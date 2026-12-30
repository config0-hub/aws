"""Remove a database password access grant: the destroy INSTRUCTION of a
db_password grant run_definition.

The grant run_definition's destroy anchor runs this workflow (saas-api
``ACCESS_DESTROY_WORKFLOWS``) with the grant's persistent arguments plus the
generic callback_delete ones: parallel_ids names the one grant schedule. A
host order has no destroy of its own, so this workflow first runs the
db-password-access-user script group with METHOD=destroy on the same host,
which drops the user c0_<first 16 hex of the grant id> (a missing user is
done). On postgres and mysql, an RDS
database, the script logs on with the admin login it reads from the secret
master_user_secret_arn names, the grant's persistent argument, so every
removal places the drop, a retry included. On mongodb the destroy anchor
resolves the grant's input-variable set. The same administrator key arguments
as create select the values passed plainly in the drop order's env. Missing
selected values fail loud. Then delete_resources_by_time removes the
access_grant row and the permanent SSM password parameter with its secret row.
delete_schedules removes the schedules, and the final callback removes the
run_definition's SaaS traces. The drop precedes generic deletion.

With keep_database_user true (a removal whose drop cannot log on) no drop
order is placed: the database user stays, and the run logs a warning naming
it; the rest of the removal runs as usual.

Names follow the CON-11 contract (ops work-log
2026-09-24/con-11-access-requests/contract.md, sections 1 and 2b).
"""

import json

# The input-variable key arguments and their MongoDB host env names.
ADMIN_CREDENTIALS = {
    "db_admin_user": "DB_ADMIN_USER",
    "db_admin_password": "DB_ADMIN_PASSWORD",
}

# The engines of an RDS database: the script reads its admin login from the
# secret master_user_secret_arn names.
RDS_ENGINES = ("postgres", "mysql")


def _drop_user(workflow, db_user, admin_env):
    """Drop the user on the grant's host, then wait before generic deletion."""
    env_vars = {
        "METHOD": "destroy",
        "DB_ENGINE": workflow.db_engine,
        "DB_ENDPOINT": workflow.db_endpoint,
        "DB_PORT": workflow.db_port,
        "DB_NAME": workflow.db_name,
        "DB_LEVEL": workflow.level,
        "DB_USER": db_user,
        **admin_env,
    }

    workflow.add_groups_to_host(display=True,
                                human_description=f"Drop database user {db_user} on {workflow.db_endpoint}",
                                env_vars=json.dumps(env_vars),
                                hostname=workflow.host,
                                install_name=workflow.install_name,
                                groups=workflow.db_user_group)

    workflow.wait_all()


def _drop_user_on_rds(workflow, db_user):
    """An RDS database: the drop logs on with the login in the secret
    master_user_secret_arn names."""
    if not workflow.get_attr("master_user_secret_arn"):
        raise ValueError(f"master_user_secret_arn is missing from the grant's arguments: "
                         f"database user {db_user} stays on {workflow.db_endpoint}; only a "
                         f"removal with keep_database_user can leave it")
    _drop_user(workflow, db_user, {"DB_MASTER_USER_SECRET_ARN": workflow.master_user_secret_arn})


# DUP-128ad001: twin in aws/workflows/_config0_configs/db_password_access/_files/run.py
def _admin_credential(workflow, key):
    """The value the argument ``key`` selects from the grant run_definition's
    resolved input variables. The error never echoes the argument: a literal
    credential passed by mistake stays out of the log."""
    value = workflow.inputvars.get(workflow.get_attr(key))
    if not value:
        raise ValueError(f"{key} names no key of the grant Run Workflow's input variables")
    return value


def _drop_user_on_mongodb(workflow, db_user):
    # DUP-128ad002: twin in aws/workflows/_config0_configs/db_password_access/_files/run.py
    admin_env = {env_name: _admin_credential(workflow, key) for key, env_name in ADMIN_CREDENTIALS.items()}
    _drop_user(workflow, db_user, admin_env)


def run(wf):
    # The generic callback_delete arguments.
    parallel_ids = wf.required("parallel_ids", default="null")
    sequential_ids = wf.required("sequential_ids", default="null")
    keep_resources = wf.required("keep_resources", default="null")
    parallel = wf.optional("parallel", default="true")

    # A removal whose drop cannot log on (a wrong or changed admin password)
    # passes keep_database_user: no drop order, and the user stays.
    keep_database_user = wf.optional("keep_database_user", types="bool", default="false")

    # The grant's persistent arguments the drop needs.
    grant_id = wf.required("grant_id", types="str")
    wf.required("level", types="str", choices=["read", "read_write"])
    db_engine = wf.required("db_engine", types="str", choices=["mongodb", "postgres", "mysql"])
    db_endpoint = wf.required("db_endpoint", types="str")
    wf.required("db_port", types="str")
    wf.required("db_name", types="str")
    wf.required("host", types="str")
    wf.required("install_name", types="str")

    # mongodb: the same input-variable key names the create workflow takes.
    wf.optional("db_admin_user", types="str", default=None)
    wf.optional("db_admin_password", types="str", default=None)

    # postgres and mysql: the secret that holds the database's admin login.
    # Read only by a removal that drops the user.
    wf.optional("master_user_secret_arn", types="str", default=None)

    wf.add_hostgroups("config0-hub:::aws::db-password-access-user", "db_user_group")
    wf.add_subworkflow("config0-hub:::config0_core::callback_delete")

    if len(parallel_ids) != 1:
        raise ValueError(f"parallel_ids must name the one grant schedule, got {parallel_ids}")
    db_user = f"c0_{grant_id[:16]}"

    if keep_database_user:
        wf.logger.warning(f"keep_database_user: database user {db_user} stays on "
                          f"{db_endpoint}; no drop order is placed")
    elif db_engine in RDS_ENGINES:
        _drop_user_on_rds(wf, db_user)
    else:
        _drop_user_on_mongodb(wf, db_user)

    wf.workflows.callback_delete.insert(display=None, arguments={
        "parallel_ids": parallel_ids,
        "sequential_ids": sequential_ids,
        "keep_resources": keep_resources,
        "parallel": parallel,
    })
