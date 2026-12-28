"""
Copyright (C) 2025 Gary Leong gary@config0.com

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


def run(workflowargs):
    """Declare one EC2 instance and an optional extra EBS volume."""
    import random

    workflow = newWorkflow(workflowargs)

    workflow.parse.add_optional(key="subnet_ids",  # comma delimited
                                types="str")

    workflow.parse.add_required(key="hostname",
                                tags="tfvar,db,ebs",
                                default="_random",
                                types="str")

    # Optional: a server reached over Session Manager or Tailscale has no key
    # pair. Unset, the instance launches without one.
    workflow.parse.add_optional(key="ssh_key_name",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_optional(key="ami_filter",
                                default='ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*',
                                tags="tfvar",
                                types="str")

    # Canonical publishes the default Ubuntu image.
    workflow.parse.add_optional(key="ami_owner",
                                default='099720109477',
                                tags="tfvar",
                                types="str")

    workflow.parse.add_optional(key="instance_type",
                                default="t3.micro",
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_optional(key="associate_public_ip_address",
                                default="true",
                                tags="tfvar",
                                types="bool")

    workflow.parse.add_optional(key="disktype",
                                default="gp2",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_optional(key="disksize",
                                default="20",
                                tags="tfvar",
                                types="int")

    # The execgroup passes this to aws_instance.user_data, not user_data_base64.
    workflow.parse.add_optional(key="user_data",
                                default="null",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_optional(key="iam_instance_profile",
                                tags="tfvar",
                                types="str")

    # SSM needs the profile and managed tag from the executor install.
    # The default orchestrated_by tag alone does not authorize SendCommand.
    workflow.parse.add_optional(key="instance_profile_name",
                                types="str")

    workflow.parse.add_optional(key="managed_tag_key",
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_optional(key="managed_tag_value",
                                tags="tfvar,db",
                                types="str")

    workflow.parse.add_optional(key="security_group_ids",  # comma delimited
                                types="str")

    workflow.parse.add_optional(key="sg_id",
                                types="str")

    workflow.parse.add_optional(key="ami",
                                tags="tfvar",
                                types="str")

    workflow.parse.add_optional(key="aws_default_region",
                                default="eu-west-1",
                                tags="tfvar,resource,db,tf_exec_env,ebs",
                                types="str")

    # Call ebs_volume only when both volume_name and volume_size are set.
    workflow.parse.add_optional(key="volume_name",
                                types="str",
                                tags="ebs")

    workflow.parse.add_optional(key="volume_size",
                                types="int",
                                tags="ebs")

    workflow.add_subworkflow('config0-hub:::aws_storage::ebs_volume')
    workflow.add_execgroup("config0-hub:::aws::ec2_server", "tf_execgroup")
    workflow.add_subworkflow('config0-hub:::config0_core::tf_executor')

    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_subworkflows()

    # Choose one subnet for this instance. The hostname seeds the pick, so a
    # rerun keeps the server in the subnet the first run chose.
    if workflow.get_attr("subnet_ids"):
        avail_subnets = workflow.to_list(workflow.subnet_ids)
        workflow.set_variable("subnet_id",
                              random.Random(workflow.hostname).choice(sorted(avail_subnets)),
                              tags="tfvar,db",
                              types="str")

    # An explicit list takes precedence over the single sg_id.
    if workflow.get_attr("security_group_ids"):
        workflow.parse.tag_key(key="security_group_ids",
                               tags="tfvar,db")
    elif workflow.get_attr("sg_id"):
        workflow.set_variable("security_group_ids",
                              workflow.sg_id,
                              tags="tfvar,db",
                              types="str")

    # Both arguments supply the same Terraform variable.
    if workflow.get_attr("instance_profile_name") and workflow.get_attr("iam_instance_profile"):
        raise ValueError("supply instance_profile_name or iam_instance_profile, not both")

    if workflow.get_attr("instance_profile_name"):
        workflow.set_variable("iam_instance_profile",
                              workflow.instance_profile_name,
                              tags="tfvar",
                              types="str")

    if bool(workflow.get_attr("managed_tag_key")) != bool(workflow.get_attr("managed_tag_value")):
        raise ValueError("managed_tag_key and managed_tag_value must be supplied together")

    workflow.set_variable("timeout", 600)

    tf = TFConstructor(workflow=workflow,
                       execgroup_name=workflow.tf_execgroup.name,
                       provider="aws",
                       resource_name=workflow.hostname,
                       resource_type="server")

    tf.include(values={
        "aws_default_region": workflow.aws_default_region,
        "hostname": workflow.hostname
    })

    # Host orders verify the SSM target against this server record.
    tf.include(keys=["account_id",
                     "region",
                     "instance_id",
                     "instance_profile",
                     "managed_tag_key",
                     "managed_tag_value"])

    tf.output(keys=["instance_id", "private_ip", "public_ip"])

    workflow.tf_executor.insert(display=True, **tf.get())

    if not workflow.get_attr("volume_size"):
        return workflow.get_results()

    if not workflow.get_attr("volume_name"):
        return workflow.get_results()

    arguments = workflow.get_tagged_vars(tag="ebs", output="dict")

    human_description = f"Creates ebs volume {workflow.volume_name}"

    inputargs = {"arguments": arguments,
                 "automation_phase": "infrastructure",
                 "human_description": human_description}

    workflow.ebs_volume.insert(display=None,
                               **inputargs)

    return workflow.get_results()
