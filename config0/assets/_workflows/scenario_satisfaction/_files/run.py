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


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.archive.run_timeout = 72000
    workflow.parse.add_required(key="task", types="str")
    workflow.parse.add_optional(key="builder_instructions", types="str")
    workflow.parse.add_required(key="build_command", types="str")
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
    workflow.parse.add_optional(key="max_attempts", types="int", default=2)
    workflow.add_subworkflow("config0-hub:::aws::ai_task")
    workflow.add_script("config0-hub:::aws::require-ai-checks", "gate")
    workflow.init_variables()
    workflow.init_subworkflows()
    workflow.init_scripts()

    server = {"hostname": workflow.hostname, "artifact_prefix": workflow.artifact_prefix,
              "repository_url": workflow.repository_url, "repository_credential_set_name": workflow.repository_credential_set_name}
    scenarios = dict(SCENARIOS)
    for name, steps in SCENARIOS.items():
        scenarios[f"repeat_{name}"] = [
            "Use different valid names and content for this independent run. " + steps[0], *steps[1:],
        ]
    checks = [
        {"check_name": "build", "workflow": "config0-hub:::aws::check_build",
         "arguments": {"build_command": workflow.build_command}},
        {"check_name": "scenarios", "workflow": "config0-hub:::aws::check_browser",
         "arguments": {**server, **workflow.get_tagged_vars(tag="tester"), "scenarios": json.dumps(scenarios)}},
    ]
    if workflow.get_attr("builder_instructions"):
        workflow.run_store.set(["builder_instructions", "zeeter"], workflow.builder_instructions)
    turns, budget = 160, 6.5
    workflow.ai_task.insert(display=True, arguments={
        **server, "branch": workflow.branch, "task_name": "zeeter", "result_selector": "zeeter_group", "max_attempts": workflow.max_attempts,
        "task": workflow.task,
        "task_schema": json.dumps({"type": "object", "required": ["summary"],
                                   "properties": {"summary": {"type": "string"}}}),
        **workflow.get_tagged_vars(tag="models"), "max_turns": turns, "max_budget_usd": budget,
        "review_max_budget_usd": 0.5, "phase2complete_timeout": 3600, "threshold": 10,
        "checks": json.dumps(checks),
        "review_task_schema": json.dumps({
            "type": "object", "required": ["score", "findings", "satisfaction"],
            "properties": {"score": {"enum": [0, 10]}, "satisfaction": {"type": "integer", "minimum": 0, "maximum": 6},
                           "findings": {"type": "array", "items": {"type": "string"}}},
            "if": {"properties": {"score": {"const": 10}}},
            "then": {"properties": {"satisfaction": {"const": 6}, "findings": {"maxItems": 0}}},
            "else": {"properties": {"findings": {"minItems": 1}}},
        }),
        "final_judge_task": "Judge the user's satisfaction from browser observations alone. Do not inspect code. "
        "Require author-only control with readable replies, updated search results after edits and the same "
        "account and posts after a name change. Require arrival on the feed, retained profile edits after setting "
        "an image and sorting without Search. A saved notification alone does not prove a change persisted. "
        "Assess all six keys separately. In satisfaction report the number of satisfactory runs out of "
        "six as an integer. Count a run only if all outcomes are supported by direct observations. "
        "Do not credit a missing repeat or average away a failure. Check both observed orders "
        "and what persisted on reopening. Compare earlier observations for regressions. Score 10 with findings [] "
        "only for 6/6 if build and scenarios passed with evidence for every outcome. Otherwise score 0. In findings "
        "cite what users saw for each failure, not the steps. Name missing evidence as unverified, not an app fault.",
    }, human_description="Build and judge repeated user scenarios in Chromium")
    workflow.gate.run(display=True, timeout=120, human_description="Require passing checks on the accepted head",
                      env_vars={"AI_TASK": "zeeter", "AI_REQUIRED": json.dumps([entry["check_name"] for entry in checks])})
    return workflow.get_results()
