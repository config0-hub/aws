"""Start once, then wait inside this run on the named run_definition's own runs."""

import json
import time


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="run_definition_action", types="str", choices=["add", "status", "remove", "replay", "drift"])
    stack.parse.add_required(key="run_definition_path", types="list")
    stack.parse.add_required(key="run_definition_wait_seconds", types="int")
    stack.parse.add_optional(key="run_definition_request", types="dict")
    stack.parse.add_optional(key="park_while_waiting", types="bool", default=False)
    stack.add_script("config0-hub:::aws::add-run-definition", "start_run_definition")
    stack.add_script("config0-hub:::aws::remove-run-definition", "remove_trial")
    stack.add_script("config0-hub:::aws::run-definition-status", "read_run_definition")
    stack.add_script("config0-hub:::aws::start-replay", "replay_run_definition")
    stack.add_script("config0-hub:::aws::start-drift", "check_drift")
    stack.init_variables()
    stack.init_scripts()

    path = stack.run_definition_path
    seconds = stack.run_definition_wait_seconds
    if not path or seconds <= 0:
        raise ValueError("A Run Workflow wait needs a store path and a positive wait in seconds")
    action = stack.run_definition_action
    deadline = int(time.time()) + seconds
    common = {"RUN_DEFINITION_PATH": json.dumps(path), "RUN_DEFINITION_DEADLINE": str(deadline)}
    if action == "remove":
        # Any run_definition of the owner: the one named in run_definition_request, else the one this path added.
        target = stack.get_attr("run_definition_request") or stack.run_store.get([*path, "add"])
        if not target:
            raise ValueError(f"No run_definition_request and no accepted add at {path}")
        request = {"run_definition_id": target["run_definition_id"], "run_definition_name": target["run_definition_name"], "force": False}
        stack.remove_trial.run(retries=1, timeout=600, env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(request)})
    elif action == "add":
        stack.start_run_definition.run(retries=1, timeout=600,
                                env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(stack.run_definition_request)})
        if stack.park_while_waiting:
            stack.add_run_wait_order(run_definition_path=path, run_definition_deadline=deadline,
                                     human_description="Wait for the run of the added Run Workflow")
            return stack.get_results()
    elif action == "replay":
        request = {"run_definition_id": stack.run_definition_request["run_definition_id"]}
        stack.replay_run_definition.run(retries=1, timeout=600, env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(request)})
    elif action == "drift":
        request = {"run_definition_id": stack.run_definition_request["run_definition_id"], "action": "drift", "autonomous": False}
        stack.check_drift.run(retries=1, timeout=600, env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(request)})
        return stack.get_results()
    else:
        common["RUN_DEFINITION_REQUEST"] = json.dumps(stack.run_definition_request)

    # Serial reads share one deadline. A later pass never starts another run.
    passes = (seconds + 419) // 420
    for index in range(passes):
        stack.read_run_definition.run(retries=1, timeout=600, env_vars={
            **common, "RUN_DEFINITION_ACTION": action, "RUN_DEFINITION_LAST": "1" if index == passes - 1 else "0",
        })
    return stack.get_results()
