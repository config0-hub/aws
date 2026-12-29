"""Read an epic from Linear, add one Run Workflow per open ticket, then tell each ticket whose run did not complete."""

import json


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.archive.run_timeout = 3600
    workflow.parse.add_required(key="ticket_ref", types="str")
    workflow.parse.add_required(key="linear_set_name", types="str")
    workflow.parse.add_required(key="owner", types="str")
    workflow.parse.add_required(key="app_url", types="str")
    workflow.parse.add_required(key="wait_seconds", types="int")
    workflow.parse.add_required(key="ticket_config", types="dict")
    workflow.parse.add_optional(key="parent_ticket", types="str", default="")
    workflow.parse.add_optional(key="parent_run_id", types="str", default="")
    workflow.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    workflow.add_subworkflow("config0-hub:::aws::launch_tickets")
    workflow.add_subworkflow("config0-hub:::aws::report_tickets")
    workflow.init_variables()
    workflow.init_scripts()
    workflow.init_subworkflows()

    # This body runs before Linear answers, so the two later workflows read the answer through these keys.
    epic_key = [workflow.stack_id, "epic", workflow.random_id()]
    ticket_key = [workflow.stack_id, "ticket", workflow.random_id()]
    workflow.connection.run(display=True, timeout=90, human_description="Read the epic and its open tickets from Linear",
                            env_vars={"AI_CONNECTION": "epic_in", "AI_SET_NAME": workflow.linear_set_name,
                                      "AI_TICKET": workflow.ticket_ref, "AI_EPIC_PATH": json.dumps(epic_key)})
    workflow.launch_tickets.insert(display=True, arguments={
        "epic_key": epic_key, "ticket_key": ticket_key, "owner": workflow.owner, "wait_seconds": workflow.wait_seconds,
        "ticket_config": workflow.ticket_config, "parent_ticket": workflow.parent_ticket,
        "parent_run_id": workflow.parent_run_id})
    workflow.report_tickets.insert(display=True, arguments={
        "epic_key": epic_key, "ticket_key": ticket_key, "linear_set_name": workflow.linear_set_name,
        "app_url": workflow.app_url})
    return workflow.get_results()
