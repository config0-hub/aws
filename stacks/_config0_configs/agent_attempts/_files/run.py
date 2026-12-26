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

# The call arguments this composition hands agent_call unchanged.
CALL_ARGUMENTS = (
    "task_schema", "acceptance_schema", "adapter", "model", "key_set_name",
    "repository_url", "branch", "repository_credential_set_name",
    "max_turns", "max_budget_usd", "hostname", "server_labels", "server_id",
    "artifact_prefix", "phase2complete_timeout",
)


# The model key sets each adapter takes, named for the tool's variable: the
# runner daemon's brief refuses any other pair (config0_agent_runner brief.py).
ADAPTER_KEY_SETS = {
    "claude": ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"),
    "pi": ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"),
}


def _check_call(stack):
    """Refuse at emission what the daemon would refuse after the brief is written.

    The daemon deletes a brief it cannot read and the order then waits out
    its deadline, so a typo fails here, before the attempt group or any
    order exists. Returns the parsed task schema.
    """
    task_schema = json.loads(stack.task_schema)
    if not isinstance(task_schema, dict):
        raise ValueError("task_schema must be a JSON object, a JSON Schema")
    validator_for(task_schema).check_schema(task_schema)
    if stack.key_set_name not in ADAPTER_KEY_SETS[stack.adapter]:
        raise ValueError(
            f"{stack.adapter} takes the key set {' or '.join(ADAPTER_KEY_SETS[stack.adapter])}, "
            f"not {stack.key_set_name!r}"
        )
    if not stack.repository_url.startswith("https://"):
        raise ValueError(f"repository_url must be an https:// URL: {stack.repository_url!r}")
    if not stack.repository_credential_set_name:
        raise ValueError("repository_credential_set_name is empty: each attempt's commit is pushed, "
                         "so the repository needs a token that can write")
    if stack.max_turns < 1 or stack.max_budget_usd <= 0:
        raise ValueError("max_turns must be at least 1 and max_budget_usd above 0")
    if not stack.artifact_prefix.startswith("s3://") or len(stack.artifact_prefix) <= len("s3://"):
        raise ValueError(f"artifact_prefix must be s3://<bucket>/<prefix>: {stack.artifact_prefix!r}")
    return task_schema


def run(stackargs):
    """One task's bounded attempts, unrolled at emission (design §2a, I1, J4).

    1. Creates the run's attempt_groups row for the task, create-only:
       queued, attempt 1, max_attempts, the task text as brief 1 and the
       attempt branch's name; attempt n+1 starts from attempt n's commit on
       that branch. Its _id is an md5 over the run id and task_name, so a
       re-run of this order finds the row and gets it back unchanged.
    2. Inserts agent_call once per attempt, max_attempts insert rows chained
       by dependency, each with attempt_group_id and its attempt. An insert
       mints its attempt's orders only at its turn, after the previous
       attempt's evaluation order completed. When an evaluation order writes
       the row evaluated, the run publisher cancels the inserts still
       queued and closes the row.
    3. With result_selector, inserts empty_stack as the next deterministic
       order, after the last attempt insert and its subtree. Its description
       is the selector::: on the row named by result_selector, a selector in
       config0.yaml whose match sets filter.resource_type attempt_group and
       keys.name the task name; it is resolved when that order fires, so it
       reads the winning attempt's result_ref. A group that ends failed
       fails the job, and this order never runs. Without result_selector
       the stack ends at the last attempt: a stack inserted after this one
       reads the row itself, as scan_agent_work does.

    Author warning: max_attempts times (phase2complete_timeout plus one
    evaluation pass of at most 600 s) and every later order must fit inside
    the run's run_timeout; a longer value is the author's mistake.
    """

    stack = newStack(stackargs)
    stack.archive.run_timeout = 7200

    # The attempt_groups row's name, unique in the run: its _id is an md5
    # over the run id and this name.
    stack.parse.add_required(key="task_name",
                             types="str")

    # Brief 1, the first attempt's task text.
    stack.parse.add_required(key="task",
                             types="str")

    stack.parse.add_optional(key="max_attempts",
                             default=3,
                             types="int")

    # The name of the config0.yaml selector on this task's row. Optional:
    # without it no empty_stack order reads the result.
    stack.parse.add_optional(key="result_selector",
                             types="str")

    # The call, as agent_call takes it.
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

    # The repository token's input variable set. The daemon pushes each
    # attempt's commit to the attempt branch, so the token must write.
    stack.parse.add_required(key="repository_credential_set_name",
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

    # P per attempt, short enough by default that three attempts, the
    # server and its removal fit this stack's run_timeout.
    stack.parse.add_optional(key="phase2complete_timeout",
                             default=1200,
                             types="int")

    stack.add_substack("config0-hub:::aws::agent_call")
    stack.add_substack("config0-hub:::config0_core::empty_stack")

    stack.init_variables()
    stack.init_substacks()

    named = [key for key in ("hostname", "server_labels", "server_id") if stack.get_attr(key)]
    if len(named) != 1:
        raise ValueError(f"name the server one way: hostname, server_labels or server_id; got {named}")

    _check_call(stack)

    group = stack.create_attempt_group(task=stack.task_name,
                                       max_attempts=stack.max_attempts,
                                       brief=stack.task)

    call_arguments = {key: stack.get_attr(key) for key in CALL_ARGUMENTS
                      if stack.get_attr(key) is not None}

    for attempt in range(1, stack.max_attempts + 1):
        stack.agent_call.insert(display=True,
                                arguments={
                                    **call_arguments,
                                    "attempt_group_id": group["_id"],
                                    "attempt": attempt,
                                    "call": "work",
                                    # One agent_result row per attempt.
                                    "call_name": f"{stack.task_name}-{attempt}",
                                },
                                human_description=f'Attempt {attempt} of "{stack.task_name}"')

    if not stack.get_attr("result_selector"):
        return stack.get_results()

    # The next deterministic order: no attempt fields, so the sweep never
    # cancels it; it depends on the last attempt insert and its subtree.
    stack.empty_stack.insert(display=True,
                             arguments={"description": f"selector:::{stack.result_selector}::result_ref"},
                             human_description=f'Read the result of "{stack.task_name}"')

    return stack.get_results()
