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


def run(wf):
    """Ask EC2 to generate the key pair and store the private key in SSM."""
    wf.run_timeout = 600

    name = wf.optional("name")
    wf.optional("key_name", tags="tfvar,db", types="str")
    wf.optional("schedule_id")
    wf.optional("run_id")
    wf.optional("job_instance_id")
    wf.optional("job_id")
    wf.optional("aws_default_region", default="us-east-1", tags="tfvar,db,resource,tf_exec_env", types="str")

    wf.add_execgroup("config0-hub:::aws::ssh_key_pair", "tf_execgroup")
    wf.add_subworkflow("config0-hub:::config0_core::tf_executor")

    if not wf.get_attr("key_name") and wf.get_attr("name"):
        wf.set_variable("key_name", name, tags="tfvar,db", types="str")

    if not wf.get_attr("key_name"):
        raise ValueError("key_name or name variable has to be set")

    # EC2 registers the public key on creation. A separate upload would collide.
    tf = TFConstructor(workflow=wf,
                       provider="aws",
                       execgroup_name=wf.execgroups.tf_execgroup.name,
                       tf_runtime="tofu:1.13.11",
                       resource_name=wf.vars.key_name,
                       resource_type="ssh_key_pair")
    tf.include(keys=["key_name", "key_pair_id", "public_key", "private_key_ssm_path"])
    wf.workflows.tf_executor.insert(display=True, **tf.get())
