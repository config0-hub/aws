variable "aws_default_region" {
  type = string
}
variable "cloud_tags" {
  type    = map(string)
  default = {}
}
variable "codebuild_name" {
  type = string
  validation {
    condition     = can(regex("^[A-Za-z][A-Za-z0-9_-]{1,149}$", var.codebuild_name))
    error_message = "Use a CodeBuild project name beginning with a letter."
  }
}
variable "github_repository" {
  type = string
  validation {
    condition     = can(regex("^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "Supply one GitHub owner/repository."
  }
}
variable "connection_arn" {
  type = string
  validation {
    condition     = can(regex("^arn:aws:codeconnections:[a-z0-9-]+:[0-9]{12}:connection/[a-fA-F0-9-]+$", var.connection_arn))
    error_message = "Supply an authorized AWS CodeConnections connection ARN."
  }
}
