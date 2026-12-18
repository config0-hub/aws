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
        "Sign in as another new member. Like only the older note. Check Newest puts the newer note first.",
        "Choose Trending without pressing Search. Require the liked note first. Switch to Newest without Search "
        "and require the newer note first again. Report the observed order for both.",
        "Return as the author. Change the first note to be about a train ride with a different hashtag.",
        "Search for the old hashtag. Only the second note should remain in those results.",
        "Find the revised note using its new hashtag. Verify the train text is visible.",
    ],
    "identity": [
        "Join as a new member. Require the feed to open automatically at sign-up or after completing the offered "
        "profile setup. Do not navigate to the feed yourself.",
        "Edit the display name and bio. Before saving either, upload an image if offered, otherwise set the image "
        "using the supported control. Save without retyping the fields.",
        "Reopen the public profile. Check the new name, bio and image all persisted. Post a greeting and sign out.",
        "Sign back in by email and change the display name. Sign out again.",
        "Sign in by username. Check the greeting still belongs to you under the new name.",
    ],
}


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
    stack.parse.add_required(key="run_timeout", types="int")
    stack.add_substack("config0-hub:::aws::ai_task")
    stack.init_variables()
    stack.init_substacks()

    server = {"hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix,
              "repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name}
    scenarios = {**SCENARIOS, **{f"repeat_{name}": steps for name, steps in SCENARIOS.items()}}
    checks = [
        {"check_name": "build", "stack": "config0-hub:::aws::check_build",
         "arguments": {"build_command": stack.build_command}},
        {"check_name": "scenarios", "stack": "config0-hub:::aws::check_browser",
         "arguments": {**server, **stack.get_tagged_vars(tag="tester"), "scenarios": json.dumps(scenarios)}},
    ]
    if stack.get_attr("builder_instructions"):
        stack.run_store.set(["builder_instructions", "zeeter"], stack.builder_instructions)
    turns, budget = 160, 6.5
    stack.ai_task.insert(display=True, arguments={
        **server, "branch": stack.branch, "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": 2,
        "task": stack.task,
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        **stack.get_tagged_vars(tag="models"), "max_turns": turns, "max_budget_usd": budget,
        "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 10,
        "checks": json.dumps(checks),
        "final_judge_task": "Judge the user's satisfaction from browser observations alone. Do not inspect code. "
        "Require author-only control with readable replies, updated search results after edits and the same "
        "account and posts after a name change. Require arrival on the feed, retained profile edits after setting "
        "an image and sorting without Search. A saved notification alone does not prove a change persisted. "
        "Require separate observations for all six keys, including each repeat. Check both observed orders "
        "and what persisted on reopening. Compare earlier observations for regressions. Score 10 with findings [] "
        "only if build and scenarios passed with evidence for every outcome. Otherwise score 0. In findings "
        "cite what users saw for each failure, not the steps. Name missing evidence as unverified, not an app fault.",
    }, human_description="Build and judge repeated user scenarios in Chromium")
    return stack.get_results()
