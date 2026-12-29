"""
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""

import json

# The work call arguments this composition hands agent_call unchanged.
CALL_ARGUMENTS = (
    "task_schema", "acceptance_schema", "adapter", "model", "key_set_name",
    "repository_url", "branch", "repository_credential_set_name",
    "max_turns", "max_budget_usd", "hostname", "server_labels", "server_id",
    "artifact_prefix", "phase2complete_timeout",
)

# The arguments the review call shares with the work call: the same
# repository, bounds, server, artifact folder and park.
SHARED_ARGUMENTS = (
    "repository_url", "branch", "repository_credential_set_name",
    "max_turns", "max_budget_usd", "hostname", "server_labels", "server_id",
    "artifact_prefix", "phase2complete_timeout",
)

# The review's task schema when the author names none: the evaluation order
# checks an integer score from 0 to 10 and a list of findings (design J2).
REVIEW_TASK_SCHEMA = {
    "type": "object",
    "required": ["score", "findings"],
    "properties": {
        "score": {"type": "integer", "minimum": 0, "maximum": 10},
        "findings": {"type": "array", "items": {"type": "string"}},
    },
}


# The work call's answer carries the agent's own summary of its turn, beside what the author's schema asks for.
SUMMARY_FIELD = "attempt_summary"
SUMMARY_SCHEMA = {
    "type": "string",
    "minLength": 1,
    "description": "Your own summary of this attempt: what you did, what you checked and what is left. "
                   "Cover only this attempt, not an earlier one. The next attempt reads it.",
}

# A schema with one of these at its top can refuse a field its author did not name.
CLOSED_SCHEMA_KEYS = {"$ref", "$dynamicRef", "allOf", "anyOf", "oneOf", "not", "if", "enum", "const", "maxProperties",
                      "patternProperties", "propertyNames", "dependentSchemas", "dependencies"}


# The six app workflows use these checks. The ask order needs a finding to compose the next brief.
APP_CHECKS = ("config0-hub:::aws::check_app_code", "config0-hub:::aws::check_browser")
APP_CHECK_RULE = (
    "\nScore 0 for any failed or unverified required check. Give each verified failure its own finding "
    "with the defect to repair. Name the verification problem for each unverified check. For a head "
    "mismatch use the mismatch summary. If verification alone is missing, give one finding explaining "
    "why this is not an app defect and needs no app change."
)


def _with_summary(workflow):
    """The author's work schemas with the summary field added, or nothing when one of them could refuse it."""
    schemas = {key: json.loads(workflow.get_attr(key)) for key in ("task_schema", "acceptance_schema")
               if workflow.get_attr(key)}
    # A schema can be a bare true or false. It names no field, so there is nothing to add to it.
    schemas = {key: schema for key, schema in schemas.items() if isinstance(schema, dict)}
    if any(CLOSED_SCHEMA_KEYS & schema.keys() for schema in schemas.values()):
        return {}
    for schema in schemas.values():
        schema["properties"] = {SUMMARY_FIELD: SUMMARY_SCHEMA, **schema.get("properties", {})}
    task_schema = schemas["task_schema"]
    task_schema["required"] = list(dict.fromkeys([*task_schema.get("required", []), SUMMARY_FIELD]))
    return {key: json.dumps(schema) for key, schema in schemas.items()}


def _insert_checks(workflow, attempt, checks):
    """Only declared subworkflows can be selected: scan locks each literal address."""
    if not isinstance(checks, list):
        raise ValueError("checks must be a JSON list of check workflows")
    if not checks:
        return []
    children = {entry["asset"]: getattr(workflow, label)
                for label, entry in workflow.get_subworkflow_catalogue().items()
                if label not in ("agent_call", "agent_ask")}
    names = []
    build = "config0-hub:::aws::check_build"
    # The build settles before even a browser check can submit a model call.
    for check in sorted(checks, key=lambda item: not isinstance(item, dict) or item.get("workflow") != build):
        if not isinstance(check, dict) or check.keys() - {"check_name", "workflow", "arguments"}:
            raise ValueError("each check takes check_name, workflow and optional arguments")
        name = check.get("check_name")
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError(f"check_name must be a unique non-empty string: {name!r}")
        names.append(name)
        child = check.get("workflow")
        if not isinstance(child, str) or child not in children:
            raise ValueError(f"check {name!r}: {child!r} is not a declared check workflow")
        arguments = check.get("arguments", {})
        if not isinstance(arguments, dict) or arguments.keys() & {*attempt, "task_name", "check_name"}:
            raise ValueError(f"check {name!r}: arguments must be an object without attempt, task or check identity")
        if child == build:
            arguments = {**arguments, "repository_url": workflow.repository_url,
                         "repository_credential_set_name": workflow.repository_credential_set_name}
        children[child].insert(display=True,
                               arguments={**arguments, **attempt, "task_name": workflow.task_name, "check_name": name},
                               human_description=f"Check {name} of attempt {workflow.attempt}")
    return names


