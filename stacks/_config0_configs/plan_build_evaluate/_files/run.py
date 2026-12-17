"""Set the acceptance criteria once, before either build starts."""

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
    stack.add_substack("config0-hub:::aws::agent_submit")
    stack.add_script("config0-hub:::aws::zeeter-check", "report")
    stack.add_substack("config0-hub:::aws::build_from_plan")
    stack.init_variables()
    stack.init_scripts()
    stack.init_substacks()

    server = {"hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix, "branch": stack.branch,
              "repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name}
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
    stack.agent_submit.insert(display=True, arguments={
        **server, "call_name": "zeeter-plan", "model": "haiku", "key_set_name": "CLAUDE_CODE_OAUTH_TOKEN",
        "max_turns": 20, "max_budget_usd": 0.5, "phase2complete_timeout": 1800, "task_schema": json.dumps(schema),
        "task": "Plan only. Do not build or change files. Read Zeeter.txt and BUILD.md. Expand the following request "
        "into a short spec and one measurable code quality criterion. Write one independent browser scenario each "
        "for identity, publishing and social interactions. Start each with no accounts and an empty app. Give "
        "visible actions and expected outcomes, not code or selectors. Before answering, check every scenario "
        "value against your spec, including lengths and formats. Correct any mismatch. Use invalid values only "
        "when the step explicitly tests rejection. Each criterion must score at least 8/10. "
        "Stay inside this checkout. Original request:\n" + stack.task,
    }, human_description="Plan the app and its acceptance criteria")
    stack.report.run(display=True, timeout=120, human_description="Save the planner's verified result",
                     env_vars={"AI_PLAN": "zeeter-plan"})
    stack.build_from_plan.insert(display=True, arguments={**server, "task": stack.task},
                                 human_description="Build and evaluate against the saved plan")
    return stack.get_results()
