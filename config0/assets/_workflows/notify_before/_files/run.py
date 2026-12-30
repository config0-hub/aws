"""Insert just before the interactive order or agent_ask, with the same answer window."""


def _will_ask(workflow):
    group = workflow.get_resource(match={"_id": workflow.attempt_group_id, "run_id": workflow.run_id},
                                  must_be_one=True, overlay_tfstate=False)[0]
    n = workflow.attempt
    if group["status"] in ("evaluated", "closed") or group["attempt"] > n:
        return False
    if group["status"] != "in_progress" or group["attempt"] != n:
        raise ValueError(f"Attempt {n} is not in progress")
    item = next(entry for entry in group["attempts"] if entry["attempt"] == n)
    if item.get("question"):
        return not item.get("answer")
    if item.get("outcome") == "failed":
        return (workflow.interactive == "yes" and n < group["max_attempts"]
                and item["failed_check"]["check"] != "build")
    if item.get("outcome") != "succeeded":
        raise ValueError(f"No work outcome for attempt {n}")
    if workflow.get_attr("threshold") is None:
        return False
    if not 0 <= workflow.threshold <= 10:
        raise ValueError("threshold must be a score from 0 to 10")
    score = (item.get("review") or {}).get("score")
    if score is None:
        raise ValueError(f"No review score for attempt {n}")
    return workflow.interactive == "yes" and score < workflow.threshold


def run(wf):
    before = wf.required("before", types="str", choices=["interactive", "ask"])
    app_url = wf.required("app_url", types="str")
    notify_set_name = wf.required("notify_set_name", types="str")
    answer_wait_seconds = wf.required("answer_wait_seconds", types="int")
    wf.optional("attempt_group_id", types="str")
    wf.optional("attempt", types="int")
    wf.optional("interactive", types="str", default="no", choices=["yes", "no"])
    wf.optional("threshold", types="int")

    wf.add_script("config0-hub:::aws::ai-workflow-connection", "connection")

    if answer_wait_seconds <= 0:
        raise ValueError("answer_wait_seconds must be positive")
    if before == "ask" and not _will_ask(wf):
        return
    env = {"AI_CONNECTION": "notify", "AI_SET_NAME": notify_set_name,
           "AI_RUN_URL": f"{app_url.rstrip('/')}/runs/{wf.run_id}",
           "AI_WINDOW": str(answer_wait_seconds)}
    wf.scripts.connection.run(env_vars=env, timeout=60, retries=1,
                              attempt_group_id=wf.get_attr("attempt_group_id"), attempt=wf.get_attr("attempt"),
                              display=True, human_description="Send the run link and answer window")
