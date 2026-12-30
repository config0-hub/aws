"""Return the draft URL to the very issue that supplied the task."""


def run(wf):
    task_name = wf.required("task_name", types="str")
    linear_set_name = wf.required("linear_set_name", types="str")

    wf.add_script("config0-hub:::aws::ai-workflow-connection", "connection")

    ticket = wf.run_store.get(["tickets", task_name])
    if not ticket:
        raise ValueError(f"No Linear ticket for task {task_name}")
    draft = wf.get_resource(match={"resource_type": "pull_request", "run_id": wf.run_id,
                                   "name": task_name}, must_be_one=True, overlay_tfstate=False)[0]
    wf.scripts.connection.run(display=True, timeout=90, retries=1, human_description="Link the draft on the Linear ticket",
                              env_vars={"AI_CONNECTION": "ticket_out", "AI_SET_NAME": linear_set_name,
                                        "AI_ISSUE_ID": ticket["id"], "AI_DRAFT": draft["url"]})
