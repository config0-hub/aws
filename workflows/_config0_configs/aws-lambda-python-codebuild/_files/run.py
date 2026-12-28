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



def run(workflowargs):

    import json
    import os

    # instantiate authoring workflow
    workflow = newWorkflow(workflowargs)

    # Add default variables
    workflow.parse.add_required(key="config0_lambda_execgroup_name")
    workflow.parse.add_required(key="lambda_name")
    workflow.parse.add_required(key="s3_bucket")

    workflow.parse.add_optional(key="handler",
                                default="app.handler")

    workflow.parse.add_optional(key="runtime",
                                default="python3.15")

    workflow.parse.add_optional(key="memory_size",
                                default="256")

    workflow.parse.add_optional(key="lambda_timeout",
                                default="900")

    workflow.parse.add_optional(key="lambda_layers")
    workflow.parse.add_optional(key="policy_template_hash")
    workflow.parse.add_optional(key="manage_log_group", types="bool")

    workflow.parse.add_optional(key="aws_default_region",
                                default="us-east-1")

    workflow.parse.add_optional(key="lambda_env_vars_hash")

    workflow.parse.add_optional(key="cloud_tags_hash",
                                default='null')

    workflow.parse.add_optional(key="stateful_id",
                                default="_random")

    workflow.parse.add_optional(key="execution_id",
                                default=None)  # None registers the key unset; the legacy "null"
                                            # string is TRUTHY in the rewrite, so the
                                            # if-not-execution_id resolution below never fired
                                            # and the buildspec baked executions/null/done

    workflow.parse.add_optional(key="share_dir",
                                default="/var/tmp/share")

    workflow.parse.add_optional(key="script_name",
                                default="docker-to-lambda.sh")  # script name to run in codebuild

    workflow.parse.add_optional(key="build_timeout",
                                types="int",
                                default=600)  # MUST stay a literal: workflow introspection reconstructs
                                           # declaration lines only, so a module constant here
                                           # resolves to a mock and breaks the scan

    # CodeBuild compute size for the build order (AWS values:
    # BUILD_GENERAL1_SMALL|MEDIUM|LARGE|XLARGE|2XLARGE); no default, the
    # engine's own project default applies when unset.
    workflow.parse.add_optional(key="compute_type",
                                types="str")

    # declare execution groups
    workflow.add_execgroup("config0-hub:::aws::py_to_lambda-codebuild",
                           "py_to_lambda")

    # add subworkflow
    workflow.add_subworkflow('config0-hub:::aws::aws_lambda')

    # initialize variables
    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_subworkflows()

    # ref 5490734650346
    workflow.add_execgroup(f"{workflow.config0_lambda_execgroup_name} {workflow.py_to_lambda.name}",
                           "buildgroups")

    if not workflow.execution_id and os.environ.get("EXECUTION_ID"):
        workflow.set_variable("execution_id", os.environ["EXECUTION_ID"])
    elif not workflow.execution_id:
        workflow.set_variable("execution_id", workflow.stateful_id)

    # reset exec groups
    workflow.reset_execgroups()

    # set more workflow vars
    workflow.set_variable("run_share_dir",
                          os.path.join(workflow.share_dir,
                          workflow.stateful_id))

    # create lambda zip file
    build_envs = {
        'DOCKER_TEMP_IMAGE': f'{workflow.lambda_name}-temp',
        'LAMBDA_PKG_NAME': workflow.lambda_name,
        'LAMBDA_PKG_DIR': "/var/tmp/package/lambda",
        'PYTHON_VERSION': workflow.runtime.split("python")[1],
        'S3_BUCKET': workflow.s3_bucket,
        'STATEFUL_ID': workflow.stateful_id,
        'EXECUTION_ID': workflow.execution_id,
        'TMP_BUCKET': workflow.tmp_bucket,
        'SHARE_DIR': workflow.share_dir,
        'WORKING_SUBDIR': 'var/tmp/lambda',
        'RUN_SHARE_DIR': workflow.run_share_dir,
        'CHROOTFILES_DEST_DIR': workflow.run_share_dir,
        'WORKING_DIR': workflow.run_share_dir,
        'SCRIPT_NAME': workflow.script_name,  # rides the SOPS-sealed env; the engine build
                                           # runs ${SCRIPT_NAME:-docker-to-lambda.sh}
                                           # (codebuild_srcfile_helper.py SRCFILE_BUILD_CMDS)
        'BUILD_TIMEOUT': workflow.build_timeout,
        'DIRECT': "True",  # Docker needs the engine's privileged CodeBuild delivery.
        "AWS_DEFAULT_REGION": workflow.aws_default_region
    }

    # Rides the CODEBUILD_PARAMS_HASH channel beside BUILD_TIMEOUT; the
    # publisher sends it as the engine payload's compute_type.
    if workflow.get_attr("compute_type"):
        build_envs['BUILD_COMPUTE_TYPE'] = workflow.compute_type

    # we need to declare app initially - lambda app
    env_vars = {
        'CODEBUILD_PARAMS_HASH': workflow.b64_encode({
            "env_vars": build_envs,
            "build_env_vars": build_envs}
        ),
        'CHROOTFILES_DEST_DIR': workflow.run_share_dir,
        "AWS_DEFAULT_REGION": workflow.aws_default_region,
        'WORKING_DIR': workflow.run_share_dir,
        'APP_NAME': "lambda",
        'APP_DIR': "var/tmp/lambda"
    }

    # The order's timeout drives BOTH the worker's done-marker watch deadline
    # and the target-account session it mints (config0-worker
    # internal/consumer: engineWatchTimeout / targetCredsDuration - deadline
    # plus margin, bounded by the 3600s AWS role-chaining cap (the hub mints
    # chained sessions, so max_session_duration does not lift it), fail loud
    # past it). Ask for the build's own timeout plus queue/provisioning
    # headroom; no clamp here.
    order_timeout = int(workflow.build_timeout) + 600

    inputargs = {
        "name": workflow.lambda_name,
        "env_vars": json.dumps(env_vars),
        "timeout": order_timeout
    }

    if workflow.cloud_tags_hash:
        inputargs["cloud_tags_hash"] = workflow.cloud_tags_hash

    workflow.buildgroups.insert(**inputargs)

    # create lambda function
    arguments = {
        "s3_key": f"{workflow.lambda_name}.zip",
        "lambda_name": workflow.lambda_name,
        "s3_bucket": workflow.s3_bucket,
        "handler": workflow.handler,
        "runtime": workflow.runtime,
        "memory_size": workflow.memory_size,
        "lambda_timeout": workflow.lambda_timeout,
        "aws_default_region": workflow.aws_default_region
    }

    if workflow.get_attr("manage_log_group"):
        arguments["manage_log_group"] = workflow.manage_log_group

    if workflow.get_attr("policy_template_hash"):
        arguments["policy_template_hash"] = workflow.policy_template_hash

    if workflow.get_attr("lambda_layers"):
        arguments["lambda_layers"] = workflow.lambda_layers

    if workflow.get_attr("lambda_env_vars_hash"):
        arguments["lambda_env_vars_hash"] = workflow.lambda_env_vars_hash

    if workflow.cloud_tags_hash:
        arguments["cloud_tags_hash"] = workflow.cloud_tags_hash

    if workflow.get_attr("stateful_id"):
        arguments["stateful_id"] = workflow.stateful_id

    inputargs = {
        "arguments": arguments,
        "automation_phase": "infrastructure",
        "human_description": f'Create lambda function for {workflow.lambda_name}'
    }

    workflow.aws_lambda.insert(display=True,
                               **inputargs)

    return workflow.get_results()
