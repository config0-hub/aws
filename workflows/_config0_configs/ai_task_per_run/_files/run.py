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

# The arguments this composition hands ai_task unchanged.
TASK_ARGUMENTS = (
    "task_name", "task", "max_attempts", "result_selector",
    "task_schema", "acceptance_schema", "adapter", "model", "key_set_name",
    "repository_url", "branch", "repository_credential_set_name",
    "max_turns", "max_budget_usd", "artifact_prefix", "phase2complete_timeout",
    "review_adapter", "review_model", "review_key_set_name", "review_task_schema", "review_max_budget_usd",
    "threshold", "interactive", "answer_wait_seconds",
    "checks", "judges", "final_judge_task",
)


# The model key sets each adapter takes, named for the tool's variable: the
# runner daemon's brief refuses any other pair (config0_agent_runner brief.py).
ADAPTER_KEY_SETS = {
    "claude": ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"),
    "pi": ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"),
}


def _per_run_hostname(run_id):
    """Per-run server hostname: ai- plus the run id with underscores as hyphens."""
    return f"ai-{run_id.replace('_', '-')}"


# What a review call's task result must carry (design J2).
REVIEW_RESULT_KEYS = ("score", "findings")


# Workflows share no code: JUDGE_KEYS, JUDGE_OPTIONAL_KEYS and _check_judges mirror
# ai_task/_files/run.py, so the per-run server is never created for judges
# ai_task refuses. Change both together. One judge: the keys it must carry and the one it may.
JUDGE_KEYS = {"area", "task"}
JUDGE_OPTIONAL_KEYS = {"task_schema"}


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
    """Refuse at emission what the daemon or a later body would refuse, before the server exists."""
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
    """One AI task (layer 3, ai_task) on a server that lives for this run only (provisional).

    1. agent_server creates the server ai-<run id>, its queue and its role,
       with lifetime per_run and exactly the grants of the submit orders: the
       artifact prefix and the named sets of the work's model key, the
       review's model key and the repository credential.
    2. A wait: the submit orders need the server row, written when its order
       finalizes.
    3. ai_task runs the task's attempts on that server: its attempt_groups
       row, one attempt_with_review insert per attempt (work, review, ask),
       then the next deterministic order.
    4. A wait over the task's subtree, then delete_resource removes the
       server row's resources, must_exists. A task whose attempts all failed,
       or whose ask timed out, fails the job, so the removal never runs and
       the server, its queue and its role stay for the user.

    Author warning: answer_wait_seconds defaults to 8 h. For each attempt,
    the work's and the review's phase2complete_timeout, two evaluation
    passes of at most 600 s, answer_wait_seconds when interactive is yes,
    and the ask order's two passes; max_attempts times that, plus the server,
    the next order and the removal, must fit inside the run's run_timeout
    (at most 86400 s). No clock is ever extended; a longer value is the
    author's mistake.
    """

    workflow = newWorkflow(workflowargs)
    # The cap: the 8 h answer wait alone exceeds a smaller number.
    workflow.archive.run_timeout = 86400

    # The server: where it runs and what it may write.
    workflow.parse.add_required(key="subnet_id",
                                types="str")

    # On: a public address and no NAT egress check, as agent_server takes it.
    workflow.parse.add_optional(key="public_subnet",
                                default="false",
                                types="bool")

    workflow.parse.add_required(key="aws_default_region",
                                types="str")

    workflow.parse.add_optional(key="instance_type",
                                types="str")

    # The task, as ai_task takes it: the attempt_groups row's name, brief 1
    # and the name of the config0.yaml selector on the row.
    workflow.parse.add_required(key="task_name",
                                types="str")

    workflow.parse.add_required(key="task",
                                types="str")

    workflow.parse.add_optional(key="max_attempts",
                                default=3,
                                types="int")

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

    # The same JSON list of check workflows as ai_task.
    # Each check's "workflow" must be one that attempt_with_review declares with add_subworkflow.
    workflow.parse.add_optional(key="checks",
                                types="str")

    # The author's judges, a JSON list of {"area", "task"} objects with an
    # optional "task_schema" object; ai_task checks it. Unset: no judges.
    workflow.parse.add_optional(key="judges",
                                types="str")

    # The final judge's prompt, required with judges; it sets the pass rules.
    workflow.parse.add_optional(key="final_judge_task",
                                types="str")

    workflow.add_subworkflow("config0-hub:::aws::agent_server")
    workflow.add_subworkflow("config0-hub:::aws::ai_task")
    workflow.add_subworkflow("config0-hub:::config0_core::delete_resource")

    workflow.init_variables()
    workflow.init_subworkflows()

    # ai_task's own checks, before the server exists (ai_task repeats them).
    _check_calls(workflow)

    hostname = _per_run_hostname(workflow.run_id)
    # agent_server names the instance role agent-server-<hostname>, and IAM caps
    # a role name at 64 characters: refused here, before the server, not in Terraform.
    role_name = f"agent-server-{hostname}"
    if len(role_name) > 64:
        raise ValueError(f"the per-run server's role name {role_name} is {len(role_name)} characters; "
                         "IAM allows at most 64, so the run id may be at most 48")

    # The exact named reads of the work and review submit orders, nothing wider.
    key_set_names = [workflow.key_set_name, workflow.repository_credential_set_name]
    if workflow.get_attr("review_key_set_name"):
        key_set_names.append(workflow.review_key_set_name)

    server_arguments = {
        # agent_server is a Class Helper: run its server job alone, as
        # saas-api's per-job expansion would, never its notifiers.
        "jobs": ["server"],
        "hostname": hostname,
        "subnet_id": workflow.subnet_id,
        "public_subnet": workflow.public_subnet,
        "aws_default_region": workflow.aws_default_region,
        "artifact_prefix": workflow.artifact_prefix,
        "key_set_names": ",".join(dict.fromkeys(key_set_names)),
        "lifetime": "per_run",
    }
    if workflow.get_attr("instance_type"):
        server_arguments["instance_type"] = workflow.instance_type

    workflow.agent_server.insert(display=True,
                                 arguments=server_arguments,
                                 human_description=f"Create the per-run agent server {hostname}")

    # The submit orders need the server row, written when its order finalizes.
    workflow.wait_all()

    task_arguments = {key: workflow.get_attr(key) for key in TASK_ARGUMENTS
                      if workflow.get_attr(key) is not None}
    task_arguments["hostname"] = hostname
    # A check on this run's server needs its hostname and artifact prefix,
    # which the author cannot know before the run. An author's own value wins.
    if workflow.get_attr("checks"):
        checks = json.loads(workflow.checks)
        for check in checks if isinstance(checks, list) else ():
            if isinstance(check, dict) and isinstance(check.get("arguments", {}), dict):
                check["arguments"] = {"hostname": hostname,
                                      "artifact_prefix": workflow.artifact_prefix,
                                      **check.get("arguments", {})}
        task_arguments["checks"] = json.dumps(checks)

    workflow.ai_task.insert(display=True,
                            arguments=task_arguments,
                            human_description=f'The AI task "{workflow.task_name}" on {hostname}')

    # The removal waits on the task's subtree: every attempt and the next order.
    workflow.wait_all()

    workflow.delete_resource.insert(display=True,
                                    arguments={"resource_type": "server",
                                               "hostname": hostname,
                                               "must_exists": "true"},
                                    human_description=f"Remove the per-run agent server {hostname}")

    return workflow.get_results()
