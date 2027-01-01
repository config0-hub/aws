# The server record's ids, as the ec2_server execgroup outputs them, and the
# server's own queue URL beside them.

output "instance_id" {
  description = "EC2 instance ID."
  value       = aws_instance.server.id
}

output "private_ip" {
  description = "Private IPv4 address of the EC2 instance."
  value       = aws_instance.server.private_ip
}

output "public_ip" {
  description = "The public IP address of the instance (empty without the public-subnet option)."
  value       = aws_instance.server.public_ip
}

output "account_id" {
  description = "ID of the AWS account that owns the instance."
  value       = data.aws_caller_identity.current.account_id
}

output "region" {
  description = "AWS region of the EC2 instance."
  value       = data.aws_region.current.name
}

output "instance_profile" {
  description = "IAM instance profile attached to the instance."
  value       = aws_instance.server.iam_instance_profile
}

output "iam_role_arn" {
  description = "ARN of the IAM role the agent server assumes."
  value       = aws_iam_role.server.arn
}

output "queue_url" {
  description = "URL of the agent server's SQS queue."
  value       = aws_sqs_queue.server.url
}

output "max_concurrent" {
  description = "The orders the server was created to run at once (null on a server created before the tag)."
  value       = try(tonumber(aws_instance.server.tags["MaxConcurrent"]), null)
}
