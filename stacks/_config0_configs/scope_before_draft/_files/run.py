"""A scope review can veto a clean build. It cannot approve a broken one."""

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
    stack.parse.add_required(key="run_timeout", types="int")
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
        "task": stack.task + "\nWhile editing run node --check on changed JavaScript, ./install and node --test. "
                "Run the formatter. Fix errors before submitting. Do not weaken any tests.",
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        **stack.get_tagged_vars(tag="models"), "max_turns": turns, "max_budget_usd": budget,
        "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 10,
        "checks": json.dumps(checks),
        "final_judge_task": "Compare the diff against Zeeter.txt and BUILD.md at the base commit. Judge scope alone. "
        "A necessary helper is fine. Veto unrelated work, missing requirements and removed or disabled tests. "
        "Give a file and consequence for each veto. Score 0 for any veto or failed check and copy the exact "
        "check error into findings. Score 10 only when build, code and scenarios passed and there is no veto.",
    }, human_description="Build, check the app and review the scope")
    stack.gate.run(display=True, timeout=120, human_description="Require passing checks on the accepted head",
                   env_vars={"AI_TASK": "zeeter", "AI_REQUIRED": json.dumps([entry["check_name"] for entry in checks])})
    stack.draft_pr.insert(display=True, arguments={**repo, "branch": stack.branch, "task_name": "zeeter"},
                          human_description="Open a draft after the scope review and checks pass")
    return stack.get_results()
