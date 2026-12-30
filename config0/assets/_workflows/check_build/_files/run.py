"""Build the work head once. Record the engine result after the order settles."""

import hashlib
import json
import os
import re


def run(wf):
    attempt_group_id = wf.required("attempt_group_id", types="str")
    attempt = wf.required("attempt", types="int")
    task_name = wf.required("task_name", types="str")
    check_name = wf.required("check_name", types="str")
    repository_url = wf.required("repository_url", types="str")
    repository_credential_set_name = wf.required("repository_credential_set_name", types="str")
    build_command = wf.required("build_command", types="str")
    build_timeout = wf.optional("build_timeout", types="int", default=1800)
    compute_type = wf.optional("compute_type", types="str")
    build_artifact = wf.optional("build_artifact", types="str")

    wf.add_execgroup("config0-hub:::aws::ai-build", "build")
    wf.add_script("config0-hub:::aws::record-ai-build", "record")

    if build_timeout > 3000:
        raise ValueError("build_timeout cannot exceed 3000 seconds. The order timeout is build_timeout + 600 "
                         "and the schedule worker refuses orders over 3600 seconds.")

    group = wf.get_resource(match={"_id": attempt_group_id, "run_id": wf.run_id,
                                   "name": task_name}, must_be_one=True, overlay_tfstate=False)[0]
    if group["status"] != "in_progress" or group["attempt"] != attempt:
        raise ValueError(f"Attempt {attempt} is not in progress")
    item = next(entry for entry in group["attempts"] if entry["attempt"] == attempt)
    if item["outcome"] == "failed":
        return
    head = (item["work"].get("diff_range") or {}).get("head")
    if not head or not build_command.strip():
        raise ValueError("The build needs a work head and a nonempty build_command")
    if not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/?", repository_url):
        raise ValueError("Use the GitHub HTTPS repository URL")

    # The run's group id and the attempt give every build its own engine history.
    path = ["checks", task_name, attempt, check_name]
    identity = f"{attempt_group_id}:{attempt}:{check_name}"
    execution = hashlib.sha256(identity.encode()).hexdigest()[:16]
    share = "/var/tmp/share"
    folder = f"{share}/{execution}"
    region = os.environ["AWS_DEFAULT_REGION"]
    build_env = {
        "METHOD": "create", "STATEFUL_ID": execution, "TMP_BUCKET": wf.tmp_bucket,
        "SHARE_DIR": share, "RUN_SHARE_DIR": folder, "CHROOTFILES_DEST_DIR": folder,
        "WORKING_DIR": folder, "WORKING_SUBDIR": "var/tmp/ai-build", "SCRIPT_NAME": "build.py",
        "AWS_DEFAULT_REGION": region, "BUILD_TIMEOUT": build_timeout,
        "CONFIG0_OWNER_ID": os.environ["CONFIG0_OWNER_ID"], "AI_SET_NAME": repository_credential_set_name,
        "AI_REPOSITORY": repository_url, "AI_BRANCH": group["attempt_branch"], "AI_HEAD": head,
        "AI_BUILD_COMMAND": build_command,
    }
    if wf.get_attr("compute_type"):
        build_env["BUILD_COMPUTE_TYPE"] = compute_type
    if wf.get_attr("build_artifact"):
        if not re.fullmatch(r"[\w-][\w.-]*", build_artifact):
            raise ValueError("build_artifact must name a file at the repository root")
        build_env["AI_ARTIFACT"] = f"{item['work']['artifact_prefix']}{head}/{build_artifact}"
    env = {
        "CODEBUILD_PARAMS_HASH": wf.serialize({"env_vars": build_env, "build_env_vars": build_env}, json=False),
        "EXECUTION_ID": execution, "CHROOTFILES_DEST_DIR": folder, "WORKING_DIR": folder,
        "AWS_DEFAULT_REGION": region, "APP_NAME": "ai-build", "APP_DIR": "var/tmp/ai-build",
    }
    attempt_fields = {"attempt_group_id": attempt_group_id, "attempt": attempt}
    wf.set_parallel(**attempt_fields)
    build = wf.execgroups.build.insert(name=f"ai-build-{execution}", env_vars=json.dumps(env), display=True,
                                       timeout=build_timeout + 600, retries=1,
                                       human_description=f"Build {head} for attempt {attempt}")
    build.update(**attempt_fields, must_succeed=False)
    wf.unset_parallel()
    record = wf.scripts.record.run(
        display=True, timeout=120, retries=1,
        human_description=f"Record the build of attempt {attempt}",
        env_vars={
            "AI_CHECK_PATH": json.dumps(path), "AI_GROUP": attempt_group_id, "AI_HEAD": head,
            "AI_BUILD_ORDER": build["queue_id"], "AI_EXECUTION": execution, "AI_TIMEOUT": str(build_timeout),
            "AI_BUILD_COMMAND": build_command,
        },
    )
    record.update(attempt_fields)
