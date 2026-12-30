"""RDS access grant: one IAM role and one database user for one grantee.

One grant is one internal run_definition, c0-access-<grant id>, and this workflow runs
once for it, in two steps. First the rds-access-user script group runs on an
existing host in the database's VPC, through the
ssm_ec2_exec_eventbridge_install record selected by install_name, and
creates the database user c0_<first 16 hex of the
grant id> with IAM authentication and the level's grants on db_name. Then the
rds-access execgroup creates the role config0-access-<grant id>, trusted by
config0-executor-remote for the grantee only until end_time, with one inline
policy for rds-db:connect as that user. The user comes first, so a failed
script leaves no role. The tf_executor write-back records the access_grant row
after a successful apply, so the row's existence proves the role exists.

The admin login never enters Config0. master_user_secret_arn is the target rds
row's: the Secrets Manager secret where RDS keeps the database's master user
name and password, and rotates them every seven days. The host script reads
the login from that secret on every run, so no order row, secret row, input
variable or log carries it; only the ARN travels.

Names and row fields follow the CON-11 contract (ops work-log
2026-09-24/con-11-access-requests/contract.md, section 2b). Removing the grant
runs rds_access_destroy, which drops the user on the same host before the
role goes; nothing here deletes one.
"""

from datetime import datetime
import json
import re

from config0_publisher.terraform import TFConstructor

TARGET_KIND = "rds"

GRANT_ID_RE = re.compile(r"^[0-9a-f]{32}\Z")
END_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def _check_master_user_secret_arn(workflow):
    """Match the secret to the grant's instance or cluster, account and region."""
    kind = "cluster" if workflow.db_resource_id.startswith("cluster-") else "db"
    prefix = (f"arn:aws:secretsmanager:{workflow.aws_default_region}:{workflow.aws_account_id}"
              f":secret:rds!{kind}-")
    if not workflow.master_user_secret_arn.startswith(prefix):
        raise ValueError(f'master_user_secret_arn must start with "{prefix}", '
                         f'got "{workflow.master_user_secret_arn}"')


def _check_grant(workflow):
    if not GRANT_ID_RE.match(workflow.grant_id):
        raise ValueError(f'grant_id must be 32 lowercase hex, got "{workflow.grant_id}"')
    # UTC ISO 8601, second precision, Z suffix; strptime raises on anything else.
    datetime.strptime(workflow.end_time, END_TIME_FORMAT)
    # MySQL and MariaDB read % in a GRANT's database name as "any characters":
    # a grant on it would reach every database on the instance.
    if "%" in workflow.db_name:
        raise ValueError(f'db_name must not contain "%", got "{workflow.db_name}"')


def run(wf):
    """Create the database user before granting its IAM role permission to connect."""
    grant_id = wf.required("grant_id", tags="tfvar", types="str")
    grantee_owner_id = wf.required("grantee_owner_id", tags="tfvar", types="str")

    # IAM controls login. The script applies the level's database permissions.
    level = wf.required("level", tags="tfvar", types="str", choices=["connect", "read_only", "read_write"])
    end_time = wf.required("end_time", tags="tfvar", types="str")
    db_engine = wf.required("db_engine", types="str", choices=["postgres", "mysql", "mariadb"])
    db_endpoint = wf.required("db_endpoint", types="str")
    db_port = wf.required("db_port", types="str")
    db_name = wf.required("db_name", types="str")

    # the DbiResourceId, or an Aurora cluster's DbClusterResourceId
    db_resource_id = wf.required("db_resource_id", tags="tfvar", types="str")

    # The script runs on an existing host in the database's VPC.
    host = wf.required("host", types="str")

    # Select the EventBridge executor installation for the host order.
    install_name = wf.required("install_name", types="str")

    # Pass the secret ARN from the rds record, not the admin login.
    master_user_secret_arn = wf.required("master_user_secret_arn", types="str")
    aws_default_region = wf.required("aws_default_region", tags="tfvar,db,resource,tf_exec_env", types="str")
    aws_account_id = wf.required("aws_account_id", tags="tfvar", types="str")

    wf.add_execgroup("config0-hub:::aws::rds-access", "tf_execgroup")
    wf.add_hostgroups("config0-hub:::aws::rds-access-user", "db_user_group")
    wf.add_subworkflow("config0-hub:::config0_core::tf_executor")

    _check_grant(wf)
    _check_master_user_secret_arn(wf)

    wf.vars.timeout = 600

    wf.verify_variables()

    role_name = f"config0-access-{grant_id}"
    # 19 characters, inside MySQL's 32; the rds-access execgroup's
    # access_policy module derives the same name.
    db_user = f"c0_{grant_id[:16]}"

    env_vars = {
        "METHOD": "create",
        "DB_ENGINE": db_engine,
        "DB_ENDPOINT": db_endpoint,
        "DB_PORT": db_port,
        "DB_NAME": db_name,
        "DB_LEVEL": level,
        "DB_USER": db_user,
        "DB_MASTER_USER_SECRET_ARN": master_user_secret_arn,
    }

    wf.add_groups_to_host(display=True,
                          human_description=f"Create database user {db_user} on {db_endpoint}",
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
        "role_arn": f"arn:aws:iam::{aws_account_id}:role/{role_name}",
        "target_kind": TARGET_KIND,
        "target_name": db_endpoint,
        "db_engine": db_engine,
        "db_endpoint": db_endpoint,
        "db_port": db_port,
        "db_name": db_name,
        "db_resource_id": db_resource_id,
        "host": host,
        "install_name": install_name,
        "db_user": db_user,
        "aws_account_id": aws_account_id,
        "region": aws_default_region,
        "workflow_fqn": wf.workflowargs["workflow"],
    })

    wf.workflows.tf_executor.insert(display=True, **tf.get())
