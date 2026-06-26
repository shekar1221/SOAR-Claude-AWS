output "aws_account_id" {
  description = "AWS account ID."
  value       = data.aws_caller_identity.current.account_id
}

output "evidence_bucket_name" {
  description = "S3 evidence bucket name."
  value       = aws_s3_bucket.evidence.bucket
}

output "kms_key_arn" {
  description = "SOAR KMS key ARN."
  value       = aws_kms_key.soar.arn
}

output "state_machine_arn" {
  description = "SOAR Step Functions state machine ARN."
  value       = module.soar_claude.state_machine_arn
}

output "lambda_name" {
  description = "SOAR Claude analyst Lambda name."
  value       = module.soar_claude.lambda_name
}

output "anthropic_secret_name" {
  description = "Secrets Manager secret name where the Anthropic API key must be stored."
  value       = module.soar_claude.anthropic_secret_name
}

output "notification_topic_arn" {
  description = "SNS topic ARN for SOAR notifications."
  value       = module.soar_claude.notification_topic_arn
}
