# CodeBuild notifications through SNS

An EventBridge rule sends CodeBuild build state changes to an SNS topic.
The module subscribes an existing Lambda function in the same account and
region and grants the topic permission to invoke it.

With `initiator` unset, the rule matches `STOPPED`, `FAILED` and `SUCCEEDED`
for all projects. Setting `initiator` restricts events to that initiator and
adds `FAULT` and `TIMED_OUT`. The rule does not filter by project name.

## Example

```hcl
module "codebuild_notifications" {
  source = "./path/to/module"

  topic_name         = "codebuild-notifications"
  aws_default_region = "us-west-2"
  lambda_name        = "my-notification-handler"
}
```

## Requirements

OpenTofu or Terraform `>= 1.1.0` and `hashicorp/aws ~> 5.0`.

## Inputs

| Name | Type | Default | Purpose |
|------|------|---------|---------|
| `topic_name` | `string` | Required | Name of the new SNS topic |
| `aws_default_region` | `string` | Required | Region of the rule, topic and function |
| `lambda_name` | `string` | Required | Function name, not its ARN |
| `initiator` | `string` | `null` | Value to match in `detail.additional-information.initiator` |
| `cloud_tags` | `map(string)` | `{}` | Default tags for AWS resources that support tagging |

## Outputs

| Name | Value |
|------|-------|
| `sns_topic_arn` | SNS topic ARN |
| `cloudwatch_name`, `cloudwatch_arn` | EventBridge rule name and ARN |
| `sns_topic_subscription` | `<topic ARN> -> <Lambda ARN>` |
| `endpoint` | Lambda function ARN |

## License

Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
