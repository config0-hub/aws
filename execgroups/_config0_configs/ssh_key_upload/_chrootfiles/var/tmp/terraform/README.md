# Import an SSH public key into EC2

The `ssh_key_upload` execgroup decodes a base64-encoded public key and
registers it as `aws_key_pair.default`. Supply the public key only. The
module neither generates nor uploads a private key.

## Example

```hcl
module "aws_key_pair" {
  source = "./path/to/module"

  aws_default_region = "eu-west-1"
  key_name           = "my-key-pair"
  public_key         = filebase64("${path.module}/my-key.pub")
}
```

## Requirements

OpenTofu or Terraform `>= 1.1.0` and `hashicorp/aws ~> 5.0`.

## Inputs

| Name | Type | Default | Purpose |
|------|------|---------|---------|
| `aws_default_region` | `string` | Required | EC2 region |
| `key_name` | `string` | Required | Key pair name in EC2 |
| `public_key` | `string` | Required | Base64-encoded public key. Terraform treats this input as sensitive. |
| `cloud_tags` | `map(string)` | `{}` | Default tags for AWS resources that support tagging |

The module declares no Terraform outputs.

## License

Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
