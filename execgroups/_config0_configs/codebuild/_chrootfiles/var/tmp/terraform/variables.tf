variable "aws_default_region" {
  description = "AWS region for the CodeBuild project."
  type        = string
  default     = "eu-west-1"
}

variable "build_image" {
  description = "The Docker image to use for the CodeBuild project."
  type        = string
  default     = "aws/codebuild/standard:8.0"
}

variable "image_type" {
  description = "The type of build environment to use for related builds."
  type        = string
  default     = "LINUX_CONTAINER"
}

variable "s3_bucket" {
  description = "S3 bucket for build logs and the s3_bucket placeholder in the buildspec."
  type        = string
}

variable "s3_bucket_output" {
  description = "S3 bucket the service role can use for build output."
  type        = string
}

variable "cloud_tags" {
  description = "Additional tags for resources that support tagging."
  type        = map(string)
  default     = {}
}

variable "codebuild_name" {
  description = "The name of the CodeBuild project."
  type        = string
}

variable "codebuild_env_vars" {
  description = "Plaintext environment variables for the CodeBuild project."
  type        = map(string)
  default     = {}
}

variable "privileged_mode" {
  description = "Whether to enable running the Docker daemon inside a Docker container."
  type        = bool
  default     = true
}

variable "description" {
  description = "Description of the CodeBuild project."
  type        = string
  default     = "Codebuild project"
}

variable "build_timeout" {
  description = "Maximum build duration in minutes."
  type        = number
  default     = 5
}

variable "compute_type" {
  description = "Compute resources the build project will use."
  type        = string
  default     = "BUILD_GENERAL1_SMALL"
}

variable "buildspec_hash" {
  description = "Base64-encoded buildspec template. The execgroup fills in the log bucket, region and account ID."
  type        = string
}

variable "vpc_id" {
  description = "VPC ID for builds. Set together with subnet_ids and security_group_ids."
  type        = string
  default     = null
}

variable "subnet_ids" {
  description = "The subnet IDs where the CodeBuild project will run."
  type        = list(string)
  default     = null
}

variable "security_group_ids" {
  description = "The security group IDs to apply to the CodeBuild project."
  type        = list(string)
  default     = null
}
