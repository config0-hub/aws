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

from config0_publisher.terraform import TFConstructor


def run(workflowargs):
    """Declare a Lambda function from a deployment package already in S3."""
    workflow = newWorkflow(workflowargs)

    workflow.parse.add_required(key="s3_bucket",
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_required(key="lambda_name",
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_optional(key="handler",
                                default="app.handler",
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_optional(key="runtime",
                                default="python3.15",
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_optional(key="memory_size",
                                default="256",
                                tags="tfvar",
                                types="int")

    workflow.parse.add_optional(key="lambda_timeout",
                                default="900",
                                tags="tfvar",
                                types="int")

    workflow.parse.add_optional(key="lambda_layers",
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_optional(key="s3_key",
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_optional(key="manage_log_group",
                                tags="tfvar",
                                types="bool")

    workflow.parse.add_optional(key="policy_template_hash",
                                tags="tfvar",
                                types="str")

    # Decoded below into the lambda_env_vars Terraform variable.
    workflow.parse.add_optional(key="lambda_env_vars_hash",
                                types="str")

    workflow.parse.add_optional(key="aws_default_region",
                                default="eu-west-1",
                                tags="tfvar,resource,db,tf_exec_env",
                                types="str")

    workflow.add_execgroup("config0-hub:::aws::add_lambda",
                           "tf_execgroup")

    workflow.add_subworkflow('config0-hub:::config0_core::tf_executor')

    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_subworkflows()

    if not workflow.get_attr("s3_key"):
        workflow.set_variable("s3_key",
                              f"{workflow.lambda_name}.zip",
                              tags="tfvar",
                              types="str")

    if workflow.get_attr("lambda_env_vars_hash"):
        lambda_env_vars = workflow.b64_decode(workflow.lambda_env_vars_hash)
    else:
        lambda_env_vars = {}

    # This limits the deployment order, not the Lambda invocation.
    workflow.set_variable("timeout", 600)

    workflow.set_variable("lambda_env_vars",
                          lambda_env_vars,
                          tags="tfvar",
                          types="str,dict")

    tf = TFConstructor(workflow=workflow,
                       provider="aws",
                       execgroup_name=workflow.tf_execgroup.name,
                       resource_name=workflow.lambda_name,
                       resource_type="aws_lambda")

    tf.include(values={
        "aws_default_region": workflow.aws_default_region,
        "function_name": workflow.lambda_name
    })

    tf.include(maps={"id": "arn"})

    tf.output(keys=[
        "s3_key",
        "s3_bucket",
        "memory_size",
        "runtime",
        "handler",
        "layers",
        "arn"
    ])

    workflow.tf_executor.insert(display=True, **tf.get())

    return workflow.get_results()
