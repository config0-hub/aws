"""Make every AI call on one agent server return a planted result, so a workflow runs with no model."""

import json


def _check(results):
    """A bad table would fail later, inside a call on the server."""
    if not isinstance(results, list) or not results:
        raise ValueError("results must be a non-empty JSON list")
    for entry in results:
        if (not isinstance(entry, dict) or not {"when", "result"} <= entry.keys()
                or entry.keys() - {"when", "result", "append", "sleep"}):
            raise ValueError(f"each entry takes when and result, optionally append and sleep: {entry!r}")
        if (not isinstance(entry["when"], list) or not entry["when"]
                or not all(isinstance(text, str) and text for text in entry["when"])):
            raise ValueError(f"when must be a non-empty list of non-empty strings: {entry!r}")
        append = entry.get("append", {"file": "", "line": ""})
        if (not isinstance(append, dict) or append.keys() != {"file", "line"}
                or not all(isinstance(text, str) for text in append.values())):
            raise ValueError(f"append takes a file and a line, both strings: {entry!r}")
        if type(entry.get("sleep", 0)) is not int or entry.get("sleep", 0) < 0:
            raise ValueError(f"sleep must be a whole number of seconds: {entry!r}")


def run(workflowargs):
    """Replace claude and pi on the named server with one program that prints planted results.

    The runner daemon, the queue, the attempt branch and every order stay real.
    The first entry of results whose when strings are all in the brief wins:

        [{"when": ["my-task", "Attempt 1 of this task failed"], "result": {"summary": "two"}},
         {"when": ["my-task"], "result": {"summary": "one"},
          "append": {"file": "NOTES.md", "line": "one"}, "sleep": 5}]

    append adds a line to a file in the checkout. sleep waits first, for a Cancel.

    Put a word of its own in every task text and match on it.
    A review's or a judge's brief quotes the builder's task, so its entry comes first.
    A later brief keeps the earlier notes, so the latest attempt comes first.
    The example is for agent_attempts. In a later brief ai_task writes "Attempt 1, failed check: build."
    or "Attempt 1, review: 3 of 10.", and each result of its work call also needs attempt_summary.
    A repair turn holds only the validation error, so match on that error.
    A brief with no entry fails its call.

    Every AI workflow that uses this server gets planted results, real work included, until the server is
    removed. Use a server of its own for a test.
    """
    workflow = newWorkflow(workflowargs)
    # The one order takes at most 600 s.
    workflow.archive.run_timeout = 1800

    # The hostname of the agent server.
    workflow.parse.add_required(key="hostname", types="str")
    workflow.parse.add_required(key="results", types="str")

    workflow.add_script("config0-hub:::aws::mock-agent-programs", "programs")

    workflow.init_variables()
    workflow.init_scripts()

    _check(json.loads(workflow.results))
    server = workflow.get_resource(resource_type="server", hostname=workflow.hostname,
                                   must_be_one=True, overlay_tfstate=False)[0]
    workflow.programs.run(display=True, timeout=600, retries=1,
                          human_description=f"Plant results for claude and pi on {workflow.hostname}",
                          env_vars={"AI_INSTANCE": server["instance_id"], "AI_REGION": server["region"],
                                    "AI_HOSTNAME": workflow.hostname, "AI_RESULTS": workflow.results})
    return workflow.get_results()
