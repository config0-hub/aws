"""A scope review can veto a clean build. It cannot approve a broken one."""

import json


def run(wf):
    wf.run_timeout = 72000
    task = wf.required("task", types="str")
    builder_instructions = wf.optional("builder_instructions", types="str")
    build_command = wf.required("build_command", types="str")
    scenarios = wf.required("scenarios", types="str")
    wf.required("adapter", types="str", choices=["claude", "pi"], tags="models")
    wf.required("model", types="str", tags="models")
    wf.required("key_set_name", types="str", tags="models")
    wf.required("review_adapter", types="str", choices=["claude", "pi"], tags="models")
    wf.required("review_model", types="str", tags="models")
    wf.required("review_key_set_name", types="str", tags="models")
    wf.required("tester_adapter", types="str", choices=["claude", "pi"], tags="tester")
    wf.required("tester_model", types="str", tags="tester")
    wf.required("tester_key_set_name", types="str", tags="tester")
    hostname = wf.required("hostname", types="str")
    artifact_prefix = wf.required("artifact_prefix", types="str")
    repository_url = wf.required("repository_url", types="str")
    repository_credential_set_name = wf.required("repository_credential_set_name", types="str")
    branch = wf.required("branch", types="str")

    wf.add_subworkflow("config0-hub:::aws::ai_task")
    wf.add_subworkflow("config0-hub:::aws::draft_pr")
    wf.add_script("config0-hub:::aws::require-ai-checks", "gate")

    repo = {"repository_url": repository_url, "repository_credential_set_name": repository_credential_set_name}
    checks = [
        {"check_name": "build", "workflow": "config0-hub:::aws::check_build",
         "arguments": {"build_command": build_command}},
        {"check_name": "code", "workflow": "config0-hub:::aws::check_app_code",
         "arguments": {**repo, "hostname": hostname, "check_mode": "tests"}},
        {"check_name": "scenarios", "workflow": "config0-hub:::aws::check_browser",
         "arguments": {**repo, "hostname": hostname, "artifact_prefix": artifact_prefix,
                       **wf.get_tagged_vars(tag="tester"), "scenarios": scenarios}},
    ]
    if wf.get_attr("builder_instructions"):
        wf.run_store.set(["builder_instructions", "zeeter"], builder_instructions)
    turns, budget = 160, 6.5
    wf.workflows.ai_task.insert(display=True, arguments={
        **repo, "branch": branch, "hostname": hostname, "artifact_prefix": artifact_prefix,
        "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": 2,
        "task": task + "\nAfter each edit run node --check on the changed scripts and the relevant "
                "tests. Before handing off, format the scripts, run ./install and run the full test suite. "
                "Revert unrelated changes. Do not weaken assertions or skip tests to turn a failure into a pass.",
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        **wf.get_tagged_vars(tag="models"), "max_turns": turns, "max_budget_usd": budget,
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
    wf.scripts.gate.run(display=True, timeout=120, human_description="Require passing checks on the accepted head",
                        env_vars={"AI_TASK": "zeeter", "AI_REQUIRED": json.dumps([entry["check_name"] for entry in checks])})
    wf.workflows.draft_pr.insert(display=True, arguments={**repo, "branch": branch, "task_name": "zeeter"},
                                 human_description="Open a draft after the scope review and checks pass")
