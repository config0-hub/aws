variable "aws_default_region" {
  description = "AWS region for the EC2 key pair."
  type        = string
}

variable "key_name" {
  description = "EC2 key pair name for the imported public key."
  type        = string
}

variable "public_key" {
  description = "Base64-encoded SSH public key to register with EC2."
  type        = string
  sensitive   = true
}

variable "cloud_tags" {
  description = "Additional tags for resources that support tagging."
  type        = map(string)
  default     = {}
}
