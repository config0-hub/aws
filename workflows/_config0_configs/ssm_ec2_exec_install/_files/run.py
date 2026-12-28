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


def run(workflowargs):
    """Install the SSM executor that waits for task-token callbacks from EC2."""
    workflow = newWorkflow(workflowargs)

    workflow.parse.add_optional(key="aws_region",
                                default="ap-northeast-1",
                                tags="tfvar",
                                types="str")

    workflow.add_execgroup("config0-hub:::aws::ssm_ec2_exec_install",
                           "tf_execgroup")

    workflow.add_subworkflow('config0-hub:::config0_core::tf_executor')

    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_subworkflows()

    tf = TFConstructor(workflow=workflow,
                       execgroup_name=workflow.tf_execgroup.name,
                       provider="aws",
                       resource_name="ssm_ec2_exec",
                       resource_type="ssm_ec2_exec_install")

    # Terraform reads aws_region. The publisher needs aws_default_region
    # on the resource record to build the state key.
    tf.include(values={"aws_default_region": workflow.aws_region})

    tf.output(keys=["state_machine_arn", "bucket_name", "instance_profile_name"])

    workflow.tf_executor.insert(display=True, **tf.get())

    return workflow.get_results()
