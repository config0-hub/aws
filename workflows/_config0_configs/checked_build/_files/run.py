"""Use the server's diagnostics, not a model's opinion of the implementation."""

import json


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="task", types="str")
    workflow.parse.add_optional(key="builder_instructions", types="str")
    workflow.parse.add_required(key="build_command", types="str")
    workflow.parse.add_required(key="scenarios", types="str")
    workflow.parse.add_required(key="adapter", types="str", choices=["claude", "pi"], tags="models")
    workflow.parse.add_required(key="model", types="str", tags="models")
    workflow.parse.add_required(key="key_set_name", types="str", tags="models")
    workflow.parse.add_required(key="tester_adapter", types="str", choices=["claude", "pi"], tags="tester")
    workflow.parse.add_required(key="tester_model", types="str", tags="tester")
    workflow.parse.add_required(key="tester_key_set_name", types="str", tags="tester")
    workflow.parse.add_required(key="hostname", types="str")
    workflow.parse.add_required(key="artifact_prefix", types="str")
    workflow.parse.add_required(key="repository_url", types="str")
    workflow.parse.add_required(key="repository_credential_set_name", types="str")
    workflow.parse.add_required(key="branch", types="str")
    workflow.parse.add_required(key="check_mode", types="str", choices=["repair", "types"])
    workflow.add_subworkflow("config0-hub:::aws::agent_call")
    workflow.add_subworkflow("config0-hub:::aws::check_build")
    workflow.add_subworkflow("config0-hub:::aws::check_app_code")
    workflow.add_subworkflow("config0-hub:::aws::check_browser")
    workflow.add_subworkflow("config0-hub:::aws::agent_ask")
    workflow.add_script("config0-hub:::aws::record-ai-build", "record")
    workflow.add_subworkflow("config0-hub:::aws::draft_pr")
    workflow.init_variables()
    workflow.init_subworkflows()
    workflow.init_scripts()

    handoff = workflow.check_mode == "repair"
    preparation = workflow.run_store.get(["preparation", "zeeter", "lint" if handoff else "correct"])
    if not preparation:
        raise ValueError("Missing starter diagnostics")
    turns, budget = 160, 6.5
    brief = workflow.task + "\nKeep your tests. Do not weaken assertions or skip tests to turn a failure into a pass."
    if not handoff:
        brief += ("\nKeep post.mjs at the repository root. On attempt 1, start with this formatted file. Repair its type "
                  "errors using JSDoc, keep strict type checking, integrate it into the app and cover it with tests.\n"
                  + preparation["source"])
    if preparation["errors"]:
        brief += "\nStarter diagnostics: " + json.dumps(preparation["errors"])
    if workflow.get_attr("builder_instructions"):
        brief += "\n" + workflow.builder_instructions
    group = workflow.create_attempt_group(task="zeeter", max_attempts=2, brief=brief)
    repo = {"repository_url": workflow.repository_url, "repository_credential_set_name": workflow.repository_credential_set_name}
    server = {**repo, "hostname": workflow.hostname, "artifact_prefix": workflow.artifact_prefix}
    for n in (1, 2):
        attempt = {"attempt_group_id": group["_id"], "attempt": n}
        check = {**attempt, "task_name": "zeeter"}
        workflow.agent_call.insert(display=True, arguments={
            **server, **attempt, **workflow.get_tagged_vars(tag="models"), "branch": workflow.branch,
            "call": "work", "call_name": f"zeeter-{n}", "writes_evaluated": "no",
            "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                       "properties": {"summary": {"type": "string", "minLength": 1}}}),
            "max_turns": turns, "max_budget_usd": budget, "phase2complete_timeout": 3600,
        }, human_description=f"Implement the task or repair failed checks, round {n}")
        workflow.check_build.insert(display=True, arguments={
            **check, **repo, "check_name": "build", "build_command": workflow.build_command,
        }, human_description=f"Build round {n}")
        workflow.check_app_code.insert(display=True, arguments={
            **check, **repo, "hostname": workflow.hostname, "check_name": "code", "check_mode": workflow.check_mode,
        }, human_description=f"Check code and tests for round {n}")
        workflow.check_browser.insert(display=True, arguments={
            **check, **server, **workflow.get_tagged_vars(tag="tester"),
            "check_name": "scenarios", "scenarios": workflow.scenarios,
        }, human_description=f"Check browser scenarios for round {n}")
        # The person can take a built branch with failing tests after the one repair.
        workflow.record.run(display=True, timeout=120, retries=1, **attempt,
                            human_description=f"Return failed checks from round {n}", env_vars={
               "AI_GROUP": group["_id"], "AI_CHECK_PATH": json.dumps(["checks", "zeeter", n]),
               "AI_REQUIRED": json.dumps(["build", "code", "scenarios"]), "AI_MODE": workflow.check_mode,
           })
        workflow.agent_ask.insert(display=True, arguments=attempt, human_description=f"Decide round {n}")
    if not handoff:
        return workflow.get_results()
    workflow.draft_pr.insert(display=True, arguments={
        **repo, "branch": workflow.branch, "task_name": "zeeter", "answer_wait_seconds": 28800,
    }, human_description="Show the check results, then open the approved branch as a draft")
    return workflow.get_results()
