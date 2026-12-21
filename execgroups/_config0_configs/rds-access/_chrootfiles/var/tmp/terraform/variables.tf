variable "aws_default_region" {
  description = "Region of the DB instance or Aurora cluster."
  type        = string
}

variable "aws_account_id" {
  description = "Target AWS account ID used to build the trusted role ARN."
  type        = string
}

variable "db_resource_id" {
  description = "The DB instance's DbiResourceId (db-...) or the Aurora cluster's DbClusterResourceId (cluster-...)."
  type        = string
}

variable "grant_id" {
  description = "Grant ID used to name the IAM role and database user."
  type        = string
}

variable "grantee_owner_id" {
  description = "Config0 owner ID the grantee must supply as sts:SourceIdentity."
  type        = string
}

variable "level" {
  description = "The grant's RDS access level: connect, read_only or read_write."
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
