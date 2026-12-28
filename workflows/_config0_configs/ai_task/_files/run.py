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

from jsonschema.validators import validator_for

# The arguments this composition hands attempt_with_review unchanged.
ATTEMPT_ARGUMENTS = (
    "task_schema", "acceptance_schema", "adapter", "model", "key_set_name",
    "repository_url", "branch", "repository_credential_set_name",
    "max_turns", "max_budget_usd", "hostname", "server_labels", "server_id",
    "artifact_prefix", "phase2complete_timeout",
    "review_adapter", "review_model", "review_key_set_name", "review_task_schema", "review_max_budget_usd",
    "threshold", "interactive", "answer_wait_seconds",
    "checks", "judges", "final_judge_task",
)

# One judge: the keys it must carry and the one it may.
JUDGE_KEYS = {"area", "task"}
JUDGE_OPTIONAL_KEYS = {"task_schema"}


# The model key sets each adapter takes, named for the tool's variable: the
# runner daemon's brief refuses any other pair (config0_agent_runner brief.py).
ADAPTER_KEY_SETS = {
    "claude": ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"),
    "pi": ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"),
}

# What a review call's task result must carry (design J2).
REVIEW_RESULT_KEYS = ("score", "findings")


def _check_judges(workflow):
    """The judges list: one object per judge, each area unique; and the final judge that decides."""
    if not workflow.get_attr("judges"):
        if workflow.get_attr("final_judge_task") and not (
                workflow.get_attr("checks") and json.loads(workflow.checks) and workflow.get_attr("review_key_set_name")):
            raise ValueError("final_judge_task without judges needs checks and review_key_set_name")
        return
    judges = json.loads(workflow.judges)
    if not isinstance(judges, list) or not judges:
        raise ValueError("judges must be a non-empty JSON list of judge objects")
    areas = []
    for judge in judges:
        if not isinstance(judge, dict):
            raise ValueError(f"each judge must be a JSON object: {judge!r}")
        missing = JUDGE_KEYS - judge.keys()
        unknown = judge.keys() - JUDGE_KEYS - JUDGE_OPTIONAL_KEYS
        if missing or unknown:
            raise ValueError(f"judge {judge.get('area')!r}: missing {sorted(missing)}, unknown {sorted(unknown)}")
        if not all(isinstance(judge[key], str) and judge[key] for key in JUDGE_KEYS):
            raise ValueError(f"judge {judge.get('area')!r}: area and task must be non-empty strings")
        if "task_schema" in judge:
            if not isinstance(judge["task_schema"], dict):
                raise ValueError(f"judge {judge['area']!r}: task_schema must be a JSON object, a JSON Schema")
            validator_for(judge["task_schema"]).check_schema(judge["task_schema"])
        areas.append(judge["area"])
    if len(set(areas)) != len(areas):
        raise ValueError(f"judge areas must be unique in the task: {areas}")
    if not workflow.get_attr("review_key_set_name") or not workflow.get_attr("final_judge_task"):
        raise ValueError("judges need review_key_set_name and final_judge_task: the final judge decides the attempt")


