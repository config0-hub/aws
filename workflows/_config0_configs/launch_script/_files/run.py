"""Run the script that an earlier order recorded at answer_key."""


def run(workflowargs):
    """One script order: the script at answer["script"], an address with its version.

    get_agent_script, get_agent_choice, or any order that writes
    {"script": <address>} at answer_key, gives the script. This body runs
    after that order, so it can read the answer. The address is run as given.
    """
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="answer_key", types="list")
    workflow.parse.add_optional(key="env_vars", types="dict")
    workflow.init_variables()

    answer = workflow.run_store.get(workflow.answer_key)
    if not answer:
        raise ValueError(f"No answer is recorded at {workflow.answer_key}")

    workflow.add_script(answer["script"], "launched")
    workflow.init_scripts()

    workflow.launched.run(display=True, retries=1, timeout=600, env_vars=workflow.get_attr("env_vars"))

    return workflow.get_results()
