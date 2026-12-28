# The workflow passes the public key as base64. EC2 expects the decoded text.
resource "aws_key_pair" "default" {
  key_name   = var.key_name
  public_key = base64decode(var.public_key)
}
