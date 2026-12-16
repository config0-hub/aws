"""Fetch the Linear ticket for a later stack to read as its first brief."""


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_required(key="ticket_ref", types="str")
    stack.parse.add_required(key="linear_set_name", types="str")
    stack.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    stack.init_variables()
    stack.init_scripts()
    stack.connection.run(display=True, timeout=90, human_description="Read the Linear ticket",
                         env_vars={"AI_CONNECTION": "ticket_in", "AI_SET_NAME": stack.linear_set_name,
                                   "AI_TICKET": stack.ticket_ref, "AI_TASK": stack.task_name})
    return stack.get_results()
