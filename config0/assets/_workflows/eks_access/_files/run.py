"""EKS access grant: one IAM role for one grantee on one EKS cluster.

One grant is one internal run_definition, c0-access-<grant id>, and this workflow runs
once for it. The eks-access execgroup creates the role
config0-access-<grant id>, trusted by config0-executor-remote for the grantee
only until end_time, with one EKS access entry and one policy association at
the grant's level. The tf_executor write-back records the access_grant row
after a successful apply, so the row's existence proves the role exists.
Names and row fields follow the CON-11 contract (ops work-log
2026-09-24/con-11-access-requests/contract.md). The run_definition destroy removes
the role; nothing here deletes one.
"""

from datetime import datetime
import re

from config0_publisher.terraform import TFConstructor

TARGET_KIND = "eks"

# level -> scope. Fixed per workflow version; the eks-access execgroup's main.tf
# carries the same table with the EKS access policy per level.
LEVEL_SCOPES = {
    "view": "cluster",
    "edit": "namespace",
    "admin": "namespace",
    "cluster_admin": "cluster",
}

GRANT_ID_RE = re.compile(r"^[0-9a-f]{32}\Z")

# The AWS name rule of the target id this workflow puts in the IAM policy; saas-api
# refuses the same shapes (AccessRequestCreate), so a typed "*" or an ARN
# fragment never widens the grant past the one target.
# EKS cluster name: 1 to 100, ^[0-9A-Za-z][A-Za-z0-9\-_]*
# (https://docs.aws.amazon.com/eks/latest/APIReference/API_CreateCluster.html).
EKS_CLUSTER_RE = re.compile(r"^[0-9A-Za-z][A-Za-z0-9_-]{0,99}\Z")

END_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def _namespaces(workflow):
    """The grant's namespaces; at least one for a namespace-scoped level."""
    namespaces = [ns for ns in workflow.to_list(workflow.access_namespaces) if ns]
    if LEVEL_SCOPES[workflow.level] == "namespace" and not namespaces:
        raise ValueError(f'level "{workflow.level}" needs at least one namespace in access_namespaces')
    return namespaces


def _check_grant(workflow):
    if not GRANT_ID_RE.match(workflow.grant_id):
        raise ValueError(f'grant_id must be 32 lowercase hex, got "{workflow.grant_id}"')
    # UTC ISO 8601, second precision, Z suffix; strptime raises on anything else.
    datetime.strptime(workflow.end_time, END_TIME_FORMAT)
    if not EKS_CLUSTER_RE.match(workflow.eks_cluster):
        raise ValueError(f'eks_cluster must be up to 100 letters, digits, hyphens or '
                         f'underscores, a letter or digit first, got "{workflow.eks_cluster}"')


def run(wf):
    grant_id = wf.required("grant_id", tags="tfvar", types="str")
    grantee_owner_id = wf.required("grantee_owner_id", tags="tfvar", types="str")
    level = wf.required("level", tags="tfvar", types="str", choices=["view", "edit", "admin", "cluster_admin"])
    end_time = wf.required("end_time", tags="tfvar", types="str")

    # comma-separated; the namespaces of an edit or admin grant
    wf.required("access_namespaces", types="str")
    eks_cluster = wf.required("eks_cluster", tags="tfvar", types="str")
    aws_default_region = wf.required("aws_default_region", tags="tfvar,db,resource,tf_exec_env", types="str")
    aws_account_id = wf.required("aws_account_id", tags="tfvar", types="str")

    wf.add_execgroup("config0-hub:::aws::eks-access", "tf_execgroup")
    wf.add_subworkflow("config0-hub:::config0_core::tf_executor")

    _check_grant(wf)
    wf.set_variable("namespaces", _namespaces(wf), tags="tfvar", types="list")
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
        "target_name": eks_cluster,
        "aws_account_id": aws_account_id,
        "region": aws_default_region,
        "workflow_fqn": wf.workflowargs["workflow"],
    })

    wf.workflows.tf_executor.insert(display=True, **tf.get())
