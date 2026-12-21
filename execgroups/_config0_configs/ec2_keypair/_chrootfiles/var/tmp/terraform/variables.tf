variable "key_name" {
  description = "Name under which EC2 registers the generated RSA public key."
  type        = string
}

variable "aws_default_region" {
  description = "AWS region for the EC2 key pair."
  type        = string
  default     = "ap-northeast-1"
}
