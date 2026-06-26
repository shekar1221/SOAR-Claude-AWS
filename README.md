# SOAR + Claude + AWS

Standalone enterprise SOAR project using AWS and Anthropic Claude.

This project routes AWS Security Hub and GuardDuty findings into an automated response workflow. A Python Lambda normalizes the finding, selects a playbook, asks Claude for structured analyst triage, prepares a response plan, stores evidence in S3, updates Security Hub when applicable, and sends SNS notifications.

## What It Builds

- KMS key for encryption.
- S3 bucket for SOAR evidence bundles.
- Secrets Manager secret for the Anthropic API key.
- SNS topic for analyst notification.
- Python Lambda for SOAR playbook logic and Claude API calls.
- Step Functions state machine for normalize, analyze, respond, and store-evidence stages.
- EventBridge rules for Security Hub and GuardDuty findings.
- CloudWatch dashboard for workflow and Lambda health.
- Sample events and scenario-by-scenario documentation.
- GitHub Actions validation workflow.

## Architecture

```mermaid
flowchart LR
    SecurityHub["Security Hub"] --> EventBridge["EventBridge"]
    GuardDuty["GuardDuty"] --> EventBridge
    EventBridge --> StepFunctions["Step Functions"]
    StepFunctions --> Lambda["SOAR Lambda"]
    Lambda --> Claude["Claude Messages API"]
    Lambda --> S3["S3 Evidence"]
    Lambda --> SNS["SNS Notification"]
    Lambda --> SecurityHubUpdate["Security Hub Update"]
```

## Repository Layout

```text
.
|-- README.md
|-- docs/
|   |-- SOAR_CLAUDE_AWS.md
|   `-- SOAR_SCENARIOS.md
|-- terraform/
|   |-- main.tf
|   |-- variables.tf
|   |-- outputs.tf
|   |-- terraform.tfvars.example
|   `-- modules/soar_claude/
|-- src/lambda/soar_claude/
|-- samples/soar/
|-- tests/
|-- ci/scripts/
`-- .github/workflows/
```

## Quick Start

```powershell
cd C:\Users\shekk\Documents\SOAR-Claude-AWS\terraform
Copy-Item terraform.tfvars.example terraform.tfvars
terraform init
terraform plan
terraform apply
```

Store the Claude API key after deployment:

```powershell
$secretName = terraform output -raw anthropic_secret_name
aws secretsmanager put-secret-value `
  --secret-id $secretName `
  --secret-string '{"api_key":"sk-ant-api-your-real-key"}'
```

Run a sample event:

```powershell
$stateMachineArn = terraform output -raw state_machine_arn
aws stepfunctions start-execution `
  --state-machine-arn $stateMachineArn `
  --input file://../samples/soar/guardduty-ec2-c2.json
```

## Documentation

- Full build guide: [docs/SOAR_CLAUDE_AWS.md](C:/Users/shekk/Documents/SOAR-Claude-AWS/docs/SOAR_CLAUDE_AWS.md)
- Scenario playbooks: [docs/SOAR_SCENARIOS.md](C:/Users/shekk/Documents/SOAR-Claude-AWS/docs/SOAR_SCENARIOS.md)

## Safety

Auto-remediation is disabled by default. The project creates analyst-ready response plans and evidence bundles. Turn on destructive actions only after adding approvals, allowlists, break-glass rollback, and change management controls.
