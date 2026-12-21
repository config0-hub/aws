variable "aws_default_region" {
  description = "Region of the DocumentDB cluster."
  type        = string
}

variable "aws_account_id" {
  description = "Target AWS account ID used to build the trusted role ARN."
  type        = string
}

variable "grant_id" {
  description = "Grant ID used in the IAM role name, in 32 lowercase hexadecimal digits."
  type        = string
}

variable "grantee_owner_id" {
  description = "Config0 owner ID the grantee must supply as sts:SourceIdentity."
  type        = string
}

variable "end_time" {
  description = "UTC timestamp in RFC 3339 format. The role stops accepting new sessions at this time."
  type        = string
}

variable "cloud_tags" {
  description = "Additional tags for resources that support tagging."
  type        = map(string)
  default     = {}
}
