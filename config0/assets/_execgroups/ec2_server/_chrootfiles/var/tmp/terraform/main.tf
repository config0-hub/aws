resource "aws_instance" "default" {
  ami                  = var.ami != null ? var.ami : data.aws_ami.default[0].id
  instance_type        = var.instance_type
  key_name             = var.ssh_key_name
  iam_instance_profile = var.iam_instance_profile
  user_data            = var.user_data

  subnet_id                   = var.subnet_id
  vpc_security_group_ids      = var.security_group_ids != null ? split(",", var.security_group_ids) : null
  associate_public_ip_address = var.associate_public_ip_address

  root_block_device {
    delete_on_termination = true
    volume_size           = var.disksize
    volume_type           = var.disktype
  }

  tags = merge(
    var.cloud_tags,
    # The starter's IAM policy requires this tag key and value for ssm:SendCommand.
    var.managed_tag_key != null && var.managed_tag_value != null ? { (var.managed_tag_key) = var.managed_tag_value } : {},
    {
      Name    = var.hostname
      Product = "ec2"
    },
  )
}
