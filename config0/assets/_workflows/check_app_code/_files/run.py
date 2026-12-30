"""Check the pushed branch on the existing agent server, outside the worktree."""

import json


def run(wf):
    attempt_group_id = wf.required("attempt_group_id", types="str")
    attempt = wf.required("attempt", types="int")
    task_name = wf.required("task_name", types="str")
    check_name = wf.required("check_name", types="str")
    hostname = wf.required("hostname", types="str")
    repository_url = wf.required("repository_url", types="str")
    repository_credential_set_name = wf.required("repository_credential_set_name", types="str")
    check_mode = wf.required("check_mode", types="str", choices=["structure", "tests", "repair", "types", "sheet"])

    wf.add_script("config0-hub:::aws::ai-code-check", "checker")

    group = wf.get_resource(match={"_id": attempt_group_id, "run_id": wf.run_id,
                                   "name": task_name}, must_be_one=True, overlay_tfstate=False)[0]
    if group["attempt"] != attempt or group["status"] != "in_progress":
        raise ValueError(f"Attempt {attempt} is not in progress")
    item = next(entry for entry in group["attempts"] if entry["attempt"] == attempt)
    if item.get("outcome") == "failed":
        return
    server = wf.get_resource(resource_type="server", hostname=hostname,
                             must_be_one=True, overlay_tfstate=False)[0]
    change = item["work"].get("diff_range") or {}
    env = {"AI_CHECK_PATH": json.dumps(["checks", task_name, attempt, check_name]),
           "AI_MODE": check_mode, "AI_INSTANCE": server["instance_id"], "AI_HEAD": change.get("head") or "",
           "AI_SET_NAME": repository_credential_set_name, "AI_REPOSITORY": repository_url,
           "AI_BRANCH": group["attempt_branch"]}
    wf.scripts.checker.run(env_vars=env, timeout=600, retries=1,
                           attempt_group_id=attempt_group_id, attempt=attempt, display=True,
                           human_description=f"Check the app on {hostname} for attempt {attempt}")
