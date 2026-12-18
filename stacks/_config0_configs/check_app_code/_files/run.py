"""Check the pushed branch on the existing agent server, outside the worktree."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="attempt_group_id", types="str")
    stack.parse.add_required(key="attempt", types="int")
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_required(key="check_name", types="str")
    stack.parse.add_required(key="hostname", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.parse.add_required(key="check_mode", types="str", choices=["structure", "tests", "repair", "types", "sheet"])
    stack.add_script("config0-hub:::aws::ai-code-check", "checker")
    stack.init_variables()
    stack.init_scripts()

    group = stack.get_resource(match={"_id": stack.attempt_group_id, "run_id": stack.run_id,
                                      "name": stack.task_name}, must_be_one=True, overlay_tfstate=False)[0]
    if group["attempt"] != stack.attempt or group["status"] != "in_progress":
        raise ValueError(f"Attempt {stack.attempt} is not in progress")
    item = next(entry for entry in group["attempts"] if entry["attempt"] == stack.attempt)
    if item.get("outcome") == "failed":
        return stack.get_results()
    server = stack.get_resource(resource_type="server", hostname=stack.hostname,
                                must_be_one=True, overlay_tfstate=False)[0]
    change = item["work"].get("diff_range") or {}
    locked = stack.get_locked_asset(shelloutconfig=stack.checker.asset)
    if not locked:
        raise ValueError(f"No lock for {stack.checker.asset}")
    env = {"AI_CHECK_PATH": json.dumps(["checks", stack.task_name, stack.attempt, stack.check_name]),
           "AI_MODE": stack.check_mode, "AI_INSTANCE": server["instance_id"], "AI_HEAD": change.get("head") or "",
           "AI_SET_NAME": stack.repository_credential_set_name, "AI_REPOSITORY": stack.repository_url,
           "AI_BRANCH": group["attempt_branch"]}
    stack.add_jiffy_cli(order_type="external-shellout::proxy", role="resource/cli/shellout", pargs="execute command",
                        overide_values={"shelloutconfig": locked, "env_vars": env}, timeout=600, retries=1,
                        attempt_group_id=stack.attempt_group_id, attempt=stack.attempt, display=True,
                        human_description=f"Check the app on {stack.hostname} for attempt {stack.attempt}")
    return stack.get_results()
