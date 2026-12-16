"""Open a draft from the accepted attempt, after the publisher's sweep."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_required(key="branch", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    stack.init_variables()
    stack.init_scripts()

    group = stack.get_resource(match={"resource_type": "attempt_group", "run_id": stack.run_id,
                                      "name": stack.task_name}, must_be_one=True, overlay_tfstate=False)[0]
    if group["status"] not in ("evaluated", "closed") or group["outcome"] != "succeeded":
        return stack.get_results()

    n = group["attempt"]
    item = next(entry for entry in group["attempts"] if entry["attempt"] == n)
    change = item["work"]["diff_range"]
    if not change or not change.get("head") or change["head"] == change["commit"]:
        raise ValueError("The accepted attempt has no changed head for a draft pull request")
    checks = stack.run_store.get(["checks", stack.task_name, n])
    stack.connection.run(display=True, timeout=300, human_description="Open the accepted change as a draft",
                         env_vars={"AI_CONNECTION": "draft_pr",
                                   "AI_SET_NAME": stack.repository_credential_set_name,
                                   "AI_REPOSITORY": stack.repository_url, "AI_BASE": stack.branch,
                                   "AI_BRANCH": group["attempt_branch"], "AI_HEAD": change["head"],
                                   "AI_GROUP": group["_id"], "AI_TASK": stack.task_name,
                                   "AI_CHECKS": json.dumps(checks or {})})
    return stack.get_results()
