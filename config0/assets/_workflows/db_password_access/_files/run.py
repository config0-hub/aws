"""Database password access grant: one temporary database user with a
generated password for one grantee, on an engine with no IAM authentication.

One grant is one internal run_definition, c0-access-<grant id>, and this workflow runs
once for it, in two jobs. The create job generates the password, writes it
permanently to the user's Parameter Store with a path-only secret row, and runs
the db-password-access-user script group on an existing host in the
database's VPC, through the ssm_ec2_exec install install_name selects. The
script creates the user c0_<first 16 hex of the grant id> with that password
and the level's grants on db_name. On the create job's success, the record
job writes the access_grant row, so the row's existence proves the user
exists. There is no IAM role and no Terraform: nothing in AWS is created, so
the row is record-only, written on the on_success edge as the
ssm_ec2_exec_eventbridge_install add-on writes its addon row. QHost's
access-session reads the password back through the hub's ssm_read for the
grantee.

The admin login, by engine. postgres and mysql are an RDS database:
master_user_secret_arn is the target rds row's, the Secrets Manager secret
where RDS keeps the master user name and password and rotates them every
seven days, and the host script reads the login from it on every run, so
Config0 copies none. mongodb: db_admin_user and db_admin_password each name
a key of the grant run_definition's resolved input variables. The workflow passes those
values plainly in the host order's env. Only the generated grant password
uses secret:::<name> to read its permanent SSM parameter.

Names and row fields follow the CON-11 contract (ops work-log
2026-09-24/con-11-access-requests/contract.md, section 2b). No engine expires
the user: once end_time passes QHost refuses to hand the password out, and
the user is dropped only when the grant is removed, by
db_password_access_destroy on the same host; nothing here deletes one.
"""

from datetime import datetime
import json
import re
import secrets
import string

TARGET_KIND = "db_password"

GRANT_ID_RE = re.compile(r"^[0-9a-f]{32}\Z")
END_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

# The input-variable key arguments and their MongoDB host env names.
ADMIN_CREDENTIALS = {
    "db_admin_user": "DB_ADMIN_USER",
    "db_admin_password": "DB_ADMIN_PASSWORD",
}

# The engines of an RDS database: the script reads its admin login from the
# secret master_user_secret_arn names.
RDS_ENGINES = ("postgres", "mysql")

# The grant user's password: its permanent SSM secret name, its length, and
# its alphabet, the [a-z0-9] the db-password-access-user script checks.
PASSWORD_SECRET = "db_password"
PASSWORD_SIZE = 32
PASSWORD_ALPHABET = string.ascii_lowercase + string.digits


def _check_grant(workflow):
    if not GRANT_ID_RE.match(workflow.grant_id):
        raise ValueError(f'grant_id must be 32 lowercase hex, got "{workflow.grant_id}"')
    # UTC ISO 8601, second precision, Z suffix; strptime raises on anything else.
    datetime.strptime(workflow.end_time, END_TIME_FORMAT)
    # MySQL and MariaDB read % in a GRANT's database name as "any characters":
    # a grant on it would reach every database on the instance.
    if "%" in workflow.db_name:
        raise ValueError(f'db_name must not contain "%", got "{workflow.db_name}"')


# DUP-128ad001: twin in aws/workflows/_config0_configs/db_password_access_destroy/_files/run.py
def _admin_credential(workflow, key):
    """The value the argument ``key`` selects from the grant run_definition's
    resolved input variables. The error never echoes the argument: a literal
    credential passed by mistake stays out of the log."""
    value = workflow.inputvars.get(workflow.get_attr(key))
    if not value:
        raise ValueError(f"{key} names no key of the grant Run Workflow's input variables")
    return value


def _check_master_user_secret_arn(workflow):
    """The secret RDS made for a DB instance's master login, in the grant's
    account and region: RDS names it rds!db-<id>, and the host's instance role
    reads only those."""
    prefix = (f"arn:aws:secretsmanager:{workflow.aws_default_region}:{workflow.aws_account_id}"
              ":secret:rds!db-")
    arn = workflow.get_attr("master_user_secret_arn") or ""
    if not arn.startswith(prefix):
        raise ValueError(f'db_engine {workflow.db_engine}: master_user_secret_arn must start '
                         f'with "{prefix}", got "{arn}"')


def _admin_login_env(workflow):
    """Pass the RDS secret ARN or the resolved MongoDB admin login to the host."""
    if workflow.db_engine in RDS_ENGINES:
        _check_master_user_secret_arn(workflow)
        return {"DB_MASTER_USER_SECRET_ARN": workflow.master_user_secret_arn}
    # DUP-128ad002: twin in aws/workflows/_config0_configs/db_password_access_destroy/_files/run.py
    return {env_name: _admin_credential(workflow, key) for key, env_name in ADMIN_CREDENTIALS.items()}


def _draw_password():
    """The grant user's password, drawn with secrets: it is a credential,
    not an id, so it does not come from workflow.random_id."""
    return "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(PASSWORD_SIZE))


