variable "aws_default_region" {
  description = "Region of the Redshift cluster."
  type        = string
}

variable "aws_account_id" {
  description = "Target AWS account ID used to build the trusted role ARN."
  type        = string
}

variable "redshift_cluster" {
  description = "Redshift cluster identifier."
  type        = string
}

variable "db_name" {
  description = "The database the credentials log on to."
  type        = string
}

variable "db_group_names" {
  description = "Existing database groups the user joins at log on; may be empty."
  type        = list(string)
}

variable "grant_id" {
  description = "Grant ID used in the IAM role name, in 32 lowercase hexadecimal digits."
  type        = string
}

variable "grantee_owner_id" {
  description = "Config0 owner ID the grantee must supply as sts:SourceIdentity."
  type        = string
}

variable "level" {
  description = "The grant's Redshift access level: connect."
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
