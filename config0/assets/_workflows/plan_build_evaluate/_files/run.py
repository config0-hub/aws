"""Set the acceptance criteria once, before either build starts."""

import json


def run(wf):
    wf.run_timeout = 72000
    task = wf.required("task", types="str")
    wf.optional("builder_instructions", types="str")
    build_command = wf.required("build_command", types="str")
    adapter = wf.required("adapter", types="str", choices=["claude", "pi"], tags="models")
    model = wf.required("model", types="str", tags="models")
    key_set_name = wf.required("key_set_name", types="str", tags="models")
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
    max_attempts = wf.optional("max_attempts", types="int", default=2)

    wf.add_subworkflow("config0-hub:::aws::agent_submit")
    wf.add_script("config0-hub:::aws::zeeter-check", "report")
    wf.add_subworkflow("config0-hub:::aws::build_from_plan")

    server = {"hostname": hostname, "artifact_prefix": artifact_prefix, "branch": branch,
              "repository_url": repository_url, "repository_credential_set_name": repository_credential_set_name}
    steps = {"type": "array", "minItems": 2, "maxItems": 6,
             "items": {"type": "string", "minLength": 1, "maxLength": 240}}
    criteria = {"identity": steps, "publishing": steps, "social": steps}
    schema = {"type": "object", "required": ["spec", "scenarios", "quality"], "additionalProperties": False,
              "properties": {
                  "spec": {"type": "string", "minLength": 1, "maxLength": 1500},
                  "scenarios": {"type": "object", "properties": criteria, "required": list(criteria),
                                "additionalProperties": False},
                  "quality": {"type": "string", "minLength": 1, "maxLength": 400},
              }}
    wf.workflows.agent_submit.insert(display=True, arguments={
        **server, "call_name": "zeeter-plan", "adapter": adapter, "model": model,
        "key_set_name": key_set_name,
        "max_turns": 20, "max_budget_usd": 0.5, "phase2complete_timeout": 1800, "task_schema": json.dumps(schema),
        "task": "Propose a contract for the evaluator before writing any code. Keep this checkout unchanged. "
        "Read Zeeter.txt and BUILD.md. Treat this request as "
        "requirements for the plan:\n" + json.dumps(task) + "\nReturn spec (up to 1500 characters), scenarios "
        "and quality (one measurable code property with a concrete pass and fail example, up to 400 "
        "characters). Write criteria a judge can "
        "score from 0 to 10 by observation. Use the first three Primary User Flows for identity, publishing and "
        "social. Start each scenario empty. Give 2 to 6 steps of at most 240 characters each, pairing each action "
        "with its visible outcome. In publishing check the displayed text after Save and before deletion. "
        "Before answering, check every scenario value against your spec, including lengths and formats. "
        "Use invalid values only to test rejection. Stop after the plan. The evaluator checks it before the builder starts.",
    }, human_description="Plan the app and its acceptance criteria")
    wf.scripts.report.run(display=True, timeout=120, human_description="Save the planner's verified result",
                          env_vars={"AI_PLAN": "zeeter-plan"})
    wf.workflows.build_from_plan.insert(display=True, arguments={
        **server, **wf.get_tagged_vars(tag="models"), **wf.get_tagged_vars(tag="tester"), "task": task,
        "builder_instructions": wf.get_attr("builder_instructions"), "build_command": build_command,
        "max_attempts": max_attempts,
    }, human_description="Build and evaluate against the saved plan")
