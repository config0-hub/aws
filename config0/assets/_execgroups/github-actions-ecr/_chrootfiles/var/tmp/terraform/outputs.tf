output "role_arn" {
  value = aws_iam_role.push.arn
}

output "region" {
  value = var.aws_default_region
}

output "registry" {
  value = split("/", data.aws_ecr_repository.target.repository_url)[0]
}

output "repository_uri" {
  value = data.aws_ecr_repository.target.repository_url
}
