output "role_arn" {
  description = "ARN of the IAM role for this access grant."
  value       = aws_iam_role.access.arn
}
