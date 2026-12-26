variable "aws_default_region" {
  type        = string
  description = "AWS region of the run_definition."
}

variable "cloud_tags" {
  type        = map(string)
  description = "Default tags for resources created by Config0."
  default     = {}
}
