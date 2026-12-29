"""AWS account access grant: one IAM role for one grantee in one AWS account.

The aws-account-access execgroup attaches the managed policy for the chosen
level and an inline deny for Config0 secrets in Parameter Store. Only
config0-executor-remote can assume the role for the grantee before end_time.

tf_executor records the access_grant after apply. Destroying the internal
run_definition c0-access-<grant id> removes the role. See CON-11, section 2b.
"""

from datetime import datetime
import re

from config0_publisher.terraform import TFConstructor

TARGET_KIND = "aws_account"

GRANT_ID_RE = re.compile(r"^[0-9a-f]{32}\Z")
END_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def _check_grant(workflow):
    if not GRANT_ID_RE.match(workflow.grant_id):
        raise ValueError(f'grant_id must be 32 lowercase hex, got "{workflow.grant_id}"')
    # UTC ISO 8601, second precision, Z suffix; strptime raises on anything else.
    datetime.strptime(workflow.end_time, END_TIME_FORMAT)


def run(workflowargs):
    workflow = newWorkflow(workflowargs)

    workflow.parse.add_required(key="grant_id",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="grantee_owner_id",
                                tags="tfvar",
                                types="str")

    # Keep the choices in sync with the policy ARNs in aws-account-access/main.tf.
    workflow.parse.add_required(key="level",
                                tags="tfvar",
                                types="str",
                                choices=["read_only", "view_only", "power_user",
                                         "admin", "security_audit", "billing"])

    workflow.parse.add_required(key="end_time",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_required(key="aws_default_region",
                                tags="tfvar,db,resource,tf_exec_env",
                                types="str")

    workflow.parse.add_required(key="aws_account_id",
                                tags="tfvar",
                                types="str")

    workflow.add_execgroup("config0-hub:::aws::aws-account-access",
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
        "target_name": workflow.aws_account_id,
        "aws_account_id": workflow.aws_account_id,
        "region": workflow.aws_default_region,
        "workflow_fqn": workflow.workflowargs["workflow"],
    })

    workflow.tf_executor.insert(display=True, **tf.get())

    return workflow.get_results()