def _db_user(workflow):
    """c0_ and the first 16 hex of the grant id, 19 characters, inside
    MySQL's 32; also a valid PostgreSQL and MongoDB user name."""
    return f"c0_{workflow.grant_id[:16]}"


class Main(newSchedWorkflow):

    def __init__(self, workflowargs):
        newSchedWorkflow.__init__(self, workflowargs)

        self.parse.add_required(key="grant_id",
                                types="str")

        self.parse.add_required(key="grantee_owner_id",
                                types="str")

        # level -> the user's grants on db_name: read or read_write.
        self.parse.add_required(key="level",
                                types="str",
                                choices=["read", "read_write"])

        self.parse.add_required(key="end_time",
                                types="str")

        self.parse.add_required(key="db_engine",
                                types="str",
                                choices=["mongodb", "postgres", "mysql"])

        self.parse.add_required(key="db_endpoint",
                                types="str")

        self.parse.add_required(key="db_port",
                                types="str")

        self.parse.add_required(key="db_name",
                                types="str")

        # hostname of the server record in the VPC the script runs on
        self.parse.add_required(key="host",
                                types="str")

        # selects the ssm_ec2_exec_eventbridge install the host order runs
        # through, and whose KMS key seals the host package
        self.parse.add_required(key="install_name",
                                types="str")

        # mongodb: each names a key of the grant run_definition's input variables
        self.parse.add_optional(key="db_admin_user",
                                types="str",
                                default=None)

        self.parse.add_optional(key="db_admin_password",
                                types="str",
                                default=None)

        # postgres and mysql: the target rds row's, the secret that holds the
        # database's admin login
        self.parse.add_optional(key="master_user_secret_arn",
                                types="str",
                                default=None)

        self.parse.add_required(key="aws_default_region",
                                types="str")

        self.parse.add_required(key="aws_account_id",
                                types="str")

        self.workflow.add_hostgroups("config0-hub:::aws::db-password-access-user",
                                     "db_user_group")

        self.workflow.init_hostgroups()

    def run_create(self):
        workflow = self.workflow

        workflow.init_variables()

        _check_grant(workflow)

        workflow.set_variable("timeout", 600)

        workflow.verify_variables()

        db_user = _db_user(workflow)

        admin_login_env = _admin_login_env(workflow)

        # The permanent SSM parameter is read by the host order and QHost.
        # QHost refuses issuance at end_time; explicit removal deletes it.
        workflow.add_secret(name=PASSWORD_SECRET,
                            value=_draw_password())

        env_vars = {
            "METHOD": "create",
            "DB_ENGINE": workflow.db_engine,
            "DB_ENDPOINT": workflow.db_endpoint,
            "DB_PORT": workflow.db_port,
            "DB_NAME": workflow.db_name,
            "DB_LEVEL": workflow.level,
            "DB_USER": db_user,
            "DB_PASSWORD": f"secret:::{PASSWORD_SECRET}",
            **admin_login_env,
        }

        workflow.add_groups_to_host(display=True,
                                    human_description=f"Create database user {db_user} on {workflow.db_endpoint}",
                                    env_vars=json.dumps(env_vars),
                                    hostname=workflow.host,
                                    install_name=workflow.install_name,
                                    groups=workflow.db_user_group)

        # The host order's child runs the script; the job settles only after
        # it, so the record job's on_success edge follows the script.
        return workflow.wait_all()

    def run_record(self):
        workflow = self.workflow

        workflow.init_variables()

        _check_grant(workflow)

        workflow.verify_variables()

        # name is the role name rule of every other kind, so the row's _id is
        # the one QHost's access-session reads by primary key, although this
        # kind has no role.
        return workflow.record_resource(values={
            "resource_type": "access_grant",
            "provider": "aws",
            "name": f"config0-access-{workflow.grant_id}",
            "grant_id": workflow.grant_id,
            "grantee_owner_id": workflow.grantee_owner_id,
            "level": workflow.level,
            "end_time": workflow.end_time,
            "target_kind": TARGET_KIND,
            "target_name": workflow.db_endpoint,
            "db_engine": workflow.db_engine,
            "db_endpoint": workflow.db_endpoint,
            "db_port": workflow.db_port,
            "db_name": workflow.db_name,
            "host": workflow.host,
            "install_name": workflow.install_name,
            "db_user": _db_user(workflow),
            "aws_account_id": workflow.aws_account_id,
            "region": workflow.aws_default_region,
            "workflow_fqn": workflow.workflowargs["workflow"],
        })

    def run(self):
        self.add_job("create")
        self.add_job("record")

        return self.finalize_jobs()

    def schedule(self):
        # The row is written only on the create job's success.
        sched = self.new_schedule()
        sched.job = "create"
        sched.archive.run_timeout = 900
        sched.archive.timewait = 120
        sched.human_description = "Create the grant's database user"
        sched.on_success = ["record"]
        self.add_schedule()

        sched = self.new_schedule()
        sched.job = "record"
        sched.archive.run_timeout = 300
        sched.archive.timewait = 30
        sched.human_description = "Record the access grant"
        self.add_schedule()

        return self.get_schedules()
