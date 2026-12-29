# Each installation owns a KMS key in the target account. Terraform reuses
# the key in state. An existing alias outside this state fails the apply.
# The handler uses the ARN on the install record to encrypt secrets.enc.json
# with SOPS. The instance role can decrypt with this key only.

resource "aws_kms_key" "sops" {
  description             = "SOPS seal key for Config0 SSM host-configuration payloads"
  enable_key_rotation     = true
  deletion_window_in_days = 7

  tags = local.tags
}

resource "aws_kms_alias" "sops" {
  name          = "alias/${local.name_prefix}-sops"
  target_key_id = aws_kms_key.sops.key_id
}
