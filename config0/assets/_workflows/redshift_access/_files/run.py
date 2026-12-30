"""Redshift access grant: one IAM role for one grantee to log on to one database.

One grant is one internal run_definition, c0-access-<grant id>, and this workflow runs
once for it. The redshift-access execgroup creates the role
config0-access-<grant id>, trusted by config0-executor-remote for the grantee
only until end_time, with one inline policy for IAM database credentials on
the cluster's one database. No database user is created here: Redshift creates
it on the first GetClusterCredentials call with Autocreate=true, and it stays
the user's own. The tf_executor write-back records the access_grant row after
a successful apply, so the row's existence proves the role exists. Names and
row fields follow the CON-11 contract (ops work-log
2026-09-24/con-11-access-requests/contract.md, section 2b). The run_definition
destroy removes the role; nothing here deletes one.
"""

from datetime import datetime
import re

from config0_publisher.terraform import TFConstructor

TARGET_KIND = "redshift"

# GetClusterCredentials DbUser: at most 64 characters. The redshift-access
# execgroup's access_policy module derives the same name.
DB_USER_MAX = 64

GRANT_ID_RE = re.compile(r"^[0-9a-f]{32}\Z")

# The AWS name rule of the target id this workflow puts in the IAM policy; saas-api
# refuses the same shapes (AccessRequestCreate), so a typed "*" or an ARN
# fragment never widens the grant past the one target.
# Redshift ClusterIdentifier: 1 to 63 lowercase letters, digits or hyphens, a
# letter first, no trailing hyphen, no two hyphens in a row
# (https://docs.aws.amazon.com/redshift/latest/APIReference/API_CreateCluster.html).
REDSHIFT_CLUSTER_RE = re.compile(r"^(?=.{1,63}\Z)[a-z](?:-?[a-z0-9])*\Z")

# db_groups, the groups the user joins at log on: comma-separated names, each
# letters, digits and underscores (the CON-11 contract's rule); saas-api
# refuses the same shape. A "*" would allow JoinGroup on every group.
DB_GROUPS_RE = re.compile(r"^[A-Za-z0-9_]+(?:,[A-Za-z0-9_]+)*\Z")

END_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def _check_grant(workflow):
    if not GRANT_ID_RE.match(workflow.grant_id):
        raise ValueError(f'grant_id must be 32 lowercase hex, got "{workflow.grant_id}"')
    # UTC ISO 8601, second precision, Z suffix; strptime raises on anything else.
    datetime.strptime(workflow.end_time, END_TIME_FORMAT)
    if not REDSHIFT_CLUSTER_RE.match(workflow.redshift_cluster):
        raise ValueError(f'redshift_cluster must be a Redshift cluster identifier, got '
                         f'"{workflow.redshift_cluster}"')
    # The default, an empty string, joins no group.
    if workflow.db_groups and not DB_GROUPS_RE.match(workflow.db_groups):
        raise ValueError(f'db_groups must be comma-separated group names of letters, digits '
                         f'or underscores, got "{workflow.db_groups}"')


def run(wf):
    """Grant access to one Redshift database and the named database groups."""
    grant_id = wf.required("grant_id", tags="tfvar", types="str")
    grantee_owner_id = wf.required("grantee_owner_id", tags="tfvar", types="str")
    level = wf.required("level", tags="tfvar", types="str", choices=["connect"])
    end_time = wf.required("end_time", tags="tfvar", types="str")
    redshift_cluster = wf.required("redshift_cluster", tags="tfvar", types="str")
    db_name = wf.required("db_name", tags="tfvar", types="str")

    # Terraform expects a list, but the grant record keeps the comma-separated names.
    db_groups = wf.optional("db_groups", types="str", default="")
    aws_default_region = wf.required("aws_default_region", tags="tfvar,db,resource,tf_exec_env", types="str")
    aws_account_id = wf.required("aws_account_id", tags="tfvar", types="str")

    wf.add_execgroup("config0-hub:::aws::redshift-access", "tf_execgroup")
    wf.add_subworkflow("config0-hub:::config0_core::tf_executor")

    _check_grant(wf)

    wf.set_variable("db_group_names",
                    [group for group in wf.to_list(db_groups) if group],
                    tags="tfvar",
                    types="list")

    wf.vars.timeout = 600

    wf.verify_variables()

    role_name = f"config0-access-{grant_id}"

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
        "target_name": redshift_cluster,
        "redshift_cluster": redshift_cluster,
        "db_name": db_name,
        "db_groups": db_groups,
        "db_user": role_name.lower()[:DB_USER_MAX],
        "aws_account_id": aws_account_id,
        "region": aws_default_region,
        "workflow_fqn": wf.workflowargs["workflow"],
    })

    wf.workflows.tf_executor.insert(display=True, **tf.get())
