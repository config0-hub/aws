"""Check that the attempt branch has a commit beyond the task's starting commit."""


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="attempt_group_id", types="str")
    stack.parse.add_required(key="attempt", types="int")
    stack.parse.add_required(key="task_name", types="str")
    stack.parse.add_required(key="check_name", types="str")
    stack.init_variables()

    group = stack.get_resource(match={"_id": stack.attempt_group_id},
                               must_be_one=True, overlay_tfstate=False)[0]
    entry = next(item for item in group["attempts"] if item["attempt"] == stack.attempt)
    if entry.get("outcome") == "failed":
        return stack.get_results()
    # The daemon records the merge base, not the previous attempt's head.
    diff = entry["work"].get("diff_range") or {}
    head = diff.get("head")
    if not head or not diff.get("commit"):
        status, summary = "unverified", "The work did not record both commits."
    elif head == diff["commit"]:
        status, summary = "failed", "The attempt branch is still at the starting commit."
    else:
        status, summary = "passed", "The attempt branch has a commit beyond the starting commit."
    stack.run_store.set(["checks", stack.task_name, stack.attempt, stack.check_name], {
        "status": status, "head": head, "summary": summary,
        "first_error": None if status == "passed" else summary, "log_ref": entry["work"].get("log_ref"),
    })
    return stack.get_results()
