"""Give the builder and evaluator the same criteria and the browser the planned actions."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task", types="str")
    stack.parse.add_required(key="hostname", types="str")
    stack.parse.add_required(key="artifact_prefix", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.parse.add_required(key="branch", types="str")
    stack.add_substack("config0-hub:::aws::ai_task")
    stack.init_variables()
    stack.init_substacks()

    plan = stack.run_store.get(["plan", "zeeter"])
    if not plan:
        raise ValueError("No verified plan for Zeeter")
    server = {"hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix,
              "repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name}
    checks = [{"check_name": "scenarios", "stack": "config0-hub:::aws::check_browser",
               "arguments": {**server, "scenarios": json.dumps(plan["scenarios"])}}]
    criteria = "\nRequire at least 8/10 on each criterion in this plan:\n" + json.dumps(plan)
    scores = {name: {"type": "integer", "minimum": 0, "maximum": 10} for name in (*plan["scenarios"], "quality")}
    evaluator = {
        "area": "evaluator",
        "task": "Use the observed Chromium actions for each scenario and inspect this checkout for code quality. "
                "Record each criterion's score separately. A visible successful edit earns credit. A success message "
                "with unchanged content does not. Never excuse a failed step or infer success from source. Score any "
                "missed criterion below 8. Give the expected and actual results for every miss. If unverified return "
                "zeros and report only the verification problem. Do not invent app faults." + criteria,
        "task_schema": {"type": "object", "required": ["scores", "findings"], "properties": {
            "scores": {"type": "object", "required": list(scores), "properties": scores, "additionalProperties": False},
            "findings": {"type": "array", "items": {"type": "string"}},
        }},
    }
    stack.ai_task.insert(display=True, arguments={
        **server, "branch": stack.branch, "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": 2,
        "task": stack.task + criteria,
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        "model": "haiku", "key_set_name": "CLAUDE_CODE_OAUTH_TOKEN", "max_turns": 160, "max_budget_usd": 6.5,
        "review_adapter": "pi", "review_model": "openai/gpt-5.4-mini", "review_key_set_name": "OPENAI_API_KEY",
        "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 8,
        "checks": json.dumps(checks), "judges": json.dumps([evaluator]),
        "final_judge_task": "Return the minimum criterion score, never an average. Fail any missed criterion, "
        "including code quality. Score 0 for any failed browser check. Copy specific failed observations and "
        "criterion findings, including regressions." + criteria,
    }, human_description="Build, drive the planned scenarios and score each criterion")
    return stack.get_results()
