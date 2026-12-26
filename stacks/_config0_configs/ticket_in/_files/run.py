"""Record the run's ticket, then fetch the Linear ticket for a later stack to read as its first brief."""


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_required(key="ticket_ref", types="str")
    stack.parse.add_required(key="linear_set_name", types="str")
    # The epic's ticket and run when an epic's run added this one. Empty, the ticket stands alone.
    stack.parse.add_optional(key="parent_ticket", types="str", default="")
    stack.parse.add_optional(key="parent_run_id", types="str", default="")
    stack.add_script("config0-hub:::aws::record-ticket", "record_ticket")
    stack.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    stack.init_variables()
    stack.init_scripts()
    stack.record_ticket.run(display=True, timeout=90, human_description="Record the ticket of this run",
                            env_vars={"TICKET_REF": stack.ticket_ref, "PARENT_TICKET": stack.parent_ticket,
                                      "PARENT_RUN_ID": stack.parent_run_id})
    stack.connection.run(display=True, timeout=90, human_description="Read the Linear ticket",
                         env_vars={"AI_CONNECTION": "ticket_in", "AI_SET_NAME": stack.linear_set_name,
                                   "AI_TICKET": stack.ticket_ref, "AI_TASK": stack.task_name})
    return stack.get_results()
