"""A scope review can veto a clean build. It cannot approve a broken one."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.archive.run_timeout = 72000
    stack.parse.add_required(key="task", types="str")
    stack.parse.add_optional(key="builder_instructions", types="str")
    stack.parse.add_required(key="build_command", types="str")
    stack.parse.add_required(key="scenarios", types="str")
    stack.parse.add_required(key="adapter", types="str", choices=["claude", "pi"], tags="models")
    stack.parse.add_required(key="model", types="str", tags="models")
    stack.parse.add_required(key="key_set_name", types="str", tags="models")
    stack.parse.add_required(key="review_adapter", types="str", choices=["claude", "pi"], tags="models")
    stack.parse.add_required(key="review_model", types="str", tags="models")
    stack.parse.add_required(key="review_key_set_name", types="str", tags="models")
    stack.parse.add_required(key="tester_adapter", types="str", choices=["claude", "pi"], tags="tester")
    stack.parse.add_required(key="tester_model", types="str", tags="tester")
    stack.parse.add_required(key="tester_key_set_name", types="str", tags="tester")
    stack.parse.add_required(key="hostname", types="str")
    stack.parse.add_required(key="artifact_prefix", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.parse.add_required(key="branch", types="str")
    stack.add_substack("config0-hub:::aws::ai_task")
    stack.add_substack("config0-hub:::aws::draft_pr")
    stack.add_script("config0-hub:::aws::require-ai-checks", "gate")
    stack.init_variables()
    stack.init_substacks()
    stack.init_scripts()

    repo = {"repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name}
    checks = [
        {"check_name": "build", "stack": "config0-hub:::aws::check_build",
         "arguments": {"build_command": stack.build_command}},
        {"check_name": "code", "stack": "config0-hub:::aws::check_app_code",
         "arguments": {**repo, "hostname": stack.hostname, "check_mode": "tests"}},
        {"check_name": "scenarios", "stack": "config0-hub:::aws::check_browser",
         "arguments": {**repo, "hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix,
                       **stack.get_tagged_vars(tag="tester"), "scenarios": stack.scenarios}},
    ]
    if stack.get_attr("builder_instructions"):
        stack.run_store.set(["builder_instructions", "zeeter"], stack.builder_instructions)
    turns, budget = 160, 6.5
    stack.ai_task.insert(display=True, arguments={
        **repo, "branch": stack.branch, "hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix,
        "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": 2,
        "task": stack.task + "\nAfter each edit run node --check on the changed scripts and the relevant "
                "tests. Before handing off, format the scripts, run ./install and run the full test suite. "
                "Revert unrelated changes. Do not weaken assertions or skip tests to turn a failure into a pass.",
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        **stack.get_tagged_vars(tag="models"), "max_turns": turns, "max_budget_usd": budget,
        "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 10,
        "checks": json.dumps(checks),
        "final_judge_task": "Judge scope alone. Compare the cumulative git diff from the supplied base to HEAD "
        "with the original task and the base versions of Zeeter.txt and BUILD.md. Examine existing_test_diff "
        "for weakened assertions, skips or deleted coverage, including tests added in an earlier attempt. "
        "Allow necessary helpers and equivalent test replacements. Veto unrelated refactors or features, "
        "unmet requirements and disabled tests. For each veto name the file, the request it conflicts with "
        "and the smallest correction. Recheck earlier vetoes against this diff. Return 0 for a veto or "
        "failed verification. Return 10 with findings [] only for a change in scope with passing checks.",
    }, human_description="Build, check the app and review the scope")
    stack.gate.run(display=True, timeout=120, human_description="Require passing checks on the accepted head",
                   env_vars={"AI_TASK": "zeeter", "AI_REQUIRED": json.dumps([entry["check_name"] for entry in checks])})
    stack.draft_pr.insert(display=True, arguments={**repo, "branch": stack.branch, "task_name": "zeeter"},
                          human_description="Open a draft after the scope review and checks pass")
    return stack.get_results()
