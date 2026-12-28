"""Build the work head once. Record the engine result after the order settles."""

import hashlib
import json
import os
import re


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="attempt_group_id", types="str")
    workflow.parse.add_required(key="attempt", types="int")
    workflow.parse.add_required(key="task_name", types="str")
    workflow.parse.add_required(key="check_name", types="str")
    workflow.parse.add_required(key="repository_url", types="str")
    workflow.parse.add_required(key="repository_credential_set_name", types="str")
    workflow.parse.add_required(key="build_command", types="str")
    workflow.parse.add_optional(key="build_timeout", types="int", default=1800)
    workflow.parse.add_optional(key="compute_type", types="str")
    workflow.parse.add_optional(key="build_artifact", types="str")
    workflow.add_execgroup("config0-hub:::aws::ai-build", "build")
    workflow.add_script("config0-hub:::aws::record-ai-build", "record")
    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_scripts()

    if workflow.build_timeout > 3000:
        raise ValueError("build_timeout cannot exceed 3000 seconds. The order timeout is build_timeout + 600 "
                         "and the schedule worker refuses orders over 3600 seconds.")

    group = workflow.get_resource(match={"_id": workflow.attempt_group_id, "run_id": workflow.run_id,
                                         "name": workflow.task_name}, must_be_one=True, overlay_tfstate=False)[0]
    if group["status"] != "in_progress" or group["attempt"] != workflow.attempt:
        raise ValueError(f"Attempt {workflow.attempt} is not in progress")
    item = next(entry for entry in group["attempts"] if entry["attempt"] == workflow.attempt)
    if item["outcome"] == "failed":
        return workflow.get_results()
    head = (item["work"].get("diff_range") or {}).get("head")
    if not head or not workflow.build_command.strip():
        raise ValueError("The build needs a work head and a nonempty build_command")
    if not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/?", workflow.repository_url):
        raise ValueError("Use the GitHub HTTPS repository URL")

    # The run's group id and the attempt give every build its own engine history.
    path = ["checks", workflow.task_name, workflow.attempt, workflow.check_name]
    identity = f"{workflow.attempt_group_id}:{workflow.attempt}:{workflow.check_name}"
    execution = hashlib.sha256(identity.encode()).hexdigest()[:16]
    share = "/var/tmp/share"
    folder = f"{share}/{execution}"
    region = os.environ["AWS_DEFAULT_REGION"]
    build_env = {
        "METHOD": "create", "STATEFUL_ID": execution, "TMP_BUCKET": workflow.tmp_bucket,
        "SHARE_DIR": share, "RUN_SHARE_DIR": folder, "CHROOTFILES_DEST_DIR": folder,
        "WORKING_DIR": folder, "WORKING_SUBDIR": "var/tmp/ai-build", "SCRIPT_NAME": "build.py",
        "AWS_DEFAULT_REGION": region, "BUILD_TIMEOUT": workflow.build_timeout,
        "CONFIG0_OWNER_ID": os.environ["CONFIG0_OWNER_ID"], "AI_SET_NAME": workflow.repository_credential_set_name,
        "AI_REPOSITORY": workflow.repository_url, "AI_BRANCH": group["attempt_branch"], "AI_HEAD": head,
        "AI_BUILD_COMMAND": workflow.build_command,
    }
    if workflow.get_attr("compute_type"):
        build_env["BUILD_COMPUTE_TYPE"] = workflow.compute_type
    if workflow.get_attr("build_artifact"):
        if not re.fullmatch(r"[\w-][\w.-]*", workflow.build_artifact):
            raise ValueError("build_artifact must name a file at the repository root")
        build_env["AI_ARTIFACT"] = f"{item['work']['artifact_prefix']}{head}/{workflow.build_artifact}"
    env = {
        "CODEBUILD_PARAMS_HASH": workflow.serialize({"env_vars": build_env, "build_env_vars": build_env}, json=False),
        "EXECUTION_ID": execution, "CHROOTFILES_DEST_DIR": folder, "WORKING_DIR": folder,
        "AWS_DEFAULT_REGION": region, "APP_NAME": "ai-build", "APP_DIR": "var/tmp/ai-build",
    }
    attempt = {"attempt_group_id": workflow.attempt_group_id, "attempt": workflow.attempt}
    workflow.set_parallel(**attempt)
    build = workflow.build.insert(name=f"ai-build-{execution}", env_vars=json.dumps(env), display=True,
                                  timeout=workflow.build_timeout + 600, retries=1,
                                  human_description=f"Build {head} for attempt {workflow.attempt}")
    build.update(**attempt, must_succeed=False)
    workflow.unset_parallel()
    record = workflow.record.run(display=True, timeout=120, retries=1,
                                 human_description=f"Record the build of attempt {workflow.attempt}", env_vars={
           "AI_CHECK_PATH": json.dumps(path), "AI_GROUP": workflow.attempt_group_id, "AI_HEAD": head,
           "AI_BUILD_ORDER": build["queue_id"], "AI_EXECUTION": execution, "AI_TIMEOUT": str(workflow.build_timeout),
           "AI_BUILD_COMMAND": workflow.build_command,
       })
    record.update(attempt)
    return workflow.get_results()
