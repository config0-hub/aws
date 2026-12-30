"""Tell each ticket whose run did not complete where that run is. A completed run links its own draft."""


def run(wf):
    epic_key = wf.required("epic_key", types="list")
    ticket_key = wf.required("ticket_key", types="list")
    linear_set_name = wf.required("linear_set_name", types="str")
    app_url = wf.required("app_url", types="str")

    wf.add_script("config0-hub:::aws::ai-workflow-connection", "connection")

    epic = wf.run_store.get(epic_key)
    if not epic:
        raise ValueError(f"No epic was read from Linear at {epic_key}")
    for ticket in epic["tickets"]:
        path = [*ticket_key, ticket["identifier"], "status"]
        answer = wf.run_store.get(path)
        if not answer:
            raise ValueError(f"No run status for {ticket['identifier']} at {path}")
        if answer["status"] == "completed":
            continue
        wf.scripts.connection.run(display=True, timeout=90, retries=1,
                                  human_description=f"Tell {ticket['identifier']} where its run is",
                                  env_vars={"AI_CONNECTION": "ticket_run", "AI_SET_NAME": linear_set_name,
                                            "AI_ISSUE_ID": ticket["id"], "AI_RUN_STATUS": answer["status"],
                                            "AI_RUN_URL": f"{app_url.rstrip('/')}/runs/{answer['run_id']}"})
