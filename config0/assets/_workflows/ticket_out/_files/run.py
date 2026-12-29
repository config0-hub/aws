"""Return the draft URL to the very issue that supplied the task."""


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="task_name", types="str")
    workflow.parse.add_required(key="linear_set_name", types="str")
    workflow.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    workflow.init_variables()
    workflow.init_scripts()
    ticket = workflow.run_store.get(["tickets", workflow.task_name])
    if not ticket:
        raise ValueError(f"No Linear ticket for task {workflow.task_name}")
    draft = workflow.get_resource(match={"resource_type": "pull_request", "run_id": workflow.run_id,
                                         "name": workflow.task_name}, must_be_one=True, overlay_tfstate=False)[0]
    workflow.connection.run(display=True, timeout=90, retries=1, human_description="Link the draft on the Linear ticket",
                            env_vars={"AI_CONNECTION": "ticket_out", "AI_SET_NAME": workflow.linear_set_name,
                                      "AI_ISSUE_ID": ticket["id"], "AI_DRAFT": draft["url"]})
    return workflow.get_results()
