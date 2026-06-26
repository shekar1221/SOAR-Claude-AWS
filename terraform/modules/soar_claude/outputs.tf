output "lambda_name" {
  description = "SOAR Lambda function name."
  value       = aws_lambda_function.soar.function_name
}

output "lambda_arn" {
  description = "SOAR Lambda function ARN."
  value       = aws_lambda_function.soar.arn
}

output "state_machine_arn" {
  description = "SOAR Step Functions state machine ARN."
  value       = aws_sfn_state_machine.soar.arn
}

output "anthropic_secret_name" {
  description = "Secrets Manager secret name for Anthropic API key."
  value       = aws_secretsmanager_secret.anthropic_api_key.name
}

output "notification_topic_arn" {
  description = "SNS notification topic ARN."
  value       = aws_sns_topic.notifications.arn
}
