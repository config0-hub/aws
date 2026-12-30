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


def run(wf):
    import json
    import os

    # Add default variables
    config0_lambda_execgroup_name = wf.required("config0_lambda_execgroup_name")
    lambda_name = wf.required("lambda_name")
    s3_bucket = wf.required("s3_bucket")
    handler = wf.optional("handler", default="app.handler")
    runtime = wf.optional("runtime", default="python3.15")
    memory_size = wf.optional("memory_size", default="256")
    lambda_timeout = wf.optional("lambda_timeout", default="900")
    lambda_layers = wf.optional("lambda_layers")
    policy_template_hash = wf.optional("policy_template_hash")
    manage_log_group = wf.optional("manage_log_group", types="bool")
    aws_default_region = wf.optional("aws_default_region", default="us-east-1")
    lambda_env_vars_hash = wf.optional("lambda_env_vars_hash")
    cloud_tags_hash = wf.optional("cloud_tags_hash", default='null')
    stateful_id = wf.optional("stateful_id", default="_random")

    # None lets an unset execution ID fall back to the environment or stateful ID.
    wf.optional("execution_id", default=None)
    share_dir = wf.optional("share_dir", default="/var/tmp/share")
    script_name = wf.optional("script_name", default="docker-to-lambda.sh")  # script name to run in codebuild

    build_timeout = wf.optional("build_timeout", types="int", default=600)

    # CodeBuild compute size for the build order (AWS values:
    # BUILD_GENERAL1_SMALL|MEDIUM|LARGE|XLARGE|2XLARGE); no default, the
    # engine's own project default applies when unset.
    compute_type = wf.optional("compute_type", types="str")

    # declare execution groups
    wf.add_execgroup("config0-hub:::aws::py_to_lambda-codebuild", "py_to_lambda")

    # add subworkflow
    wf.add_subworkflow('config0-hub:::aws::aws_lambda')

    # ref 5490734650346
    # Combine the caller's group and the declared Lambda build group in one order.
    wf.add_execgroup(f"{config0_lambda_execgroup_name} {wf.execgroups.py_to_lambda.name}", "buildgroups")

    if not wf.vars.execution_id and os.environ.get("EXECUTION_ID"):
        wf.vars.execution_id = os.environ["EXECUTION_ID"]
    elif not wf.vars.execution_id:
        wf.vars.execution_id = stateful_id

    wf.vars.run_share_dir = os.path.join(share_dir, stateful_id)

    # create lambda zip file
    build_envs = {
        'DOCKER_TEMP_IMAGE': f'{lambda_name}-temp',
        'LAMBDA_PKG_NAME': lambda_name,
        'LAMBDA_PKG_DIR': "/var/tmp/package/lambda",
        'PYTHON_VERSION': runtime.split("python")[1],
        'S3_BUCKET': s3_bucket,
        'STATEFUL_ID': stateful_id,
        'EXECUTION_ID': wf.vars.execution_id,
        'TMP_BUCKET': wf.tmp_bucket,
        'SHARE_DIR': share_dir,
        'WORKING_SUBDIR': 'var/tmp/lambda',
        'RUN_SHARE_DIR': wf.vars.run_share_dir,
        'CHROOTFILES_DEST_DIR': wf.vars.run_share_dir,
        'WORKING_DIR': wf.vars.run_share_dir,
        # The engine runs ${SCRIPT_NAME:-docker-to-lambda.sh} from the SOPS-sealed env.
        'SCRIPT_NAME': script_name,
        'BUILD_TIMEOUT': build_timeout,
        'DIRECT': "True",  # Docker needs the engine's privileged CodeBuild delivery.
        "AWS_DEFAULT_REGION": aws_default_region
    }

    # Rides the CODEBUILD_PARAMS_HASH channel beside BUILD_TIMEOUT; the
    # publisher sends it as the engine payload's compute_type.
    if wf.get_attr("compute_type"):
        build_envs['BUILD_COMPUTE_TYPE'] = compute_type

    # we need to declare app initially - lambda app
    env_vars = {
        'CODEBUILD_PARAMS_HASH': wf.b64_encode({
            "env_vars": build_envs,
            "build_env_vars": build_envs}
        ),
        'CHROOTFILES_DEST_DIR': wf.vars.run_share_dir,
        "AWS_DEFAULT_REGION": aws_default_region,
        'WORKING_DIR': wf.vars.run_share_dir,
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
    order_timeout = int(build_timeout) + 600

    inputargs = {
        "name": lambda_name,
        "env_vars": json.dumps(env_vars),
        "timeout": order_timeout
    }

    if cloud_tags_hash:
        inputargs["cloud_tags_hash"] = cloud_tags_hash

    wf.execgroups.buildgroups.insert(**inputargs)

    # create lambda function
    arguments = {
        "s3_key": f"{lambda_name}.zip",
        "lambda_name": lambda_name,
        "s3_bucket": s3_bucket,
        "handler": handler,
        "runtime": runtime,
        "memory_size": memory_size,
        "lambda_timeout": lambda_timeout,
        "aws_default_region": aws_default_region
    }

    if wf.get_attr("manage_log_group"):
        arguments["manage_log_group"] = manage_log_group

    if wf.get_attr("policy_template_hash"):
        arguments["policy_template_hash"] = policy_template_hash

    if wf.get_attr("lambda_layers"):
        arguments["lambda_layers"] = lambda_layers

    if wf.get_attr("lambda_env_vars_hash"):
        arguments["lambda_env_vars_hash"] = lambda_env_vars_hash

    if cloud_tags_hash:
        arguments["cloud_tags_hash"] = cloud_tags_hash

    if wf.get_attr("stateful_id"):
        arguments["stateful_id"] = stateful_id

    inputargs = {
        "arguments": arguments,
        "automation_phase": "infrastructure",
        "human_description": f'Create lambda function for {lambda_name}'
    }

    wf.workflows.aws_lambda.insert(display=True, **inputargs)
