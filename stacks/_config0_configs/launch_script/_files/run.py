"""Run the script that an earlier order recorded at answer_key."""


def run(stackargs):
    """One script order: the script at answer["script"], an address with its version.

    get_agent_script, get_agent_choice, or any order that writes
    {"script": <address>} at answer_key, gives the script. This body runs
    after that order, so it can read the answer. The address is run as given.
    """
    stack = newStack(stackargs)
    stack.parse.add_required(key="answer_key", types="list")
    stack.parse.add_optional(key="env_vars", types="dict")
    stack.init_variables()

    answer = stack.run_store.get(stack.answer_key)
    if not answer:
        raise ValueError(f"No answer is recorded at {stack.answer_key}")

    stack.add_script(answer["script"], "launched")
    stack.init_scripts()

    stack.launched.run(display=True, retries=1, timeout=600, env_vars=stack.get_attr("env_vars"))

    return stack.get_results()
