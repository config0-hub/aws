"""Plan a plain text request in one conversation on a named agent server.

Use a server created with a runner that supports dialogue. Older runners
discard briefs with unknown fields and the submit order waits until expiry.
"""

import json


def run(wf):
    wf.run_timeout = 7200
    task = wf.required("task", types="str")

    # Pass the call settings to agent_submit. It resolves the server and
    # checks the model key, repository, result schema and spending bounds.
    call_name = wf.required("call_name", types="str", tags="submit")
    wf.optional("adapter", types="str", choices=["claude", "pi"], tags="submit")
    wf.optional("model", types="str", tags="submit")
    wf.required("key_set_name", types="str", tags="submit")
    wf.required("repository_url", types="str", tags="submit")
    wf.optional("branch", types="str", tags="submit")
    wf.optional("repository_credential_set_name", types="str", tags="submit")
    wf.required("max_turns", types="int", tags="submit")
    wf.required("max_budget_usd", types="float", tags="submit")
    wf.optional("hostname", types="str", tags="submit")
    wf.optional("server_labels", types="str", tags="submit")
    wf.optional("server_id", types="str", tags="submit")
    wf.optional("labels", types="str", tags="submit")
    wf.required("artifact_prefix", types="str", tags="submit")
    wf.optional("phase2complete_timeout", types="int", tags="submit")
    wf.add_subworkflow("config0-hub:::aws::agent_submit")

    wf.workflows.agent_submit.insert(display=True, arguments={
        **wf.get_tagged_vars(tag="submit"),
        "dialogue": True,
        "task": (
            "Help the user plan the request below. Leave the checkout unchanged and do not execute the plan. "
            "Ask the user when a missing decision would change the plan. Use their replies to decide what "
            "else, if anything, needs clarification. When you have enough information, return the plan in "
            "the plan field, including the decisions, remaining assumptions and steps.\n\n"
            f"{task}"
        ),
        "task_schema": json.dumps({
            "type": "object", "required": ["plan"], "additionalProperties": False,
            "properties": {"plan": {"type": "string", "minLength": 1}},
        }),
    }, human_description=f'Plan "{call_name}" with the user')
