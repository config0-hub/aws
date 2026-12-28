"""
# Copyright (C) 2025 Gary Leong <gary@config0.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""

from config0_publisher.terraform import TFConstructor


def run(workflowargs):
    """Declare a Fargate service and its cluster with ECS Exec enabled."""
    workflow = newWorkflow(workflowargs)

    workflow.parse.add_required(key="subnet_ids")

    workflow.parse.add_required(key="sg_id",
                                types="str")

    # ecs_access identifies the target by both cluster and service name.
    workflow.parse.add_required(key="ecs_cluster",
                                tags="resource,tf_exec_env,db,tfvar",
                                types="str")

    workflow.parse.add_optional(key="ecs_service",
                                default=None,
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_optional(key="cpu",
                                default=256,
                                tags="tfvar",
                                types="int")

    workflow.parse.add_optional(key="memory",
                                default=512,
                                tags="tfvar",
                                types="int")

    workflow.parse.add_optional(key="desired_count",
                                default=1,
                                tags="tfvar",
                                types="int")

    workflow.parse.add_optional(key="aws_default_region",
                                default="eu-west-1",
                                tags="tfvar,db,resource,tf_exec_env",
                                types="str")

    workflow.add_execgroup("config0-hub:::aws::ecs_service",
                           "tf_execgroup")

    workflow.add_subworkflow("config0-hub:::config0_core::tf_executor")

    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_subworkflows()

    workflow.set_variable("security_group_ids",
                          workflow.to_list(workflow.sg_id),
                          tags="tfvar",
                          types="list")

    workflow.set_variable("subnet_ids",
                          workflow.to_list(workflow.subnet_ids),
                          tags="tfvar",
                          types="list")

    # Use the cluster name when the caller omits the service name.
    if not workflow.get_attr("ecs_service"):
        workflow.set_variable("ecs_service",
                              workflow.ecs_cluster,
                              tags="tfvar,db",
                              types="str")

    workflow.set_variable("timeout", 1800)

    tf = TFConstructor(workflow=workflow,
                       execgroup_name=workflow.tf_execgroup.name,
                       provider="aws",
                       resource_name=workflow.ecs_cluster,
                       resource_type="ecs")

    tf.include(maps={"id": "arn"})

    output_keys = [
        "ecs_cluster",
        "ecs_service",
        "arn",
        "cluster_arn",
        "task_definition_arn",
        "task_role_arn",
        "log_group_name",
        "launch_type",
        "desired_count",
        "enable_execute_command"
    ]

    tf.output(keys=output_keys)

    workflow.tf_executor.insert(display=True, **tf.get())

    return workflow.get_results()
