"""Insert the stack that an earlier order recorded at answer_key."""


def run(stackargs):
    """One insert: the stack at answer["stack"], an address with its version.

    get_agent_choice, or any order that writes {"stack": <address>} at
    answer_key, chooses the stack. This body runs after that order, so it can
    read the answer. The address is used as given, so the stack runs at the
    version the main stack locked.
    """
    stack = newStack(stackargs)
    stack.parse.add_required(key="answer_key", types="list")

    # The chosen stack's arguments.
    stack.parse.add_optional(key="arguments", types="dict")
    stack.init_variables()

    answer = stack.run_store.get(stack.answer_key)
    if not answer:
        raise ValueError(f"No answer is recorded at {stack.answer_key}")

    stack.add_substack(answer["stack"], label="launched")
    stack.init_substacks()

    stack.launched.insert(display=True, arguments=stack.get_attr("arguments"))

    return stack.get_results()
