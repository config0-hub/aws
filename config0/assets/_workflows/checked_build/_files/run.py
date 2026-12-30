"""Use the server's diagnostics, not a model's opinion of the implementation."""

import json


def run(wf):
    task = wf.required("task", types="str")
    builder_instructions = wf.optional("builder_instructions", types="str")
    build_command = wf.required("build_command", types="str")
    scenarios = wf.required("scenarios", types="str")
    wf.required("adapter", types="str", choices=["claude", "pi"], tags="models")
    wf.required("model", types="str", tags="models")
    wf.required("key_set_name", types="str", tags="models")
    wf.required("tester_adapter", types="str", choices=["claude", "pi"], tags="tester")
    wf.required("tester_model", types="str", tags="tester")
    wf.required("tester_key_set_name", types="str", tags="tester")
    hostname = wf.required("hostname", types="str")
    artifact_prefix = wf.required("artifact_prefix", types="str")
    repository_url = wf.required("repository_url", types="str")
    repository_credential_set_name = wf.required("repository_credential_set_name", types="str")
    branch = wf.required("branch", types="str")
    check_mode = wf.required("check_mode", types="str", choices=["repair", "types"])

    wf.add_subworkflow("config0-hub:::aws::agent_call")
    wf.add_subworkflow("config0-hub:::aws::check_build")
    wf.add_subworkflow("config0-hub:::aws::check_app_code")
    wf.add_subworkflow("config0-hub:::aws::check_browser")
    wf.add_subworkflow("config0-hub:::aws::agent_ask")
    wf.add_script("config0-hub:::aws::record-ai-build", "record")
    wf.add_subworkflow("config0-hub:::aws::draft_pr")

    handoff = check_mode == "repair"
    preparation = wf.run_store.get(["preparation", "zeeter", "lint" if handoff else "correct"])
    if not preparation:
        raise ValueError("Missing starter diagnostics")
    turns, budget = 160, 6.5
    brief = task + "\nKeep your tests. Do not weaken assertions or skip tests to turn a failure into a pass."
    if not handoff:
        brief += ("\nKeep post.mjs at the repository root. On attempt 1, start with this formatted file. Repair its type "
                  "errors using JSDoc, keep strict type checking, integrate it into the app and cover it with tests.\n"
                  + preparation["source"])
    if preparation["errors"]:
        brief += "\nStarter diagnostics: " + json.dumps(preparation["errors"])
    if wf.get_attr("builder_instructions"):
        brief += "\n" + builder_instructions
    group = wf.create_attempt_group(task="zeeter", max_attempts=2, brief=brief)
    repo = {"repository_url": repository_url, "repository_credential_set_name": repository_credential_set_name}
    server = {**repo, "hostname": hostname, "artifact_prefix": artifact_prefix}
    for n in (1, 2):
        attempt = {"attempt_group_id": group["_id"], "attempt": n}
        check = {**attempt, "task_name": "zeeter"}
        wf.workflows.agent_call.insert(display=True, arguments={
            **server, **attempt, **wf.get_tagged_vars(tag="models"), "branch": branch,
            "call": "work", "call_name": f"zeeter-{n}", "writes_evaluated": "no",
            "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                       "properties": {"summary": {"type": "string", "minLength": 1}}}),
            "max_turns": turns, "max_budget_usd": budget, "phase2complete_timeout": 3600,
        }, human_description=f"Implement the task or repair failed checks, round {n}")
        wf.workflows.check_build.insert(display=True, arguments={
            **check, **repo, "check_name": "build", "build_command": build_command,
        }, human_description=f"Build round {n}")
        wf.workflows.check_app_code.insert(display=True, arguments={
            **check, **repo, "hostname": hostname, "check_name": "code", "check_mode": check_mode,
        }, human_description=f"Check code and tests for round {n}")
        wf.workflows.check_browser.insert(display=True, arguments={
            **check, **server, **wf.get_tagged_vars(tag="tester"),
            "check_name": "scenarios", "scenarios": scenarios,
        }, human_description=f"Check browser scenarios for round {n}")
        # The person can take a built branch with failing tests after the one repair.
        wf.scripts.record.run(
            display=True, timeout=120, retries=1, **attempt,
            human_description=f"Return failed checks from round {n}",
            env_vars={
                "AI_GROUP": group["_id"], "AI_CHECK_PATH": json.dumps(["checks", "zeeter", n]),
                "AI_REQUIRED": json.dumps(["build", "code", "scenarios"]), "AI_MODE": check_mode,
            },
        )
        wf.workflows.agent_ask.insert(display=True, arguments=attempt, human_description=f"Decide round {n}")
    if not handoff:
        return
    wf.workflows.draft_pr.insert(display=True, arguments={
        **repo, "branch": branch, "task_name": "zeeter", "answer_wait_seconds": 28800,
    }, human_description="Show the check results, then open the approved branch as a draft")
