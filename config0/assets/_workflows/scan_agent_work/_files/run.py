"""Scan the commit the agent left for a task, then record the script it wrote."""

import json


def run(wf):
    """Two orders: a scan order on the accepted attempt's commit, then record-agent-script.

    This body runs after the agent, so it can read the attempt group of this
    run. The scan answer goes to [stack_id, "scan", random_id].
    record-agent-script checks the pinned script against the accepted edit and writes
    {"recorded_by": <its queue_id>, "script": <address with version>} at
    answer_key.
    """
    task_name = wf.required("task_name", types="str")
    answer_key = wf.required("answer_key", types="list")
    repository_url = wf.required("repository_url", types="str")
    wf.add_script("config0-hub:::aws::record-agent-script", "record_script")

    group = wf.get_resource(
        match={"resource_type": "attempt_group", "run_id": wf.run_id, "name": task_name},
        must_be_one=True, overlay_tfstate=False,
    )[0]
    item = next(entry for entry in group["attempts"] if entry["attempt"] == group["attempt"])
    change = item["work"]["diff_range"]
    head = change["head"]

    repo_owner, repo_name = repository_url.removeprefix("https://github.com/").removesuffix(".git").split("/")
    scan_key = [wf.stack_id, "scan", wf.random_id()]
    wf.add_scan_order(repo_owner=repo_owner, repo_name=repo_name,
                      branch=group["attempt_branch"], commit=head,
                      run_store_key=scan_key,
                      human_description=f'Scan the commit the agent wrote for "{task_name}"')

    wf.scripts.record_script.run(display=True, retries=1, timeout=600,
                                 human_description=f'Record the script "{task_name}"',
                                 env_vars={"SCAN_KEY": json.dumps(scan_key),
                                           "AI_HEAD": head, "AI_DIFF_REF": change["diff_ref"],
                                           "SCRIPT_NAME": task_name,
                                           "ANSWER_KEY": json.dumps(answer_key)})
