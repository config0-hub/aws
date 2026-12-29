# EC2 server with an optional EBS volume

`aws_ec2_server` launches one EC2 instance. Supply `ami` to skip the image
search. Otherwise the execgroup selects the newest HVM image that matches
`ami_owner` and `ami_filter`.

## Instance settings

| Argument | Purpose | Default |
|----------|---------|---------|
| `hostname` | Server name and EC2 `Name` tag | `_random` |
| `aws_default_region` | AWS region | `eu-west-1` |
| `ami` | Explicit AMI ID | Unset |
| `ami_filter` | AMI name pattern | `ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*` |
| `ami_owner` | AMI owner's AWS account ID | `099720109477` |
| `instance_type` | EC2 instance type | `t3.micro` |
| `ssh_key_name` | EC2 key pair name | No key pair |
| `user_data` | Launch script passed to `aws_instance.user_data` | `null` |
| `disktype` | Root EBS volume type | `gp2` |
| `disksize` | Root volume size in GiB | `20` |

To request an extra EBS volume, supply both `volume_name` and `volume_size`
in GiB. If either is missing, the workflow skips `ebs_volume`.

## Networking and SSM

| Argument | Purpose | Default |
|----------|---------|---------|
| `subnet_ids` | Comma-separated subnet IDs. The workflow chooses one from the hostname, so a rerun keeps the same subnet. | Unset |
| `security_group_ids` | Comma-separated security group IDs | Unset |
| `sg_id` | Single security group ID, used only without `security_group_ids` | Unset |
| `associate_public_ip_address` | Request a public IP address | `true` |
| `iam_instance_profile` | IAM instance profile name | Unset |
| `instance_profile_name` | Profile name from the SSM executor installation | Unset |
| `managed_tag_key` | SSM executor's target tag key | Unset |
| `managed_tag_value` | Matching target tag value | Unset |

Use either `instance_profile_name` or `iam_instance_profile`. Supplying both
fails the workflow. Supply the two managed tag arguments together. The default
`orchestrated_by` tag alone does not authorize SSM commands.

## Dependencies

- Subworkflows: `config0-hub:::config0_core::tf_executor` and `config0-hub:::aws_storage::ebs_volume`
- Execgroup: `config0-hub:::aws::ec2_server`
- Execgroup script: `config0-hub:::terraform::resource_wrapper`

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>
