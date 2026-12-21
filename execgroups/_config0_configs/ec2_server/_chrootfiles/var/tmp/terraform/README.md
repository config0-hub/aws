# EC2 instance

The `ec2_server` execgroup launches one instance. Supply `ami` to use a
specific image. Otherwise the module selects the newest HVM image matching
`ami_filter` and `ami_owner`, Ubuntu 24.04 from Canonical by default.
The root EBS volume is deleted when the instance terminates.

## Usage

```hcl
module "ec2_instance" {
  source = "./path/to/module"

  hostname           = "web-server-01"
  ssh_key_name       = "my-key-pair"
  instance_type      = "t3.medium"
  disksize           = 50
  security_group_ids = "sg-1234abcd,sg-5678efab"
}
```

## Requirements

OpenTofu or Terraform `>= 1.1.0` and `hashicorp/aws ~> 5.0`.

## Inputs

| Name | Description | Type | Default | Required |
|------|-------------|------|---------|:--------:|
| hostname | Hostname for the EC2 instance, used in Name tag | string | n/a | yes |
| ssh_key_name | Name of the SSH key pair to use for the instance | string | `null` | no |
| aws_default_region | AWS region where resources will be created | string | `"us-east-2"` | no |
| ami | AMI ID to launch; when null the AMI data source picks the newest image matching ami_filter and ami_owner | string | `null` | no |
| associate_public_ip_address | Whether to associate a public IP address with the instance | bool | `true` | no |
| instance_type | EC2 instance type | string | `"t3.micro"` | no |
| disktype | EBS volume type for the root block device | string | `"gp2"` | no |
| disksize | Root EBS volume size in GiB | number | `20` | no |
| user_data | Launch script as text. The AWS provider handles base64 encoding. | string | `null` | no |
| ami_filter | Filter pattern to locate specific AMI | string | `"ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"` | no |
| ami_owner | AWS account ID of the AMI owner (Canonical for Ubuntu) | string | `"099720109477"` | no |
| iam_instance_profile | IAM instance profile to attach to the instance | string | `null` | no |
| subnet_id | VPC Subnet ID to launch the instance in | string | `null` | no |
| security_group_ids | Comma-separated list of security group IDs to associate with the instance | string | `null` | no |
| managed_tag_key | Key of the SSM executor's target tag | string | `null` | no |
| managed_tag_value | Value of the instance tag named by `managed_tag_key` | string | `null` | no |
| cloud_tags | Default tags for AWS resources that support tagging | map(string) | `{}` | no |

The module applies the managed tag only when both fields are set. Use the
executor's instance profile for SSM permissions. Host orders check that the
server's managed tag matches the install record.

## Outputs

| Name | Description |
|------|-------------|
| instance_id | The ID of the created EC2 instance |
| ami | The AMI ID used for the instance |
| arn | The ARN of the created EC2 instance |
| availability_zone | The availability zone where the instance was created |
| private_dns | The private DNS name of the instance |
| private_ip | The private IP address of the instance |
| public_dns | The public DNS name of the instance |
| public_ip | The public IP address of the instance |
| account_id | AWS account ID of the instance |
| region | AWS region of the instance |
| instance_profile | Attached IAM instance profile |
| managed_tag_key | Requested SSM target tag key |
| managed_tag_value | Requested SSM target tag value |

## License

Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
