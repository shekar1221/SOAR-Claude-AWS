resource "aws_kms_key" "soar" {
  description             = "KMS key for ${local.name} SOAR evidence and secrets"
  deletion_window_in_days = 10
  enable_key_rotation     = true

  tags = merge(local.common_tags, {
    Name = "${local.name}-kms"
  })
}

resource "aws_kms_alias" "soar" {
  name          = "alias/${local.name}-soar"
  target_key_id = aws_kms_key.soar.key_id
}

resource "aws_s3_bucket" "evidence" {
  bucket = "${local.name}-evidence-${random_id.suffix.hex}"

  tags = merge(local.common_tags, {
    Name = "${local.name}-evidence"
  })
}

resource "aws_s3_bucket_public_access_block" "evidence" {
  bucket                  = aws_s3_bucket.evidence.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "evidence" {
  bucket = aws_s3_bucket.evidence.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "evidence" {
  bucket = aws_s3_bucket.evidence.id

  rule {
    apply_server_side_encryption_by_default {
      kms_master_key_id = aws_kms_key.soar.arn
      sse_algorithm     = "aws:kms"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "evidence" {
  bucket = aws_s3_bucket.evidence.id

  rule {
    id     = "evidence-retention"
    status = "Enabled"

    filter {
      prefix = "soar/incidents/"
    }

    expiration {
      days = var.evidence_retention_days
    }

    noncurrent_version_expiration {
      noncurrent_days = 30
    }
  }
}

module "soar_claude" {
  source = "./modules/soar_claude"

  name                     = local.name
  aws_region               = var.aws_region
  evidence_bucket_name     = aws_s3_bucket.evidence.bucket
  evidence_bucket_arn      = aws_s3_bucket.evidence.arn
  kms_key_arn              = aws_kms_key.soar.arn
  anthropic_model          = var.anthropic_model
  notification_email       = var.soar_notification_email
  auto_remediation_enabled = var.soar_auto_remediation_enabled
  lambda_source_dir        = "${path.root}/../src/lambda/soar_claude"
  tags                     = local.common_tags
}
