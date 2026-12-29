"""Record the run's ticket, then fetch the Linear ticket for a later workflow to read as its first brief."""


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="task_name", types="str")
    workflow.parse.add_required(key="ticket_ref", types="str")
    workflow.parse.add_required(key="linear_set_name", types="str")
    # The epic's ticket and run when an epic's run added this one. Empty, the ticket stands alone.
    workflow.parse.add_optional(key="parent_ticket", types="str", default="")
    workflow.parse.add_optional(key="parent_run_id", types="str", default="")
    workflow.add_script("config0-hub:::aws::record-ticket", "record_ticket")
    workflow.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    workflow.init_variables()
    workflow.init_scripts()
    workflow.record_ticket.run(display=True, timeout=90, human_description="Record the ticket of this run",
                               env_vars={"TICKET_REF": workflow.ticket_ref, "PARENT_TICKET": workflow.parent_ticket,
                                         "PARENT_RUN_ID": workflow.parent_run_id})
    workflow.connection.run(display=True, timeout=90, human_description="Read the Linear ticket",
                            env_vars={"AI_CONNECTION": "ticket_in", "AI_SET_NAME": workflow.linear_set_name,
                                      "AI_TICKET": workflow.ticket_ref, "AI_TASK": workflow.task_name})
    return workflow.get_results()
