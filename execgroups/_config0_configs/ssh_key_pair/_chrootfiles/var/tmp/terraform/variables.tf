variable "key_name" {
  description = "Name of the EC2 key pair. EC2 key pair names are unique per account and region."
  type        = string
}

variable "key_type" {
  description = "Type of key pair EC2 generates."
  type        = string
  default     = "rsa"
}

variable "aws_default_region" {
  description = "AWS region of the key pair and of its SSM parameter."
  type        = string
}
