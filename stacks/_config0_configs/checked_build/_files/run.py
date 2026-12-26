"""Use the server's diagnostics, not a model's opinion of the implementation."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task", types="str")
    stack.parse.add_optional(key="builder_instructions", types="str")
    stack.parse.add_required(key="build_command", types="str")
    stack.parse.add_required(key="scenarios", types="str")
    stack.parse.add_required(key="adapter", types="str", choices=["claude", "pi"], tags="models")
    stack.parse.add_required(key="model", types="str", tags="models")
    stack.parse.add_required(key="key_set_name", types="str", tags="models")
    stack.parse.add_required(key="tester_adapter", types="str", choices=["claude", "pi"], tags="tester")
    stack.parse.add_required(key="tester_model", types="str", tags="tester")
    stack.parse.add_required(key="tester_key_set_name", types="str", tags="tester")
    stack.parse.add_required(key="hostname", types="str")
    stack.parse.add_required(key="artifact_prefix", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.parse.add_required(key="branch", types="str")
    stack.parse.add_required(key="check_mode", types="str", choices=["repair", "types"])
    stack.add_substack("config0-hub:::aws::agent_call")
    stack.add_substack("config0-hub:::aws::check_build")
    stack.add_substack("config0-hub:::aws::check_app_code")
    stack.add_substack("config0-hub:::aws::check_browser")
    stack.add_substack("config0-hub:::aws::agent_ask")
    stack.add_script("config0-hub:::aws::record-ai-build", "record")
    stack.add_substack("config0-hub:::aws::draft_pr")
    stack.init_variables()
    stack.init_substacks()
    stack.init_scripts()

    handoff = stack.check_mode == "repair"
    preparation = stack.run_store.get(["preparation", "zeeter", "lint" if handoff else "correct"])
    if not preparation:
        raise ValueError("Missing starter diagnostics")
    turns, budget = 160, 6.5
    brief = stack.task + "\nKeep your tests. Do not weaken assertions or skip tests to turn a failure into a pass."
    if not handoff:
        brief += ("\nKeep post.mjs at the repository root. On attempt 1, start with this formatted file. Repair its type "
                  "errors using JSDoc, keep strict type checking, integrate it into the app and cover it with tests.\n"
                  + preparation["source"])
    if preparation["errors"]:
        brief += "\nStarter diagnostics: " + json.dumps(preparation["errors"])
    if stack.get_attr("builder_instructions"):
        brief += "\n" + stack.builder_instructions
    group = stack.create_attempt_group(task="zeeter", max_attempts=2, brief=brief)
    repo = {"repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name}
    server = {**repo, "hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix}
    for n in (1, 2):
        attempt = {"attempt_group_id": group["_id"], "attempt": n}
        check = {**attempt, "task_name": "zeeter"}
        stack.agent_call.insert(display=True, arguments={
            **server, **attempt, **stack.get_tagged_vars(tag="models"), "branch": stack.branch,
            "call": "work", "call_name": f"zeeter-{n}", "writes_evaluated": "no",
            "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                       "properties": {"summary": {"type": "string", "minLength": 1}}}),
            "max_turns": turns, "max_budget_usd": budget, "phase2complete_timeout": 3600,
        }, human_description=f"Implement the task or repair failed checks, round {n}")
        stack.check_build.insert(display=True, arguments={
            **check, **repo, "check_name": "build", "build_command": stack.build_command,
        }, human_description=f"Build round {n}")
        stack.check_app_code.insert(display=True, arguments={
            **check, **repo, "hostname": stack.hostname, "check_name": "code", "check_mode": stack.check_mode,
        }, human_description=f"Check code and tests for round {n}")
        stack.check_browser.insert(display=True, arguments={
            **check, **server, **stack.get_tagged_vars(tag="tester"),
            "check_name": "scenarios", "scenarios": stack.scenarios,
        }, human_description=f"Check browser scenarios for round {n}")
        # The person can take a built branch with failing tests after the one repair.
        stack.record.run(display=True, timeout=120, retries=1, **attempt,
                         human_description=f"Return failed checks from round {n}", env_vars={
            "AI_GROUP": group["_id"], "AI_CHECK_PATH": json.dumps(["checks", "zeeter", n]),
            "AI_REQUIRED": json.dumps(["build", "code", "scenarios"]), "AI_MODE": stack.check_mode,
        })
        stack.agent_ask.insert(display=True, arguments=attempt, human_description=f"Decide round {n}")
    if not handoff:
        return stack.get_results()
    stack.draft_pr.insert(display=True, arguments={
        **repo, "branch": stack.branch, "task_name": "zeeter", "answer_wait_seconds": 28800,
    }, human_description="Show the check results, then open the approved branch as a draft")
    return stack.get_results()
