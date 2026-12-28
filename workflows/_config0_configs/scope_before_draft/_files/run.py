"""A scope review can veto a clean build. It cannot approve a broken one."""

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
    workflow.add_subworkflow("config0-hub:::aws::ai_task")
    workflow.add_subworkflow("config0-hub:::aws::draft_pr")
    workflow.add_script("config0-hub:::aws::require-ai-checks", "gate")
    workflow.init_variables()
    workflow.init_subworkflows()
    workflow.init_scripts()

    repo = {"repository_url": workflow.repository_url, "repository_credential_set_name": workflow.repository_credential_set_name}
    checks = [
        {"check_name": "build", "workflow": "config0-hub:::aws::check_build",
         "arguments": {"build_command": workflow.build_command}},
        {"check_name": "code", "workflow": "config0-hub:::aws::check_app_code",
         "arguments": {**repo, "hostname": workflow.hostname, "check_mode": "tests"}},
        {"check_name": "scenarios", "workflow": "config0-hub:::aws::check_browser",
         "arguments": {**repo, "hostname": workflow.hostname, "artifact_prefix": workflow.artifact_prefix,
                       **workflow.get_tagged_vars(tag="tester"), "scenarios": workflow.scenarios}},
    ]
    if workflow.get_attr("builder_instructions"):
        workflow.run_store.set(["builder_instructions", "zeeter"], workflow.builder_instructions)
    turns, budget = 160, 6.5
    workflow.ai_task.insert(display=True, arguments={
        **repo, "branch": workflow.branch, "hostname": workflow.hostname, "artifact_prefix": workflow.artifact_prefix,
        "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": 2,
        "task": workflow.task + "\nAfter each edit run node --check on the changed scripts and the relevant "
                "tests. Before handing off, format the scripts, run ./install and run the full test suite. "
                "Revert unrelated changes. Do not weaken assertions or skip tests to turn a failure into a pass.",
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        **workflow.get_tagged_vars(tag="models"), "max_turns": turns, "max_budget_usd": budget,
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
    workflow.gate.run(display=True, timeout=120, human_description="Require passing checks on the accepted head",
                      env_vars={"AI_TASK": "zeeter", "AI_REQUIRED": json.dumps([entry["check_name"] for entry in checks])})
    workflow.draft_pr.insert(display=True, arguments={**repo, "branch": workflow.branch, "task_name": "zeeter"},
                             human_description="Open a draft after the scope review and checks pass")
    return workflow.get_results()
