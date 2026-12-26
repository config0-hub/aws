"""Scan the commit the agent left for a task, then record the script it wrote."""

import json


def run(stackargs):
    """Two orders: a scan order on the accepted attempt's commit, then record-agent-script.

    This body runs after the agent, so it can read the attempt group of this
    run. The scan answer goes to [stack_id, "scan", random_id].
    record-agent-script finds the script named task_name in it and writes
    {"recorded_by": <its queue_id>, "script": <address with version>} at
    answer_key.
    """
    stack = newStack(stackargs)
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_required(key="answer_key", types="list")
    stack.parse.add_required(key="repository_url", types="str")
    stack.add_script("config0-hub:::aws::record-agent-script", "record_script")
    stack.init_variables()
    stack.init_scripts()

    group = stack.get_resource(match={"resource_type": "attempt_group", "run_id": stack.run_id,
                                      "name": stack.task_name}, must_be_one=True, overlay_tfstate=False)[0]
    item = next(entry for entry in group["attempts"] if entry["attempt"] == group["attempt"])
    head = item["work"]["diff_range"]["head"]

    repo_owner, repo_name = stack.repository_url.removeprefix("https://github.com/").removesuffix(".git").split("/")
    scan_key = [stack.stack_id, "scan", stack.random_id()]
    stack.add_scan_order(repo_owner=repo_owner, repo_name=repo_name,
                         branch=group["attempt_branch"], commit=head,
                         run_store_key=scan_key,
                         human_description=f'Scan the commit the agent wrote for "{stack.task_name}"')

    stack.record_script.run(display=True, retries=1, timeout=600,
                            human_description=f'Record the script "{stack.task_name}"',
                            env_vars={"SCAN_KEY": json.dumps(scan_key),
                                      "SCRIPT_NAME": stack.task_name,
                                      "ANSWER_KEY": json.dumps(stack.answer_key)})

    return stack.get_results()
