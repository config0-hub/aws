# CodeBuild project

The `codebuild` execgroup uses `cloudposse/codebuild/aws` version `2.0.2` to
create a project, its IAM service role and an S3 cache. It creates a CloudWatch
log group and also sends logs to `s3://<s3_bucket>/codebuild/logs`.

## Source and buildspec

The project uses `NO_SOURCE` and `NO_ARTIFACTS`. Each build starts in an
empty workspace. The `aws_codebuild` workflow supplies a base64-encoded buildspec.
The execgroup decodes it and substitutes `${s3_bucket}`, `${aws_default_region}`
and `${aws_account_id}`.

The workflow's default `pre_build` writes `SSH_KEY` to `~/.ssh/id_rsa`, fetches
`GIT_URL` and checks out `COMMIT_HASH`. The CI workflow supplies the key from
`/ec2/keypair/<key_pair_id>` in Parameter Store. If the caller supplies a
`buildspecOverride`, that buildspec must fetch its own source.

## Module settings

- `label_value_case = "none"` preserves the case of `codebuild_name`.
- `default_permissions_enabled = false` replaces the module's default permissions
  with `local.service_policy`. The module adds a separate cache policy.
- The module creates its own S3 cache bucket. With an existing bucket, this
  version produces invalid resource ARNs in the cache policy, Cloud Posse issue
  #148. Destroying the project also removes its cache bucket and contents.

## Runtime

The module requires OpenTofu or Terraform `>= 1.3` and `hashicorp/aws >= 5.0`.
This execgroup has no provider lock file. The `aws_codebuild` workflow selects
`tofu:1.13.11`.

## Inputs

| Name | Type | Default | Purpose |
|------|------|---------|---------|
| `codebuild_name` | `string` | Required | Project and service role name |
| `buildspec_hash` | `string` | Required | Base64-encoded inline buildspec |
| `s3_bucket` | `string` | Required | Bucket for build logs |
| `s3_bucket_output` | `string` | Required | Bucket the role may write to. The buildspec must upload any output. |
| `aws_default_region` | `string` | `eu-west-1` | Project region |
| `description` | `string` | `Codebuild project` | Project description |
| `build_image` | `string` | `aws/codebuild/standard:8.0` | Build image |
| `image_type` | `string` | `LINUX_CONTAINER` | Build environment type |
| `compute_type` | `string` | `BUILD_GENERAL1_SMALL` | Compute size |
| `privileged_mode` | `bool` | `true` | Allow Docker builds inside the container |
| `build_timeout` | `number` | `5` | Minutes per build. The workflow passes `444` by default. |
| `codebuild_env_vars` | `map(string)` | `{}` | Plaintext environment variables |
| `vpc_id` | `string` | `null` | VPC for builds |
| `subnet_ids` | `list(string)` | `null` | Build subnets |
| `security_group_ids` | `list(string)` | `null` | Security groups for build traffic |
| `cloud_tags` | `map(string)` | `{}` | Default tags for AWS resources that support tagging |

The module configures VPC placement only when all three network inputs are set.

## Outputs

| Name | Value |
|------|-------|
| `arn`, `project_name` | Project ARN and name |
| `cache_bucket_name` | S3 cache bucket name |
| `service_role` | IAM service role ARN |
| `environment` | `compute_type`, `image`, `type` and `privileged_mode` |

## License

Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
