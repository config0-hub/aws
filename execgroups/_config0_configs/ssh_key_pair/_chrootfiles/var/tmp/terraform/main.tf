# Omit public_key_material so EC2 generates the pair and stores the private
# key at /ec2/keypair/<key_pair_id> in Parameter Store. EC2 deletes the
# parameter with the pair. The private key never enters Terraform state.
resource "awscc_ec2_key_pair" "this" {
  key_name = var.key_name
  key_type = var.key_type

  # Every property is create-only, tags included: a changed tag replaces the
  # key pair, and with it the private half. The tags stay fixed.
  tags = [
    { key = "ManagedBy", value = "config0" },
    { key = "Component", value = "ssh-key-pair" },
  ]
}

# The public half, read back from EC2.
data "aws_key_pair" "this" {
  key_pair_id        = awscc_ec2_key_pair.this.key_pair_id
  include_public_key = true
}