def _check_calls(workflow):
    """Refuse at emission what the daemon or a later body would refuse, before the group exists."""
    task_schema = json.loads(workflow.task_schema)
    if not isinstance(task_schema, dict):
        raise ValueError("task_schema must be a JSON object, a JSON Schema")
    validator_for(task_schema).check_schema(task_schema)
    if workflow.get_attr("acceptance_schema"):
        acceptance = json.loads(workflow.acceptance_schema)
        if not isinstance(acceptance, (dict, bool)):
            raise ValueError("acceptance_schema must be a JSON Schema")
        validator_for(acceptance).check_schema(acceptance)
    calls = [(workflow.adapter, workflow.key_set_name)]
    if workflow.get_attr("review_key_set_name"):
        budget = workflow.get_attr("review_max_budget_usd")
        if budget is not None and budget <= 0:
            raise ValueError("review_max_budget_usd must be above 0")
        calls.append((workflow.review_adapter, workflow.review_key_set_name))
        if workflow.get_attr("review_task_schema"):
            review_schema = json.loads(workflow.review_task_schema)
            missing = [key for key in REVIEW_RESULT_KEYS
                       if not isinstance(review_schema, dict) or key not in review_schema.get("required", [])]
            if missing:
                raise ValueError(f"review_task_schema must require {list(REVIEW_RESULT_KEYS)}; missing {missing}")
            validator_for(review_schema).check_schema(review_schema)
    for adapter, key_set_name in calls:
        if key_set_name not in ADAPTER_KEY_SETS[adapter]:
            raise ValueError(
                f"{adapter} takes the key set {' or '.join(ADAPTER_KEY_SETS[adapter])}, not {key_set_name!r}"
            )
    if not workflow.repository_url.startswith("https://"):
        raise ValueError(f"repository_url must be an https:// URL: {workflow.repository_url!r}")
    if not workflow.repository_credential_set_name:
        raise ValueError("repository_credential_set_name is empty: each attempt's commit is pushed, "
                         "so the repository needs a token that can write")
    if workflow.max_turns < 1 or workflow.max_budget_usd <= 0:
        raise ValueError("max_turns must be at least 1 and max_budget_usd above 0")
    if not workflow.artifact_prefix.startswith("s3://") or len(workflow.artifact_prefix) <= len("s3://"):
        raise ValueError(f"artifact_prefix must be s3://<bucket>/<prefix>: {workflow.artifact_prefix!r}")
    if not 0 <= workflow.threshold <= 10:
        raise ValueError(f"threshold must be a score from 0 to 10, got {workflow.threshold}")
    if workflow.answer_wait_seconds <= 0:
        raise ValueError(f"answer_wait_seconds must be positive, got {workflow.answer_wait_seconds}")
    if (workflow.get_attr("checks") and json.loads(workflow.checks)
            and not workflow.get_attr("final_judge_task") and not (workflow.get_attr("judges") and json.loads(workflow.judges))):
        raise ValueError("checks require judges to read the results")
    _check_judges(workflow)


