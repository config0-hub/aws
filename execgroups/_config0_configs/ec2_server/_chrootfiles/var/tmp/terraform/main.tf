# EC2 Instance resource
resource "aws_instance" "default" {
  ami                         = var.ami != null ? var.ami : data.aws_ami.default[0].id
  instance_type               = var.instance_type
  associate_public_ip_address = var.associate_public_ip_address
  key_name                    = var.ssh_key_name

  subnet_id              = var.subnet_id
  vpc_security_group_ids = var.security_group_ids != null ? split(",", var.security_group_ids) : null
  user_data              = var.user_data

  root_block_device {
    delete_on_termination = true
    volume_size           = var.disksize
    volume_type           = var.disktype
  }

  iam_instance_profile = var.iam_instance_profile

  tags = merge(
    var.cloud_tags,
    # Executor managed tag — the SSM starter's SendCommand instance condition
    # matches on exactly this key/value; applied only when both are supplied.
    var.managed_tag_key != null && var.managed_tag_value != null ? { (var.managed_tag_key) = var.managed_tag_value } : {},
    {
      Name    = var.hostname
      Product = "ec2"
    },
  )
}

