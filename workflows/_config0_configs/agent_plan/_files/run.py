"""Plan a plain text request in one conversation on a named agent server.

Use a server created with a runner that supports dialogue. Older runners
discard briefs with unknown fields and the submit order waits until expiry.
"""

import json


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.archive.run_timeout = 7200
    workflow.parse.add_required(key="task", types="str")

    # Pass the call settings to agent_submit. It resolves the server and
    # checks the model key, repository, result schema and spending bounds.
    workflow.parse.add_required(key="call_name", types="str", tags="submit")
    workflow.parse.add_optional(key="adapter", types="str", choices=["claude", "pi"], tags="submit")
    workflow.parse.add_optional(key="model", types="str", tags="submit")
    workflow.parse.add_required(key="key_set_name", types="str", tags="submit")
    workflow.parse.add_required(key="repository_url", types="str", tags="submit")
    workflow.parse.add_optional(key="branch", types="str", tags="submit")
    workflow.parse.add_optional(key="repository_credential_set_name", types="str", tags="submit")
    workflow.parse.add_required(key="max_turns", types="int", tags="submit")
    workflow.parse.add_required(key="max_budget_usd", types="float", tags="submit")
    workflow.parse.add_optional(key="hostname", types="str", tags="submit")
    workflow.parse.add_optional(key="server_labels", types="str", tags="submit")
    workflow.parse.add_optional(key="server_id", types="str", tags="submit")
    workflow.parse.add_optional(key="labels", types="str", tags="submit")
    workflow.parse.add_required(key="artifact_prefix", types="str", tags="submit")
    workflow.parse.add_optional(key="phase2complete_timeout", types="int", tags="submit")
    workflow.add_subworkflow("config0-hub:::aws::agent_submit")
    workflow.init_variables()
    workflow.init_subworkflows()

    workflow.agent_submit.insert(display=True, arguments={
        **workflow.get_tagged_vars(tag="submit"),
        "dialogue": True,
        "task": (
            "Help the user plan the request below. Leave the checkout unchanged and do not execute the plan. "
            "Ask the user when a missing decision would change the plan. Use their replies to decide what "
            "else, if anything, needs clarification. When you have enough information, return the plan in "
            "the plan field, including the decisions, remaining assumptions and steps.\n\n"
            f"{workflow.task}"
        ),
        "task_schema": json.dumps({
            "type": "object", "required": ["plan"], "additionalProperties": False,
            "properties": {"plan": {"type": "string", "minLength": 1}},
        }),
    }, human_description=f'Plan "{workflow.call_name}" with the user')
    return workflow.get_results()
