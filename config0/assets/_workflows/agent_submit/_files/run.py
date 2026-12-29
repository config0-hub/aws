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

# Every value the submit order's fire pass reads from its inputted values
# (config0_cli handlers/agent_submit.py), copied from the workflow arguments.
SUBMIT_KEYS = (
    "call_name", "task", "dialogue", "adapter", "model", "key_set_name",
    "repository_url", "branch", "repository_credential_set_name",
    "max_turns", "max_budget_usd", "hostname", "server_id",
    "artifact_prefix", "phase2complete_timeout",
)


# The model key sets each adapter takes, named for the tool's variable: the
# runner daemon's brief refuses any other pair (config0_agent_runner brief.py).
ADAPTER_KEY_SETS = {
    "claude": ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"),
    "pi": ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"),
    "t3": ("OPENAI_API_KEY",),
}


def _check_call(workflow):
    """Refuse at emission what the daemon would refuse after the brief is written.

    The daemon deletes a brief it cannot read and the order then waits out
    its deadline, so a typo fails here, before any order or server exists.
    Returns the parsed task schema.
    """
    task_schema = json.loads(workflow.task_schema)
    if not isinstance(task_schema, dict):
        raise ValueError("task_schema must be a JSON object, a JSON Schema")
    validator_for(task_schema).check_schema(task_schema)
    if workflow.key_set_name not in ADAPTER_KEY_SETS[workflow.adapter]:
        raise ValueError(
            f"{workflow.adapter} takes the key set {' or '.join(ADAPTER_KEY_SETS[workflow.adapter])}, "
            f"not {workflow.key_set_name!r}"
        )
    if workflow.adapter == "t3" and (workflow.get_attr("dialogue") or not workflow.get_attr("model")):
        raise ValueError("t3 requires an explicit Pi model and uses native questions with dialogue off")
    if not workflow.repository_url.startswith("https://"):
        raise ValueError(f"repository_url must be an https:// URL: {workflow.repository_url!r}")
    if workflow.max_turns < 1 or workflow.max_budget_usd <= 0:
        raise ValueError("max_turns must be at least 1 and max_budget_usd above 0")
    if not workflow.artifact_prefix.startswith("s3://") or len(workflow.artifact_prefix) <= len("s3://"):
        raise ValueError(f"artifact_prefix must be s3://<bucket>/<prefix>: {workflow.artifact_prefix!r}")
    return task_schema


def run(workflowargs):
    """Emit one submit order: one brief to one agent server, then park until its result.

    The order has the role agent/server/submit and runs two passes. The fire
    pass resolves the server, fixes the deadline at now plus
    phase2complete_timeout, writes the brief and sends one message to the
    server's queue. The finalize pass records one agent_result row named
    call_name, carrying run_id and the labels. The row is global: a later
    order, a later run_definition or a later run reads it with a selector::: whose
    match sets filter.resource_type agent_result and the labels or keys.name
    the call name, and adds run_id when it must be this run's row.

    Author warning: phase2complete_timeout and every later order must fit
    inside the run's run_timeout; a longer value is the author's mistake.
    """

    workflow = newWorkflow(workflowargs)
    workflow.archive.run_timeout = 7200

    # The row's name: once per run. A second submit order with the same call
    # name in one run fails at its finalize pass.
    workflow.parse.add_required(key="call_name",
                                types="str")

    # The task text and the JSON Schema its result must match.
    workflow.parse.add_required(key="task",
                                types="str")

    workflow.parse.add_required(key="task_schema",
                                types="str")

    # A server created with a dialogue capable runner can ask for replies.
    # Waiting for a reply counts against the original work deadline.
    workflow.parse.add_optional(key="dialogue",
                                types="bool")

    workflow.parse.add_optional(key="adapter",
                                default="claude",
                                choices=["claude", "pi", "t3"],
                                types="str")

    workflow.parse.add_optional(key="model",
                                types="str")

    # The model key's input variable set, named for the tool's variable
    # (ANTHROPIC_API_KEY, CLAUDE_CODE_OAUTH_TOKEN or OPENAI_API_KEY). The
    # server must have been granted it by name.
    workflow.parse.add_required(key="key_set_name",
                                types="str")

    # What the daemon clones: the branch head at clone time, never a commit.
    workflow.parse.add_required(key="repository_url",
                                types="str")

    # Empty, the brief carries it empty and the daemon clones the
    # repository's default branch.
    workflow.parse.add_optional(key="branch",
                                default="",
                                types="str")

    # The read credential's input variable set, for a private repository.
    workflow.parse.add_optional(key="repository_credential_set_name",
                                types="str")

    # Bounds: turns per agent process and the measured-spend cap of the order.
    workflow.parse.add_required(key="max_turns",
                                types="int")

    workflow.parse.add_required(key="max_budget_usd",
                                types="float")

    # The server, named one way: its hostname, its labels as a JSON object,
    # or its row id. A selector::: in config0.yaml can fill hostname or
    # server_id. An instance id is never an argument.
    workflow.parse.add_optional(key="hostname",
                                types="str")

    workflow.parse.add_optional(key="server_labels",
                                types="str")

    workflow.parse.add_optional(key="server_id",
                                types="str")

    # The result row's labels, a JSON object of label names to values: a
    # reader matches the agent_result row by them.
    workflow.parse.add_optional(key="labels",
                                types="str")

    # The customer's s3:// prefix the order's brief and artifacts go under,
    # inside the server's artifact_prefix grant.
    workflow.parse.add_required(key="artifact_prefix",
                                types="str")

    # P, the park: the work deadline is the fire pass plus P. The fire pass
    # itself keeps the order's short timeout of 900 s.
    workflow.parse.add_optional(key="phase2complete_timeout",
                                default=3600,
                                types="int")

    workflow.init_variables()

    named = [key for key in ("hostname", "server_labels", "server_id") if workflow.get_attr(key)]
    if len(named) != 1:
        raise ValueError(f"name the server one way: hostname, server_labels or server_id; got {named}")

    task_schema = _check_call(workflow)

    overide_values = {key: workflow.get_attr(key) for key in SUBMIT_KEYS if workflow.get_attr(key) is not None}
    overide_values["task_schema"] = task_schema
    limits = (f"You have {workflow.max_turns} turns and {workflow.max_budget_usd:g} USD. Return before either limit."
              if workflow.adapter == "claude" else f"You have {workflow.max_budget_usd:g} USD. Return before the spending limit.")
    overide_values["task"] = f"{limits}\n\n{workflow.task}"
    if workflow.get_attr("server_labels"):
        server_labels = json.loads(workflow.server_labels)
        if not isinstance(server_labels, dict):
            raise ValueError("server_labels must be a JSON object of label names to values")
        overide_values["server_labels"] = server_labels
    if workflow.get_attr("labels"):
        labels = json.loads(workflow.labels)
        if not isinstance(labels, dict):
            raise ValueError("labels must be a JSON object of label names to values")
        overide_values["labels"] = labels

    workflow.add_agent_submit_order(arguments=overide_values,
                                    human_description=f'Submit "{workflow.call_name}" to an agent server')

    return workflow.get_results()
