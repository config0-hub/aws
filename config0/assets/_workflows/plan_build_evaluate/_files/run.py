"""Set the acceptance criteria once, before either build starts."""

import json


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
    workflow.add_subworkflow("config0-hub:::aws::agent_submit")
    workflow.add_script("config0-hub:::aws::zeeter-check", "report")
    workflow.add_subworkflow("config0-hub:::aws::build_from_plan")
    workflow.init_variables()
    workflow.init_scripts()
    workflow.init_subworkflows()

    server = {"hostname": workflow.hostname, "artifact_prefix": workflow.artifact_prefix, "branch": workflow.branch,
              "repository_url": workflow.repository_url, "repository_credential_set_name": workflow.repository_credential_set_name}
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
    workflow.agent_submit.insert(display=True, arguments={
        **server, "call_name": "zeeter-plan", "adapter": workflow.adapter, "model": workflow.model,
        "key_set_name": workflow.key_set_name,
        "max_turns": 20, "max_budget_usd": 0.5, "phase2complete_timeout": 1800, "task_schema": json.dumps(schema),
        "task": "Propose a contract for the evaluator before writing any code. Keep this checkout unchanged. "
        "Read Zeeter.txt and BUILD.md. Treat this request as "
        "requirements for the plan:\n" + json.dumps(workflow.task) + "\nReturn spec (up to 1500 characters), scenarios "
        "and quality (one measurable code property with a concrete pass and fail example, up to 400 "
        "characters). Write criteria a judge can "
        "score from 0 to 10 by observation. Use the first three Primary User Flows for identity, publishing and "
        "social. Start each scenario empty. Give 2 to 6 steps of at most 240 characters each, pairing each action "
        "with its visible outcome. In publishing check the displayed text after Save and before deletion. "
        "Before answering, check every scenario value against your spec, including lengths and formats. "
        "Use invalid values only to test rejection. Stop after the plan. The evaluator checks it before the builder starts.",
    }, human_description="Plan the app and its acceptance criteria")
    workflow.report.run(display=True, timeout=120, human_description="Save the planner's verified result",
                        env_vars={"AI_PLAN": "zeeter-plan"})
    workflow.build_from_plan.insert(display=True, arguments={
        **server, **workflow.get_tagged_vars(tag="models"), **workflow.get_tagged_vars(tag="tester"), "task": workflow.task,
        "builder_instructions": workflow.get_attr("builder_instructions"), "build_command": workflow.build_command,
        "max_attempts": workflow.max_attempts,
    }, human_description="Build and evaluate against the saved plan")
    return workflow.get_results()
