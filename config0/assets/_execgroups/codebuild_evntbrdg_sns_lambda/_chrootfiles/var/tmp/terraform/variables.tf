variable "topic_name" {
  description = "SNS topic name for CodeBuild state changes."
  type        = string
}

variable "aws_default_region" {
  description = "AWS region for the EventBridge rule, SNS topic and Lambda function."
  type        = string
}

variable "cloud_tags" {
  description = "Additional tags for resources that support tagging."
  type        = map(string)
  default     = {}
}

variable "initiator" {
  description = "CodeBuild initiator to match. Null accepts any initiator but excludes FAULT and TIMED_OUT events."
  type        = string
  default     = null
}

variable "lambda_name" {
  description = "Name of the existing Lambda function that receives SNS notifications."
  type        = string
}
