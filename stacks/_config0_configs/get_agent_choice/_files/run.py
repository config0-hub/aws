"""Ask an agent to pick one name from the main stack's list, check it, record it."""

import json

# agent_submit's call arguments, handed on unchanged when set.
SUBMIT_ARGUMENTS = (
    "adapter", "model", "key_set_name", "repository_url", "branch",
    "repository_credential_set_name", "max_turns", "max_budget_usd",
    "hostname", "server_labels", "server_id", "labels", "artifact_prefix",
    "phase2complete_timeout",
)

# The kind as a person reads it on the run page.
KIND_WORDS = {"stack": "stack", "execgroup": "execution group", "script": "script"}


def run(stackargs):
    """Three orders: the agent picks a name, a script checks it, a script records it.

    The main stack holds the list. It declares each choice, so the scan locks
    its version, and passes choices as {name: locked address}. The agent is
    told the names and must answer with one of them, the closest one when
    none fits exactly. check-agent-choice fails the run if the answer is not
    a name on the list. record-agent-choice writes
    {"recorded_by": <its queue_id>, <kind>: <the chosen address>} at
    answer_key, where launch_stack, launch_execgroup or launch_script reads it.
    """
    stack = newStack(stackargs)
    stack.archive.run_timeout = 7200

    # {name: address with its locked version}, built by the main stack.
    stack.parse.add_required(key="choices", types="dict")

    # What the choices are. The recorded field has this name.
    stack.parse.add_optional(key="kind",
                             default="stack",
                             choices=["stack", "execgroup", "script"],
                             types="str")

    stack.parse.add_required(key="agent_prompt", types="str")

    # [stack_id, "choice", random_id] of the main stack.
    stack.parse.add_required(key="answer_key", types="list")

    # The call, as agent_submit takes it.
    stack.parse.add_optional(key="adapter",
                             default="claude",
                             choices=["claude", "pi"],
                             types="str")
    stack.parse.add_optional(key="model", types="str")
    stack.parse.add_required(key="key_set_name", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_optional(key="branch", types="str")
    stack.parse.add_optional(key="repository_credential_set_name", types="str")
    stack.parse.add_required(key="max_turns", types="int")
    stack.parse.add_required(key="max_budget_usd", types="float")
    stack.parse.add_optional(key="hostname", types="str")
    stack.parse.add_optional(key="server_labels", types="str")
    stack.parse.add_optional(key="server_id", types="str")
    stack.parse.add_optional(key="labels", types="str")
    stack.parse.add_required(key="artifact_prefix", types="str")
    stack.parse.add_optional(key="phase2complete_timeout", types="int")

    stack.add_substack("config0-hub:::aws::agent_submit")
    stack.add_script("config0-hub:::aws::check-agent-choice", "check_choice")
    stack.add_script("config0-hub:::aws::record-agent-choice", "record_choice")
    stack.init_variables()
    stack.init_substacks()
    stack.init_scripts()

    names = list(stack.choices)
    if not names:
        raise ValueError("choices is empty: the main stack must list at least one name")
    call_name = f"choice-{stack.answer_key[-1]}"
    submit = {key: stack.get_attr(key) for key in SUBMIT_ARGUMENTS if stack.get_attr(key) is not None}

    stack.agent_submit.insert(display=True, arguments={
        **submit,
        "call_name": call_name,
        "task": (f"{stack.agent_prompt}\n\nAnswer with one of these names: {', '.join(names)}. "
                 "If no name fits exactly, answer with the one that fits best."),
        "task_schema": json.dumps({
            "type": "object",
            "required": [stack.kind],
            "properties": {stack.kind: {"type": "string", "enum": names}}}),
    }, human_description=f"Ask the agent to choose one {KIND_WORDS[stack.kind]}")

    env = {"CALL_NAME": call_name,
           "CHOICES": json.dumps(stack.choices),
           "KIND": stack.kind,
           "ANSWER_KEY": json.dumps(stack.answer_key)}
    stack.check_choice.run(display=True, retries=1, timeout=600, env_vars=env,
                           human_description="Check the agent's choice")
    stack.record_choice.run(display=True, retries=1, timeout=600, env_vars=env,
                            human_description="Record the agent's choice")

    return stack.get_results()
