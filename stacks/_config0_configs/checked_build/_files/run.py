"""Use the server's diagnostics, not a model's opinion of the implementation."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task", types="str")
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
    brief = stack.task
    if not handoff:
        brief += ("\nKeep post.mjs at the repository root. Start with this formatted file. Repair its type errors using "
                  "JSDoc, keep strict type checking, integrate it into the app and cover it with tests.\n"
                  + preparation["source"])
    brief += "\nStarter diagnostics: " + json.dumps(preparation["errors"])
    group = stack.create_attempt_group(task="zeeter", max_attempts=2, brief=brief)
    repo = {"repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name}
    checks = [{"check_name": "code", "stack": "config0-hub:::aws::check_app_code",
               "arguments": {**repo, "hostname": stack.hostname, "check_mode": stack.check_mode}}]
    for n in (1, 2):
        # The second test report goes to the person even if red. A zero
        # threshold ends the work, not the person's decision on the draft.
        stack.attempt_with_review.insert(display=True, arguments={
            **repo, "hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix, "branch": stack.branch,
            "task_name": "zeeter", "attempt_group_id": group["_id"], "attempt": n,
            "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                       "properties": {"summary": {"type": "string"}}}),
            "model": "haiku", "key_set_name": "CLAUDE_CODE_OAUTH_TOKEN", "max_turns": 160, "max_budget_usd": 6.5,
            "review_adapter": "pi", "review_model": "openai/gpt-5.4-mini", "review_key_set_name": "OPENAI_API_KEY",
            "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 0 if handoff and n == 2 else 10,
            "checks": json.dumps(checks),
            "final_judge_task": "Transcribe the current code check only. Never review the code or decide acceptance. "
            "If passed return score 10 and empty findings. If failed return score 0 and copy the exact diagnostics "
            "from summary into findings for the repair.",
        }, human_description=f"Build and test round {n} of 2")
    if not handoff:
        return stack.get_results()
    stack.add_interactive_order(
        message=f"Review {group['attempt_branch']} and its latest code check, which may still be red. "
                "Approve to open a draft pull request or deny to stop.",
        reference=f"{stack.repository_url}/tree/{group['attempt_branch']}", timeout=3600)
    stack.draft_pr.insert(display=True, arguments={**repo, "branch": stack.branch, "task_name": "zeeter"},
                          human_description="Open the approved branch as a draft")
    return stack.get_results()
