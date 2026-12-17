"""A scope review can veto a clean build. It cannot approve a broken one."""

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
    stack.add_substack("config0-hub:::aws::draft_pr")
    stack.add_script("config0-hub:::aws::require-ai-checks", "gate")
    stack.init_variables()
    stack.init_substacks()
    stack.init_scripts()

    repo = {"repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name}
    checks = [{"check_name": "code", "stack": "config0-hub:::aws::check_app_code",
               "arguments": {**repo, "hostname": stack.hostname, "check_mode": "tests"}}]
    stack.ai_task.insert(display=True, arguments={
        **repo, "branch": stack.branch, "hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix,
        "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": 2,
        "task": stack.task + "\nWhile editing run node --check on changed JavaScript, ./install and node --test. "
                "Run the formatter. Fix errors before submitting. Do not weaken any tests.",
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        "model": "haiku", "key_set_name": "CLAUDE_CODE_OAUTH_TOKEN", "max_turns": 160, "max_budget_usd": 6.5,
        "review_adapter": "pi", "review_model": "openai/gpt-5.4-mini", "review_key_set_name": "OPENAI_API_KEY",
        "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 10,
        "checks": json.dumps(checks),
        "final_judge_task": f"Original request: {stack.task}\nCompare git diff $(git rev-list --max-parents=0 HEAD) HEAD "
        "with the original Zeeter.txt and BUILD.md in this checkout's root commit. Judge scope alone. "
        "A necessary helper is fine. Veto unrelated work, missing requirements and removed or disabled tests. "
        "Give a file and consequence for each veto. Score 0 for any veto or failed check and copy the exact "
        "check error into findings. Score 10 only when the check passed and there is no veto.",
    }, human_description="Build, check the app and review the scope")
    stack.gate.run(display=True, timeout=120, human_description="Require passing checks on the accepted head",
                   env_vars={"AI_TASK": "zeeter", "AI_REQUIRED": json.dumps([entry["check_name"] for entry in checks])})
    stack.draft_pr.insert(display=True, arguments={**repo, "branch": stack.branch, "task_name": "zeeter"},
                          human_description="Open a draft after the scope review and checks pass")
    return stack.get_results()
