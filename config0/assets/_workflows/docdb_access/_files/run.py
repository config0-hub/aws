"""DocumentDB access grant: one IAM role and one DocumentDB user for one grantee.

One grant is one internal run_definition, c0-access-<grant id>, and this workflow runs
once for it, in two steps. First the docdb-access-user script group runs on
an existing host in the cluster's VPC, through the
ssm_ec2_exec_eventbridge_install record selected by install_name, and
creates the $external user whose name is the grant
role's ARN, authenticated by MONGODB-AWS, with read or readWrite on db_name.
Then the docdb-access execgroup creates the role config0-access-<grant id>,
trusted by config0-executor-remote for the grantee only until end_time. The
role needs no permissions policy: DocumentDB checks no IAM action, the role
ARN in createUser is what lets it in. The user comes first, so a failed
script leaves no role. The tf_executor write-back records the access_grant row
after a successful apply, so the row's existence proves the role exists.

The admin login never enters Config0. master_user_secret_arn is the target
docdb row's: the Secrets Manager secret where DocumentDB keeps the cluster's
master user name and password, and rotates them every seven days. The host
script reads the login from that secret on every run, so no order row, secret
row, input variable or log carries it; only the ARN travels.

Names and row fields follow the CON-11 contract (ops work-log
2026-09-24/con-11-access-requests/contract.md, section 2b). Removing the grant
runs docdb_access_destroy, which drops the user on the same host before the
role goes; nothing here deletes one.
"""

from datetime import datetime
import json
import re

from config0_publisher.terraform import TFConstructor

TARGET_KIND = "docdb"

GRANT_ID_RE = re.compile(r"^[0-9a-f]{32}\Z")
END_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def _check_master_user_secret_arn(workflow):
    """Check the cluster secret ARN against the grant's account and region.

    DocumentDB uses the rds!cluster- prefix from the RDS management API.
    """
    prefix = (f"arn:aws:secretsmanager:{workflow.aws_default_region}:{workflow.aws_account_id}"
              ":secret:rds!cluster-")
    if not workflow.master_user_secret_arn.startswith(prefix):
        raise ValueError(f'master_user_secret_arn must start with "{prefix}", '
                         f'got "{workflow.master_user_secret_arn}"')


def _check_grant(workflow):
    if not GRANT_ID_RE.match(workflow.grant_id):
        raise ValueError(f'grant_id must be 32 lowercase hex, got "{workflow.grant_id}"')
    # UTC ISO 8601, second precision, Z suffix; strptime raises on anything else.
    datetime.strptime(workflow.end_time, END_TIME_FORMAT)


def run(wf):
    """Create the DocumentDB user before granting access through its IAM role."""

    grant_id = wf.required("grant_id", tags="tfvar", types="str")
    grantee_owner_id = wf.required("grantee_owner_id", tags="tfvar", types="str")

    # The level changes the database permissions, not the IAM role.
    level = wf.required("level", types="str", choices=["read", "read_write"])
    end_time = wf.required("end_time", tags="tfvar", types="str")
    db_endpoint = wf.required("db_endpoint", types="str")
    db_port = wf.required("db_port", types="str")
    db_name = wf.required("db_name", types="str")

    # The script runs on an existing host in the cluster's VPC.
    host = wf.required("host", types="str")

    # Select the EventBridge executor installation for the host order.
    install_name = wf.required("install_name", types="str")

    # Pass the secret ARN from the docdb record, not the admin login.
    master_user_secret_arn = wf.required("master_user_secret_arn", types="str")
    aws_default_region = wf.required("aws_default_region", tags="tfvar,db,resource,tf_exec_env", types="str")
    aws_account_id = wf.required("aws_account_id", tags="tfvar", types="str")

    wf.add_execgroup("config0-hub:::aws::docdb-access", "tf_execgroup")
    wf.add_hostgroups("config0-hub:::aws::docdb-access-user", "db_user_group")
    wf.add_subworkflow("config0-hub:::config0_core::tf_executor")

    _check_grant(wf)
    _check_master_user_secret_arn(wf)

    wf.vars.timeout = 600
    wf.verify_variables()

    role_name = f"config0-access-{grant_id}"
    role_arn = f"arn:aws:iam::{aws_account_id}:role/{role_name}"

    env_vars = {
        "METHOD": "create",
        "DB_ENDPOINT": db_endpoint,
        "DB_PORT": db_port,
        "DB_NAME": db_name,
        "DB_LEVEL": level,
        "DB_USER": role_arn,
        "DB_MASTER_USER_SECRET_ARN": master_user_secret_arn,
    }

    wf.add_groups_to_host(display=True,
                          human_description=f"Create DocumentDB user {role_name} on {db_endpoint}",
                          env_vars=json.dumps(env_vars),
                          hostname=host,
                          install_name=install_name,
                          groups=wf.db_user_group)

    # The host order's child runs the script; the role waits for it.
    wf.wait_all()

    tf = TFConstructor(workflow=wf,
                       provider="aws",
                       execgroup_name=wf.execgroups.tf_execgroup.name,
                       resource_name=role_name,
                       resource_type="access_grant")

    tf.include(values={
        "grant_id": grant_id,
        "grantee_owner_id": grantee_owner_id,
        "level": level,
        "end_time": end_time,
        "role_name": role_name,
        "role_arn": role_arn,
        "target_kind": TARGET_KIND,
        "target_name": db_endpoint,
        "db_endpoint": db_endpoint,
        "db_port": db_port,
        "db_name": db_name,
        "host": host,
        "install_name": install_name,
        # the $external user's name is the role ARN
        "db_user": role_arn,
        "aws_account_id": aws_account_id,
        "region": aws_default_region,
        "workflow_fqn": wf.workflowargs["workflow"],
    })

    wf.workflows.tf_executor.insert(display=True, **tf.get())
