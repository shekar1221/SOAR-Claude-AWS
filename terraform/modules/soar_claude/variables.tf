variable "name" {
  description = "Name prefix."
  type        = string
}

variable "aws_region" {
  description = "AWS region."
  type        = string
}

variable "evidence_bucket_name" {
  description = "S3 bucket used for SOAR evidence."
  type        = string
}

variable "evidence_bucket_arn" {
  description = "S3 evidence bucket ARN."
  type        = string
}

variable "kms_key_arn" {
  description = "KMS key ARN used by the evidence bucket."
  type        = string
}

variable "anthropic_model" {
  description = "Claude model used for incident analysis."
  type        = string
}

variable "notification_email" {
  description = "Optional email address for SOAR SNS alerts."
  type        = string
  default     = null
}

variable "auto_remediation_enabled" {
  description = "Enable controlled remediation actions."
  type        = bool
  default     = false
}

variable "lambda_source_dir" {
  description = "Path to SOAR Lambda source directory."
  type        = string
}

variable "tags" {
  description = "Common tags."
  type        = map(string)
}
