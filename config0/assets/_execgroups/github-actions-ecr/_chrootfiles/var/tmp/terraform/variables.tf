variable "aws_default_region" {
  type        = string
  description = "AWS region of the run_definition."
}

variable "cloud_tags" {
  type        = map(string)
  description = "Default tags for resources created by Config0."
  default     = {}
}

variable "ecr_repo" {
  type        = string
  description = "Exact ECR repository name in this account and region."
}

variable "role_name" {
  type        = string
  description = "Name of the new GitHub Actions push role."
}

variable "github_subjects" {
  type        = set(string)
  description = "Exact GitHub Actions OIDC sub claims for the trusted jobs."

  validation {
    condition = length(var.github_subjects) > 0 && alltrue([
      for sub in var.github_subjects : can(regex(
        "^repo:([a-zA-Z0-9-]+/[a-zA-Z0-9._-]+|[a-zA-Z0-9-]+@[1-9][0-9]*/[a-zA-Z0-9._-]+@[1-9][0-9]*):(ref:refs/(heads|tags)/[a-zA-Z0-9._/-]+|environment:[a-zA-Z0-9._% /-]+)$", sub
      ))
    ])
    error_message = "Supply exact GitHub branch, tag or environment subjects. Include both immutable IDs or neither."
  }
}
