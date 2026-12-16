# AWS Lambda with CodeBuild

## Description

This stack creates an AWS Lambda function using AWS CodeBuild to package your Python code. It provides a seamless way to build and deploy Python code to AWS Lambda, handling all the necessary build processes through CodeBuild and deploying the resulting package to Lambda.

## Variables

### Required Variables

| Name | Description | Default |
|------|-------------|---------|
| config0_lambda_execgroup_name | Execution group name for the Lambda deployment | &nbsp; |
| lambda_name | Lambda function name | &nbsp; |
| s3_bucket | S3 bucket name | &nbsp; |

### Optional Variables

| Name | Description | Default |
|------|-------------|---------|
| handler | Lambda function handler | app.handler |
| runtime | Configuration for runtime | python3.15 |
| memory_size | Configuration for memory size | 256 |
| lambda_timeout | Lambda function timeout (seconds) | 900 |
| lambda_layers | Lambda function layers | &nbsp; |
| policy_template_hash | IAM policy templates in base64 | &nbsp; |
| aws_default_region | Default AWS region | us-east-1 |
| lambda_env_vars_hash | Lambda environment variables in base64 | &nbsp; |
| cloud_tags_hash | Resource tags for cloud provider | null |
| stateful_id | Stateful ID for storing the resource code/state | _random |
| share_dir | Directory for sharing files between containers | /var/tmp/share |
| script_name | Script name to run in codebuild | docker-to-lambda.sh |
| build_timeout | Configuration for build timeout | 600 |
| compute_type | CodeBuild compute size for the build order (AWS BUILD_GENERAL1_SMALL/MEDIUM/LARGE/XLARGE/2XLARGE); unset = the engine's default | &nbsp; |

## Dependencies

### Substacks
- [config0-hub:::aws::aws_lambda](http://config0.http.redirects.s3-website-us-east-1.amazonaws.com/assets/stacks/config0-hub/aws_lambda/default)

### Execgroups
- [config0-hub:::aws::py_to_lambda-codebuild](http://config0.http.redirects.s3-website-us-east-1.amazonaws.com/assets/exec/groups/config0-hub/aws/py_to_lambda-codebuild/default)

### Scripts
- [config0-hub:::terraform::resource_wrapper](http://config0.http.redirects.s3-website-us-east-1.amazonaws.com/assets/scripts/config0-hub/terraform/resource_wrapper/default)

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>