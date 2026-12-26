"""Open a draft from the accepted attempt, after the publisher's sweep."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_optional(key="title", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_required(key="branch", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.parse.add_optional(key="review_checklist", types="str")
    # Set it to ask a person before the draft opens.
    stack.parse.add_optional(key="answer_wait_seconds", types="int")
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
    checks = stack.run_store.get(["checks", stack.task_name, n]) or {}
    if stack.get_attr("answer_wait_seconds") is not None:
        lines = [f"Open a draft pull request from commit {change['head']}?"]
        for name, check in sorted(checks.items()):
            # A code check's error starts with its command. Leave room for the failing test after it.
            error = " ".join((check.get("first_error") or "").split())[:600]
            lines.append(f"{name}: {check['status']}" + (f". {error}" if error else ""))
        if any(check.get("existing_test_diff") for check in checks.values()):
            lines.append("This commit changes existing tests. Read those changes on the branch.")
        lines.append("Approve to open the draft or deny to stop.")
        stack.add_interactive_order(message="\n".join(lines), timeout=stack.answer_wait_seconds,
                                    reference=f"{stack.repository_url}/tree/{group['attempt_branch']}")
    stack.connection.run(display=True, timeout=300, human_description="Open the accepted change as a draft",
                         env_vars={"AI_CONNECTION": "draft_pr",
                                   "AI_TITLE": stack.get_attr("title") or stack.task_name,
                                   "AI_SET_NAME": stack.repository_credential_set_name,
                                   "AI_REPOSITORY": stack.repository_url, "AI_BASE": stack.branch,
                                   "AI_BRANCH": group["attempt_branch"], "AI_HEAD": change["head"],
                                   "AI_GROUP": group["_id"], "AI_TASK": stack.task_name,
                                   "AI_REVIEW_CHECKLIST": stack.get_attr("review_checklist") or "",
                                   "AI_CHECKS": json.dumps(checks)})
    return stack.get_results()
