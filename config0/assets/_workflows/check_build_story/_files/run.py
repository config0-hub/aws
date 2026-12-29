"""Run one user action on the accepted build, outside the attempt group."""

import json


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="task_name", types="str")
    workflow.parse.add_required(key="build_check_name", types="str")
    workflow.parse.add_required(key="check_name", types="str")
    workflow.parse.add_required(key="hostname", types="str")
    workflow.parse.add_required(key="install_name", types="str")
    workflow.parse.add_required(key="action_path", types="str")
    workflow.parse.add_required(key="expected", types="str")
    workflow.add_script("config0-hub:::aws::ai-build-story", "story")
    workflow.add_execgroup("config0-hub:::aws::build-story", "application")
    workflow.init_variables()
    workflow.init_scripts()
    workflow.init_execgroups()

    group = workflow.get_resource(match={"resource_type": "attempt_group", "name": workflow.task_name,
                                         "run_id": workflow.run_id}, must_be_one=True, overlay_tfstate=False)[0]
    if group["status"] not in ("evaluated", "closed") or group["outcome"] != "succeeded":
        return workflow.get_results()
    n = group["attempt"]
    item = next(entry for entry in group["attempts"] if entry["attempt"] == n)
    head = ((item.get("work") or {}).get("diff_range") or {}).get("head")
    path = ["checks", workflow.task_name, n]
    build = workflow.run_store.get([*path, workflow.build_check_name])
    if workflow.build_check_name == workflow.check_name:
        raise ValueError("The build and user story need distinct check names")
    if not head or not build or build["status"] != "passed" or build["head"] != head:
        workflow.run_store.set([*path, workflow.check_name], {
            "head": None, "status": "unverified", "summary": "No passing build for the accepted head.",
            "first_error": None, "log_ref": None})
        return workflow.get_results()

    # The build saved the app under the accepted work call's artifact prefix.
    artifact = f"{item['work']['artifact_prefix']}{head}/app.pyz"
    workspace = workflow.random_id(size=10)
    package = workflow.get_locked_asset(execgroup=workflow.application.name)
    if not package:
        raise ValueError("No lock for the build-story execution group")
    workflow.story.run(display=True, timeout=120, human_description="Stage the accepted build in the host workspace",
                       env_vars={"AI_ARTIFACT": artifact, "AI_WORKSPACE": workspace})
    host = workflow.add_groups_to_host(hostname=workflow.hostname, install_name=workflow.install_name,
                                       groups=[package], workspace_id=workspace, display=True,
                                       human_description="Run the user story on the accepted build",
                                       env_vars={"AI_STORY": json.dumps({"head": head, "path": workflow.action_path})})
    workflow.wait_all()
    workflow.story.run(display=True, timeout=120, human_description="Read the host order's result",
                       env_vars={"AI_HOST_ORDER": host["queue_id"], "AI_HEAD": head, "AI_EXPECTED": workflow.expected,
                                 "AI_CHECK_PATH": json.dumps([*path, workflow.check_name])})
    return workflow.get_results()
