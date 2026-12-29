# Register an existing SSH public key with EC2

Set `key_name` or `name`. If you supply both, `key_name` wins. The workflow
registers the public key in the selected AWS region and records an
`ssh_public_key` resource.

## How the workflow finds the key

1. Use the `public_key` argument if supplied.
2. Otherwise read `public_key` from the schedule's input variables.
3. Otherwise look for an `ssh_key_pair` record with the selected name. If
   none exists, look for an `ssh_public_key` record with that name.

Each lookup must match at most one record. The workflow uses `public_key_hash`
when present or base64-encodes the record's `public_key`. The workflow fails if
it cannot find a key.

## Arguments

| Name | Purpose | Default |
|------|---------|---------|
| `key_name` | EC2 key pair name and resource lookup name | Value of `name` |
| `name` | Alternative to `key_name` | Unset |
| `public_key` | Base64-encoded SSH public key | Look up as described above |
| `aws_default_region` | AWS region | `eu-west-1` |

## Dependencies

- Subworkflow: `config0-hub:::config0_core::tf_executor`
- Execgroup: `config0-hub:::aws::ssh_key_upload`
- Execgroup script: `config0-hub:::terraform::resource_wrapper`

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>
