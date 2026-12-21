variable "policy" {
  description = "Base64-encoded JSON policy to attach to the IAM user."
  type        = string
  default     = "eyJWZXJzaW9uIjogIjIwMTItMTAtMTciLCAiU3RhdGVtZW50IjogW3siQWN0aW9uIjogWyJzMzoqIiwgImVjcjoqIiwgImVjMjoqIiwgInNzbToqIiwgImVrczoqIiwgInJkczoqIiwgImR5bmFtb2RiOioiXSwgIlJlc291cmNlIjogIioiLCAiRWZmZWN0IjogIkFsbG93In1dfQ=="
}

variable "policy_name" {
  description = "Name of the IAM policy to create."
  type        = string
  default     = "eval-config0-user"
}

variable "iam_name" {
  description = "Name of the IAM user under the /system/ path."
  type        = string
  default     = "test-config0-user"
}

variable "aws_default_region" {
  description = "AWS region for the AWS provider."
  type        = string
  default     = "us-east-1"
}

variable "cloud_tags" {
  description = "Additional tags for resources that support tagging."
  type        = map(string)
  default     = {}
}
