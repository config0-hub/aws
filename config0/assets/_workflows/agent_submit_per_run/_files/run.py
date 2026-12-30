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

# The submit arguments this composition hands agent_submit unchanged.
SUBMIT_ARGUMENTS = (
    "call_name", "task", "task_schema", "adapter", "model", "key_set_name",
    "repository_url", "branch", "repository_credential_set_name",
    "max_turns", "max_budget_usd", "artifact_prefix", "phase2complete_timeout",
    "labels",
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
    if not workflow.repository_url.startswith("https://"):
        raise ValueError(f"repository_url must be an https:// URL: {workflow.repository_url!r}")
    if workflow.max_turns < 1 or workflow.max_budget_usd <= 0:
        raise ValueError("max_turns must be at least 1 and max_budget_usd above 0")
    if not workflow.artifact_prefix.startswith("s3://") or len(workflow.artifact_prefix) <= len("s3://"):
        raise ValueError(f"artifact_prefix must be s3://<bucket>/<prefix>: {workflow.artifact_prefix!r}")
    return task_schema


def run(wf):
    """One agent call on a server that lives for this run only (design A1).

    1. agent_server creates the server ai-<run id>, its queue and its role,
       with lifetime per_run and exactly the grants of the submit order below:
       the artifact prefix and the named sets of the model key and the
       repository credential.
    2. agent_submit hands the brief to that server and parks until its result.
    3. Only after the submit order succeeded, delete_resource removes the
       server row's resources, must_exists: the instance, its queue, its
       security group, its profile and its role, one Terraform state. A failed
       or cancelled call removes nothing: the server, its queue and its role
       stay for the user.

    Author warning: the server, the park and the removal must fit inside the
    run's run_timeout.
    """

    wf.run_timeout = 7200

    # The server: where it runs and what it may write.
    subnet_id = wf.required("subnet_id", types="str")

    # On: a public address and no NAT egress check, as agent_server takes it.
    public_subnet = wf.optional("public_subnet", default="false", types="bool")
    aws_default_region = wf.required("aws_default_region", types="str")
    instance_type = wf.optional("instance_type", types="str")

    # The call, as agent_submit takes it.
    call_name = wf.required("call_name", types="str")
    wf.required("task", types="str")
    wf.required("task_schema", types="str")
    wf.optional("adapter", default="claude", choices=["claude", "pi"], types="str")
    wf.optional("model", types="str")
    key_set_name = wf.required("key_set_name", types="str")
    wf.required("repository_url", types="str")

    # Empty, the daemon clones the repository's default branch.
    wf.optional("branch", default="", types="str")
    repository_credential_set_name = wf.optional("repository_credential_set_name", types="str")
    wf.required("max_turns", types="int")
    wf.required("max_budget_usd", types="float")
    artifact_prefix = wf.required("artifact_prefix", types="str")

    # The result row's labels, a JSON object, as agent_submit takes it.
    wf.optional("labels", types="str")

    # P, short enough by default that the server, the park and the removal
    # fit this workflow's run_timeout.
    wf.optional("phase2complete_timeout", default=1800, types="int")

    wf.add_subworkflow("config0-hub:::aws::agent_server")
    wf.add_subworkflow("config0-hub:::aws::agent_submit")
    wf.add_subworkflow("config0-hub:::config0_core::delete_resource")

    # The call's own checks, before the server exists (agent_submit repeats them).
    _check_call(wf)

    hostname = _per_run_hostname(wf.run_id)
    # agent_server names the instance role agent-server-<hostname>, and IAM caps
    # a role name at 64 characters: refused here, before the server, not in Terraform.
    role_name = f"agent-server-{hostname}"
    if len(role_name) > 64:
        raise ValueError(f"the per-run server's role name {role_name} is {len(role_name)} characters; "
                         "IAM allows at most 64, so the run id may be at most 48")

    # The exact named reads of the submit order, nothing wider.
    key_set_names = [key_set_name]
    if wf.get_attr("repository_credential_set_name"):
        key_set_names.append(repository_credential_set_name)

    server_arguments = {
        # agent_server is a Class Helper: run its server job alone, as
        # saas-api's per-job expansion would, never its notifiers.
        "jobs": ["server"],
        "hostname": hostname,
        "subnet_id": subnet_id,
        "public_subnet": public_subnet,
        "aws_default_region": aws_default_region,
        "artifact_prefix": artifact_prefix,
        "key_set_names": ",".join(key_set_names),
        "lifetime": "per_run",
    }
    if wf.get_attr("instance_type"):
        server_arguments["instance_type"] = instance_type

    wf.workflows.agent_server.insert(display=True,
                                     arguments=server_arguments,
                                     human_description=f"Create the per-run agent server {hostname}")

    # The submit order needs the server row, written when its order finalizes.
    wf.wait_all()

    submit_arguments = {key: wf.get_attr(key) for key in SUBMIT_ARGUMENTS
                        if wf.get_attr(key) is not None}
    submit_arguments["hostname"] = hostname

    wf.workflows.agent_submit.insert(display=True,
                                     arguments=submit_arguments,
                                     human_description=f'Submit "{call_name}" to {hostname}')

    # Removal follows only a settled submit order; a failed one fails the job,
    # so the removal never runs and the server stays.
    wf.wait_all()

    wf.workflows.delete_resource.insert(display=True,
                                        arguments={"resource_type": "server",
                                                   "hostname": hostname,
                                                   "must_exists": "true"},
                                        human_description=f"Remove the per-run agent server {hostname}")
