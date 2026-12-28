"""Grant ECS Exec access to tasks in the target service's cluster.

The access_grant record identifies one service. The ecs-access policy scopes
DescribeServices to that service but allows ExecuteCommand on every task in
the cluster. The role trusts config0-executor-remote for the grantee until
end_time. Destroying the internal run_definition removes the role. See CON-11, section 2b.
"""

from datetime import datetime
import re

from config0_publisher.terraform import TFConstructor

TARGET_KIND = "ecs"

GRANT_ID_RE = re.compile(r"^[0-9a-f]{32}\Z")

# The AWS name rule of the target id this workflow puts in the IAM policy; saas-api
# refuses the same shapes (AccessRequestCreate), so a typed "*" or an ARN
# fragment never widens the grant past the one target.
# ECS clusterName and serviceName: up to 255 letters, digits, underscores and
# hyphens (https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_CreateCluster.html,
# https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_CreateService.html).
ECS_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,255}\Z")

END_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def _check_grant(workflow):
    if not GRANT_ID_RE.match(workflow.grant_id):
        raise ValueError(f'grant_id must be 32 lowercase hex, got "{workflow.grant_id}"')
    # UTC ISO 8601, second precision, Z suffix; strptime raises on anything else.
    datetime.strptime(workflow.end_time, END_TIME_FORMAT)
    for field in ("ecs_cluster", "ecs_service"):
        value = getattr(workflow, field)
        if not ECS_NAME_RE.match(value):
            raise ValueError(f'{field} must be up to 255 letters, digits, underscores or '
                             f'hyphens, got "{value}"')


def run(workflowargs):
    workflow = newWorkflow(workflowargs)

    workflow.parse.add_required(key="grant_id",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="grantee_owner_id",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="level",
                                tags="tfvar",
                                types="str",
                                choices=["exec"])

    workflow.parse.add_required(key="end_time",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="ecs_cluster",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="ecs_service",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="aws_default_region",
                                tags="tfvar,db,resource,tf_exec_env",
                                types="str")

    workflow.parse.add_required(key="aws_account_id",
                                tags="tfvar",
                                types="str")

    workflow.add_execgroup("config0-hub:::aws::ecs-access",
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
        "target_kind": TARGET_KIND,
        "target_name": f"{workflow.ecs_cluster}/{workflow.ecs_service}",
        "ecs_cluster": workflow.ecs_cluster,
        "ecs_service": workflow.ecs_service,
        "aws_account_id": workflow.aws_account_id,
        "region": workflow.aws_default_region,
        "workflow_fqn": workflow.workflowargs["workflow"],
    })

    workflow.tf_executor.insert(display=True, **tf.get())

    return workflow.get_results()
