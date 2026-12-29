# The lambda-build order uploads three zip files under a new S3 prefix for
# each execution. A changed object key tells Terraform to update the code.
# Lambda supplies AWS_REGION to the handlers at runtime.

resource "aws_lambda_function" "starter" {
  function_name = local.starter_function_name
  role          = aws_iam_role.starter.arn
  runtime       = "python3.15"
  handler       = "handler.handler"
  s3_bucket     = var.s3_bucket
  s3_key        = var.s3_key_starter
  timeout       = var.lambda_timeout_seconds

  environment {
    variables = {
      TOKEN_TABLE        = aws_dynamodb_table.tokens.name
      OUTPUT_BUCKET      = aws_s3_bucket.logs.bucket
      SSM_LOG_GROUP_NAME = local.ssm_log_group_name
    }
  }

  tags = local.tags

  depends_on = [aws_cloudwatch_log_group.starter]
}

resource "aws_lambda_function" "callback" {
  function_name = local.callback_function_name
  role          = aws_iam_role.callback.arn
  runtime       = "python3.15"
  handler       = "handler.handler"
  s3_bucket     = var.s3_bucket
  s3_key        = var.s3_key_callback
  timeout       = var.lambda_timeout_seconds

  environment {
    variables = {
      TOKEN_TABLE = aws_dynamodb_table.tokens.name
    }
  }

  tags = local.tags

  depends_on = [aws_cloudwatch_log_group.callback]
}

resource "aws_lambda_function" "fallback" {
  function_name = local.fallback_function_name
  role          = aws_iam_role.fallback.arn
  runtime       = "python3.15"
  handler       = "handler.handler"
  s3_bucket     = var.s3_bucket
  s3_key        = var.s3_key_fallback
  timeout       = var.lambda_timeout_seconds

  environment {
    variables = {
      TOKEN_TABLE = aws_dynamodb_table.tokens.name
    }
  }

  tags = local.tags

  depends_on = [aws_cloudwatch_log_group.fallback]
}
