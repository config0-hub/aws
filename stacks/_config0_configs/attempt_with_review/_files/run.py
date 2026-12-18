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


# The six app workflows use these checks. The ask order needs a finding to compose the next brief.
APP_CHECKS = ("config0-hub:::aws::check_app_code", "config0-hub:::aws::check_browser")
APP_CHECK_RULE = (
    "\nScore 0 for any failed or unverified required check. Give each verified failure its own finding "
    "with the defect to repair. Name the verification problem for each unverified check. For a head "
    "mismatch use the mismatch summary. If verification alone is missing, give one finding explaining "
    "why this is not an app defect and needs no app change."
)


def _insert_checks(stack, attempt, checks):
    """Only declared substacks can be selected: scan locks each literal address."""
    if not isinstance(checks, list):
        raise ValueError("checks must be a JSON list of check stacks")
    if not checks:
        return []
    children = {entry["asset"]: getattr(stack, label)
                for label, entry in stack.get_substack_catalogue().items()
                if label not in ("agent_call", "agent_ask")}
    names = []
    build = "config0-hub:::aws::check_build"
    # The build settles before even a browser check can submit a model call.
    for check in sorted(checks, key=lambda item: not isinstance(item, dict) or item.get("stack") != build):
        if not isinstance(check, dict) or check.keys() - {"check_name", "stack", "arguments"}:
            raise ValueError("each check takes check_name, stack and optional arguments")
        name = check.get("check_name")
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError(f"check_name must be a unique non-empty string: {name!r}")
        names.append(name)
        child = check.get("stack")
        if not isinstance(child, str) or child not in children:
            raise ValueError(f"check {name!r}: {child!r} is not a declared check stack")
        arguments = check.get("arguments", {})
        if not isinstance(arguments, dict) or arguments.keys() & {*attempt, "task_name", "check_name"}:
            raise ValueError(f"check {name!r}: arguments must be an object without attempt, task or check identity")
        if child == build:
            arguments = {**arguments, "repository_url": stack.repository_url,
                         "repository_credential_set_name": stack.repository_credential_set_name}
        children[child].insert(display=True,
                               arguments={**arguments, **attempt, "task_name": stack.task_name, "check_name": name},
                               human_description=f"Check {name} of attempt {stack.attempt}")
    return names


