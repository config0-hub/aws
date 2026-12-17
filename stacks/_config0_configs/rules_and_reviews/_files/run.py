"""Review the app against executable structure rules and two independent reviews."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task", types="str")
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
    checks = [{"check_name": "code", "stack": "config0-hub:::aws::check_app_code",
               "arguments": {**repo, "check_mode": "structure"}}]
    judges = [
        {"area": "behavior", "task": "Check Zeeter.txt against the app and tests. Prove a defect with a concrete "
         "action, expected result and actual result. A member changing their own post is fine, changing another's "
         "is not. Check earlier fixes too."},
        {"area": "structure", "task": "Review client and server boundaries and the build rules. Cite the dependency "
         "and consequence. A client importing a local view is fine, importing server storage is not. "
         "Give a repair for each lint or structure failure."},
    ]
    for judge in judges:
        judge["task"] += (" Stay in this checkout. Score 10 with no open findings. Score 0 on failed checks. "
                          "If unverified, score 0 and report only the verification problem. Do not invent app faults.")
    stack.ai_task.insert(display=True, arguments={
        **repo, "branch": stack.branch, "artifact_prefix": stack.artifact_prefix,
        "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": 2,
        "task": stack.task + "\nKeep browser scripts in public/ and server dependencies outside it. "
                "Review your own diff before submitting. Reproduce and fix each confirmed reviewer finding.",
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        "model": "haiku", "key_set_name": "CLAUDE_CODE_OAUTH_TOKEN", "max_turns": 160, "max_budget_usd": 6.5,
        "review_adapter": "pi", "review_model": "openai/gpt-5.4-mini", "review_key_set_name": "OPENAI_API_KEY",
        "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 10,
        "checks": json.dumps(checks), "judges": json.dumps(judges),
        "final_judge_task": "Require passing code checks and no open reviewer finding. Score 0 and copy diagnostics "
        "with repairs for a failed check. Confirm each finding against Zeeter.txt, BUILD.md and this checkout. "
        "Score 0 with reproducible findings for any remaining issue or regression. Score 10 only when clean.",
    }, human_description="Build, check dependencies and answer both reviewers")
    return stack.get_results()
