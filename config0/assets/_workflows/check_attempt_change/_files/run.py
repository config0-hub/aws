"""Check that the attempt branch has a commit beyond the task's starting commit."""


def run(wf):
    attempt_group_id = wf.required("attempt_group_id", types="str")
    attempt = wf.required("attempt", types="int")
    task_name = wf.required("task_name", types="str")
    check_name = wf.required("check_name", types="str")

    group = wf.get_resource(match={"_id": attempt_group_id},
                            must_be_one=True, overlay_tfstate=False)[0]
    entry = next(item for item in group["attempts"] if item["attempt"] == attempt)
    if entry.get("outcome") == "failed":
        return
    # The daemon records the merge base, not the previous attempt's head.
    diff = entry["work"].get("diff_range") or {}
    head = diff.get("head")
    if not head or not diff.get("commit"):
        status, summary = "unverified", "The work did not record both commits."
    elif head == diff["commit"]:
        status, summary = "failed", "The attempt branch is still at the starting commit."
    else:
        status, summary = "passed", "The attempt branch has a commit beyond the starting commit."
    wf.run_store.set(["checks", task_name, attempt, check_name], {
        "status": status, "head": head, "summary": summary,
        "first_error": None if status == "passed" else summary, "log_ref": entry["work"].get("log_ref"),
    })
