# Lambda function from an S3 deployment package

`aws_lambda` deploys a zip file already in S3. Upload `<lambda_name>.zip` to
`s3_bucket` or supply `s3_key` for another location in the bucket. The workflow
also creates the execution role and its policy.

## Required arguments

| Name | Purpose |
|------|---------|
| `s3_bucket` | Bucket containing the deployment package |
| `lambda_name` | Lambda function name |

## Optional arguments

| Name | Purpose | Default |
|------|---------|---------|
| `s3_key` | Object key of the deployment zip | `<lambda_name>.zip` |
| `handler` | Function entry point | `app.handler` |
| `runtime` | Lambda runtime | `python3.15` |
| `memory_size` | Memory in MB | `256` |
| `lambda_timeout` | Invocation timeout in seconds | `900` |
| `lambda_layers` | Comma-separated layer ARNs | No layers |
| `manage_log_group` | Create a separate log group for this function | `false` in the execgroup |
| `policy_template_hash` | Base64-encoded IAM policy template | CloudWatch Logs permissions |
| `lambda_env_vars_hash` | Base64-encoded JSON map of environment variables | Empty map |
| `aws_default_region` | AWS region | `eu-west-1` |

The deployment order has a separate 600-second timeout. Changing
`lambda_timeout` changes only how long the function can run per invocation.

## Dependencies

- Subworkflow: `config0-hub:::config0_core::tf_executor`
- Execgroup: `config0-hub:::aws::add_lambda`
- Execgroup script: `config0-hub:::terraform::resource_wrapper`

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>
