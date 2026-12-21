locals {
  sorted_cloud_tags = [
    for k in sort(keys(var.cloud_tags)) : {
      key   = k
      value = var.cloud_tags[k]
    }
  ]

  # The Config0 tag takes precedence over the same key in cloud_tags.
  all_tags = merge(
    { for item in local.sorted_cloud_tags : item.key => item.value },
    {
      orchestrated_by = "config0"
    }
  )
}

provider "aws" {
  region = var.aws_default_region

  default_tags {
    tags = local.all_tags
  }

  ignore_tags {}
}

terraform {
  required_version = ">= 1.1.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    # The instance profile's propagation wait (main.tf).
    time = {
      source  = "hashicorp/time"
      version = "0.13.1"
    }
  }
}
