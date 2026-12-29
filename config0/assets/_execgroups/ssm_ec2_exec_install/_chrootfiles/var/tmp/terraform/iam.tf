# AWS checks both resources on each SendCommand call. The state machine
# can run only AWS-RunShellScript and only on instances with the configured tag.

resource "aws_iam_role" "sfn_exec" {
  name = "${local.name_prefix}-sfn-exec"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "states.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })

  tags = local.tags
}

resource "aws_iam_role_policy" "sfn_send_command" {
  name = "ssm-send-command"
  role = aws_iam_role.sfn_exec.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "SendCommandDocument"
        Effect   = "Allow"
        Action   = ["ssm:SendCommand"]
        Resource = "arn:aws:ssm:${var.aws_region}::document/AWS-RunShellScript"
      },
      {
        Sid      = "SendCommandTaggedInstances"
        Effect   = "Allow"
        Action   = ["ssm:SendCommand"]
        Resource = "arn:aws:ec2:${var.aws_region}:${local.account_id}:instance/*"
        Condition = {
          StringEquals = {
            "ssm:resourceTag/${var.managed_tag_key}" = var.managed_tag_value
          }
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "sfn_logging" {
  name = "cloudwatch-logs-delivery"
  role = aws_iam_role.sfn_exec.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "SfnLogDelivery"
        Effect = "Allow"
        Action = [
          "logs:CreateLogDelivery",
          "logs:GetLogDelivery",
          "logs:UpdateLogDelivery",
          "logs:DeleteLogDelivery",
          "logs:ListLogDeliveries",
          "logs:PutResourcePolicy",
          "logs:DescribeResourcePolicies",
          "logs:DescribeLogGroups",
        ]
        Resource = "*"
      }
    ]
  })
}

# The instance wrapper returns the task token. The state machine waits for
# the callback instead of polling SSM for command status.

resource "aws_iam_role" "instance" {
  name = "${local.name_prefix}-instance"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "ec2.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })

  tags = local.tags
}

resource "aws_iam_role_policy_attachment" "instance_ssm_core" {
  role       = aws_iam_role.instance.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "instance_task_token_callback" {
  name = "sfn-task-token-callback"
  role = aws_iam_role.instance.id

  # AWS does not support a state machine or execution ARN for these actions.
  # The task token identifies the waiting task. TimeoutSecondsPath sets the
  # deadline, so the wrapper does not send heartbeats.
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "SendTaskOutcome"
        Effect = "Allow"
        Action = [
          "states:SendTaskSuccess",
          "states:SendTaskFailure",
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy" "instance_bucket_access" {
  name = "payload-and-output-bucket"
  role = aws_iam_role.instance.id

  # The wrapper knows each key under <date>/<run-id>/attempt-<n>/ and
  # needs no ListBucket permission. SSM writes separately under native-output/.
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadPayloadPrefix"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.logs.arn}/*/*/attempt-*/payload"
      },
      {
        Sid      = "WriteRunManifest"
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = "${aws_s3_bucket.logs.arn}/*/*/attempt-*/manifest.json"
      },
      {
        # The wrapper uploads stdout and stderr alongside the manifest.
        Sid    = "WriteRunLogs"
        Effect = "Allow"
        Action = ["s3:PutObject"]
        Resource = [
          "${aws_s3_bucket.logs.arn}/*/*/attempt-*/stdout.log",
          "${aws_s3_bucket.logs.arn}/*/*/attempt-*/stderr.log",
        ]
      },
      {
        Sid      = "WriteNativeOutput"
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = "${aws_s3_bucket.logs.arn}/native-output/*"
      }
    ]
  })
}

resource "aws_iam_role_policy" "instance_ssm_output_logs" {
  name = "ssm-output-log-delivery"
  role = aws_iam_role.instance.id

  # The SSM agent calls DescribeLogGroups and CreateLogGroup even when
  # Terraform has already created the group. DescribeLogGroups needs "*".
  # Use the explicit log-stream ARN for delivery and the group ARN for
  # DescribeLogStreams. A group-only grant failed delivery on a live instance.
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "SsmOutputLogGroupsList"
        Effect   = "Allow"
        Action   = ["logs:DescribeLogGroups"]
        Resource = "*"
      },
      {
        Sid    = "SsmOutputLogStreamDelivery"
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents",
        ]
        Resource = "${aws_cloudwatch_log_group.ssm.arn}:log-stream:*"
      },
      {
        Sid      = "SsmOutputLogGroupDescribe"
        Effect   = "Allow"
        Action   = ["logs:DescribeLogStreams"]
        Resource = "${aws_cloudwatch_log_group.ssm.arn}:*"
      }
    ]
  })
}

resource "aws_iam_instance_profile" "instance" {
  name = "${local.name_prefix}-instance"
  role = aws_iam_role.instance.name

  tags = local.tags
}
