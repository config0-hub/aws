variable "aws_region" {
  description = "AWS region for the SSM executor."
  type        = string
  default     = "ap-northeast-1"
}

# Reusing a name in the same account causes resource name collisions.
variable "install_name" {
  description = "Name that distinguishes this installation from others in the same AWS account."
  type        = string
  default     = "main"

  validation {
    # Bounded by the tightest consumer: the "-ssm-invocation-terminal"
    # EventBridge rule name (AWS 64-char limit) leaves at most 15 chars here.
    condition     = can(regex("^[a-z0-9][a-z0-9-]{0,14}$", var.install_name))
    error_message = "install_name must be 1-15 lowercase alphanumeric characters or hyphens, starting with a letter or digit."
  }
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
  description = "Retention in days for Step Functions, SSM and Lambda logs."
  type        = number
  default     = 30
}

variable "s3_log_expiration_days" {
  description = "Number of days before S3 expires payloads and command output."
  type        = number
  default     = 30
}

variable "lambda_timeout_seconds" {
  description = "Timeout in seconds for each invocation of the starter, callback or fallback function."
  type        = number
  default     = 60
}

# The lambda-build order uploads all three packages to this bucket.
variable "s3_bucket" {
  description = "Name of the S3 bucket holding the Lambda deployment packages (created by the bucket order)."
  type        = string
}

variable "s3_key_starter" {
  description = "S3 key of the starter Lambda deployment zip."
  type        = string
}

variable "s3_key_callback" {
  description = "S3 key of the callback Lambda deployment zip."
  type        = string
}

variable "s3_key_fallback" {
  description = "S3 key of the fallback Lambda deployment zip."
  type        = string
}
