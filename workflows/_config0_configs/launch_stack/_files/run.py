"""Insert the workflow that an earlier order recorded at answer_key."""


def run(workflowargs):
    """One insert: the workflow at answer["workflow"], an address with its version.

    get_agent_choice, or any order that writes {"workflow": <address>} at
    answer_key, chooses the workflow. This body runs after that order, so it can
    read the answer. The address is used as given, so the workflow runs at the
    version the main workflow locked.
    """
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="answer_key", types="list")

    # The chosen workflow's arguments.
    workflow.parse.add_optional(key="arguments", types="dict")
    workflow.init_variables()

    answer = workflow.run_store.get(workflow.answer_key)
    if not answer:
        raise ValueError(f"No answer is recorded at {workflow.answer_key}")

    workflow.add_subworkflow(answer["workflow"], label="launched")
    workflow.init_subworkflows()

    workflow.launched.insert(display=True, arguments=workflow.get_attr("arguments"))

    return workflow.get_results()
