"""Review the app against executable structure rules and two independent reviews."""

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
    stack.init_variables()
    stack.init_substacks()

    repo = {"hostname": stack.hostname, "repository_url": stack.repository_url,
            "repository_credential_set_name": stack.repository_credential_set_name}
    checks = [
        {"check_name": "build", "stack": "config0-hub:::aws::check_build",
         "arguments": {"build_command": stack.build_command}},
        {"check_name": "code", "stack": "config0-hub:::aws::check_app_code",
         "arguments": {**repo, "check_mode": "structure"}},
        {"check_name": "scenarios", "stack": "config0-hub:::aws::check_browser",
         "arguments": {**repo, "artifact_prefix": stack.artifact_prefix,
                       **stack.get_tagged_vars(tag="tester"), "scenarios": stack.scenarios}},
    ]
    judges = [
        {"area": "behavior", "task": "Check Zeeter.txt against the app and tests. Prove a defect with a concrete "
         "action, expected result and actual result. A member changing their own post is fine, changing another's "
         "is not. Trace follow, like and comment actions to the recipient's notifications. "
         "Check current regression tests against the implementation."},
        {"area": "structure", "task": "Review client and server boundaries and the build rules. Cite the dependency "
         "and consequence. A client importing a local view is fine, importing server storage is not. "
         "Describe a repair for each lint or structure failure."},
    ]
    for judge in judges:
        judge["task"] += (" Score 10 with findings [] when every check passed and you prove no defect. "
                          "Score 0 for a failed or unverified check or a proved defect. Report each proved "
                          "defect with reproducible evidence, even when all checks passed.")
    if stack.get_attr("builder_instructions"):
        stack.run_store.set(["builder_instructions", "zeeter"], stack.builder_instructions)
    turns, budget = 160, 6.5
    stack.ai_task.insert(display=True, arguments={
        **repo, "branch": stack.branch, "artifact_prefix": stack.artifact_prefix,
        "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": 2,
        "task": stack.task + "\nKeep browser scripts in public/ and server dependencies outside it. "
                "Review your own diff before submitting. Reproduce and fix each confirmed reviewer finding.",
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        **stack.get_tagged_vars(tag="models"), "max_turns": turns, "max_budget_usd": budget,
        "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 10,
        "checks": json.dumps(checks), "judges": json.dumps(judges),
        "final_judge_task": "Require passing build, code and browser checks and no open reviewer finding. "
        "Score 0 and copy diagnostics with repairs for a failed check. Confirm each finding against Zeeter.txt, BUILD.md and this checkout. "
        "Score 0 with reproducible findings for any remaining issue or regression. Score 10 with findings [] only when clean.",
    }, human_description="Build, check dependencies and answer both reviewers")
    return stack.get_results()
