# SendCommand passes the task token to the instance as TASK_TOKEN.
# The state machine waits for the wrapper's callback and checks exit_code
# to decide whether the command succeeded.

resource "aws_sfn_state_machine" "ssm_ec2_exec" {
  name     = local.name_prefix
  type     = "STANDARD"
  role_arn = aws_iam_role.sfn_exec.arn

  definition = templatefile("${path.module}/statemachine.asl.json", {
    bucket_name        = aws_s3_bucket.logs.bucket
    ssm_log_group_name = local.ssm_log_group_name
  })

  logging_configuration {
    log_destination        = "${aws_cloudwatch_log_group.sfn.arn}:*"
    include_execution_data = true
    level                  = "ALL"
  }

  tags = local.tags
}
