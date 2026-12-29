variable "aws_default_region" {
  description = "Region of the EKS cluster."
  type        = string
}

variable "aws_account_id" {
  description = "Target AWS account ID used to build the trusted role ARN."
  type        = string
}

variable "eks_cluster" {
  description = "EKS cluster name (the access target name)."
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

variable "level" {
  description = "The grant's EKS access level: view, edit, admin or cluster_admin."
  type        = string
}

variable "end_time" {
  description = "UTC timestamp in RFC 3339 format. The role stops accepting new sessions at this time."
  type        = string
}

variable "namespaces" {
  description = "Namespaces for the namespace-scoped levels (edit, admin); unused for view and cluster_admin."
  type        = list(string)
}

variable "cloud_tags" {
  description = "Additional tags for resources that support tagging."
  type        = map(string)
  default     = {}
}
