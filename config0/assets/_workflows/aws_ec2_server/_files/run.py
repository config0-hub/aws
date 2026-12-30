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


def run(wf):
    """Declare one EC2 instance and an optional extra EBS volume."""
    import random

    subnet_ids = wf.optional("subnet_ids", types="str")  # comma delimited

    hostname = wf.required("hostname", tags="tfvar,db,ebs", default="_random", types="str")

    # Optional: a server reached over Session Manager or Tailscale has no key
    # pair. Unset, the instance launches without one.
    wf.optional("ssh_key_name", tags="tfvar", types="str")
    wf.optional("ami_filter",
                default='ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*',
                tags="tfvar",
                types="str")

    # Canonical publishes the default Ubuntu image.
    wf.optional("ami_owner", default='099720109477', tags="tfvar", types="str")
    wf.optional("instance_type", default="t3.micro", tags="tfvar,db", types="str")
    wf.optional("associate_public_ip_address", default="true", tags="tfvar", types="bool")
    wf.optional("disktype", default="gp2", tags="tfvar", types="str")
    wf.optional("disksize", default="20", tags="tfvar", types="int")

    # The execgroup passes this to aws_instance.user_data, not user_data_base64.
    wf.optional("user_data", default="null", tags="tfvar", types="str")
    wf.optional("iam_instance_profile", tags="tfvar", types="str")

    # SSM needs the profile and managed tag from the executor install.
    # The default orchestrated_by tag alone does not authorize SendCommand.
    instance_profile_name = wf.optional("instance_profile_name", types="str")
    wf.optional("managed_tag_key", tags="tfvar,db", types="str")
    wf.optional("managed_tag_value", tags="tfvar,db", types="str")
    wf.optional("security_group_ids", types="str")  # comma delimited

    sg_id = wf.optional("sg_id", types="str")
    wf.optional("ami", tags="tfvar", types="str")
    aws_default_region = wf.optional("aws_default_region",
                                     default="eu-west-1",
                                     tags="tfvar,resource,db,tf_exec_env,ebs",
                                     types="str")

    # Call ebs_volume only when both volume_name and volume_size are set.
    volume_name = wf.optional("volume_name", types="str", tags="ebs")
    wf.optional("volume_size", types="int", tags="ebs")

    wf.add_subworkflow('config0-hub:::aws_storage::ebs_volume')
    wf.add_execgroup("config0-hub:::aws::ec2_server", "tf_execgroup")
    wf.add_subworkflow('config0-hub:::config0_core::tf_executor')

    # Choose one subnet for this instance. The hostname seeds the pick, so a
    # rerun keeps the server in the subnet the first run chose.
    if wf.get_attr("subnet_ids"):
        avail_subnets = wf.to_list(subnet_ids)
        wf.set_variable("subnet_id",
                        random.Random(hostname).choice(sorted(avail_subnets)),
                        tags="tfvar,db",
                        types="str")

    # An explicit list takes precedence over the single sg_id.
    if wf.get_attr("security_group_ids"):
        wf.parse.tag_key(key="security_group_ids", tags="tfvar,db")
    elif wf.get_attr("sg_id"):
        wf.set_variable("security_group_ids",
                        sg_id,
                        tags="tfvar,db",
                        types="str")

    # Both arguments supply the same Terraform variable.
    if wf.get_attr("instance_profile_name") and wf.get_attr("iam_instance_profile"):
        raise ValueError("supply instance_profile_name or iam_instance_profile, not both")

    if wf.get_attr("instance_profile_name"):
        wf.set_variable("iam_instance_profile",
                        instance_profile_name,
                        tags="tfvar",
                        types="str")

    if bool(wf.get_attr("managed_tag_key")) != bool(wf.get_attr("managed_tag_value")):
        raise ValueError("managed_tag_key and managed_tag_value must be supplied together")

    wf.vars.timeout = 600

    tf = TFConstructor(workflow=wf,
                       execgroup_name=wf.execgroups.tf_execgroup.name,
                       provider="aws",
                       resource_name=hostname,
                       resource_type="server")

    tf.include(values={
        "aws_default_region": aws_default_region,
        "hostname": hostname
    })

    # Host orders verify the SSM target against this server record.
    tf.include(keys=["account_id",
                     "region",
                     "instance_id",
                     "instance_profile",
                     "managed_tag_key",
                     "managed_tag_value"])

    tf.output(keys=["instance_id", "private_ip", "public_ip"])

    wf.workflows.tf_executor.insert(display=True, **tf.get())

    if not wf.get_attr("volume_size"):
        return

    if not wf.get_attr("volume_name"):
        return

    arguments = wf.get_tagged_vars(tag="ebs", output="dict")

    human_description = f"Creates ebs volume {volume_name}"

    inputargs = {"arguments": arguments,
                 "automation_phase": "infrastructure",
                 "human_description": human_description}

    wf.workflows.ebs_volume.insert(display=None, **inputargs)
