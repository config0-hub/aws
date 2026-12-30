"""Read an epic from Linear, add one Run Workflow per open ticket, then tell each ticket whose run did not complete."""

import json


def run(wf):
    wf.run_timeout = 3600
    ticket_ref = wf.required("ticket_ref", types="str")
    linear_set_name = wf.required("linear_set_name", types="str")
    owner = wf.required("owner", types="str")
    app_url = wf.required("app_url", types="str")
    wait_seconds = wf.required("wait_seconds", types="int")
    ticket_config = wf.required("ticket_config", types="dict")
    parent_ticket = wf.optional("parent_ticket", types="str", default="")
    parent_run_id = wf.optional("parent_run_id", types="str", default="")

    wf.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    wf.add_subworkflow("config0-hub:::aws::launch_tickets")
    wf.add_subworkflow("config0-hub:::aws::report_tickets")

    # This body runs before Linear answers, so the two later workflows read the answer through these keys.
    epic_key = [wf.stack_id, "epic", wf.random_id()]
    ticket_key = [wf.stack_id, "ticket", wf.random_id()]
    wf.scripts.connection.run(display=True, timeout=90, human_description="Read the epic and its open tickets from Linear",
                              env_vars={"AI_CONNECTION": "epic_in", "AI_SET_NAME": linear_set_name,
                                        "AI_TICKET": ticket_ref, "AI_EPIC_PATH": json.dumps(epic_key)})
    wf.workflows.launch_tickets.insert(display=True, arguments={
        "epic_key": epic_key, "ticket_key": ticket_key, "owner": owner, "wait_seconds": wait_seconds,
        "ticket_config": ticket_config, "parent_ticket": parent_ticket,
        "parent_run_id": parent_run_id})
    wf.workflows.report_tickets.insert(display=True, arguments={
        "epic_key": epic_key, "ticket_key": ticket_key, "linear_set_name": linear_set_name,
        "app_url": app_url})
