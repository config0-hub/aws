"""Run one user action on the accepted build, outside the attempt group."""

import json


def run(wf):
    task_name = wf.required("task_name", types="str")
    build_check_name = wf.required("build_check_name", types="str")
    check_name = wf.required("check_name", types="str")
    hostname = wf.required("hostname", types="str")
    install_name = wf.required("install_name", types="str")
    action_path = wf.required("action_path", types="str")
    expected = wf.required("expected", types="str")

    wf.add_script("config0-hub:::aws::ai-build-story", "story")
    wf.add_execgroup("config0-hub:::aws::build-story", "application")

    group = wf.get_resource(match={"resource_type": "attempt_group", "name": task_name,
                                   "run_id": wf.run_id}, must_be_one=True, overlay_tfstate=False)[0]
    if group["status"] not in ("evaluated", "closed") or group["outcome"] != "succeeded":
        return
    n = group["attempt"]
    item = next(entry for entry in group["attempts"] if entry["attempt"] == n)
    head = ((item.get("work") or {}).get("diff_range") or {}).get("head")
    path = ["checks", task_name, n]
    build = wf.run_store.get([*path, build_check_name])
    if build_check_name == check_name:
        raise ValueError("The build and user story need distinct check names")
    if not head or not build or build["status"] != "passed" or build["head"] != head:
        wf.run_store.set([*path, check_name], {
            "head": None, "status": "unverified", "summary": "No passing build for the accepted head.",
            "first_error": None, "log_ref": None})
        return

    # The build saved the app under the accepted work call's artifact prefix.
    artifact = f"{item['work']['artifact_prefix']}{head}/app.pyz"
    workspace = wf.random_id(size=10)
    package = wf.get_locked_asset(execgroup=wf.execgroups.application.name)
    if not package:
        raise ValueError("No lock for the build-story execution group")
    wf.scripts.story.run(display=True, timeout=120, human_description="Stage the accepted build in the host workspace",
                         env_vars={"AI_ARTIFACT": artifact, "AI_WORKSPACE": workspace})
    host = wf.add_groups_to_host(hostname=hostname, install_name=install_name,
                                 groups=[package], workspace_id=workspace, display=True,
                                 human_description="Run the user story on the accepted build",
                                 env_vars={"AI_STORY": json.dumps({"head": head, "path": action_path})})
    wf.wait_all()
    wf.scripts.story.run(display=True, timeout=120, human_description="Read the host order's result",
                         env_vars={"AI_HOST_ORDER": host["queue_id"], "AI_HEAD": head, "AI_EXPECTED": expected,
                                   "AI_CHECK_PATH": json.dumps([*path, check_name])})
