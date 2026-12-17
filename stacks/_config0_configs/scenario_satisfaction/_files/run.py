"""Judge observed user outcomes on the shared server, not the source code."""

import json

# Derived from the roles and features in Zeeter.txt. The builder cannot edit these steps.
SCENARIOS = {
    "ownership": [
        "Join as a new member and post a short invitation to a chess club.",
        "Switch to a second new member. Find the invitation and comment that you will attend.",
        "Check that you cannot edit or delete the first member's invitation.",
        "Return as the author. Check that the invitation is intact and the reply is visible.",
    ],
    "discovery": [
        "Join and publish two different notes about a river trip, with the same hashtag.",
        "Change the first note to be about a train ride with a different hashtag.",
        "Search for the old hashtag. Only the second note should remain in those results.",
        "Find the revised note using its new hashtag. Verify the train text is visible.",
    ],
    "identity": [
        "Create a member, choose a display name, post a greeting and sign out.",
        "Sign back in by email and change the display name. Sign out again.",
        "Sign in by username. Check the greeting still belongs to you under the new name.",
    ],
}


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

    server = {"hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix,
              "repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name}
    scenarios = {**SCENARIOS, **{f"repeat_{name}": steps for name, steps in SCENARIOS.items()}}
    checks = [{"check_name": "scenarios", "stack": "config0-hub:::aws::check_browser",
               "arguments": {**server, "scenarios": json.dumps(scenarios)}}]
    stack.ai_task.insert(display=True, arguments={
        **server, "branch": stack.branch, "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": 2,
        "task": stack.task,
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        "model": "haiku", "key_set_name": "CLAUDE_CODE_OAUTH_TOKEN", "max_turns": 160, "max_budget_usd": 6.5,
        "review_adapter": "pi", "review_model": "openai/gpt-5.4-mini", "review_key_set_name": "OPENAI_API_KEY",
        "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 10,
        "checks": json.dumps(checks),
        "final_judge_task": "Judge the user's satisfaction from browser observations alone. Do not inspect code. "
        "Require author-only control with readable replies, updated search results after edits and the same "
        "account and posts after a name change. A saved notification alone does not prove a change persisted. "
        "Require both passes of each scenario on the current head. Compare earlier observations for regressions. "
        "Score 10 only for a passed check with every outcome satisfactory. For failed or unsatisfactory results "
        "score 0 and report what users could not do, with observed evidence, not the test steps.",
    }, human_description="Build and judge repeated user scenarios in Chromium")
    return stack.get_results()
