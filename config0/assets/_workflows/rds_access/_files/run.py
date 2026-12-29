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


def run(workflowargs):
    """Create the database user before granting its IAM role permission to connect."""
    workflow = newWorkflow(workflowargs)

    workflow.parse.add_required(key="grant_id",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="grantee_owner_id",
                                tags="tfvar",
                                types="str")

    # IAM controls login. The script applies the level's database permissions.
    workflow.parse.add_required(key="level",
                                tags="tfvar",
                                types="str",
                                choices=["connect", "read_only", "read_write"])

    workflow.parse.add_required(key="end_time",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="db_engine",
                                types="str",
                                choices=["postgres", "mysql", "mariadb"])

    workflow.parse.add_required(key="db_endpoint",
                                types="str")

    workflow.parse.add_required(key="db_port",
                                types="str")

    workflow.parse.add_required(key="db_name",
                                types="str")

    # the DbiResourceId, or an Aurora cluster's DbClusterResourceId
    workflow.parse.add_required(key="db_resource_id",
                                tags="tfvar",
                                types="str")

    # The script runs on an existing host in the database's VPC.
    workflow.parse.add_required(key="host",
                                types="str")

    # Select the EventBridge executor installation for the host order.
    workflow.parse.add_required(key="install_name",
                                types="str")

    # Pass the secret ARN from the rds record, not the admin login.
    workflow.parse.add_required(key="master_user_secret_arn",
                                types="str")

    workflow.parse.add_required(key="aws_default_region",
                                tags="tfvar,db,resource,tf_exec_env",
                                types="str")

    workflow.parse.add_required(key="aws_account_id",
                                tags="tfvar",
                                types="str")

    workflow.add_execgroup("config0-hub:::aws::rds-access",
                           "tf_execgroup")

    workflow.add_hostgroups("config0-hub:::aws::rds-access-user",
                            "db_user_group")

    workflow.add_subworkflow("config0-hub:::config0_core::tf_executor")

    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_hostgroups()
    workflow.init_subworkflows()

    _check_grant(workflow)
    _check_master_user_secret_arn(workflow)

    workflow.set_variable("timeout", 600)

    workflow.verify_variables()

    role_name = f"config0-access-{workflow.grant_id}"
    # 19 characters, inside MySQL's 32; the rds-access execgroup's
    # access_policy module derives the same name.
    db_user = f"c0_{workflow.grant_id[:16]}"

    env_vars = {
        "METHOD": "create",
        "DB_ENGINE": workflow.db_engine,
        "DB_ENDPOINT": workflow.db_endpoint,
        "DB_PORT": workflow.db_port,
        "DB_NAME": workflow.db_name,
        "DB_LEVEL": workflow.level,
        "DB_USER": db_user,
        "DB_MASTER_USER_SECRET_ARN": workflow.master_user_secret_arn,
    }

    workflow.add_groups_to_host(display=True,
                                human_description=f"Create database user {db_user} on {workflow.db_endpoint}",
                                env_vars=json.dumps(env_vars),
                                hostname=workflow.host,
                                install_name=workflow.install_name,
                                groups=workflow.db_user_group)

    # The host order's child runs the script; the role waits for it.
    workflow.wait_all()

    tf = TFConstructor(workflow=workflow,
                       provider="aws",
                       execgroup_name=workflow.tf_execgroup.name,
                       resource_name=role_name,
                       resource_type="access_grant")

    tf.include(values={
        "grant_id": workflow.grant_id,
        "grantee_owner_id": workflow.grantee_owner_id,
        "level": workflow.level,
        "end_time": workflow.end_time,
        "role_name": role_name,
        "role_arn": f"arn:aws:iam::{workflow.aws_account_id}:role/{role_name}",
        "target_kind": TARGET_KIND,
        "target_name": workflow.db_endpoint,
        "db_engine": workflow.db_engine,
        "db_endpoint": workflow.db_endpoint,
        "db_port": workflow.db_port,
        "db_name": workflow.db_name,
        "db_resource_id": workflow.db_resource_id,
        "host": workflow.host,
        "install_name": workflow.install_name,
        "db_user": db_user,
        "aws_account_id": workflow.aws_account_id,
        "region": workflow.aws_default_region,
        "workflow_fqn": workflow.workflowargs["workflow"],
    })

    workflow.tf_executor.insert(display=True, **tf.get())

    return workflow.get_results()
