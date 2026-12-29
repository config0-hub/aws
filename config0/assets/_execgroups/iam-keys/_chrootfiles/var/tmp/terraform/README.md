# IAM user and access key

The `iam-keys` execgroup creates an IAM user under `/system/`, creates an
access key and attaches a managed policy to the user. The module requires
OpenTofu or Terraform `>= 1.1.0` and `hashicorp/aws ~> 5.0`.

## Example

```hcl
module "iam_user" {
  source = "./path/to/module"

  iam_name    = "artifact-reader"
  policy_name = "read-artifacts"
  policy = base64encode(jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject"]
      Resource = "arn:aws:s3:::example-bucket/artifacts/*"
    }]
  }))
}
```

## Inputs

| Name | Type | Default | Purpose |
|------|------|---------|---------|
| `policy` | `string` | See below | Base64-encoded JSON policy |
| `policy_name` | `string` | `eval-config0-user` | IAM policy name |
| `iam_name` | `string` | `test-config0-user` | IAM username |
| `aws_default_region` | `string` | `us-east-1` | AWS provider region |
| `cloud_tags` | `map(string)` | `{}` | Default tags for AWS resources that support tagging |

The module default allows all S3, ECR, EC2, SSM, EKS, RDS and DynamoDB actions
on all resources. The `aws_iam` workflow supplies its own policy instead. Its
default includes Lambda rather than DynamoDB. To restrict access, supply a
policy with the actions and resources the user needs.

## Outputs

The module declares no Terraform outputs. The `aws_iam` workflow maps the access
key ID and secret from Terraform state into the credentials record.

## License

Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
