locals {
  account_id = data.aws_caller_identity.current.account_id

  # Leave room for install_name in the 64-character EventBridge rule name.
  # Only the S3 bucket needs an account ID to distinguish it across accounts.
  name_prefix = "ssm_ec2_exec_eventbridge-${var.install_name}"

  bucket_name = "ssm-ec2-exec-eventbridge-logs-${local.account_id}-${var.install_name}"

  dynamodb_table_name = "ssm_ec2_exec_eventbridge_tokens-${var.install_name}"

  starter_function_name  = "${local.name_prefix}-starter"
  callback_function_name = "${local.name_prefix}-callback"
  fallback_function_name = "${local.name_prefix}-fallback"

  sfn_log_group_name = "/aws/vendedlogs/states/ssm_ec2_exec_eventbridge-${var.install_name}"
  ssm_log_group_name = "/ssm/ssm_ec2_exec_eventbridge-${var.install_name}"

  tags = {
    ManagedBy = "config0"
    Component = "ssm-ec2-exec-eventbridge"
  }
}
