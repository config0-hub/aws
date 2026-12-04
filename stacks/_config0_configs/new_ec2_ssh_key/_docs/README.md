# EC2 SSH Key Management

## Description

This stack creates an EC2 SSH key pair directly through the `aws::ssh_key_pair` Terraform execgroup. AWS keeps the private half in SSM Parameter Store at `/ec2/keypair/<key_pair_id>`. The `ssh_key_pair` resource row records `key_name`, `key_pair_id`, `public_key` and `private_key_ssm_path`, the parameter's name. No Config0 state, order or resource row holds the private half. Removing the resource deletes the key pair and its SSM parameter.

The public half is already registered in EC2. There is no separate upload or worker-owned key-generation step.

## Variables

### Required

None explicitly required, but either `key_name` or `name` must be set.

### Optional

| Name | Description | Default |
|------|-------------|---------|
| name | Configuration for name | &nbsp; |
| key_name | SSH key identifier for resource access | &nbsp; |
| schedule_id | config0 builtin - id of schedule associated with a stack/workflow | &nbsp; |
| run_id | config0 builtin - id of a run for the instance of a stack/workflow | &nbsp; |
| job_instance_id | config0 builtin - id of a job instance of a job in a schedule | &nbsp; |
| job_id | config0 builtin - id of job in a schedule | &nbsp; |
| aws_default_region | Default AWS region | us-east-1 |

## Dependencies

### Substacks

- `config0-hub:::config0_core::tf_executor`

### Execgroups

- `config0-hub:::aws::ssh_key_pair`

### Scripts

None

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>