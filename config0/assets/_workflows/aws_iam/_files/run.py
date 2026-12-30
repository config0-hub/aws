"""
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""

from config0_publisher.terraform import TFConstructor


def _get_default_policy(workflow):
    """Replace the default statement if the caller supplies any allows or denies."""
    actions = [
        "s3:*",
        "lambda:*",
        "ecr:*",
        "ec2:*",
        "ssm:*",
        "eks:*",
        "rds:*"
    ]

    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Action": actions,
                "Effect": "Allow",
                "Resource": "*"
            }
        ]
    }

    if workflow.get_attr("allows_hash") or workflow.get_attr("denies_hash"):
        policy["Statement"] = []

    if workflow.get_attr("denies_hash"):
        denies = workflow.b64_decode(workflow.denies_hash)

        for _deny in denies:
            _statement = {
                "Action": _deny["actions"],
                "Effect": "Deny",
                "Resource": _deny["resources"]
            }

            policy["Statement"].append(_statement)

    if workflow.get_attr("allows_hash"):
        allows = workflow.b64_decode(workflow.allows_hash)

        for _allow in allows:
            _statement = {
                "Action": _allow["actions"],
                "Effect": "Allow",
                "Resource": _allow["resources"]
            }

            policy["Statement"].append(_statement)

    return policy


def run(wf):
    """Declare an IAM user, its access key and an attached policy."""
    wf.required("iam_name", tags="resource,db,tf_exec_env,tfvar", types="str")
    policy_name = wf.required("policy_name", tags="resource,db,tf_exec_env,tfvar", types="str")
    wf.optional("aws_default_region", default="eu-west-1", tags="tfvar,db,resource,tf_exec_env", types="str")

    # A complete policy takes precedence over individual statements.
    policy_hash = wf.optional("policy_hash")
    wf.optional("allows_hash")
    wf.optional("denies_hash")

    wf.add_execgroup("config0-hub:::aws::iam-keys", "tf_execgroup")

    wf.add_subworkflow('config0-hub:::config0_core::tf_executor')

    if wf.get_attr("policy_hash"):
        policy = wf.b64_decode(str(policy_hash).strip())
    else:
        policy = _get_default_policy(wf)

    wf.set_variable("policy",
                    wf.b64_encode(policy),
                    tags="tfvar",
                    types="str")

    wf.vars.timeout = 600

    wf.verify_variables()

    tf = TFConstructor(workflow=wf,
                       provider="aws",
                       terraform_type="aws_iam_access_key",
                       execgroup_name=wf.execgroups.tf_execgroup.name,
                       resource_name=policy_name,
                       resource_type="credentials")

    tf.include(keys=["id", "secret"], values={"cred_type": "aws"})

    tf.include(maps={
        "values": {
            "AWS_ACCESS_KEY_ID": "id",
            "AWS_SECRET_ACCESS_KEY": "secret"
        }
    })

    tf.exclude(keys=["ses_smtp_password_v4"])

    wf.workflows.tf_executor.insert(display=True, **tf.get())
