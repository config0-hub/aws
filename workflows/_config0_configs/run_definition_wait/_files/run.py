"""Start once, then wait inside this run on the named run_definition's own runs."""

import json
import time


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="run_definition_action", types="str", choices=["add", "status", "remove", "replay", "drift"])
    workflow.parse.add_required(key="run_definition_path", types="list")
    workflow.parse.add_required(key="run_definition_wait_seconds", types="int")
    workflow.parse.add_optional(key="run_definition_request", types="dict")
    workflow.parse.add_optional(key="park_while_waiting", types="bool", default=False)
    workflow.add_script("config0-hub:::aws::add-run-definition", "start_run_definition")
    workflow.add_script("config0-hub:::aws::remove-run-definition", "remove_trial")
    workflow.add_script("config0-hub:::aws::run-definition-status", "read_run_definition")
    workflow.add_script("config0-hub:::aws::start-replay", "replay_run_definition")
    workflow.add_script("config0-hub:::aws::start-drift", "check_drift")
    workflow.init_variables()
    workflow.init_scripts()

    path = workflow.run_definition_path
    seconds = workflow.run_definition_wait_seconds
    if not path or seconds <= 0:
        raise ValueError("A Run Workflow wait needs a store path and a positive wait in seconds")
    action = workflow.run_definition_action
    deadline = int(time.time()) + seconds
    common = {"RUN_DEFINITION_PATH": json.dumps(path), "RUN_DEFINITION_DEADLINE": str(deadline)}
    if action == "remove":
        # Any run_definition of the owner: the one named in run_definition_request, else the one this path added.
        target = workflow.get_attr("run_definition_request") or workflow.run_store.get([*path, "add"])
        if not target:
            raise ValueError(f"No run_definition_request and no accepted add at {path}")
        request = {"run_definition_id": target["run_definition_id"], "run_definition_name": target["run_definition_name"], "force": False}
        workflow.remove_trial.run(retries=1, timeout=600, env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(request)})
    elif action == "add":
        workflow.start_run_definition.run(retries=1, timeout=600,
                                env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(workflow.run_definition_request)})
        if workflow.park_while_waiting:
            workflow.add_run_wait_order(run_definition_path=path, run_definition_deadline=deadline,
                                        human_description="Wait for the run of the added Run Workflow")
            return workflow.get_results()
    elif action == "replay":
        request = {"run_definition_id": workflow.run_definition_request["run_definition_id"]}
        workflow.replay_run_definition.run(retries=1, timeout=600, env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(request)})
    elif action == "drift":
        request = {"run_definition_id": workflow.run_definition_request["run_definition_id"], "action": "drift", "autonomous": False}
        workflow.check_drift.run(retries=1, timeout=600, env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(request)})
        return workflow.get_results()
    else:
        common["RUN_DEFINITION_REQUEST"] = json.dumps(workflow.run_definition_request)

    # Serial reads share one deadline. A later pass never starts another run.
    passes = (seconds + 419) // 420
    for index in range(passes):
        workflow.read_run_definition.run(retries=1, timeout=600, env_vars={
            **common, "RUN_DEFINITION_ACTION": action, "RUN_DEFINITION_LAST": "1" if index == passes - 1 else "0",
        })
    return workflow.get_results()
