"""Insert the execution group that an earlier order recorded at answer_key."""

import json


def run(wf):
    """One insert: the execution group at answer["execgroup"], an address with its version.

    get_agent_choice, or any order that writes {"execgroup": <address>} at
    answer_key, chooses the group. This body runs after that order, so it can
    read the answer. The group's recipe is read from its own published
    doc.json at that version.
    """
    answer_key = wf.required("answer_key", types="list")

    # The insert's inputs, as an execution group takes them anywhere else.
    resource_name = wf.required("resource_name", types="str")
    wf.optional("env_vars", types="dict")
    wf.optional("timeout", types="int")

    answer = wf.run_store.get(answer_key)
    if not answer:
        raise ValueError(f"No answer is recorded at {answer_key}")

    wf.add_execgroup(answer["execgroup"], "launched")

    values = {"name": resource_name}
    if wf.get_attr("env_vars"):
        values["env_vars"] = json.dumps(wf.vars.env_vars)
    if wf.get_attr("timeout"):
        values["timeout"] = wf.vars.timeout
    wf.execgroups.launched.insert(display=True, **values)
