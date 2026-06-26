variable "aws_region" {
  description = "AWS region for SOAR deployment."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Project name used for resource naming."
  type        = string
  default     = "soar-claude-aws"
}

variable "environment" {
  description = "Environment name."
  type        = string
  default     = "dev"
}

variable "owner" {
  description = "Resource owner tag."
  type        = string
  default     = "shekhar-peddi"
}

variable "anthropic_model" {
  description = "Claude model used by the SOAR analyst Lambda."
  type        = string
  default     = "claude-3-5-sonnet-20241022"
}

variable "soar_auto_remediation_enabled" {
  description = "Allow controlled remediation actions. Keep false for safe demos."
  type        = bool
  default     = false
}

variable "soar_notification_email" {
  description = "Optional analyst email address for SNS notifications."
  type        = string
  default     = null
}

variable "evidence_retention_days" {
  description = "Number of days to retain evidence objects in S3."
  type        = number
  default     = 180
}
