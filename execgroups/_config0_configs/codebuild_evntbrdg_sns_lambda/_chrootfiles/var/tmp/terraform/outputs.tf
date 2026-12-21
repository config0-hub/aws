output "sns_topic_arn" {
  description = "ARN of the created SNS topic."
  value       = aws_sns_topic.builds.arn
}

output "cloudwatch_name" {
  description = "Name of the EventBridge rule for CodeBuild state changes."
  value       = aws_cloudwatch_event_rule.builds.name
}

output "cloudwatch_arn" {
  description = "ARN of the EventBridge rule for CodeBuild state changes."
  value       = aws_cloudwatch_event_rule.builds.arn
}

output "sns_topic_subscription" {
  description = "SNS topic ARN and Lambda endpoint ARN, separated by an arrow."
  value       = "${aws_sns_topic_subscription.sns.topic_arn} -> ${aws_sns_topic_subscription.sns.endpoint}"
}

output "endpoint" {
  description = "ARN of the Lambda function subscribed to the topic."
  value       = aws_sns_topic_subscription.sns.endpoint
}
