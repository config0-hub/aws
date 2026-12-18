"""Use the server's diagnostics, not a model's opinion of the implementation."""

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
    stack.parse.add_required(key="check_mode", types="str", choices=["repair", "types"])
    stack.add_substack("config0-hub:::aws::attempt_with_review")
    stack.add_substack("config0-hub:::aws::draft_pr")
    stack.init_variables()
    stack.init_substacks()

    handoff = stack.check_mode == "repair"
    preparation = stack.run_store.get(["preparation", "zeeter", "lint" if handoff else "correct"])
    if not preparation:
        raise ValueError("Missing starter diagnostics")
    turns, budget = 160, 6.5
    stack.run_store.set(["work_task", "zeeter"], stack.task)
    brief = stack.task
    if not handoff:
        brief += ("\nKeep post.mjs at the repository root. Start with this formatted file. Repair its type errors using "
                  "JSDoc, keep strict type checking, integrate it into the app and cover it with tests.\n"
                  + preparation["source"])
    brief += "\nStarter diagnostics: " + json.dumps(preparation["errors"])
    if stack.get_attr("builder_instructions"):
        brief += "\n" + stack.builder_instructions
    group = stack.create_attempt_group(task="zeeter", max_attempts=2, brief=brief)
    repo = {"repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name}
    checks = [
        {"check_name": "build", "stack": "config0-hub:::aws::check_build",
         "arguments": {"build_command": stack.build_command}},
        {"check_name": "code", "stack": "config0-hub:::aws::check_app_code",
         "arguments": {**repo, "hostname": stack.hostname, "check_mode": stack.check_mode}},
        {"check_name": "scenarios", "stack": "config0-hub:::aws::check_browser",
         "arguments": {**repo, "hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix,
                       **stack.get_tagged_vars(tag="tester"), "scenarios": stack.scenarios}},
    ]
    for n in (1, 2):
        # The second test report goes to the person even if red. A zero
        # threshold ends the work, not the person's decision on the draft.
        stack.attempt_with_review.insert(display=True, arguments={
            **repo, "hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix, "branch": stack.branch,
            "task_name": "zeeter", "attempt_group_id": group["_id"], "attempt": n,
            "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                       "properties": {"summary": {"type": "string"}}}),
            **stack.get_tagged_vars(tag="models"), "max_turns": turns, "max_budget_usd": budget,
            "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 0 if handoff and n == 2 else 10,
            "checks": json.dumps(checks),
            "final_judge_task": "Transcribe only this attempt's build, code and scenarios results. "
            "If all passed, return score 10 and findings []. Otherwise score 0. Copy each failed command, "
            "directory and diagnostic, and every failed browser observation into separate findings.",
        }, human_description=f"Build and test round {n} of 2")
    if not handoff:
        return stack.get_results()
    stack.add_interactive_order(
        message=f"Review {group['attempt_branch']} and its latest code and browser checks, which may still be red. "
                "Approve to open a draft pull request or deny to stop.",
        reference=f"{stack.repository_url}/tree/{group['attempt_branch']}", timeout=3600)
    stack.draft_pr.insert(display=True, arguments={**repo, "branch": stack.branch, "task_name": "zeeter"},
                          human_description="Open the approved branch as a draft")
    return stack.get_results()
