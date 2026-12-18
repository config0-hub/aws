"""Build the work head once. Record the engine result after the order settles."""

import hashlib
import json
import os
import re


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="attempt_group_id", types="str")
    stack.parse.add_required(key="attempt", types="int")
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_required(key="check_name", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.parse.add_required(key="build_command", types="str")
    stack.parse.add_optional(key="build_timeout", types="int", default=1800)
    stack.parse.add_optional(key="compute_type", types="str")
    stack.parse.add_optional(key="build_artifact", types="str")
    stack.add_execgroup("config0-hub:::aws::ai-build", "build")
    stack.add_script("config0-hub:::aws::record-ai-build", "record")
    stack.init_variables()
    stack.init_execgroups()
    stack.init_scripts()

    if stack.build_timeout > 3000:
        raise ValueError("build_timeout cannot exceed 3000 seconds. The order timeout is build_timeout + 600 "
                         "and the schedule worker refuses orders over 3600 seconds.")

    group = stack.get_resource(match={"_id": stack.attempt_group_id, "run_id": stack.run_id,
                                      "name": stack.task_name}, must_be_one=True, overlay_tfstate=False)[0]
    if group["status"] != "in_progress" or group["attempt"] != stack.attempt:
        raise ValueError(f"Attempt {stack.attempt} is not in progress")
    item = next(entry for entry in group["attempts"] if entry["attempt"] == stack.attempt)
    if item["outcome"] == "failed":
        return stack.get_results()
    head = (item["work"].get("diff_range") or {}).get("head")
    if not head or not stack.build_command.strip():
        raise ValueError("The build needs a work head and a nonempty build_command")
    if not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/?", stack.repository_url):
        raise ValueError("Use the GitHub HTTPS repository URL")

    # The run's group id and the attempt give every build its own engine history.
    path = ["checks", stack.task_name, stack.attempt, stack.check_name]
    identity = f"{stack.attempt_group_id}:{stack.attempt}:{stack.check_name}"
    execution = hashlib.sha256(identity.encode()).hexdigest()[:16]
    share = "/var/tmp/share"
    folder = f"{share}/{execution}"
    region = os.environ["AWS_DEFAULT_REGION"]
    build_env = {
        "METHOD": "create", "STATEFUL_ID": execution, "TMP_BUCKET": stack.tmp_bucket,
        "SHARE_DIR": share, "RUN_SHARE_DIR": folder, "CHROOTFILES_DEST_DIR": folder,
        "WORKING_DIR": folder, "WORKING_SUBDIR": "var/tmp/ai-build", "SCRIPT_NAME": "build.py",
        "AWS_DEFAULT_REGION": region, "BUILD_TIMEOUT": stack.build_timeout,
        "CONFIG0_OWNER_ID": os.environ["CONFIG0_OWNER_ID"], "AI_SET_NAME": stack.repository_credential_set_name,
        "AI_REPOSITORY": stack.repository_url, "AI_BRANCH": group["attempt_branch"], "AI_HEAD": head,
        "AI_BUILD_COMMAND": stack.build_command,
    }
    if stack.get_attr("compute_type"):
        build_env["BUILD_COMPUTE_TYPE"] = stack.compute_type
    if stack.get_attr("build_artifact"):
        if not re.fullmatch(r"[\w-][\w.-]*", stack.build_artifact):
            raise ValueError("build_artifact must name a file at the repository root")
        build_env["AI_ARTIFACT"] = f"{item['work']['artifact_prefix']}{head}/{stack.build_artifact}"
    env = {
        "CODEBUILD_PARAMS_HASH": stack.serialize({"env_vars": build_env, "build_env_vars": build_env}, json=False),
        "EXECUTION_ID": execution, "CHROOTFILES_DEST_DIR": folder, "WORKING_DIR": folder,
        "AWS_DEFAULT_REGION": region, "APP_NAME": "ai-build", "APP_DIR": "var/tmp/ai-build",
    }
    attempt = {"attempt_group_id": stack.attempt_group_id, "attempt": stack.attempt}
    stack.set_parallel(**attempt)
    build = stack.build.insert(name=f"ai-build-{execution}", env_vars=json.dumps(env), display=True,
                               timeout=stack.build_timeout + 600, retries=1,
                               human_description=f"Build {head} for attempt {stack.attempt}")
    build.update(**attempt, must_succeed=False)
    stack.unset_parallel()
    record = stack.record.run(display=True, timeout=120, retries=1,
                              human_description=f"Record the build of attempt {stack.attempt}", env_vars={
        "AI_CHECK_PATH": json.dumps(path), "AI_GROUP": stack.attempt_group_id, "AI_HEAD": head,
        "AI_BUILD_ORDER": build["queue_id"], "AI_EXECUTION": execution, "AI_TIMEOUT": str(stack.build_timeout),
        "AI_BUILD_COMMAND": stack.build_command,
    })
    record.update(attempt)
    return stack.get_results()
