"""EC2 access grant: one IAM role for one grantee on one EC2 instance.

One grant is one internal run_definition, c0-access-<grant id>, and this workflow runs
once for it. It serves two target kinds: ec2 (session, port_forward, ssh) and
ec2_windows (rdp); target_kind picks the level set. The ec2-access execgroup
creates the role config0-access-<grant id>, trusted by config0-executor-remote
for the grantee only until end_time, with one inline policy for the level,
scoped to the instance. The tf_executor write-back records the access_grant row
after a successful apply, so the row's existence proves the role exists. Names
and row fields follow the CON-11 contract (ops work-log
2026-09-24/con-11-access-requests/contract.md, section 2b). The run_definition destroy
removes the role; nothing here deletes one.
"""

from datetime import datetime
import re

from config0_publisher.terraform import TFConstructor

# The target kind limits the levels the ec2-access policy can grant.
KIND_LEVELS = {
    "ec2": ("session", "port_forward", "ssh"),
    "ec2_windows": ("rdp",),
}

GRANT_ID_RE = re.compile(r"^[0-9a-f]{32}\Z")

# The AWS name rule of the target id this workflow puts in the IAM policy; saas-api
# refuses the same shapes (AccessRequestCreate), so a typed "*" or an ARN
# fragment never widens the grant past the one target.
# EC2: "i-" and 8 or 17 hex characters
# (https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/resource-ids.html).
INSTANCE_ID_RE = re.compile(r"^i-(?:[0-9a-f]{8}|[0-9a-f]{17})\Z")

END_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def _check_grant(workflow):
    if workflow.level not in KIND_LEVELS[workflow.target_kind]:
        raise ValueError(f'level "{workflow.level}" is not a {workflow.target_kind} level; '
                         f'{workflow.target_kind} levels are {", ".join(KIND_LEVELS[workflow.target_kind])}')
    if not GRANT_ID_RE.match(workflow.grant_id):
        raise ValueError(f'grant_id must be 32 lowercase hex, got "{workflow.grant_id}"')
    # UTC ISO 8601, second precision, Z suffix; strptime raises on anything else.
    datetime.strptime(workflow.end_time, END_TIME_FORMAT)
    if not INSTANCE_ID_RE.match(workflow.instance_id):
        raise ValueError(f'instance_id must be "i-" and 8 or 17 lowercase hex, got "{workflow.instance_id}"')


def run(workflowargs):
    """Validate the target and record the instance ID with the grant."""
    workflow = newWorkflow(workflowargs)

    workflow.parse.add_required(key="grant_id",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="grantee_owner_id",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="target_kind",
                                types="str",
                                choices=["ec2", "ec2_windows"])

    # Parse the full list here. _check_grant rejects levels for the wrong kind.
    workflow.parse.add_required(key="level",
                                tags="tfvar",
                                types="str",
                                choices=["session", "port_forward", "ssh", "rdp"])

    workflow.parse.add_required(key="end_time",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="instance_id",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="aws_default_region",
                                tags="tfvar,db,resource,tf_exec_env",
                                types="str")

    workflow.parse.add_required(key="aws_account_id",
                                tags="tfvar",
                                types="str")

    workflow.add_execgroup("config0-hub:::aws::ec2-access",
                           "tf_execgroup")

    workflow.add_subworkflow("config0-hub:::config0_core::tf_executor")

    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_subworkflows()

    _check_grant(workflow)

    workflow.set_variable("timeout", 600)

    workflow.verify_variables()

    role_name = f"config0-access-{workflow.grant_id}"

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
        "target_kind": workflow.target_kind,
        "target_name": workflow.instance_id,
        "instance_id": workflow.instance_id,
        "aws_account_id": workflow.aws_account_id,
        "region": workflow.aws_default_region,
        "workflow_fqn": workflow.workflowargs["workflow"],
    })

    workflow.tf_executor.insert(display=True, **tf.get())

    return workflow.get_results()
