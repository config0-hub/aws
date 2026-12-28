# Build and deploy a Python Lambda function

`aws-lambda-python-codebuild` combines your source execgroup with
`py_to_lambda-codebuild`. CodeBuild packages the function and uploads
`<lambda_name>.zip` to S3. The `aws_lambda` subworkflow deploys that object.

## Required arguments

| Name | Purpose |
|------|---------|
| `config0_lambda_execgroup_name` | Execgroup containing the function source |
| `lambda_name` | Function name and base name of the deployment zip |
| `s3_bucket` | Bucket for the deployment zip |

## Build settings

| Argument | Purpose | Default |
|----------|---------|---------|
| `build_timeout` | CodeBuild timeout in seconds. The order allows another 600 seconds for queuing and provisioning. | `600` |
| `compute_type` | CodeBuild compute size | Engine default |
| `script_name` | Script CodeBuild runs | `docker-to-lambda.sh` |
| `share_dir` | Parent directory for the build workspace | `/var/tmp/share` |
| `stateful_id` | Workspace subdirectory and ID passed to the deployment | `_random` |
| `execution_id` | Build execution ID | `EXECUTION_ID` if set, otherwise `stateful_id` |
| `cloud_tags_hash` | Encoded cloud tags for the build and deployment | `null` |
| `aws_default_region` | Build and deployment region | `us-east-1` |

## Function settings

| Argument | Purpose | Default |
|----------|---------|---------|
| `handler` | Python handler | `app.handler` |
| `runtime` | Lambda runtime and source of the Python build version | `python3.15` |
| `memory_size` | Memory in MB | `256` |
| `lambda_timeout` | Invocation timeout in seconds | `900` |
| `lambda_layers` | Comma-separated layer ARNs | No layers |
| `manage_log_group` | Create a separate CloudWatch log group | `false` in the execgroup |
| `policy_template_hash` | Base64-encoded IAM policy template | CloudWatch Logs permissions |
| `lambda_env_vars_hash` | Base64-encoded JSON map of environment variables | Empty map |

## Dependencies

- Subworkflow: `config0-hub:::aws::aws_lambda`
- Build execgroup: `config0-hub:::aws::py_to_lambda-codebuild`
- Build script: `config0-hub:::aws::codebuild-srcfile`

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>
