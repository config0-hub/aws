data "aws_caller_identity" "current" {}

locals {
  account   = data.aws_caller_identity.current.account_id
  log_group = "/aws/codebuild/${var.codebuild_name}"
}

resource "aws_cloudwatch_log_group" "runner" {
  name = local.log_group
}

resource "aws_iam_role" "runner" {
  name_prefix = "codebuild-gha-"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "codebuild.amazonaws.com" }
      Action    = "sts:AssumeRole"
      Condition = {
        StringEquals = {
          "aws:SourceAccount" = local.account
          "aws:SourceArn"     = "arn:aws:codebuild:${var.aws_default_region}:${local.account}:project/${var.codebuild_name}"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "runner" {
  name = "connection-and-logs"
  role = aws_iam_role.runner.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["codeconnections:GetConnection", "codeconnections:GetConnectionToken"]
        Resource = var.connection_arn
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.runner.arn}:*"
      }
    ]
  })
}

resource "aws_codebuild_project" "runner" {
  name         = var.codebuild_name
  service_role = aws_iam_role.runner.arn
  depends_on   = [aws_iam_role_policy.runner]

  lifecycle {
    precondition {
      condition     = split(":", var.connection_arn)[4] == local.account
      error_message = "The connection must belong to the project account."
    }
  }

  artifacts { type = "NO_ARTIFACTS" }

  environment {
    type            = "LINUX_CONTAINER"
    image           = "aws/codebuild/standard:7.0"
    compute_type    = "BUILD_GENERAL1_SMALL"
    privileged_mode = false
  }

  source {
    type     = "GITHUB"
    location = "https://github.com/${var.github_repository}.git"
    auth {
      type     = "CODECONNECTIONS"
      resource = var.connection_arn
    }
  }

  logs_config {
    cloudwatch_logs {
      status     = "ENABLED"
      group_name = aws_cloudwatch_log_group.runner.name
    }
  }
}

resource "aws_codebuild_webhook" "runner" {
  project_name = aws_codebuild_project.runner.name
  filter_group {
    filter {
      type    = "EVENT"
      pattern = "WORKFLOW_JOB_QUEUED"
    }
  }
}
