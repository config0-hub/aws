"""Ask an agent to pick one name from the main workflow's list, check it, record it."""

import json

# agent_submit's call arguments, handed on unchanged when set.
SUBMIT_ARGUMENTS = (
    "adapter", "model", "key_set_name", "repository_url", "branch",
    "repository_credential_set_name", "max_turns", "max_budget_usd",
    "hostname", "server_labels", "server_id", "labels", "artifact_prefix",
    "phase2complete_timeout",
)

# The kind as a person reads it on the run page.
KIND_WORDS = {"workflow": "workflow", "execgroup": "execution group", "script": "script"}


def run(wf):
    """Three orders: the agent picks a name, a script checks it, a script records it.

    The main workflow holds the list. It declares each choice, so the scan locks
    its version, and passes choices as {name: locked address}. The agent is
    told the names and must answer with one of them, the closest one when
    none fits exactly. check-agent-choice fails the run if the answer is not
    a name on the list. record-agent-choice writes
    {"recorded_by": <its queue_id>, <kind>: <the chosen address>} at
    answer_key, where launch_stack, launch_execgroup or launch_script reads it.
    """
    wf.run_timeout = 7200

    # {name: address with its locked version}, built by the main workflow.
    choices = wf.required("choices", types="dict")

    # What the choices are. The recorded field has this name.
    kind = wf.optional("kind", default="workflow", choices=["workflow", "execgroup", "script"], types="str")
    agent_prompt = wf.required("agent_prompt", types="str")

    # [stack_id, "choice", random_id] of the main workflow.
    answer_key = wf.required("answer_key", types="list")

    # The call, as agent_submit takes it.
    wf.optional("adapter", default="claude", choices=["claude", "pi"], types="str")
    wf.optional("model", types="str")
    wf.required("key_set_name", types="str")
    wf.required("repository_url", types="str")
    wf.optional("branch", types="str")
    wf.optional("repository_credential_set_name", types="str")
    wf.required("max_turns", types="int")
    wf.required("max_budget_usd", types="float")
    wf.optional("hostname", types="str")
    wf.optional("server_labels", types="str")
    wf.optional("server_id", types="str")
    wf.optional("labels", types="str")
    wf.required("artifact_prefix", types="str")
    wf.optional("phase2complete_timeout", types="int")

    wf.add_subworkflow("config0-hub:::aws::agent_submit")
    wf.add_script("config0-hub:::aws::check-agent-choice", "check_choice")
    wf.add_script("config0-hub:::aws::record-agent-choice", "record_choice")

    names = list(choices)
    if not names:
        raise ValueError("choices is empty: the main workflow must list at least one name")
    call_name = f"choice-{answer_key[-1]}"
    submit = {key: wf.get_attr(key) for key in SUBMIT_ARGUMENTS if wf.get_attr(key) is not None}

    wf.workflows.agent_submit.insert(display=True, arguments={
        **submit,
        "call_name": call_name,
        "task": (f"{agent_prompt}\n\nAnswer with one of these names: {', '.join(names)}. "
                 "If no name fits exactly, answer with the one that fits best."),
        "task_schema": json.dumps({
            "type": "object",
            "required": [kind],
            "properties": {kind: {"type": "string", "enum": names}}}),
    }, human_description=f"Ask the agent to choose one {KIND_WORDS[kind]}")

    env = {"CALL_NAME": call_name,
           "CHOICES": json.dumps(choices),
           "KIND": kind,
           "ANSWER_KEY": json.dumps(answer_key)}
    wf.scripts.check_choice.run(display=True, retries=1, timeout=600, env_vars=env,
                                human_description="Check the agent's choice")
    wf.scripts.record_choice.run(display=True, retries=1, timeout=600, env_vars=env,
                                 human_description="Record the agent's choice")
