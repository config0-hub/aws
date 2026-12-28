"""Review the app against executable structure rules and two independent reviews."""

import json


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.archive.run_timeout = 72000
    workflow.parse.add_required(key="task", types="str")
    workflow.parse.add_optional(key="builder_instructions", types="str")
    workflow.parse.add_required(key="build_command", types="str")
    workflow.parse.add_required(key="scenarios", types="str")
    workflow.parse.add_required(key="adapter", types="str", choices=["claude", "pi"], tags="models")
    workflow.parse.add_required(key="model", types="str", tags="models")
    workflow.parse.add_required(key="key_set_name", types="str", tags="models")
    workflow.parse.add_required(key="review_adapter", types="str", choices=["claude", "pi"], tags="models")
    workflow.parse.add_required(key="review_model", types="str", tags="models")
    workflow.parse.add_required(key="review_key_set_name", types="str", tags="models")
    workflow.parse.add_required(key="tester_adapter", types="str", choices=["claude", "pi"], tags="tester")
    workflow.parse.add_required(key="tester_model", types="str", tags="tester")
    workflow.parse.add_required(key="tester_key_set_name", types="str", tags="tester")
    workflow.parse.add_required(key="hostname", types="str")
    workflow.parse.add_required(key="artifact_prefix", types="str")
    workflow.parse.add_required(key="repository_url", types="str")
    workflow.parse.add_required(key="repository_credential_set_name", types="str")
    workflow.parse.add_required(key="branch", types="str")
    workflow.parse.add_optional(key="max_attempts", types="int", default=2)
    workflow.add_subworkflow("config0-hub:::aws::ai_task")
    workflow.add_script("config0-hub:::aws::require-ai-checks", "gate")
    workflow.init_variables()
    workflow.init_subworkflows()
    workflow.init_scripts()

    repo = {"hostname": workflow.hostname, "repository_url": workflow.repository_url,
            "repository_credential_set_name": workflow.repository_credential_set_name}
    checks = [
        {"check_name": "build", "workflow": "config0-hub:::aws::check_build",
         "arguments": {"build_command": workflow.build_command}},
        {"check_name": "code", "workflow": "config0-hub:::aws::check_app_code",
         "arguments": {**repo, "check_mode": "structure"}},
        {"check_name": "scenarios", "workflow": "config0-hub:::aws::check_browser",
         "arguments": {**repo, "artifact_prefix": workflow.artifact_prefix,
                       **workflow.get_tagged_vars(tag="tester"), "scenarios": workflow.scenarios}},
    ]
    judges = [
        {"area": "behavior", "task": "Check Zeeter.txt against the app and tests. Prove a defect with a concrete "
         "action, expected result and actual result. A member changing their own post is fine, changing another's "
         "is not. Trace follow, like and comment actions to the recipient's notifications. "
         "Identify the smallest regression test for each failure and check that the test actually "
         "exercises the affected code."},
        {"area": "structure", "task": "Review client and server boundaries and the build rules. Cite the dependency "
         "and consequence. A client importing a local view is fine, importing server storage is not. "
         "Read the imports and existing_test_diff. Name a repair and a verification command for "
         "each violated rule. Check for bypasses such as server dependencies in inline browser scripts."},
    ]
    for judge in judges:
        judge["task"] += (" Score 10 with findings [] when every check passed and you prove no defect. "
                          "Score 0 for a failed or unverified check or a proved defect. Report each proved "
                          "defect with reproducible evidence, even when all checks passed.")
    if workflow.get_attr("builder_instructions"):
        workflow.run_store.set(["builder_instructions", "zeeter"], workflow.builder_instructions)
    turns, budget = 160, 6.5
    workflow.ai_task.insert(display=True, arguments={
        **repo, "branch": workflow.branch, "artifact_prefix": workflow.artifact_prefix,
        "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": workflow.max_attempts,
        "task": workflow.task + "\nKeep browser scripts in public/ and server dependencies outside it. "
                "Review your own diff against Zeeter.txt and BUILD.md before submitting. "
                "For each review finding reproduce the failure in the running app or dependency check, "
                "repair it, rerun the same check and report the before and after evidence in summary.",
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        **workflow.get_tagged_vars(tag="models"), "max_turns": turns, "max_budget_usd": budget,
        "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 10,
        "checks": json.dumps(checks), "judges": json.dumps(judges),
        "final_judge_task": "Require both behavior and structure reviewers to score 10 with no open findings. "
        "Compare each earlier objection to the current diff and tests. A removed assertion is not a repair. "
        "Resolve contradictions against Zeeter.txt and BUILD.md. Score 0 for a failed check, outstanding "
        "objection or regression. For each give the rule, evidence, repair and way to verify it. "
        "Score 10 with findings [] only after both reviewers and all checks pass.",
    }, human_description="Build, check dependencies and answer both reviewers")
    workflow.gate.run(display=True, timeout=120, human_description="Require passing checks on the accepted head",
                      env_vars={"AI_TASK": "zeeter", "AI_REQUIRED": json.dumps([entry["check_name"] for entry in checks])})
    return workflow.get_results()
