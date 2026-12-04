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


def run(stackargs):
    """Declare the EC2 key pair directly, with its private half kept in SSM."""
    # Instantiate authoring stack
    stack = newStack(stackargs)

    # Add default variables
    stack.parse.add_optional(key="name")
    stack.parse.add_optional(key="key_name", tags="tfvar,db", types="str")
    stack.parse.add_optional(key="schedule_id")
    stack.parse.add_optional(key="run_id")
    stack.parse.add_optional(key="job_instance_id")
    stack.parse.add_optional(key="job_id")
    stack.parse.add_optional(key="aws_default_region", default="us-east-1",
                             tags="tfvar,db,resource,tf_exec_env", types="str")

    stack.add_execgroup("config0-hub:::aws::ssh_key_pair", "tf_execgroup")
    stack.add_substack("config0-hub:::config0_core::tf_executor")

    stack.init_variables()
    stack.init_execgroups()
    stack.init_substacks()

    if not stack.get_attr("key_name") and stack.get_attr("name"):
        stack.set_variable("key_name", stack.name, tags="tfvar,db", types="str")

    if not stack.get_attr("key_name"):
        raise ValueError("key_name or name variable has to be set")

    # The existing execgroup creates the pair in EC2 and leaves the private
    # half in SSM. Uploading the same public half again would collide with it.
    tf = TFConstructor(stack=stack,
                       provider="aws",
                       execgroup_name=stack.tf_execgroup.name,
                       tf_runtime="tofu:1.11.14",
                       resource_name=stack.key_name,
                       resource_type="ssh_key_pair")
    tf.include(keys=["key_name", "key_pair_id", "public_key", "private_key_ssm_path"])
    stack.tf_executor.insert(display=True, **tf.get())

    return stack.get_results()
