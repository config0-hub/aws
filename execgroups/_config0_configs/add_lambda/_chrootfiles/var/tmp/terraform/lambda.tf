# Use a new group, never adopt or collide with an existing Lambda default
# group. The function references it so Terraform destroys the function first.
resource "aws_cloudwatch_log_group" "default" {
  count       = var.manage_log_group ? 1 : 0
  name_prefix = "/aws/lambda/${var.lambda_name}-"
  tags        = local.all_tags
}

resource "aws_lambda_function" "default" {
  function_name = var.lambda_name
  layers        = var.lambda_layers != null ? split(",", var.lambda_layers) : []
  timeout       = var.lambda_timeout
  memory_size   = var.memory_size
  s3_bucket     = var.s3_bucket
  s3_key        = var.s3_key
  role          = aws_iam_role.lambda.arn
  handler       = var.handler
  runtime       = var.runtime
  publish       = true
  depends_on    = [aws_iam_role_policy_attachment.default]

  dynamic "logging_config" {
    for_each = aws_cloudwatch_log_group.default

    content {
      log_format = "Text"
      log_group  = logging_config.value.name
    }
  }

  dynamic "environment" {
    for_each = length(var.lambda_env_vars) > 0 ? [true] : []

    content {
      variables = var.lambda_env_vars
    }
  }

  tags = local.all_tags
}

