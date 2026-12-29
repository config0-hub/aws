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
  # cloudposse/codebuild/aws 2.0.2 needs OpenTofu or Terraform >= 1.3
  required_version = ">= 1.3"

  required_providers {
    aws = {
      source = "hashicorp/aws"
      # cloudposse/codebuild/aws 2.0.2 needs >= 5.0. No lock file pins the
      # provider, so init resolves the newest release that satisfies this.
      version = ">= 5.0"
    }
  }
}
