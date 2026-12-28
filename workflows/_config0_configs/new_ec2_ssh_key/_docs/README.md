# Generate an EC2 SSH key pair

`new_ec2_ssh_key` asks EC2 to generate and register a key pair. EC2 stores the
private key in Parameter Store at `/ec2/keypair/<key_pair_id>`. The
`ssh_key_pair` record contains `key_name`, `key_pair_id`, `public_key` and
`private_key_ssm_path`. The path names the parameter, not the private key.

Do not upload the public key again. EC2 has already registered it. Destroying
the key pair also removes its SSM parameter.

## Arguments

Supply `key_name` or `name`. If both are set, `key_name` wins.

| Name | Purpose | Default |
|------|---------|---------|
| `key_name` | Name of the EC2 key pair | Value of `name` |
| `name` | Alternative to `key_name` | Unset |
| `aws_default_region` | Region for the key pair and SSM parameter | `us-east-1` |

The workflow also declares `schedule_id`, `run_id`, `job_instance_id` and
`job_id` for the corresponding Config0 identifiers.

## Dependencies

- Subworkflow: `config0-hub:::config0_core::tf_executor`
- Execgroup: `config0-hub:::aws::ssh_key_pair`
- Execgroup script: `config0-hub:::terraform::resource_wrapper`

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>
