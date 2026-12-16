"""Read the repository CI build between work evaluation and the judges."""


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="attempt_group_id", types="str")
    stack.parse.add_required(key="attempt", types="int")
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_required(key="check_name", types="str")
    stack.parse.add_required(key="codebuild_name", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.parse.add_optional(key="build_wait_seconds", types="int", default=420)
    stack.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    stack.init_variables()
    stack.init_scripts()

    if not 0 <= stack.build_wait_seconds <= 480:
        raise ValueError("build_wait_seconds must be 0 to 480 to fit the script order")
    group = stack.get_resource(match={"_id": stack.attempt_group_id, "run_id": stack.run_id,
                                      "name": stack.task_name}, must_be_one=True, overlay_tfstate=False)[0]
    if group["status"] != "in_progress" or group["attempt"] != stack.attempt:
        raise ValueError(f"Attempt {stack.attempt} is not in progress")
    item = next(entry for entry in group["attempts"] if entry["attempt"] == stack.attempt)
    change = (item.get("work") or {}).get("diff_range") or {}
    script = stack.get_locked_asset(shelloutconfig=stack.connection.asset)
    if not script:
        raise ValueError("No lock for the CodeBuild check script")
    env = {"AI_CONNECTION": "codebuild", "AI_SET_NAME": stack.repository_credential_set_name,
           "AI_REPOSITORY": stack.repository_url, "AI_BRANCH": group["attempt_branch"],
           "AI_HEAD": change.get("head") or "", "AI_BUILD_PROJECT": stack.codebuild_name,
           "AI_BUILD_WAIT": str(stack.build_wait_seconds), "AI_TASK": stack.task_name,
           "AI_ATTEMPT": str(stack.attempt), "AI_CHECK": stack.check_name}
    stack.add_jiffy_cli(order_type="external-shellout::proxy", role="resource/cli/shellout", pargs="execute command",
                        overide_values={"shelloutconfig": script, "env_vars": env}, timeout=600, retries=1,
                        attempt_group_id=stack.attempt_group_id, attempt=stack.attempt,
                        display=True, human_description=f"Read CodeBuild CI for attempt {stack.attempt}")
    return stack.get_results()
