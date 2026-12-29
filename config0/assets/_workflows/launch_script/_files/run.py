"""Run the script that an earlier order recorded at answer_key."""


def run(wf):
    """One script order: the script at answer["script"], an address with its version.

    get_agent_script, get_agent_choice, or any order that writes
    {"script": <address>} at answer_key, gives the script. This body runs
    after that order, so it can read the answer. The address is run as given.
    """
    answer_key = wf.required("answer_key", types="list")
    wf.optional("env_vars", types="dict")

    answer = wf.run_store.get(answer_key)
    if not answer:
        raise ValueError(f"No answer is recorded at {answer_key}")

    wf.add_script(answer["script"], "launched")

    wf.scripts.launched.run(display=True, retries=1, timeout=600, env_vars=wf.get_attr("env_vars"))
