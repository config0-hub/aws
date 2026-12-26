"""Insert the execution group that an earlier order recorded at answer_key."""

import json


def run(stackargs):
    """One insert: the execution group at answer["execgroup"], an address with its version.

    get_agent_choice, or any order that writes {"execgroup": <address>} at
    answer_key, chooses the group. This body runs after that order, so it can
    read the answer. The group's recipe is read from its own published
    doc.json at that version.
    """
    stack = newStack(stackargs)
    stack.parse.add_required(key="answer_key", types="list")

    # The insert's inputs, as an execution group takes them anywhere else.
    stack.parse.add_required(key="resource_name", types="str")
    stack.parse.add_optional(key="env_vars", types="dict")
    stack.parse.add_optional(key="timeout", types="int")
    stack.init_variables()

    answer = stack.run_store.get(stack.answer_key)
    if not answer:
        raise ValueError(f"No answer is recorded at {stack.answer_key}")

    stack.add_execgroup(answer["execgroup"], "launched")
    stack.init_execgroups()

    values = {"name": stack.resource_name}
    if stack.get_attr("env_vars"):
        values["env_vars"] = json.dumps(stack.env_vars)
    if stack.get_attr("timeout"):
        values["timeout"] = stack.timeout
    stack.launched.insert(display=True, **values)

    return stack.get_results()
