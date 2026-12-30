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


def run(wf):
    """Declare a Fargate service and its cluster with ECS Exec enabled."""
    subnet_ids = wf.required("subnet_ids")
    sg_id = wf.required("sg_id", types="str")

    # ecs_access identifies the target by both cluster and service name.
    ecs_cluster = wf.required("ecs_cluster", tags="resource,tf_exec_env,db,tfvar", types="str")
    wf.optional("ecs_service", default=None, tags="tfvar,db", types="str")
    wf.optional("cpu", default=256, tags="tfvar", types="int")
    wf.optional("memory", default=512, tags="tfvar", types="int")
    wf.optional("desired_count", default=1, tags="tfvar", types="int")
    wf.optional("aws_default_region", default="eu-west-1", tags="tfvar,db,resource,tf_exec_env", types="str")

    wf.add_execgroup("config0-hub:::aws::ecs_service", "tf_execgroup")

    wf.add_subworkflow("config0-hub:::config0_core::tf_executor")

    wf.set_variable("security_group_ids",
                    wf.to_list(sg_id),
                    tags="tfvar",
                    types="list")

    wf.set_variable("subnet_ids",
                    wf.to_list(subnet_ids),
                    tags="tfvar",
                    types="list")

    # Use the cluster name when the caller omits the service name.
    if not wf.get_attr("ecs_service"):
        wf.set_variable("ecs_service",
                        ecs_cluster,
                        tags="tfvar,db",
                        types="str")

    wf.vars.timeout = 1800

    tf = TFConstructor(workflow=wf,
                       execgroup_name=wf.execgroups.tf_execgroup.name,
                       provider="aws",
                       resource_name=ecs_cluster,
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

    wf.workflows.tf_executor.insert(display=True, **tf.get())