def run(workflowargs):
    """Layer 3, the AI task (provisional, design J): one task's bounded attempts with review and ask.

    1. Creates the run's attempt_groups row for the task, create-only:
       queued, attempt 1, max_attempts, the task text as brief 1 and the
       attempt branch's name; attempt n+1 starts from attempt n's commit on
       that branch.
    2. Inserts attempt_with_review once per attempt, max_attempts insert
       rows chained by dependency, each with attempt_group_id and its
       attempt. Each body runs at its attempt's turn and its calls read the
       row's current brief then. When an order writes the row evaluated,
       the run publisher cancels the inserts still queued and closes the
       row.
    3. Inserts empty_stack as the next deterministic order, after the last
       attempt insert and its subtree; its description is the selector:::
       on the row named by result_selector, resolved when it fires.

    With judges, each attempt runs the author's judges side by side under
    one parallel anchor after the work, then a wait row, then the final
    judge (a review call with final_judge_task) in place of the review.
    Each judge reviews with the review model and key.

    The task keeps its original text and a list of what each attempt did,
    and the next attempt gets both: see attempt_with_review.

    Rows per attempt: twelve with no review model named, eighteen with one,
    fourteen when failed work makes the review run empty (design J1). One
    more with a plain review after a person's text.

    Author warning: answer_wait_seconds defaults to 8 h. For each attempt,
    the work's and the review's phase2complete_timeout, two evaluation
    passes of at most 600 s, with judges each judge's phase2complete_timeout
    and one more evaluation pass per judge (count every judge: side by side
    they can still queue on one server), answer_wait_seconds when
    interactive is yes, and the ask order's two passes; max_attempts times
    that, plus every
    later order, must fit inside the run's run_timeout (at most 86400 s).
    No clock is ever extended; a longer value is the author's mistake.
    """

    workflow = newWorkflow(workflowargs)
    # The cap: the 8 h answer wait alone exceeds a smaller number.
    workflow.archive.run_timeout = 86400

    # The attempt_groups row's name, unique in the run: its _id is an md5
    # over the run id and this name.
    workflow.parse.add_required(key="task_name",
                                types="str")

    # Brief 1, the first attempt's task text.
    workflow.parse.add_required(key="task",
                                types="str")

    workflow.parse.add_optional(key="max_attempts",
                                default=3,
                                types="int")

    # The name of the config0.yaml selector on this task's row.
    workflow.parse.add_required(key="result_selector",
                                types="str")

    # The work call.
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

    # The repository token's input variable set. The daemon pushes each
    # attempt's commit to the attempt branch, so the token must write.
    workflow.parse.add_required(key="repository_credential_set_name",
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

    # The review call: the reviewing model and its own key. Unset key: no review.
    workflow.parse.add_optional(key="review_adapter",
                                default="claude",
                                choices=["claude", "pi"],
                                types="str")

    workflow.parse.add_optional(key="review_model",
                                types="str")

    # A separate per-call cap for the judges, including the final judge.
    workflow.parse.add_optional(key="review_max_budget_usd",
                                types="float")

    workflow.parse.add_optional(key="review_key_set_name",
                                types="str")

    # Unset: attempt_with_review's schema, an integer score 0 to 10 and findings.
    workflow.parse.add_optional(key="review_task_schema",
                                types="str")

    # The score at or above which an attempt succeeds with no person.
    workflow.parse.add_optional(key="threshold",
                                default=7,
                                types="int")

    # yes: an attempt below the threshold, or failed with attempts left,
    # waits for a person's answer. A failed build check never asks: the next
    # attempt starts by rule, and on the last attempt the run fails.
    # A string: a bare YAML yes is a boolean.
    workflow.parse.add_optional(key="interactive",
                                default="no",
                                choices=["yes", "no"],
                                types="str")

    # How long the ask order waits for the person: 8 h (decided 2026-10-25).
    workflow.parse.add_optional(key="answer_wait_seconds",
                                default=28800,
                                types="int")

    # JSON list of {"check_name", "workflow", optional "arguments"}. Each
    # check runs between work and judging, inside the attempt's clock.
    # Each check's "workflow" must be one that attempt_with_review declares with add_subworkflow.
    workflow.parse.add_optional(key="checks",
                                types="str")

    # The author's judges: a JSON list of {"area": ..., "task": ...} objects,
    # each with an optional "task_schema" object (default: an integer score
    # 0 to 10 and findings). Each judge runs with the review model and key.
    workflow.parse.add_optional(key="judges",
                                types="str")

    # The final judge's prompt, required with judges. The judges' verdicts
    # for the attempt are added to it. With checks alone it is the only judge.
    workflow.parse.add_optional(key="final_judge_task",
                                types="str")

    workflow.add_subworkflow("config0-hub:::aws::attempt_with_review")
    workflow.add_subworkflow("config0-hub:::config0_core::empty_stack")

    workflow.init_variables()
    workflow.init_subworkflows()

    named = [key for key in ("hostname", "server_labels", "server_id") if workflow.get_attr(key)]
    if len(named) != 1:
        raise ValueError(f"name the server one way: hostname, server_labels or server_id; got {named}")

    _check_calls(workflow)

    # The author's request, never rewritten. Every later attempt, judge and reviewer gets it, without the
    # builder's private instructions.
    workflow.run_store.set(["work_task", workflow.task_name], workflow.task)
    brief = workflow.task
    if workflow.get_attr("final_judge_task"):
        private = workflow.run_store.get(["builder_instructions", workflow.task_name])
        if private:
            brief += "\n" + private
    group = workflow.create_attempt_group(task=workflow.task_name,
                                          max_attempts=workflow.max_attempts,
                                          brief=brief)

    attempt_arguments = {key: workflow.get_attr(key) for key in ATTEMPT_ARGUMENTS
                         if workflow.get_attr(key) is not None}

    for attempt in range(1, workflow.max_attempts + 1):
        workflow.attempt_with_review.insert(display=True,
                                            arguments={
                                                **attempt_arguments,
                                                "attempt_group_id": group["_id"],
                                                "attempt": attempt,
                                                "task_name": workflow.task_name,
                                            },
                                            human_description=f'Attempt {attempt} of "{workflow.task_name}"')

    # The next deterministic order: no attempt fields, so the sweep never
    # cancels it; it depends on the last attempt insert and its subtree.
    workflow.empty_stack.insert(display=True,
                                arguments={"description": f"selector:::{workflow.result_selector}::result_ref"},
                                human_description=f'Read the result of "{workflow.task_name}"')

    return workflow.get_results()
