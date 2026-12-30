"""Open a draft from the accepted attempt, after the publisher's sweep."""

import json


def run(wf):
    task_name = wf.required("task_name", types="str")
    wf.optional("title", types="str")
    repository_url = wf.required("repository_url", types="str")
    branch = wf.required("branch", types="str")
    repository_credential_set_name = wf.required("repository_credential_set_name", types="str")
    wf.optional("review_checklist", types="str")
    # Set it to ask a person before the draft opens.
    answer_wait_seconds = wf.optional("answer_wait_seconds", types="int")

    wf.add_script("config0-hub:::aws::ai-workflow-connection", "connection")

    group = wf.get_resource(match={"resource_type": "attempt_group", "run_id": wf.run_id,
                                   "name": task_name}, must_be_one=True, overlay_tfstate=False)[0]
    if group["status"] not in ("evaluated", "closed") or group["outcome"] != "succeeded":
        return

    n = group["attempt"]
    item = next(entry for entry in group["attempts"] if entry["attempt"] == n)
    change = item["work"]["diff_range"]
    if not change or not change.get("head") or change["head"] == change["commit"]:
        raise ValueError("The accepted attempt has no changed head for a draft pull request")
    checks = wf.run_store.get(["checks", task_name, n]) or {}
    if wf.get_attr("answer_wait_seconds") is not None:
        lines = [f"Open a draft pull request from commit {change['head']}?"]
        for name, check in sorted(checks.items()):
            # A code check's error starts with its command. Leave room for the failing test after it.
            error = " ".join((check.get("first_error") or "").split())[:600]
            lines.append(f"{name}: {check['status']}" + (f". {error}" if error else ""))
        if any(check.get("existing_test_diff") for check in checks.values()):
            lines.append("This commit changes existing tests. Read those changes on the branch.")
        lines.append("Approve to open the draft or deny to stop.")
        wf.add_interactive_order(message="\n".join(lines), timeout=answer_wait_seconds,
                                 reference=f"{repository_url}/tree/{group['attempt_branch']}")
    wf.scripts.connection.run(display=True, timeout=300, human_description="Open the accepted change as a draft",
                              env_vars={"AI_CONNECTION": "draft_pr",
                                        "AI_TITLE": wf.get_attr("title") or task_name,
                                        "AI_SET_NAME": repository_credential_set_name,
                                        "AI_REPOSITORY": repository_url, "AI_BASE": branch,
                                        "AI_BRANCH": group["attempt_branch"], "AI_HEAD": change["head"],
                                        "AI_GROUP": group["_id"], "AI_TASK": task_name,
                                        "AI_REVIEW_CHECKLIST": wf.get_attr("review_checklist") or "",
                                        "AI_CHECKS": json.dumps(checks)})
