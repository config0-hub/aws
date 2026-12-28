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

from config0_publisher.terraform import TFConstructor


def _find_key_row(workflow, resource_type):
    """Return the only matching key record, or None to try the next source."""
    rows = workflow.get_resource(resource_type=resource_type,
                                 name=workflow.key_name)

    if len(rows) > 1:
        raise Exception(f"expected at most one {resource_type} named "
                        f"{workflow.key_name}, found {len(rows)}")

    if not rows:
        return None

    workflow.logger.debug(f"found public key {resource_type} {workflow.key_name}")
    return rows[0]


def _get_ssh_public_key(workflow):
    """Prefer a key pair over a public key record and return base64 text."""
    results = _find_key_row(workflow, "ssh_key_pair")

    if not results:
        results = _find_key_row(workflow, "ssh_public_key")

    # No inputvars lookup: an inputvars row holds only its SSM path, never the
    # set's values. The schedule's input variables arrive as workflow.inputvars,
    # which run() reads before calling this.
    if not results:
        raise Exception("could not retrieve public key")

    public_key_hash = results.get("public_key_hash")

    if public_key_hash:
        return public_key_hash

    public_key = results.get("public_key")

    if public_key:
        return workflow.b64_encode(public_key)

    raise Exception("could not retrieve public key/public key hash from query")


def run(workflowargs):
    """Import a public key from arguments, input variables or a resource record."""
    workflow = newWorkflow(workflowargs)
    workflow.archive.run_timeout = 600

    workflow.parse.add_optional(key="key_name",
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_optional(key="name",
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_optional(key="public_key",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_optional(key="aws_default_region",
                                default="eu-west-1",
                                tags="tfvar,resource,db,tf_exec_env",
                                types="str")

    workflow.add_execgroup("config0-hub:::aws::ssh_key_upload",
                           "tf_execgroup")

    workflow.add_subworkflow('config0-hub:::config0_core::tf_executor')

    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_subworkflows()

    if not workflow.get_attr("key_name") and workflow.get_attr("name"):
        workflow.set_variable("key_name",
                              workflow.name,
                              tags="tfvar,db",
                              types="str")

    if not workflow.get_attr("key_name"):
        msg = "key_name or name variable has to be set"
        raise Exception(msg)

    if not workflow.get_attr("public_key") and workflow.inputvars.get("public_key"):
        workflow.logger.debug("public key found in inputvars")
        workflow.set_variable("public_key",
                              workflow.inputvars["public_key"],
                              tags="tfvar",
                              types="str")
    elif not workflow.get_attr("public_key"):
        workflow.logger.debug("public key found in resources table")
        _public_key = _get_ssh_public_key(workflow)
        workflow.set_variable("public_key",
                              _public_key,
                              tags="tfvar",
                              types="str")

    if not workflow.get_attr("public_key"):
        msg = "public_key is missing"
        raise Exception(msg)

    tf = TFConstructor(workflow=workflow,
                       provider="aws",
                       execgroup_name=workflow.tf_execgroup.name,
                       resource_name=workflow.key_name,
                       resource_type="ssh_public_key")

    tf.include(values={"public_key_hash": workflow.public_key})

    workflow.tf_executor.insert(display=True, **tf.get())

    return workflow.get_results()
