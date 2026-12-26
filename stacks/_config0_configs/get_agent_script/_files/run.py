"""An agent writes a script and commits it. The run scans the commit and records the script."""

# agent_attempts' call arguments, handed on unchanged when set.
ATTEMPT_ARGUMENTS = (
    "max_attempts", "task_schema", "acceptance_schema", "adapter", "model",
    "key_set_name", "repository_url", "branch", "repository_credential_set_name",
    "max_turns", "max_budget_usd", "hostname", "server_labels", "server_id",
    "artifact_prefix", "phase2complete_timeout",
)


def run(stackargs):
    """Two inserts: agent_attempts, then scan_agent_work after it and everything under it.

    The agent writes scripts/_config0_configs/_bin/<script_name> on the
    attempt branch. scan_agent_work scans the accepted attempt's commit and
    writes {"recorded_by": <its queue_id>, "script": <address with version>}
    at answer_key, where launch_script reads it.
    """
    stack = newStack(stackargs)
    stack.archive.run_timeout = 7200
    stack.parse.add_required(key="agent_prompt", types="str")

    # The script's asset name, and the attempt group's task name.
    stack.parse.add_required(key="script_name", types="str")

    # [stack_id, "script", random_id] of the main stack.
    stack.parse.add_required(key="answer_key", types="list")

    # The call, as agent_attempts takes it.
    stack.parse.add_optional(key="max_attempts", types="int")
    stack.parse.add_required(key="task_schema", types="str")
    stack.parse.add_optional(key="acceptance_schema", types="str")
    stack.parse.add_optional(key="adapter",
                             default="claude",
                             choices=["claude", "pi"],
                             types="str")
    stack.parse.add_optional(key="model", types="str")
    stack.parse.add_required(key="key_set_name", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_optional(key="branch", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.parse.add_required(key="max_turns", types="int")
    stack.parse.add_required(key="max_budget_usd", types="float")
    stack.parse.add_optional(key="hostname", types="str")
    stack.parse.add_optional(key="server_labels", types="str")
    stack.parse.add_optional(key="server_id", types="str")
    stack.parse.add_required(key="artifact_prefix", types="str")
    stack.parse.add_optional(key="phase2complete_timeout", types="int")

    stack.add_substack("config0-hub:::aws::agent_attempts")
    stack.add_substack("config0-hub:::aws::scan_agent_work")
    stack.init_variables()
    stack.init_substacks()

    attempts = {key: stack.get_attr(key) for key in ATTEMPT_ARGUMENTS if stack.get_attr(key) is not None}
    stack.agent_attempts.insert(display=True, arguments={
        **attempts,
        "task_name": stack.script_name,
        "task": (f"{stack.agent_prompt}\n\nWrite it as the executable script "
                 f"scripts/_config0_configs/_bin/{stack.script_name} and commit it."),
    }, human_description=f'The agent writes the script "{stack.script_name}"')

    stack.scan_agent_work.insert(display=True, arguments={
        "task_name": stack.script_name,
        "answer_key": stack.answer_key,
        "repository_url": stack.repository_url,
    }, human_description=f'Scan and record the script "{stack.script_name}"')

    return stack.get_results()
