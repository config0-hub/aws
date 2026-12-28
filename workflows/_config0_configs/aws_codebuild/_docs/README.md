# AWS CodeBuild project

`aws_codebuild` creates a project with no source checkout. The default
buildspec fetches `GIT_URL`, checks out `COMMIT_HASH`, then builds and pushes
a Docker image. Supply `buildspec_hash` to replace the whole buildspec, or
supply individual phases to replace just those commands.

## Required arguments

| Name | Purpose |
|------|---------|
| `codebuild_name` | Project and IAM service role name |
| `s3_bucket` | S3 bucket for build logs |
| `s3_bucket_output` | S3 bucket the service role may use for build output |

## Build settings

| Argument | Purpose | Default |
|----------|---------|---------|
| `image_type` | Build environment type | `LINUX_CONTAINER` |
| `build_image` | Container image | `aws/codebuild/standard:8.0` |
| `build_timeout` | Build timeout in minutes | `444` |
| `compute_type` | CodeBuild compute size | `BUILD_GENERAL1_SMALL` |
| `privileged_mode` | Enable Docker builds inside the container | `true` |
| `description` | Project description | `Codebuild project <codebuild_name>` |
| `docker_registry` | Registry for the default build commands, `ecr` or `dockerhub` | `ecr` |
| `aws_default_region` | Region for the project | `eu-west-1` |

## Buildspec and environment

The following arguments accept base64-encoded values. Omit an individual
phase to use its default commands. `buildspec_hash` bypasses phase generation
and the generated Parameter Store section.

| Argument | Decoded value |
|----------|---------------|
| `buildspec_hash` | Complete buildspec text |
| `prebuild_hash` | JSON list of `pre_build` commands |
| `build_hash` | JSON list of `build` commands |
| `postbuild_hash` | JSON list of `post_build` commands |
| `ssm_params_hash` | JSON map of environment names to Parameter Store names, including `SSH_KEY` for the default SSH checkout |
| `codebuild_env_vars_hash` | JSON map of plaintext project environment variables |

## VPC placement

Set `vpc_id`, `subnet_ids` and `security_group_id` together. The workflow sorts
the subnet IDs and passes the security group as a one-element list. The
execgroup omits VPC configuration if any of the three inputs is missing.

## Dependencies

- Subworkflow: `config0-hub:::config0_core::tf_executor`
- Execgroup: `config0-hub:::aws::codebuild`
- Execgroup script: `config0-hub:::terraform::resource_wrapper`

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>
