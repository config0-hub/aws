"""Check one attempt's Forth implementation after work and before review."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="attempt_group_id", types="str")
    stack.parse.add_required(key="attempt", types="int")
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_required(key="check_name", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.add_script("config0-hub:::aws::forth-check", "checker")
    stack.init_variables()
    stack.init_scripts()

    group = stack.get_resource(match={"_id": stack.attempt_group_id},
                               must_be_one=True, overlay_tfstate=False)[0]
    if group["attempt"] != stack.attempt or group["name"] != stack.task_name:
        raise ValueError("Forth check does not match the task and current attempt")
    work = next(item["work"] for item in group["attempts"] if item["attempt"] == stack.attempt)
    locked = stack.get_locked_asset(shelloutconfig=stack.checker.asset)
    if not locked:
        raise ValueError(f"No lock entry for {stack.checker.asset}")

    # Script.run cannot stamp the two attempt fields the publisher sweeps.
    stack.add_jiffy_cli(
        order_type="external-shellout::proxy", role="resource/cli/shellout", pargs="execute command",
        overide_values={"shelloutconfig": locked, "env_vars": {
            "FORTH_REPOSITORY": stack.repository_url,
            "FORTH_CREDENTIAL_SET": stack.repository_credential_set_name,
            "FORTH_BRANCH": group["attempt_branch"],
            "FORTH_HEAD": (work.get("diff_range") or {}).get("head") or "",
            "FORTH_PATH": json.dumps(["checks", stack.task_name, stack.attempt, stack.check_name]),
        }},
        attempt_group_id=stack.attempt_group_id, attempt=stack.attempt,
        timeout=300, retries=1, display=True,
        human_description=f'Check Forth for "{stack.task_name}", attempt {stack.attempt}',
    )
    return stack.get_results()
