# Step Functions delivers execution history under /aws/vendedlogs/states/.
resource "aws_cloudwatch_log_group" "sfn" {
  name              = local.sfn_log_group_name
  retention_in_days = var.log_retention_days

  tags = local.tags
}

# The SSM agent writes command output separately from execution history.
resource "aws_cloudwatch_log_group" "ssm" {
  name              = local.ssm_log_group_name
  retention_in_days = var.log_retention_days

  tags = local.tags
}
