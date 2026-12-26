"""Tell each ticket whose run did not complete where that run is. A completed run links its own draft."""


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="epic_key", types="list")
    stack.parse.add_required(key="ticket_key", types="list")
    stack.parse.add_required(key="linear_set_name", types="str")
    stack.parse.add_required(key="app_url", types="str")
    stack.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    stack.init_variables()
    stack.init_scripts()

    epic = stack.run_store.get(stack.epic_key)
    if not epic:
        raise ValueError(f"No epic was read from Linear at {stack.epic_key}")
    for ticket in epic["tickets"]:
        path = [*stack.ticket_key, ticket["identifier"], "status"]
        answer = stack.run_store.get(path)
        if not answer:
            raise ValueError(f"No run status for {ticket['identifier']} at {path}")
        if answer["status"] == "completed":
            continue
        stack.connection.run(display=True, timeout=90, retries=1,
                             human_description=f"Tell {ticket['identifier']} where its run is",
                             env_vars={"AI_CONNECTION": "ticket_run", "AI_SET_NAME": stack.linear_set_name,
                                       "AI_ISSUE_ID": ticket["id"], "AI_RUN_STATUS": answer["status"],
                                       "AI_RUN_URL": f"{stack.app_url.rstrip('/')}/runs/{answer['run_id']}"})
    return stack.get_results()
