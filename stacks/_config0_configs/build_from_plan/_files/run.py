"""Give the builder and evaluator the same criteria and the browser the planned actions."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task", types="str")
    stack.parse.add_optional(key="builder_instructions", types="str")
    stack.parse.add_required(key="build_command", types="str")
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
    stack.init_variables()
    stack.init_substacks()

    plan = stack.run_store.get(["plan", "zeeter"])
    if not plan:
        raise ValueError("No verified plan for Zeeter")
    server = {"hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix,
              "repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name}
    checks = [
        {"check_name": "build", "stack": "config0-hub:::aws::check_build",
         "arguments": {"build_command": stack.build_command}},
        {"check_name": "scenarios", "stack": "config0-hub:::aws::check_browser",
         "arguments": {**server, **stack.get_tagged_vars(tag="tester"), "scenarios": json.dumps(plan["scenarios"])}},
    ]
    criteria = "\nPlan:\n" + json.dumps(plan)
    scores = {name: {"type": "integer", "minimum": 0, "maximum": 10} for name in (*plan["scenarios"], "quality")}
    evaluator = {
        "area": "evaluator",
        "task": "Return scores.identity, scores.publishing, scores.social and scores.quality as integers 0 to 10 "
                "and findings. Eight is the pass mark, not a target. Score browser outcomes from observations only. "
                "A missing or failed observation scores below 8. For publishing cite the text before and after Save, "
                "not a success message. For quality cite file evidence from this checkout. Include expected and actual "
                "results for each miss. For an unverified check return zeros and the reason, retaining proved failures." + criteria,
        "task_schema": {"type": "object", "required": ["scores", "findings"], "properties": {
            "scores": {"type": "object", "required": list(scores), "properties": scores, "additionalProperties": False},
            "findings": {"type": "array", "items": {"type": "string"}},
        }},
    }
    if stack.get_attr("builder_instructions"):
        stack.run_store.set(["builder_instructions", "zeeter"], stack.builder_instructions)
    turns, budget = 160, 6.5
    stack.ai_task.insert(display=True, arguments={
        **server, "branch": stack.branch, "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": 2,
        "task": stack.task + "\nA browser tester will run the planned scenarios. A judge will score each criterion "
                "from 0 to 10. Each must reach 8. Test against the plan and report results in summary."
                + criteria,
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        **stack.get_tagged_vars(tag="models"), "max_turns": turns, "max_budget_usd": budget,
        "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 8,
        "checks": json.dumps(checks), "judges": json.dumps([evaluator]),
        "final_judge_task": "Score 0 if a required check failed or is unverified, or a claimed pass contradicts "
        "current observations. Otherwise return the minimum of the four current scores. In findings cite the "
        "evidence for each contradiction, regression and criterion below 8. Return findings [] if clear." + criteria,
    }, human_description="Build, drive the planned scenarios and score each criterion")
    return stack.get_results()