def run(workflowargs):
    """Layer 2, one attempt with review (provisional, design J): work, review, ask.

    The body runs when this workflow's exec order fires, at the attempt's turn,
    and inserts subworkflows, each behind the previous one and its
    subtree:

    1. agent_call with call work, writes_evaluated no: the work's submit
       order and its evaluation, which records the outcome and exits 0;
    2. agent_call with call review, when review_key_set_name names the
       reviewing model's key: a second model reads the work's diff against
       the brief and returns a score and findings; failed work makes this
       insert run empty;
    3. the script record-ai-attempt: adds the attempt's entry to the list;
    4. agent_ask: closes the attempt, composes brief n+1, or parks for the
       person. threshold rides it only when a review is composed.

    With no review model named the attempt is the work call, the script and
    the ask order, four orders of work; with one, six (design J1).

    A task keeps its original text and a list of what each attempt did, in
    the run store. The original is at work_task / task_name. Attempt n's
    entry is at iterations / task_name / n, in two parts that are written
    once and never rewritten:

    - turn: the working agent's own summary of its turn, the review's score
      and findings or the failed check, and where the attempt's brief.json
      and result.json are (input_ref, output_ref). It is written before the
      ask order, so an accepted, a stopped and a last attempt have one too.
    - person: the text a person sent after it. This body writes it at the
      start of attempt n+1.

    The work call of attempt n+1 gets the original task and every entry in
    order. Reviewers and judges get the original task and every text a person
    sent, never an agent's own summary. The summary is one more required
    field of the work call's task schema, attempt_summary. A schema that
    could refuse the field is left as the author wrote it. The agent's whole
    answer is the summary then.

    Each named check runs after work and before the parallel anchor. It
    writes one result at checks / task_name / attempt / check_name.
    With judges (the ai-judging-loop design), the review is replaced by:

    2a. one agent_call with call judge per judge, under one parallel
        anchor, so they run together; each judge's evaluation order writes
        its verdict to the run store;
    2b. the wait row, over every earlier row of this attempt;
    2c. the final judge, agent_call with call review and final_judge_task,
        which reads the verdicts when its body runs after the wait row.

    A plain review reads the row's brief. The ask order writes a person's text
    there alone, so the script rebuild-ai-brief then runs before the work
    call and puts the original task and every text a person sent on the row.

    The workflow that creates the attempt group must call
    workflow.run_store.set(["work_task", task_name], public_task)
    before inserting attempt_with_review. Save the original request without
    private builder instructions. Save those at
    ["builder_instructions", task_name], or a later attempt does not get
    them. ai_task saves the original request for you.
    """

    workflow = newWorkflow(workflowargs)

    # The attempt_groups row's _id and this attempt's number.
    workflow.parse.add_required(key="attempt_group_id",
                                types="str")

    workflow.parse.add_required(key="attempt",
                                types="int")

    # The task's name: each call's agent_result row is named after it.
    workflow.parse.add_required(key="task_name",
                                types="str")

    # The work call, as agent_call takes it.
    workflow.parse.add_required(key="task_schema",
                                types="str")

    workflow.parse.add_optional(key="acceptance_schema",
                                types="str")

    workflow.parse.add_optional(key="adapter",
                                default="claude",
                                choices=["claude", "pi"],
                                types="str")

    workflow.parse.add_optional(key="model",
                                types="str")

    workflow.parse.add_required(key="key_set_name",
                                types="str")

    workflow.parse.add_required(key="repository_url",
                                types="str")

    # Empty, the daemon clones the repository's default branch.
    workflow.parse.add_optional(key="branch",
                                default="",
                                types="str")

    workflow.parse.add_optional(key="repository_credential_set_name",
                                types="str")

    workflow.parse.add_required(key="max_turns",
                                types="int")

    workflow.parse.add_required(key="max_budget_usd",
                                types="float")

    workflow.parse.add_optional(key="hostname",
                                types="str")

    workflow.parse.add_optional(key="server_labels",
                                types="str")

    workflow.parse.add_optional(key="server_id",
                                types="str")

    workflow.parse.add_required(key="artifact_prefix",
                                types="str")

    workflow.parse.add_optional(key="phase2complete_timeout",
                                default=1200,
                                types="int")

    # The reviewing model and its own key. Unset key: no review.
    workflow.parse.add_optional(key="review_adapter",
                                default="claude",
                                choices=["claude", "pi"],
                                types="str")

    workflow.parse.add_optional(key="review_model",
                                types="str")

    workflow.parse.add_optional(key="review_max_budget_usd",
                                types="float")

    workflow.parse.add_optional(key="review_key_set_name",
                                types="str")

    # Unset: REVIEW_TASK_SCHEMA, an integer score 0 to 10 and findings.
    workflow.parse.add_optional(key="review_task_schema",
                                types="str")

    # The ask order's arguments.
    workflow.parse.add_optional(key="threshold",
                                default=7,
                                types="int")

    workflow.parse.add_optional(key="interactive",
                                default="no",
                                choices=["yes", "no"],
                                types="str")

    workflow.parse.add_optional(key="answer_wait_seconds",
                                default=28800,
                                types="int")

    workflow.parse.add_optional(key="checks",
                                types="str")

    # The author's judges, a JSON list of {"area", "task"} objects with an
    # optional "task_schema" object; ai_task checks it. Unset: no judges.
    workflow.parse.add_optional(key="judges",
                                types="str")

    # The final judge's prompt, the author's; it sets the pass rules.
    workflow.parse.add_optional(key="final_judge_task",
                                types="str")

    workflow.add_subworkflow("config0-hub:::aws::agent_call")
    workflow.add_subworkflow("config0-hub:::aws::agent_ask")
    # Declare each selectable check here so scan can pin its version.
    workflow.add_subworkflow("config0-hub:::aws::check_attempt_change")
    workflow.add_subworkflow("config0-hub:::aws::check_app_code")
    workflow.add_subworkflow("config0-hub:::aws::zeeter_check")
    workflow.add_subworkflow("config0-hub:::aws::check_browser")
    workflow.add_subworkflow("config0-hub:::aws::check_build")
    workflow.add_script("config0-hub:::aws::record-ai-attempt", "record")
    workflow.add_script("config0-hub:::aws::rebuild-ai-brief", "rebuild")

    workflow.init_variables()
    workflow.init_subworkflows()
    workflow.init_scripts()

    judges = json.loads(workflow.judges) if workflow.get_attr("judges") else []
    checks = json.loads(workflow.checks) if workflow.get_attr("checks") else []
    path = ["work_task", workflow.task_name]
    if not workflow.run_store.get(path):
        raise ValueError(
            f"In the workflow that creates the attempt group, call workflow.run_store.set({json.dumps(path)}, public_task) "
            "before inserting attempt_with_review. Save the original request without private builder instructions."
        )

    attempt = {"attempt_group_id": workflow.attempt_group_id, "attempt": workflow.attempt}

    if workflow.attempt > 1:
        previous = workflow.attempt - 1
        group = workflow.get_resource(match={"_id": workflow.attempt_group_id}, must_be_one=True, overlay_tfstate=False)[0]
        answer = next((entry.get("answer") for entry in group["attempts"] if entry["attempt"] == previous), None)
        if answer and answer["kind"] == "brief":
            workflow.run_store.set(["iterations", workflow.task_name, previous, "person"], answer["text"])
            if workflow.get_attr("review_key_set_name") and not (judges or checks):
                # A second pass writes the same brief.
                workflow.rebuild.run(display=True, timeout=120, retries=2, **attempt,
                                     human_description=f"Add the person's text to the task of attempt {workflow.attempt}",
                                     env_vars={"AI_GROUP": workflow.attempt_group_id, "AI_TASK": workflow.task_name,
                                               "AI_ATTEMPT": str(workflow.attempt)})

    work = {key: workflow.get_attr(key) for key in CALL_ARGUMENTS if workflow.get_attr(key) is not None}
    work.update(_with_summary(workflow))
    workflow.agent_call.insert(display=True,
                               arguments={**work, **attempt,
                                          "call": "work",
                                          # Strings: a bare YAML yes would arrive as a boolean.
                                          "writes_evaluated": "no",
                                          "task_name": workflow.task_name,
                                          "call_name": f"{workflow.task_name}-{workflow.attempt}"},
                               human_description=f"Work of attempt {workflow.attempt}")

    check_names = _insert_checks(workflow, attempt, checks)
    if (check_names or judges) and not (workflow.get_attr("review_key_set_name") and workflow.get_attr("final_judge_task")):
        raise ValueError("checks and judges need review_key_set_name and final_judge_task")

    reviewed = bool(workflow.get_attr("review_key_set_name"))
    if reviewed:
        review = {key: workflow.get_attr(key) for key in SHARED_ARGUMENTS if workflow.get_attr(key) is not None}
        review.update(adapter=workflow.review_adapter,
                      key_set_name=workflow.review_key_set_name,
                      task_schema=workflow.get_attr("review_task_schema") or json.dumps(REVIEW_TASK_SCHEMA))
        if workflow.get_attr("review_model"):
            review["model"] = workflow.review_model
        if workflow.get_attr("review_max_budget_usd") is not None:
            review["max_budget_usd"] = workflow.review_max_budget_usd

    if check_names:
        review["check_names"] = json.dumps(check_names)
    if judges:
        # The judges wait for the anchor alone, so they start together. The
        # anchor and the wait row are this attempt's orders too.
        workflow.set_parallel(attempt_group_id=workflow.attempt_group_id, attempt=workflow.attempt)
        for judge in judges:
            workflow.agent_call.insert(display=True,
                                       arguments={**review, **attempt,
                                                  "task_schema": json.dumps(judge.get("task_schema", REVIEW_TASK_SCHEMA)),
                                                  "call": "judge",
                                                  "writes_evaluated": "no",
                                                  "call_name": f"{workflow.task_name}-{workflow.attempt}-judge-{judge['area']}",
                                                  "task": judge["task"],
                                                  "task_name": workflow.task_name,
                                                  "area": judge["area"]},
                                       human_description=f"Judge {judge['area']} of attempt {workflow.attempt}")
        # The wait row: the final judge runs after every judge's evaluation order.
        workflow.unset_parallel()
    if judges or check_names:
        review.update(task=workflow.final_judge_task, task_name=workflow.task_name,
                      judge_areas=json.dumps([judge["area"] for judge in judges]))
        if any(check["workflow"] in APP_CHECKS for check in checks):
            review["task"] += APP_CHECK_RULE

    if reviewed:
        workflow.agent_call.insert(display=True,
                                   arguments={**review, **attempt,
                                              "call": "review",
                                              "writes_evaluated": "no",
                                              "call_name": f"{workflow.task_name}-{workflow.attempt}-review"},
                                   human_description=f"{'Final judge' if judges else 'Review'} of attempt {workflow.attempt}")

    # Before the ask order: when that order ends the task, nothing after it in the attempt runs.
    workflow.record.run(display=True, timeout=120, retries=2, **attempt,
                        human_description=f"Record what attempt {workflow.attempt} did", env_vars={
           "AI_GROUP": workflow.attempt_group_id,
           "AI_ENTRY_PATH": json.dumps(["iterations", workflow.task_name, workflow.attempt, "turn"]),
       })

    ask = {**attempt, "interactive": workflow.interactive, "answer_wait_seconds": workflow.answer_wait_seconds}
    if reviewed:
        ask["threshold"] = workflow.threshold
    workflow.agent_ask.insert(display=True,
                              arguments=ask,
                              human_description=f"Decide attempt {workflow.attempt}")

    return workflow.get_results()
