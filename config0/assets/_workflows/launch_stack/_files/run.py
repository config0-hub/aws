"""Insert the workflow that an earlier order recorded at answer_key."""


def run(wf):
    """One insert: the workflow at answer["workflow"], an address with its version.

    get_agent_choice, or any order that writes {"workflow": <address>} at
    answer_key, chooses the workflow. This body runs after that order, so it can
    read the answer. The address is used as given, so the workflow runs at the
    version the main workflow locked.
    """
    answer_key = wf.required("answer_key", types="list")

    # The chosen workflow's arguments.
    wf.optional("arguments", types="dict")

    answer = wf.run_store.get(answer_key)
    if not answer:
        raise ValueError(f"No answer is recorded at {answer_key}")

    wf.add_subworkflow(answer["workflow"], label="launched")

    wf.workflows.launched.insert(display=True, arguments=wf.get_attr("arguments"))
