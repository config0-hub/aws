"""An agent writes a script and commits it. The run scans the commit and records the script."""

# agent_attempts' call arguments, handed on unchanged when set.
ATTEMPT_ARGUMENTS = (
    "max_attempts", "task_schema", "acceptance_schema", "adapter", "model",
    "key_set_name", "repository_url", "branch", "repository_credential_set_name",
    "max_turns", "max_budget_usd", "hostname", "server_labels", "server_id",
    "artifact_prefix", "phase2complete_timeout",
)


def run(wf):
    """Two inserts: agent_attempts, then scan_agent_work after it and everything under it.

    The agent writes in the repository's mapped scripts folder or, without
    a map, config0/assets/_scripts. scan_agent_work scans the accepted commit and
    writes {"recorded_by": <its queue_id>, "script": <address with version>}
    at answer_key, where launch_script reads it.
    """
    wf.run_timeout = 7200
    agent_prompt = wf.required("agent_prompt", types="str")

    # The script's asset name, and the attempt group's task name.
    script_name = wf.required("script_name", types="str")

    # [stack_id, "script", random_id] of the main wf.
    answer_key = wf.required("answer_key", types="list")

    # The call, as agent_attempts takes it.
    wf.optional("max_attempts", types="int")
    wf.required("task_schema", types="str")
    wf.optional("acceptance_schema", types="str")
    wf.optional("adapter",
                default="claude",
                choices=["claude", "pi"],
                types="str")
    wf.optional("model", types="str")
    wf.required("key_set_name", types="str")
    repository_url = wf.required("repository_url", types="str")
    wf.optional("branch", types="str")
    wf.required("repository_credential_set_name", types="str")
    wf.required("max_turns", types="int")
    wf.required("max_budget_usd", types="float")
    wf.optional("hostname", types="str")
    wf.optional("server_labels", types="str")
    wf.optional("server_id", types="str")
    wf.required("artifact_prefix", types="str")
    wf.optional("phase2complete_timeout", types="int")

    wf.add_subworkflow("config0-hub:::aws::agent_attempts")
    wf.add_subworkflow("config0-hub:::aws::scan_agent_work")

    attempts = {key: wf.get_attr(key) for key in ATTEMPT_ARGUMENTS if wf.get_attr(key) is not None}
    wf.workflows.agent_attempts.insert(display=True, arguments={
        **attempts,
        "task_name": script_name,
        "task": (f"{agent_prompt}\n\nRead config0/contrib_repo.yaml at the repository root if present. "
                 f"It is the complete map. Write the executable script {script_name} directly in the folder "
                 "named by assets.scripts.folder, relative to the repository root. If the map omits scripts, "
                 f"report the missing folder. Only when there is no map, write config0/assets/_scripts/{script_name}. "
                 "Leave the map and other copies alone. Commit the script."),
    }, human_description=f'The agent writes the script "{script_name}"')

    wf.workflows.scan_agent_work.insert(display=True, arguments={
        "task_name": script_name,
        "answer_key": answer_key,
        "repository_url": repository_url,
    }, human_description=f'Scan and record the script "{script_name}"')
