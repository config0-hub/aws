"""Read an epic from Linear, add one Run Workflow per open ticket, then tell each ticket whose run did not complete."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.archive.run_timeout = 3600
    stack.parse.add_required(key="ticket_ref", types="str")
    stack.parse.add_required(key="linear_set_name", types="str")
    stack.parse.add_required(key="owner", types="str")
    stack.parse.add_required(key="app_url", types="str")
    stack.parse.add_required(key="wait_seconds", types="int")
    stack.parse.add_required(key="ticket_config", types="dict")
    stack.parse.add_optional(key="parent_ticket", types="str", default="")
    stack.parse.add_optional(key="parent_run_id", types="str", default="")
    stack.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    stack.add_substack("config0-hub:::aws::launch_tickets")
    stack.add_substack("config0-hub:::aws::report_tickets")
    stack.init_variables()
    stack.init_scripts()
    stack.init_substacks()

    # This body runs before Linear answers, so the two later stacks read the answer through these keys.
    epic_key = [stack.stack_id, "epic", stack.random_id()]
    ticket_key = [stack.stack_id, "ticket", stack.random_id()]
    stack.connection.run(display=True, timeout=90, human_description="Read the epic and its open tickets from Linear",
                         env_vars={"AI_CONNECTION": "epic_in", "AI_SET_NAME": stack.linear_set_name,
                                   "AI_TICKET": stack.ticket_ref, "AI_EPIC_PATH": json.dumps(epic_key)})
    stack.launch_tickets.insert(display=True, arguments={
        "epic_key": epic_key, "ticket_key": ticket_key, "owner": stack.owner, "wait_seconds": stack.wait_seconds,
        "ticket_config": stack.ticket_config, "parent_ticket": stack.parent_ticket,
        "parent_run_id": stack.parent_run_id})
    stack.report_tickets.insert(display=True, arguments={
        "epic_key": epic_key, "ticket_key": ticket_key, "linear_set_name": stack.linear_set_name,
        "app_url": stack.app_url})
    return stack.get_results()
