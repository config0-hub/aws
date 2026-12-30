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


def run(wf):
    grant_id = wf.required("grant_id", tags="tfvar", types="str")
    grantee_owner_id = wf.required("grantee_owner_id", tags="tfvar", types="str")

    # Keep the choices in sync with the policy ARNs in aws-account-access/main.tf.
    level = wf.required("level",
                        tags="tfvar",
                        types="str",
                        choices=["read_only", "view_only", "power_user",
                                 "admin", "security_audit", "billing"])

    end_time = wf.required("end_time", tags="tfvar", types="str")
    aws_default_region = wf.required("aws_default_region", tags="tfvar,db,resource,tf_exec_env", types="str")
    aws_account_id = wf.required("aws_account_id", tags="tfvar", types="str")

    wf.add_execgroup("config0-hub:::aws::aws-account-access", "tf_execgroup")

    wf.add_subworkflow("config0-hub:::config0_core::tf_executor")

    _check_grant(wf)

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
        "target_name": aws_account_id,
        "aws_account_id": aws_account_id,
        "region": aws_default_region,
        "workflow_fqn": wf.workflowargs["workflow"],
    })

    wf.workflows.tf_executor.insert(display=True, **tf.get())
