variable "key_name" {
  description = "Name of the EC2 key pair. EC2 key pair names are unique per account and region."
  type        = string
}

variable "key_type" {
  description = "Key algorithm for the EC2-generated pair."
  type        = string
  default     = "rsa"
}

variable "aws_default_region" {
  description = "AWS region for both the EC2 key pair and its SSM parameter."
  type        = string
}
