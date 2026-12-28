"""Check the pushed branch on the existing agent server, outside the worktree."""

import json


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="attempt_group_id", types="str")
    workflow.parse.add_required(key="attempt", types="int")
    workflow.parse.add_required(key="task_name", types="str")
    workflow.parse.add_required(key="check_name", types="str")
    workflow.parse.add_required(key="hostname", types="str")
    workflow.parse.add_required(key="repository_url", types="str")
    workflow.parse.add_required(key="repository_credential_set_name", types="str")
    workflow.parse.add_required(key="check_mode", types="str", choices=["structure", "tests", "repair", "types", "sheet"])
    workflow.add_script("config0-hub:::aws::ai-code-check", "checker")
    workflow.init_variables()
    workflow.init_scripts()

    group = workflow.get_resource(match={"_id": workflow.attempt_group_id, "run_id": workflow.run_id,
                                         "name": workflow.task_name}, must_be_one=True, overlay_tfstate=False)[0]
    if group["attempt"] != workflow.attempt or group["status"] != "in_progress":
        raise ValueError(f"Attempt {workflow.attempt} is not in progress")
    item = next(entry for entry in group["attempts"] if entry["attempt"] == workflow.attempt)
    if item.get("outcome") == "failed":
        return workflow.get_results()
    server = workflow.get_resource(resource_type="server", hostname=workflow.hostname,
                                   must_be_one=True, overlay_tfstate=False)[0]
    change = item["work"].get("diff_range") or {}
    env = {"AI_CHECK_PATH": json.dumps(["checks", workflow.task_name, workflow.attempt, workflow.check_name]),
           "AI_MODE": workflow.check_mode, "AI_INSTANCE": server["instance_id"], "AI_HEAD": change.get("head") or "",
           "AI_SET_NAME": workflow.repository_credential_set_name, "AI_REPOSITORY": workflow.repository_url,
           "AI_BRANCH": group["attempt_branch"]}
    workflow.checker.run(env_vars=env, timeout=600, retries=1,
                         attempt_group_id=workflow.attempt_group_id, attempt=workflow.attempt, display=True,
                         human_description=f"Check the app on {workflow.hostname} for attempt {workflow.attempt}")
    return workflow.get_results()
