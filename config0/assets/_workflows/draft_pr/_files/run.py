"""Open a draft from the accepted attempt, after the publisher's sweep."""

import json


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="task_name", types="str")
    workflow.parse.add_optional(key="title", types="str")
    workflow.parse.add_required(key="repository_url", types="str")
    workflow.parse.add_required(key="branch", types="str")
    workflow.parse.add_required(key="repository_credential_set_name", types="str")
    workflow.parse.add_optional(key="review_checklist", types="str")
    # Set it to ask a person before the draft opens.
    workflow.parse.add_optional(key="answer_wait_seconds", types="int")
    workflow.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    workflow.init_variables()
    workflow.init_scripts()

    group = workflow.get_resource(match={"resource_type": "attempt_group", "run_id": workflow.run_id,
                                         "name": workflow.task_name}, must_be_one=True, overlay_tfstate=False)[0]
    if group["status"] not in ("evaluated", "closed") or group["outcome"] != "succeeded":
        return workflow.get_results()

    n = group["attempt"]
    item = next(entry for entry in group["attempts"] if entry["attempt"] == n)
    change = item["work"]["diff_range"]
    if not change or not change.get("head") or change["head"] == change["commit"]:
        raise ValueError("The accepted attempt has no changed head for a draft pull request")
    checks = workflow.run_store.get(["checks", workflow.task_name, n]) or {}
    if workflow.get_attr("answer_wait_seconds") is not None:
        lines = [f"Open a draft pull request from commit {change['head']}?"]
        for name, check in sorted(checks.items()):
            # A code check's error starts with its command. Leave room for the failing test after it.
            error = " ".join((check.get("first_error") or "").split())[:600]
            lines.append(f"{name}: {check['status']}" + (f". {error}" if error else ""))
        if any(check.get("existing_test_diff") for check in checks.values()):
            lines.append("This commit changes existing tests. Read those changes on the branch.")
        lines.append("Approve to open the draft or deny to stop.")
        workflow.add_interactive_order(message="\n".join(lines), timeout=workflow.answer_wait_seconds,
                                       reference=f"{workflow.repository_url}/tree/{group['attempt_branch']}")
    workflow.connection.run(display=True, timeout=300, human_description="Open the accepted change as a draft",
                            env_vars={"AI_CONNECTION": "draft_pr",
                                      "AI_TITLE": workflow.get_attr("title") or workflow.task_name,
                                      "AI_SET_NAME": workflow.repository_credential_set_name,
                                      "AI_REPOSITORY": workflow.repository_url, "AI_BASE": workflow.branch,
                                      "AI_BRANCH": group["attempt_branch"], "AI_HEAD": change["head"],
                                      "AI_GROUP": group["_id"], "AI_TASK": workflow.task_name,
                                      "AI_REVIEW_CHECKLIST": workflow.get_attr("review_checklist") or "",
                                      "AI_CHECKS": json.dumps(checks)})
    return workflow.get_results()
