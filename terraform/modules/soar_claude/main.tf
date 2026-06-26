data "aws_partition" "current" {}

resource "aws_secretsmanager_secret" "anthropic_api_key" {
  name        = "${var.name}/soar/anthropic-api-key"
  description = "Anthropic API key for SOAR Claude analyst. Store the value after deploy."
  kms_key_id  = var.kms_key_arn

  tags = merge(var.tags, {
    Name = "${var.name}-anthropic-api-key"
  })
}

resource "aws_sns_topic" "notifications" {
  name              = "${var.name}-soar-notifications"
  kms_master_key_id = var.kms_key_arn

  tags = merge(var.tags, {
    Name = "${var.name}-soar-notifications"
  })
}

resource "aws_sns_topic_subscription" "email" {
  count = var.notification_email == null ? 0 : 1

  topic_arn = aws_sns_topic.notifications.arn
  protocol  = "email"
  endpoint  = var.notification_email
}

data "aws_iam_policy_document" "lambda_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda" {
  name               = "${var.name}-soar-claude-lambda"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json

  tags = merge(var.tags, {
    Name = "${var.name}-soar-claude-lambda"
  })
}

resource "aws_iam_role_policy_attachment" "lambda_basic" {
  role       = aws_iam_role.lambda.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

data "aws_iam_policy_document" "lambda" {
  statement {
    sid = "EvidenceBucketAccess"
    actions = [
      "s3:GetObject",
      "s3:ListBucket",
      "s3:PutObject"
    ]
    resources = [
      var.evidence_bucket_arn,
      "${var.evidence_bucket_arn}/*"
    ]
  }

  statement {
    sid = "KmsAccess"
    actions = [
      "kms:Decrypt",
      "kms:DescribeKey",
      "kms:Encrypt",
      "kms:GenerateDataKey"
    ]
    resources = [var.kms_key_arn]
  }

  statement {
    sid       = "ReadAnthropicSecret"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.anthropic_api_key.arn]
  }

  statement {
    sid = "SecurityRead"
    actions = [
      "ec2:DescribeInstances",
      "ec2:DescribeNetworkInterfaces",
      "ec2:DescribeSecurityGroups",
      "guardduty:GetFindings",
      "guardduty:ListDetectors",
      "guardduty:ListFindings",
      "iam:GetAccessKeyLastUsed",
      "iam:GetUser",
      "securityhub:BatchUpdateFindings",
      "securityhub:GetFindings",
      "securityhub:UpdateFindings"
    ]
    resources = ["*"]
  }

  statement {
    sid       = "NotifyAnalysts"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.notifications.arn]
  }

  dynamic "statement" {
    for_each = var.auto_remediation_enabled ? [1] : []

    content {
      sid = "ControlledRemediation"
      actions = [
        "ec2:CreateTags",
        "ec2:ModifyInstanceAttribute",
        "ec2:RevokeSecurityGroupEgress",
        "ec2:RevokeSecurityGroupIngress",
        "iam:UpdateAccessKey"
      ]
      resources = ["*"]
    }
  }
}

