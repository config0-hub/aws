# Input variables
variable "hostname" {
  description = "Hostname for the EC2 instance, used in Name tag."
  type        = string
}

variable "ssh_key_name" {
  description = "Name of the SSH key pair to use for the instance (null launches without one)."
  type        = string
  default     = null
}

variable "aws_default_region" {
  description = "AWS region for the EC2 instance."
  type        = string
  default     = "us-east-2"
}

variable "ami" {
  description = "AMI ID to launch; when null the AMI data source picks the newest image matching ami_filter and ami_owner."
  type        = string
  default     = null
}

variable "associate_public_ip_address" {
  description = "Whether to associate a public IP address with the instance."
  type        = bool
  default     = true
}

variable "instance_type" {
  description = "EC2 instance type."
  type        = string
  default     = "t3.micro"
}

variable "disktype" {
  description = "EBS volume type for the root block device."
  type        = string
  default     = "gp2"
}

variable "disksize" {
  description = "Size of the root EBS volume in GiB."
  type        = number
  default     = 20
}

variable "user_data" {
  description = "User data passed to the EC2 instance at launch. The AWS provider handles base64 encoding."
  type        = string
  default     = null
}

variable "ami_filter" {
  description = "Name pattern for selecting the newest matching HVM image."
  type        = string
  default     = "ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"
}

variable "ami_owner" {
  description = "AWS account ID of the AMI owner. The default is Canonical."
  type        = string
  default     = "099720109477" # Canonical
}

variable "iam_instance_profile" {
  description = "IAM instance profile to attach to the instance."
  type        = string
  default     = null
}

variable "subnet_id" {
  description = "VPC Subnet ID to launch the instance in."
  type        = string
  default     = null
}

variable "security_group_ids" {
  description = "Comma-separated list of security group IDs to associate with the instance."
  type        = string
  default     = null
}

variable "managed_tag_key" {
  description = "Tag key for the SSM executor. Supply both managed tag fields to apply the tag."
  type        = string
  default     = null
}

variable "managed_tag_value" {
  description = "Value of the instance tag named by managed_tag_key."
  type        = string
  default     = null
}

variable "cloud_tags" {
  description = "Additional tags for resources that support tagging."
  type        = map(string)
  default     = {}
}
