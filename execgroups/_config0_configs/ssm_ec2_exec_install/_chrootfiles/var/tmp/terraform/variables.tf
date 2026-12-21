variable "aws_region" {
  description = "AWS region for the SSM executor."
  type        = string
  default     = "ap-northeast-1"
}

variable "managed_tag_key" {
  description = "Instance tag key that SSM checks before allowing SendCommand."
  type        = string
  default     = "config0:managed"
}

variable "managed_tag_value" {
  description = "Value the instance tag must have for SSM to allow SendCommand."
  type        = string
  default     = "true"
}

variable "log_retention_days" {
  description = "Retention in days for Step Functions and SSM logs."
  type        = number
  default     = 30
}

variable "s3_log_expiration_days" {
  description = "Number of days before S3 expires payloads and command output."
  type        = number
  default     = 30
}
