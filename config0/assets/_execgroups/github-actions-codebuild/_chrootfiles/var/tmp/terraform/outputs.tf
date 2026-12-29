output "project_arn" {
  value = aws_codebuild_project.runner.arn
}

output "runs_on" {
  value = "codebuild-${aws_codebuild_project.runner.name}-$${{ github.run_id }}-$${{ github.run_attempt }}"
}

output "log_group" {
  value = aws_cloudwatch_log_group.runner.name
}
