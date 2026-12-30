"""Remove an RDS access grant: the destroy INSTRUCTION of an rds grant run_definition.

The grant run_definition's destroy anchor runs this workflow (saas-api
``ACCESS_DESTROY_WORKFLOWS``) with the grant's persistent arguments plus the
generic callback_delete ones: parallel_ids names the one grant schedule. A
host order has no destroy of its own, so this workflow first runs the
rds-access-user script group with METHOD=destroy on the same host, which drops
the grant's database user. The script logs on with the admin login it reads
from the secret master_user_secret_arn names, the grant's persistent argument,
so the removal needs no input variables and no sealed row. A missing user is
done, so every removal places the drop, a retry included. Then, exactly as
callback_delete does, delete_resources_by_time removes the Terraform-backed
role and the access_grant row, delete_schedules removes the schedules, and the
final callback removes the run_definition's SaaS traces.

With keep_database_user true (a removal whose drop cannot log on: the
database, the host or the secret is gone) no drop order is placed: the
database user stays, and the run logs a warning naming it; the rest of the
removal runs as usual.

Names follow the CON-11 contract (ops work-log
2026-09-24/con-11-access-requests/contract.md, sections 1 and 2b).
"""

import json


def _drop_user(workflow, db_user):
    """Run the script group with METHOD=destroy on the grant's host, logging
    on with the login in the secret master_user_secret_arn names, and wait for
    it before the generic delete."""
    if not workflow.get_attr("master_user_secret_arn"):
        raise ValueError(f"master_user_secret_arn is missing from the grant's arguments: "
                         f"database user {db_user} stays on {workflow.db_endpoint}; only a "
                         f"removal with keep_database_user can leave it")
    env_vars = {
        "METHOD": "destroy",
        "DB_ENGINE": workflow.db_engine,
        "DB_ENDPOINT": workflow.db_endpoint,
        "DB_PORT": workflow.db_port,
        "DB_NAME": workflow.db_name,
        "DB_LEVEL": workflow.level,
        "DB_USER": db_user,
        "DB_MASTER_USER_SECRET_ARN": workflow.master_user_secret_arn,
    }

    workflow.add_groups_to_host(display=True,
                                human_description=f"Drop database user {db_user} on {workflow.db_endpoint}",
                                env_vars=json.dumps(env_vars),
                                hostname=workflow.host,
                                install_name=workflow.install_name,
                                groups=workflow.db_user_group)

    workflow.wait_all()


def run(wf):
    # The generic callback_delete arguments.
    parallel_ids = wf.required("parallel_ids", default="null")
    sequential_ids = wf.required("sequential_ids", default="null")
    keep_resources = wf.required("keep_resources", default="null")
    parallel = wf.optional("parallel", default="true")

    # A removal whose drop cannot log on (the database, the host or the
    # secret is gone) passes keep_database_user: no drop order, and the user
    # stays.
    keep_database_user = wf.optional("keep_database_user", types="bool", default="false")

    # The grant's persistent arguments the drop needs.
    grant_id = wf.required("grant_id", types="str")
    wf.required("level", types="str", choices=["connect", "read_only", "read_write"])
    wf.required("db_engine", types="str", choices=["postgres", "mysql", "mariadb"])
    db_endpoint = wf.required("db_endpoint", types="str")
    wf.required("db_port", types="str")
    wf.required("db_name", types="str")
    wf.required("host", types="str")
    wf.required("install_name", types="str")

    # The secret that holds the database's admin login. Read only by a
    # removal that drops the user, so keep_database_user works without it.
    wf.optional("master_user_secret_arn", types="str", default=None)

    wf.add_hostgroups("config0-hub:::aws::rds-access-user", "db_user_group")
    wf.add_subworkflow("config0-hub:::config0_core::callback_delete")

    if len(parallel_ids) != 1:
        raise ValueError(f"parallel_ids must name the one grant schedule, got {parallel_ids}")

    db_user = f"c0_{grant_id[:16]}"

    if keep_database_user:
        wf.logger.warning(f"keep_database_user: database user {db_user} stays on "
                          f"{db_endpoint}; no drop order is placed")
    else:
        _drop_user(wf, db_user)

    wf.workflows.callback_delete.insert(display=None, arguments={
        "parallel_ids": parallel_ids,
        "sequential_ids": sequential_ids,
        "keep_resources": keep_resources,
        "parallel": parallel,
    })
