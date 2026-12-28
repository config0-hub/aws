# IAM user and credentials

`aws_iam` creates an IAM user under `/system/`, an access key and an attached
policy. The workflow uses the policy name for the `credentials` resource record.

## Arguments

| Name | Purpose | Default |
|------|---------|---------|
| `iam_name` | IAM username | Required |
| `policy_name` | Name of the managed IAM policy | Required |
| `aws_default_region` | AWS region | `eu-west-1` |
| `policy_hash` | Base64-encoded JSON policy document | Unset |
| `allows_hash` | Base64-encoded JSON list of allow statements | Unset |
| `denies_hash` | Base64-encoded JSON list of deny statements | Unset |

## How the workflow selects the policy

A complete `policy_hash` takes precedence over both statement lists.
Otherwise, supplying either list replaces the default statement. Each list
entry supplies `actions` and `resources`. The workflow adds denies first, then
allows. A deny list alone adds no allow statement.

Without any policy argument, the workflow allows all S3, Lambda, ECR, EC2, SSM,
EKS and RDS actions on all resources.

## Dependencies

- Subworkflow: `config0-hub:::config0_core::tf_executor`
- Execgroup: `config0-hub:::aws::iam-keys`
- Execgroup script: `config0-hub:::terraform::resource_wrapper`

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>
