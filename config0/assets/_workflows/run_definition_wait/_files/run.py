"""Start once, then wait inside this run on the named run_definition's own runs."""

import json
import time


def run(wf):
    action = wf.required("run_definition_action", types="str", choices=["add", "status", "remove", "replay", "drift"])
    path = wf.required("run_definition_path", types="list")
    seconds = wf.required("run_definition_wait_seconds", types="int")
    # Only removal can fall back to the stored add when the request is missing.
    wf.optional("run_definition_request", types="dict")
    park_while_waiting = wf.optional("park_while_waiting", types="bool", default=False)

    wf.add_script("config0-hub:::aws::add-run-definition", "start_run_definition")
    wf.add_script("config0-hub:::aws::remove-run-definition", "remove_trial")
    wf.add_script("config0-hub:::aws::run-definition-status", "read_run_definition")
    wf.add_script("config0-hub:::aws::start-replay", "replay_run_definition")
    wf.add_script("config0-hub:::aws::start-drift", "check_drift")

    if not path or seconds <= 0:
        raise ValueError("A Run Workflow wait needs a store path and a positive wait in seconds")
    deadline = int(time.time()) + seconds
    common = {"RUN_DEFINITION_PATH": json.dumps(path), "RUN_DEFINITION_DEADLINE": str(deadline)}
    if action == "remove":
        # Any run_definition of the owner: the one named in run_definition_request, else the one this path added.
        target = wf.get_attr("run_definition_request") or wf.run_store.get([*path, "add"])
        if not target:
            raise ValueError(f"No run_definition_request and no accepted add at {path}")
        request = {"run_definition_id": target["run_definition_id"], "run_definition_name": target["run_definition_name"], "force": False}
        wf.scripts.remove_trial.run(retries=1, timeout=600, env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(request)})
    elif action == "add":
        wf.scripts.start_run_definition.run(retries=1, timeout=600,
                                            env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(wf.run_definition_request)})
        if park_while_waiting:
            wf.add_run_wait_order(run_definition_path=path, run_definition_deadline=deadline,
                                  human_description="Wait for the run of the added Run Workflow")
            return
    elif action == "replay":
        request = {"run_definition_id": wf.run_definition_request["run_definition_id"]}
        wf.scripts.replay_run_definition.run(retries=1, timeout=600, env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(request)})
    elif action == "drift":
        request = {"run_definition_id": wf.run_definition_request["run_definition_id"], "action": "drift", "autonomous": False}
        wf.scripts.check_drift.run(retries=1, timeout=600, env_vars={**common, "RUN_DEFINITION_REQUEST": json.dumps(request)})
        return
    else:
        common["RUN_DEFINITION_REQUEST"] = json.dumps(wf.run_definition_request)

    # Serial reads share one deadline. A later pass never starts another run.
    passes = (seconds + 419) // 420
    for index in range(passes):
        wf.scripts.read_run_definition.run(retries=1, timeout=600, env_vars={
            **common, "RUN_DEFINITION_ACTION": action, "RUN_DEFINITION_LAST": "1" if index == passes - 1 else "0",
        })
