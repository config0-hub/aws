"""Check that the attempt branch has a commit beyond the task's starting commit."""


def run(workflowargs):
    workflow = newWorkflow(workflowargs)
    workflow.parse.add_required(key="attempt_group_id", types="str")
    workflow.parse.add_required(key="attempt", types="int")
    workflow.parse.add_required(key="task_name", types="str")
    workflow.parse.add_required(key="check_name", types="str")
    workflow.init_variables()

    group = workflow.get_resource(match={"_id": workflow.attempt_group_id},
                                  must_be_one=True, overlay_tfstate=False)[0]
    entry = next(item for item in group["attempts"] if item["attempt"] == workflow.attempt)
    if entry.get("outcome") == "failed":
        return workflow.get_results()
    # The daemon records the merge base, not the previous attempt's head.
    diff = entry["work"].get("diff_range") or {}
    head = diff.get("head")
    if not head or not diff.get("commit"):
        status, summary = "unverified", "The work did not record both commits."
    elif head == diff["commit"]:
        status, summary = "failed", "The attempt branch is still at the starting commit."
    else:
        status, summary = "passed", "The attempt branch has a commit beyond the starting commit."
    workflow.run_store.set(["checks", workflow.task_name, workflow.attempt, workflow.check_name], {
        "status": status, "head": head, "summary": summary,
        "first_error": None if status == "passed" else summary, "log_ref": entry["work"].get("log_ref"),
    })
    return workflow.get_results()
