"""Tell each ticket whose run did not complete where that run is. A completed run links its own draft."""


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="epic_key", types="list")
    workflow.parse.add_required(key="ticket_key", types="list")
    workflow.parse.add_required(key="linear_set_name", types="str")
    workflow.parse.add_required(key="app_url", types="str")
    workflow.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    workflow.init_variables()
    workflow.init_scripts()

    epic = workflow.run_store.get(workflow.epic_key)
    if not epic:
        raise ValueError(f"No epic was read from Linear at {workflow.epic_key}")
    for ticket in epic["tickets"]:
        path = [*workflow.ticket_key, ticket["identifier"], "status"]
        answer = workflow.run_store.get(path)
        if not answer:
            raise ValueError(f"No run status for {ticket['identifier']} at {path}")
        if answer["status"] == "completed":
            continue
        workflow.connection.run(display=True, timeout=90, retries=1,
                                human_description=f"Tell {ticket['identifier']} where its run is",
                                env_vars={"AI_CONNECTION": "ticket_run", "AI_SET_NAME": workflow.linear_set_name,
                                          "AI_ISSUE_ID": ticket["id"], "AI_RUN_STATUS": answer["status"],
                                          "AI_RUN_URL": f"{workflow.app_url.rstrip('/')}/runs/{answer['run_id']}"})
    return workflow.get_results()
