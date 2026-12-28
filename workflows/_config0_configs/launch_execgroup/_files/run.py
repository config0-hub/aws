"""Insert the execution group that an earlier order recorded at answer_key."""

import json


def run(workflowargs):
    """One insert: the execution group at answer["execgroup"], an address with its version.

    get_agent_choice, or any order that writes {"execgroup": <address>} at
    answer_key, chooses the group. This body runs after that order, so it can
    read the answer. The group's recipe is read from its own published
    doc.json at that version.
    """
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="answer_key", types="list")

    # The insert's inputs, as an execution group takes them anywhere else.
    workflow.parse.add_required(key="resource_name", types="str")
    workflow.parse.add_optional(key="env_vars", types="dict")
    workflow.parse.add_optional(key="timeout", types="int")
    workflow.init_variables()

    answer = workflow.run_store.get(workflow.answer_key)
    if not answer:
        raise ValueError(f"No answer is recorded at {workflow.answer_key}")

    workflow.add_execgroup(answer["execgroup"], "launched")
    workflow.init_execgroups()

    values = {"name": workflow.resource_name}
    if workflow.get_attr("env_vars"):
        values["env_vars"] = json.dumps(workflow.env_vars)
    if workflow.get_attr("timeout"):
        values["timeout"] = workflow.timeout
    workflow.launched.insert(display=True, **values)

    return workflow.get_results()
