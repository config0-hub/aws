"""Start once, then wait inside this run on the named project's own runs."""

import json
import time


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="project_action", types="str", choices=["add", "status", "remove", "replay", "drift"])
    stack.parse.add_required(key="project_path", types="list")
    stack.parse.add_required(key="project_wait_seconds", types="int")
    stack.parse.add_optional(key="project_request", types="dict")
    stack.parse.add_optional(key="park_while_waiting", types="bool", default=False)
    stack.add_script("config0-hub:::aws::add-project", "start_project")
    stack.add_script("config0-hub:::aws::remove-project", "remove_trial")
    stack.add_script("config0-hub:::aws::project-status", "read_project")
    stack.add_script("config0-hub:::aws::start-replay", "replay_project")
    stack.add_script("config0-hub:::aws::start-drift", "check_drift")
    stack.init_variables()
    stack.init_scripts()

    path = stack.project_path
    seconds = stack.project_wait_seconds
    if not path or seconds <= 0:
        raise ValueError("A project wait needs a store path and a positive wait in seconds")
    action = stack.project_action
    deadline = int(time.time()) + seconds
    common = {"PROJECT_PATH": json.dumps(path), "PROJECT_DEADLINE": str(deadline)}
    if action == "remove":
        added = stack.run_store.get([*path, "add"])
        if not added:
            raise ValueError(f"No accepted add at {path}")
        request = {"project_id": added["project_id"], "project_name": added["project_name"], "force": False}
        stack.remove_trial.run(retries=1, timeout=600, env_vars={**common, "PROJECT_REQUEST": json.dumps(request)})
    elif action == "add":
        stack.start_project.run(retries=1, timeout=600,
                                env_vars={**common, "PROJECT_REQUEST": json.dumps(stack.project_request)})
        if stack.park_while_waiting:
            stack.add_jiffy_cli(order_type="check-wait::api",
                                role="check/wait/run",
                                pargs="check wait run",
                                jkwargs={},
                                overide_values={"project_path": path, "project_deadline": deadline},
                                park_while_waiting=True,
                                retries=1,
                                display=True,
                                human_description="Wait for the run returned by Add Project")
            return stack.get_results()
    elif action == "replay":
        request = {"project_id": stack.project_request["project_id"]}
        stack.replay_project.run(retries=1, timeout=600, env_vars={**common, "PROJECT_REQUEST": json.dumps(request)})
    elif action == "drift":
        request = {"project_id": stack.project_request["project_id"], "action": "drift", "autonomous": False}
        stack.check_drift.run(retries=1, timeout=600, env_vars={**common, "PROJECT_REQUEST": json.dumps(request)})
        return stack.get_results()
    else:
        common["PROJECT_REQUEST"] = json.dumps(stack.project_request)

    # Serial reads share one deadline. A later pass never starts another run.
    passes = (seconds + 419) // 420
    for index in range(passes):
        stack.read_project.run(retries=1, timeout=600, env_vars={
            **common, "PROJECT_ACTION": action, "PROJECT_LAST": "1" if index == passes - 1 else "0",
        })
    return stack.get_results()
