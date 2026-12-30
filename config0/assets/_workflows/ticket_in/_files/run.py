"""Record the run's ticket, then fetch the Linear ticket for a later workflow to read as its first brief."""


def run(wf):
    task_name = wf.required("task_name", types="str")
    ticket_ref = wf.required("ticket_ref", types="str")
    linear_set_name = wf.required("linear_set_name", types="str")
    # The epic's ticket and run when an epic's run added this one. Empty, the ticket stands alone.
    parent_ticket = wf.optional("parent_ticket", types="str", default="")
    parent_run_id = wf.optional("parent_run_id", types="str", default="")

    wf.add_script("config0-hub:::aws::record-ticket", "record_ticket")
    wf.add_script("config0-hub:::aws::ai-workflow-connection", "connection")

    wf.scripts.record_ticket.run(display=True, timeout=90, human_description="Record the ticket of this run",
                                 env_vars={"TICKET_REF": ticket_ref, "PARENT_TICKET": parent_ticket,
                                           "PARENT_RUN_ID": parent_run_id})
    wf.scripts.connection.run(display=True, timeout=90, human_description="Read the Linear ticket",
                              env_vars={"AI_CONNECTION": "ticket_in", "AI_SET_NAME": linear_set_name,
                                        "AI_TICKET": ticket_ref, "AI_TASK": task_name})