def run(stackargs):
    """Layer 2, one attempt with review (provisional, design J): work, review, ask.

    The body runs when this stack's exec order fires, at the attempt's turn,
    and inserts substacks, each behind the previous one and its
    subtree:

    1. agent_call with call work, writes_evaluated no: the work's submit
       order and its evaluation, which records the outcome and exits 0;
    2. agent_call with call review, when review_key_set_name names the
       reviewing model's key: a second model reads the work's diff against
       the brief and returns a score and findings; failed work makes this
       insert run empty;
    3. agent_ask: closes the attempt, composes brief n+1, or parks for the
       person. threshold rides it only when a review is composed.

    With no review model named the attempt is the work call and the ask
    order, three orders of work; with one, five (design J1).

    Each named check runs after work and before the parallel anchor. It
    writes one result at checks / task_name / attempt / check_name.
    With judges (the ai-judging-loop design), the review is replaced by:

    2a. one agent_call with call judge per judge, under one parallel
        anchor, so they run together; each judge's evaluation order writes
        its verdict to the run store;
    2b. the wait row, over every earlier row of this attempt;
    2c. the final judge, agent_call with call review and final_judge_task,
        which reads the verdicts when its body runs after the wait row.

    With judges or final_judge_task, the stack that creates the attempt group
    must call stack.run_store.set(["work_task", task_name], public_task)
    before inserting attempt_with_review. Save the original request without
    private builder instructions. ai_task does this for you.
    """

    stack = newStack(stackargs)

    # The attempt_groups row's _id and this attempt's number.
    stack.parse.add_required(key="attempt_group_id",
                             types="str")

    stack.parse.add_required(key="attempt",
                             types="int")

    # The task's name: each call's agent_result row is named after it.
    stack.parse.add_required(key="task_name",
                             types="str")

    # The work call, as agent_call takes it.
    stack.parse.add_required(key="task_schema",
                             types="str")

    stack.parse.add_optional(key="acceptance_schema",
                             types="str")

    stack.parse.add_optional(key="adapter",
                             default="claude",
                             choices=["claude", "pi"],
                             types="str")

    stack.parse.add_optional(key="model",
                             types="str")

    stack.parse.add_required(key="key_set_name",
                             types="str")

    stack.parse.add_required(key="repository_url",
                             types="str")

    # Empty, the daemon clones the repository's default branch.
    stack.parse.add_optional(key="branch",
                             default="",
                             types="str")

    stack.parse.add_optional(key="repository_credential_set_name",
                             types="str")

    stack.parse.add_required(key="max_turns",
                             types="int")

    stack.parse.add_required(key="max_budget_usd",
                             types="float")

    stack.parse.add_optional(key="hostname",
                             types="str")

    stack.parse.add_optional(key="server_labels",
                             types="str")

    stack.parse.add_optional(key="server_id",
                             types="str")

    stack.parse.add_required(key="artifact_prefix",
                             types="str")

    stack.parse.add_optional(key="phase2complete_timeout",
                             default=1200,
                             types="int")

    # The reviewing model and its own key. Unset key: no review.
    stack.parse.add_optional(key="review_adapter",
                             default="claude",
                             choices=["claude", "pi"],
                             types="str")

    stack.parse.add_optional(key="review_model",
                             types="str")

    stack.parse.add_optional(key="review_max_budget_usd",
                             types="float")

    stack.parse.add_optional(key="review_key_set_name",
                             types="str")

    # Unset: REVIEW_TASK_SCHEMA, an integer score 0 to 10 and findings.
    stack.parse.add_optional(key="review_task_schema",
                             types="str")

    # The ask order's arguments.
    stack.parse.add_optional(key="threshold",
                             default=7,
                             types="int")

    stack.parse.add_optional(key="interactive",
                             default="no",
                             choices=["yes", "no"],
                             types="str")

    stack.parse.add_optional(key="answer_wait_seconds",
                             default=28800,
                             types="int")

    stack.parse.add_optional(key="checks",
                             types="str")

    # The author's judges, a JSON list of {"area", "task"} objects with an
    # optional "task_schema" object; ai_task checks it. Unset: no judges.
    stack.parse.add_optional(key="judges",
                             types="str")

    # The final judge's prompt, the author's; it sets the pass rules.
    stack.parse.add_optional(key="final_judge_task",
                             types="str")

    stack.add_substack("config0-hub:::aws::agent_call")
    stack.add_substack("config0-hub:::aws::agent_ask")
    # Declare each selectable check here so scan can pin its version.
    stack.add_substack("config0-hub:::aws::check_attempt_change")
    stack.add_substack("config0-hub:::aws::check_app_code")
    stack.add_substack("config0-hub:::aws::zeeter_check")
    stack.add_substack("config0-hub:::aws::check_browser")
    stack.add_substack("config0-hub:::aws::check_build")

    stack.init_variables()
    stack.init_substacks()

    judges = json.loads(stack.judges) if stack.get_attr("judges") else []
    if judges or stack.get_attr("final_judge_task"):
        path = ["work_task", stack.task_name]
        if not stack.run_store.get(path):
            raise ValueError(
                f"In the stack that creates the attempt group, call stack.run_store.set({json.dumps(path)}, public_task) "
                "before inserting attempt_with_review. Save the original request without private builder instructions."
            )

    attempt = {"attempt_group_id": stack.attempt_group_id, "attempt": stack.attempt}

    work = {key: stack.get_attr(key) for key in CALL_ARGUMENTS if stack.get_attr(key) is not None}
    stack.agent_call.insert(display=True,
                            arguments={**work, **attempt,
                                       "call": "work",
                                       # Strings: a bare YAML yes would arrive as a boolean.
                                       "writes_evaluated": "no",
                                       "call_name": f"{stack.task_name}-{stack.attempt}"},
                            human_description=f"Work of attempt {stack.attempt}")

    checks = json.loads(stack.checks) if stack.get_attr("checks") else []
    check_names = _insert_checks(stack, attempt, checks)
    if (check_names or judges) and not (stack.get_attr("review_key_set_name") and stack.get_attr("final_judge_task")):
        raise ValueError("checks and judges need review_key_set_name and final_judge_task")

    reviewed = bool(stack.get_attr("review_key_set_name"))
    if reviewed:
        review = {key: stack.get_attr(key) for key in SHARED_ARGUMENTS if stack.get_attr(key) is not None}
        review.update(adapter=stack.review_adapter,
                      key_set_name=stack.review_key_set_name,
                      task_schema=stack.get_attr("review_task_schema") or json.dumps(REVIEW_TASK_SCHEMA))
        if stack.get_attr("review_model"):
            review["model"] = stack.review_model
        if stack.get_attr("review_max_budget_usd") is not None:
            review["max_budget_usd"] = stack.review_max_budget_usd

    if check_names:
        review["check_names"] = json.dumps(check_names)
    if judges:
        # The judges wait for the anchor alone, so they start together. The
        # anchor and the wait row are this attempt's orders too.
        stack.set_parallel(attempt_group_id=stack.attempt_group_id, attempt=stack.attempt)
        for judge in judges:
            stack.agent_call.insert(display=True,
                                    arguments={**review, **attempt,
                                               "task_schema": json.dumps(judge.get("task_schema", REVIEW_TASK_SCHEMA)),
                                               "call": "judge",
                                               "writes_evaluated": "no",
                                               "call_name": f"{stack.task_name}-{stack.attempt}-judge-{judge['area']}",
                                               "task": judge["task"],
                                               "task_name": stack.task_name,
                                               "area": judge["area"]},
                                    human_description=f"Judge {judge['area']} of attempt {stack.attempt}")
        # The wait row: the final judge runs after every judge's evaluation order.
        stack.unset_parallel()
    if judges or check_names:
        review.update(task=stack.final_judge_task, task_name=stack.task_name,
                      judge_areas=json.dumps([judge["area"] for judge in judges]))
        if any(check["stack"] in APP_CHECKS for check in checks):
            review["task"] += APP_CHECK_RULE

    if reviewed:
        stack.agent_call.insert(display=True,
                                arguments={**review, **attempt,
                                           "call": "review",
                                           "writes_evaluated": "no",
                                           "call_name": f"{stack.task_name}-{stack.attempt}-review"},
                                human_description=f"{'Final judge' if judges else 'Review'} of attempt {stack.attempt}")

    ask = {**attempt, "interactive": stack.interactive, "answer_wait_seconds": stack.answer_wait_seconds}
    if reviewed:
        ask["threshold"] = stack.threshold
    stack.agent_ask.insert(display=True,
                           arguments=ask,
                           human_description=f"Decide attempt {stack.attempt}")

    return stack.get_results()
