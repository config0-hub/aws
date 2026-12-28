"""Scan the commit the agent left for a task, then record the script it wrote."""

import json


def run(workflowargs):
    """Two orders: a scan order on the accepted attempt's commit, then record-agent-script.

    This body runs after the agent, so it can read the attempt group of this
    run. The scan answer goes to [stack_id, "scan", random_id].
    record-agent-script finds the script named task_name in it and writes
    {"recorded_by": <its queue_id>, "script": <address with version>} at
    answer_key.
    """
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="task_name", types="str")
    workflow.parse.add_required(key="answer_key", types="list")
    workflow.parse.add_required(key="repository_url", types="str")
    workflow.add_script("config0-hub:::aws::record-agent-script", "record_script")
    workflow.init_variables()
    workflow.init_scripts()

    group = workflow.get_resource(match={"resource_type": "attempt_group", "run_id": workflow.run_id,
                                         "name": workflow.task_name}, must_be_one=True, overlay_tfstate=False)[0]
    item = next(entry for entry in group["attempts"] if entry["attempt"] == group["attempt"])
    head = item["work"]["diff_range"]["head"]

    repo_owner, repo_name = workflow.repository_url.removeprefix("https://github.com/").removesuffix(".git").split("/")
    scan_key = [workflow.stack_id, "scan", workflow.random_id()]
    workflow.add_scan_order(repo_owner=repo_owner, repo_name=repo_name,
                            branch=group["attempt_branch"], commit=head,
                            run_store_key=scan_key,
                            human_description=f'Scan the commit the agent wrote for "{workflow.task_name}"')

    workflow.record_script.run(display=True, retries=1, timeout=600,
                               human_description=f'Record the script "{workflow.task_name}"',
                               env_vars={"SCAN_KEY": json.dumps(scan_key),
                                         "SCRIPT_NAME": workflow.task_name,
                                         "ANSWER_KEY": json.dumps(workflow.answer_key)})

    return workflow.get_results()
