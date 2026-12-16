"""Return the draft URL to the very issue that supplied the task."""


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_required(key="linear_set_name", types="str")
    stack.add_script("config0-hub:::aws::ai-workflow-connection", "connection")
    stack.init_variables()
    stack.init_scripts()
    ticket = stack.run_store.get(["tickets", stack.task_name])
    if not ticket:
        raise ValueError(f"No Linear ticket for task {stack.task_name}")
    draft = stack.get_resource(match={"resource_type": "pull_request", "run_id": stack.run_id,
                                      "name": stack.task_name}, must_be_one=True, overlay_tfstate=False)[0]
    stack.connection.run(display=True, timeout=90, retries=1, human_description="Link the draft on the Linear ticket",
                         env_vars={"AI_CONNECTION": "ticket_out", "AI_SET_NAME": stack.linear_set_name,
                                   "AI_ISSUE_ID": ticket["id"], "AI_DRAFT": draft["url"]})
    return stack.get_results()
