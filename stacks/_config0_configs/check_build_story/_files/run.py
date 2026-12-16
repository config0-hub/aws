"""Run one user action on the accepted build, outside the attempt group."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_required(key="build_check_name", types="str")
    stack.parse.add_required(key="check_name", types="str")
    stack.parse.add_required(key="s3_bucket_output", types="str")
    stack.parse.add_required(key="hostname", types="str")
    stack.parse.add_required(key="install_name", types="str")
    stack.parse.add_required(key="action_path", types="str")
    stack.parse.add_required(key="expected", types="str")
    stack.add_script("config0-hub:::aws::ai-build-story", "story")
    stack.add_execgroup("config0-hub:::aws::build-story", "application")
    stack.init_variables()
    stack.init_scripts()
    stack.init_execgroups()

    group = stack.get_resource(match={"resource_type": "attempt_group", "name": stack.task_name,
                                      "run_id": stack.run_id}, must_be_one=True, overlay_tfstate=False)[0]
    if group["status"] not in ("evaluated", "closed") or group["outcome"] != "succeeded":
        return stack.get_results()
    n = group["attempt"]
    item = next(entry for entry in group["attempts"] if entry["attempt"] == n)
    head = ((item.get("work") or {}).get("diff_range") or {}).get("head")
    path = ["checks", stack.task_name, n]
    build = stack.run_store.get([*path, stack.build_check_name])
    if stack.build_check_name == stack.check_name:
        raise ValueError("The build and user story need distinct check names")
    if not head or not build or build["status"] != "passed" or build["head"] != head:
        stack.run_store.set([*path, stack.check_name], {
            "head": None, "status": "unverified", "summary": "No passing build for the accepted head.",
            "first_error": None, "log_ref": None})
        return stack.get_results()

    # The SSM host has the workspace transfer URLs, not the CI bucket credentials.
    workspace = stack.random_id(size=10)
    package = stack.get_locked_asset(execgroup=stack.application.name)
    if not package:
        raise ValueError("No lock for the build-story execution group")
    stack.story.run(display=True, timeout=120, human_description="Stage the accepted build in the host workspace",
                    env_vars={"AI_STAGE_BUCKET": stack.s3_bucket_output, "AI_HEAD": head, "AI_WORKSPACE": workspace})
    host = stack.add_groups_to_host(hostname=stack.hostname, install_name=stack.install_name,
                                    groups=[package], workspace_id=workspace, display=True,
                                    human_description="Run the user story on the accepted build",
                                    env_vars={"AI_STORY": json.dumps({"head": head, "path": stack.action_path})})
    stack.wait_all()
    stack.story.run(display=True, timeout=120, human_description="Read the host order's result",
                    env_vars={"AI_HOST_ORDER": host["queue_id"], "AI_HEAD": head, "AI_EXPECTED": stack.expected,
                              "AI_CHECK_PATH": json.dumps([*path, stack.check_name])})
    return stack.get_results()