resource "aws_iam_policy" "lambda" {
  name        = "${var.name}-soar-claude-lambda"
  description = "Permissions for Claude-powered SOAR analyst Lambda"
  policy      = data.aws_iam_policy_document.lambda.json

  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "lambda" {
  role       = aws_iam_role.lambda.name
  policy_arn = aws_iam_policy.lambda.arn
}

data "archive_file" "lambda" {
  type        = "zip"
  source_dir  = var.lambda_source_dir
  output_path = "${path.module}/${var.name}-soar-claude.zip"
}

resource "aws_lambda_function" "soar" {
  function_name    = "${var.name}-soar-claude"
  role             = aws_iam_role.lambda.arn
  handler          = "index.handler"
  runtime          = "python3.12"
  filename         = data.archive_file.lambda.output_path
  source_code_hash = data.archive_file.lambda.output_base64sha256
  timeout          = 90
  memory_size      = 512

  environment {
    variables = {
      ANTHROPIC_API_KEY_SECRET_ARN = aws_secretsmanager_secret.anthropic_api_key.arn
      ANTHROPIC_MODEL              = var.anthropic_model
      AWS_REGION_NAME              = var.aws_region
      AUTO_REMEDIATION_ENABLED     = tostring(var.auto_remediation_enabled)
      EVIDENCE_BUCKET              = var.evidence_bucket_name
      SNS_TOPIC_ARN                = aws_sns_topic.notifications.arn
    }
  }

  tags = merge(var.tags, {
    Name = "${var.name}-soar-claude"
  })

  depends_on = [
    aws_iam_role_policy_attachment.lambda_basic,
    aws_iam_role_policy_attachment.lambda
  ]
}

data "aws_iam_policy_document" "sfn_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["states.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "sfn" {
  name               = "${var.name}-soar-sfn"
  assume_role_policy = data.aws_iam_policy_document.sfn_assume_role.json

  tags = merge(var.tags, {
    Name = "${var.name}-soar-sfn"
  })
}

data "aws_iam_policy_document" "sfn" {
  statement {
    sid       = "InvokeSoarLambda"
    actions   = ["lambda:InvokeFunction"]
    resources = [aws_lambda_function.soar.arn]
  }
}

resource "aws_iam_policy" "sfn" {
  name        = "${var.name}-soar-sfn"
  description = "Step Functions permissions for SOAR workflow"
  policy      = data.aws_iam_policy_document.sfn.json

  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "sfn" {
  role       = aws_iam_role.sfn.name
  policy_arn = aws_iam_policy.sfn.arn
}

resource "aws_sfn_state_machine" "soar" {
  name     = "${var.name}-soar-claude-workflow"
  role_arn = aws_iam_role.sfn.arn
  type     = "STANDARD"

  definition = jsonencode({
    Comment = "SOAR workflow using Claude to triage AWS security findings"
    StartAt = "NormalizeFinding"
    States = {
      NormalizeFinding = {
        Type     = "Task"
        Resource = "arn:aws:states:::lambda:invoke"
        Parameters = {
          FunctionName = aws_lambda_function.soar.arn
          Payload = {
            action    = "normalize"
            "event.$" = "$"
          }
        }
        OutputPath = "$.Payload"
        Next       = "ClaudeTriage"
      }
      ClaudeTriage = {
        Type     = "Task"
        Resource = "arn:aws:states:::lambda:invoke"
        Parameters = {
          FunctionName = aws_lambda_function.soar.arn
          Payload = {
            action       = "analyze"
            "incident.$" = "$"
          }
        }
        OutputPath = "$.Payload"
        Next       = "PrepareResponse"
      }
      PrepareResponse = {
        Type     = "Task"
        Resource = "arn:aws:states:::lambda:invoke"
        Parameters = {
          FunctionName = aws_lambda_function.soar.arn
          Payload = {
            action       = "respond"
            "incident.$" = "$"
          }
        }
        OutputPath = "$.Payload"
        Next       = "StoreEvidence"
      }
      StoreEvidence = {
        Type     = "Task"
        Resource = "arn:aws:states:::lambda:invoke"
        Parameters = {
          FunctionName = aws_lambda_function.soar.arn
          Payload = {
            action       = "store_evidence"
            "incident.$" = "$"
          }
        }
        OutputPath = "$.Payload"
        End        = true
      }
    }
  })

  tags = merge(var.tags, {
    Name = "${var.name}-soar-claude-workflow"
  })

  depends_on = [aws_iam_role_policy_attachment.sfn]
}

data "aws_iam_policy_document" "events_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["events.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "events" {
  name               = "${var.name}-soar-events"
  assume_role_policy = data.aws_iam_policy_document.events_assume_role.json

  tags = merge(var.tags, {
    Name = "${var.name}-soar-events"
  })
}

data "aws_iam_policy_document" "events" {
  statement {
    actions   = ["states:StartExecution"]
    resources = [aws_sfn_state_machine.soar.arn]
  }
}

resource "aws_iam_policy" "events" {
  name        = "${var.name}-soar-events"
  description = "EventBridge permissions to start SOAR workflow"
  policy      = data.aws_iam_policy_document.events.json

  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "events" {
  role       = aws_iam_role.events.name
  policy_arn = aws_iam_policy.events.arn
}

resource "aws_cloudwatch_event_rule" "securityhub" {
  name        = "${var.name}-securityhub-findings"
  description = "Route Security Hub findings to SOAR workflow"

  event_pattern = jsonencode({
    source      = ["aws.securityhub"]
    detail-type = ["Security Hub Findings - Imported"]
    detail = {
      findings = {
        Severity = {
          Label = ["MEDIUM", "HIGH", "CRITICAL"]
        }
      }
    }
  })

  tags = merge(var.tags, {
    Name = "${var.name}-securityhub-findings"
  })
}

resource "aws_cloudwatch_event_target" "securityhub" {
  rule     = aws_cloudwatch_event_rule.securityhub.name
  arn      = aws_sfn_state_machine.soar.arn
  role_arn = aws_iam_role.events.arn
}

resource "aws_cloudwatch_event_rule" "guardduty" {
  name        = "${var.name}-guardduty-findings"
  description = "Route GuardDuty findings to SOAR workflow"

  event_pattern = jsonencode({
    source      = ["aws.guardduty"]
    detail-type = ["GuardDuty Finding"]
    detail = {
      severity = [{ numeric = [">=", 4] }]
    }
  })

  tags = merge(var.tags, {
    Name = "${var.name}-guardduty-findings"
  })
}

resource "aws_cloudwatch_event_target" "guardduty" {
  rule     = aws_cloudwatch_event_rule.guardduty.name
  arn      = aws_sfn_state_machine.soar.arn
  role_arn = aws_iam_role.events.arn
}

resource "aws_cloudwatch_dashboard" "soar" {
  dashboard_name = "${var.name}-soar"

  dashboard_body = jsonencode({
    widgets = [
      {
        type   = "text"
        x      = 0
        y      = 0
        width  = 24
        height = 3
        properties = {
          markdown = "# ${var.name} SOAR + Claude\nSecurity Hub and GuardDuty findings triaged by Step Functions, Lambda, and Claude."
        }
      },
      {
        type   = "metric"
        x      = 0
        y      = 3
        width  = 12
        height = 6
        properties = {
          region = var.aws_region
          title  = "SOAR Lambda Errors"
          metrics = [
            ["AWS/Lambda", "Errors", "FunctionName", aws_lambda_function.soar.function_name]
          ]
          stat   = "Sum"
          period = 300
        }
      },
      {
        type   = "metric"
        x      = 12
        y      = 3
        width  = 12
        height = 6
        properties = {
          region = var.aws_region
          title  = "SOAR Workflow Executions"
          metrics = [
            ["AWS/States", "ExecutionsStarted", "StateMachineArn", aws_sfn_state_machine.soar.arn]
          ]
          stat   = "Sum"
          period = 300
        }
      }
    ]
  })
}
