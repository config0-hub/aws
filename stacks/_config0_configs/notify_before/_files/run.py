"""Insert just before the interactive order or agent_ask, with the same answer window."""


def _will_ask(stack):
    group = stack.get_resource(match={"_id": stack.attempt_group_id, "run_id": stack.run_id},
                               must_be_one=True, overlay_tfstate=False)[0]
    n = stack.attempt
    if group["status"] in ("evaluated", "closed") or group["attempt"] > n:
        return False
    if group["status"] != "in_progress" or group["attempt"] != n:
        raise ValueError(f"Attempt {n} is not in progress")
    item = next(entry for entry in group["attempts"] if entry["attempt"] == n)
    if item.get("question"):
        return not item.get("answer")
    if item.get("outcome") == "failed":
        return (stack.interactive == "yes" and n < group["max_attempts"]
                and item["failed_check"]["check"] != "build")
    if item.get("outcome") != "succeeded":
        raise ValueError(f"No work outcome for attempt {n}")
    if stack.get_attr("threshold") is None:
        return False
    if not 0 <= stack.threshold <= 10:
        raise ValueError("threshold must be a score from 0 to 10")
    score = (item.get("review") or {}).get("score")
    if score is None:
        raise ValueError(f"No review score for attempt {n}")
    return stack.interactive == "yes" and score < stack.threshold


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="before", types="str", choices=["interactive", "ask"])
    stack.parse.add_required(key="app_url", types="str")
    stack.parse.add_required(key="notify_set_name", types="str")
    stack.parse.add_required(key="answer_wait_seconds", types="int")
    stack.parse.add_optional(key="attempt_group_id", types="str")
    stack.parse.add_optional(key="attempt", types="int")
    stack.parse.add_optional(key="interactive", types="str", default="no", choices=["yes", "no"])
    stack.parse.add_optional(key="threshold", types="int")
    stack.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    stack.init_variables()
    stack.init_scripts()

    if stack.answer_wait_seconds <= 0:
        raise ValueError("answer_wait_seconds must be positive")
    if stack.before == "ask" and not _will_ask(stack):
        return stack.get_results()
    script = stack.get_locked_asset(shelloutconfig=stack.connection.asset)
    if not script:
        raise ValueError("No lock for the notification script")
    env = {"AI_CONNECTION": "notify", "AI_SET_NAME": stack.notify_set_name,
           "AI_RUN_URL": f"{stack.app_url.rstrip('/')}/runs/{stack.run_id}",
           "AI_WINDOW": str(stack.answer_wait_seconds)}
    stack.add_jiffy_cli(order_type="external-shellout::proxy", role="resource/cli/shellout", pargs="execute command",
                        overide_values={"shelloutconfig": script, "env_vars": env}, timeout=60, retries=1,
                        attempt_group_id=stack.get_attr("attempt_group_id"), attempt=stack.get_attr("attempt"),
                        display=True, human_description="Send the run link and answer window")
    return stack.get_results()
