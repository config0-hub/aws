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


def run(wf):
    """Declare a Lambda function from a deployment package already in S3."""

    wf.required("s3_bucket", tags="tfvar,db", types="str")
    lambda_name = wf.required("lambda_name", tags="tfvar,db", types="str")
    wf.optional("handler", default="app.handler", tags="tfvar,db", types="str")
    wf.optional("runtime", default="python3.15", tags="tfvar,db", types="str")
    wf.optional("memory_size", default="256", tags="tfvar", types="int")
    wf.optional("lambda_timeout", default="900", tags="tfvar", types="int")
    wf.optional("lambda_layers", tags="tfvar,db", types="str")
    wf.optional("s3_key", tags="tfvar,db", types="str")
    wf.optional("manage_log_group", tags="tfvar", types="bool")
    wf.optional("policy_template_hash", tags="tfvar", types="str")

    # Decoded below into the lambda_env_vars Terraform variable.
    lambda_env_vars_hash = wf.optional("lambda_env_vars_hash", types="str")
    aws_default_region = wf.optional("aws_default_region",
                                     default="eu-west-1",
                                     tags="tfvar,resource,db,tf_exec_env",
                                     types="str")

    wf.add_execgroup("config0-hub:::aws::add_lambda", "tf_execgroup")
    wf.add_subworkflow('config0-hub:::config0_core::tf_executor')

    if not wf.get_attr("s3_key"):
        wf.set_variable("s3_key", f"{lambda_name}.zip", tags="tfvar", types="str")

    if wf.get_attr("lambda_env_vars_hash"):
        lambda_env_vars = wf.b64_decode(lambda_env_vars_hash)
    else:
        lambda_env_vars = {}

    # This limits the deployment order, not the Lambda invocation.
    wf.vars.timeout = 600
    wf.set_variable("lambda_env_vars", lambda_env_vars, tags="tfvar", types="str,dict")

    tf = TFConstructor(workflow=wf,
                       provider="aws",
                       execgroup_name=wf.execgroups.tf_execgroup.name,
                       resource_name=lambda_name,
                       resource_type="aws_lambda")

    tf.include(values={
        "aws_default_region": aws_default_region,
        "function_name": lambda_name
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

    wf.workflows.tf_executor.insert(display=True, **tf.get())
