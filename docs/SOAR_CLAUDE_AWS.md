# SOAR + Claude + AWS Project

## What This Project Builds

This standalone project creates a Claude-powered SOAR layer on AWS.

SOAR means Security Orchestration, Automation, and Response. In this build, AWS security findings are routed into an automated incident workflow. Claude acts as an analyst assistant that summarizes the incident, maps it to a playbook, recommends containment steps, and writes an evidence bundle for audit and follow-up.

## Architecture

```mermaid
flowchart LR
    SecurityHub["AWS Security Hub findings"] --> EventBridge["Amazon EventBridge"]
    GuardDuty["Amazon GuardDuty findings"] --> EventBridge
    Custom["Custom security events"] --> StepFunctions["Step Functions SOAR workflow"]
    EventBridge --> StepFunctions
    StepFunctions --> Normalize["Lambda: normalize finding"]
    Normalize --> Analyze["Lambda: Claude triage"]
    Analyze --> Respond["Lambda: response plan"]
    Respond --> Evidence["Lambda: store evidence"]
    Analyze --> Claude["Claude Messages API"]
    Evidence --> S3["S3 evidence bundle"]
    Evidence --> SNS["SNS analyst notification"]
    Respond --> SecHubUpdate["Security Hub workflow update"]
```

## AWS Components

| Component | Purpose |
|---|---|
| EventBridge | Captures Security Hub and GuardDuty events |
| Step Functions | Orchestrates the SOAR workflow |
| Lambda | Runs Python playbook logic and Claude calls |
| Claude API | Performs analyst-style triage and structured incident analysis |
| Secrets Manager | Stores the Anthropic API key |
| S3 | Stores evidence bundles and incident records |
| SNS | Sends analyst notifications |
| Security Hub | Source of findings and workflow status update target |
| CloudWatch | Logs, metrics, dashboard, and operational troubleshooting |
| KMS | Encrypts secrets, notifications, and evidence data |

## Workflow

1. Security Hub or GuardDuty emits a finding.
2. EventBridge matches medium, high, or critical findings.
3. EventBridge starts the SOAR Step Functions workflow.
4. Lambda normalizes the event into a common incident schema.
5. Lambda selects the best playbook.
6. Lambda sends the incident to Claude using the Messages API.
7. Claude returns structured JSON analysis.
8. Lambda builds a response plan.
9. Lambda updates Security Hub workflow status when possible.
10. Lambda stores the full evidence bundle in S3.
11. Lambda publishes an SNS notification for analysts.

## Claude Integration

The Lambda uses the direct Claude API:

- Endpoint: `https://api.anthropic.com/v1/messages`
- Authentication: `x-api-key` from AWS Secrets Manager
- API version header: `anthropic-version: 2023-06-01`
- Default model variable: `claude-3-5-sonnet-20241022`

Production upgrade: use Anthropic Workload Identity Federation instead of a long-lived API key when your organization is ready. That removes static Claude secrets from the runtime path.

## Deploy

From the Terraform directory:

```powershell
cd C:\Users\shekk\Documents\SOAR-Claude-AWS\terraform
terraform init
terraform plan -var-file=..\environments\dev\terraform.tfvars
terraform apply -var-file=..\environments\dev\terraform.tfvars
```

After deployment, store the Anthropic API key:

```powershell
$secretName = terraform output -raw soar_anthropic_secret_name
aws secretsmanager put-secret-value `
  --secret-id $secretName `
  --secret-string '{"api_key":"sk-ant-api-your-real-key"}'
```

Optional notification email:

```hcl
soar_notification_email = "security-team@example.com"
```

If email notification is configured, confirm the SNS subscription from the email inbox.

## Test With Sample Events

Start a Step Functions execution with a sample event:

```powershell
$stateMachineArn = terraform output -raw soar_state_machine_arn
aws stepfunctions start-execution `
  --state-machine-arn $stateMachineArn `
  --input file://../samples/soar/guardduty-ec2-c2.json
```

Other sample events:

```powershell
aws stepfunctions start-execution --state-machine-arn $stateMachineArn --input file://../samples/soar/securityhub-iam-key-compromise.json
aws stepfunctions start-execution --state-machine-arn $stateMachineArn --input file://../samples/soar/custom-s3-public.json
```

Check execution:

```powershell
aws stepfunctions list-executions --state-machine-arn $stateMachineArn
aws logs tail "/aws/lambda/$(terraform output -raw soar_lambda_name)" --follow
```

Evidence is written under:

```text
s3://<artifact-bucket>/soar/incidents/<incident-id>/evidence.json
```

## Safety Model

The project is safe by default:

- `soar_auto_remediation_enabled = false`
- The Lambda creates response plans and notifications.
- It does not disable keys, isolate instances, or change security groups unless you explicitly extend and approve that behavior.

For production, keep remediation behind:

- Manual approval.
- Change management.
- IAM condition controls.
- Break-glass role.
- Explicit allowlist of accounts/resources.
- Full evidence logging.

## DevSecOps vs SOAR

| Area | DevSecOps | SOAR |
|---|---|---|
| Main goal | Build secure software and infrastructure continuously | Respond to security incidents quickly and consistently |
| Timing | Before and during deployment | After detection or alert generation |
| Trigger | Pull request, build, image scan, Terraform plan, deployment | SIEM alert, Security Hub finding, GuardDuty finding, phishing report |
| Workflows | SAST, SCA, IaC scan, container scan, policy-as-code, secrets scan | Triage, enrichment, containment, notification, ticketing, evidence collection |
| Users | Developers, platform engineers, DevOps, security engineers | SOC analysts, incident responders, SecOps, cloud security team |
| Automation style | Prevent bad changes from reaching production | Reduce incident response time and analyst workload |
| Example | Block Terraform that opens S3 public access | Detect public S3 bucket, notify owner, create evidence, prepare remediation |
| Metrics | Vulnerabilities blocked, policy compliance, deployment quality | MTTR, alert reduction, containment time, false-positive rate |

Short version:

- DevSecOps prevents and shifts security left.
- SOAR detects, coordinates, and responds when something happens.
- Mature organizations need both.

## Where This Fits In Your Portfolio

This SOAR build stands on its own as a SecOps and AI automation project:

- AWS skills: EventBridge, Lambda, Step Functions, S3, KMS, IAM, Security Hub, GuardDuty, SNS.
- Python skills: event normalization, API integration, JSON schema-style analysis, evidence generation.
- AI skills: Claude prompt engineering, analyst summarization, incident response recommendations.
- DevOps skills: Terraform module design, environment variables, CI/CD validation, operations documentation.
- Security skills: SOC playbooks, cloud incident response, audit evidence, automated triage.

## What To Learn Next

Priority learning path:

1. AWS Security Hub, GuardDuty, Inspector, Config, CloudTrail, IAM Access Analyzer.
2. EventBridge event patterns and Step Functions orchestration.
3. Incident response lifecycle: preparation, detection, containment, eradication, recovery, lessons learned.
4. MITRE ATT&CK, especially cloud and container techniques.
5. SIEM basics: Splunk, Microsoft Sentinel, OpenSearch, Datadog Security.
6. SOAR platforms: Splunk SOAR, Cortex XSOAR, IBM QRadar SOAR, ServiceNow SecOps.
7. Claude API: Messages API, system prompts, structured JSON, tool use, evals, rate limits.
8. Secure AI operations: prompt injection controls, data leakage prevention, secret handling, audit logging.
9. Policy-as-code: Kyverno, OPA Gatekeeper, AWS Config rules.
10. Forensics basics: CloudTrail investigation, VPC Flow Logs, EBS snapshots, evidence chain of custody.

## Portfolio Summary

Use this summary in interviews:

```text
Built an AWS SOAR platform using Terraform, EventBridge, Step Functions, Lambda, Security Hub, GuardDuty, SNS, S3, KMS, and Claude. Security findings are normalized into a common incident schema, mapped to response playbooks, analyzed by Claude through the Messages API, stored as evidence bundles in S3, and sent to analysts through SNS. The design keeps remediation disabled by default and supports controlled approval-based response for enterprise environments.
```

## Sources

- Anthropic API overview: https://platform.claude.com/docs/en/api/overview
- Anthropic authentication: https://platform.claude.com/docs/en/manage-claude/authentication
- Anthropic get started: https://platform.claude.com/docs/en/get-started
- NIST SOAR glossary: https://csrc.nist.gov/glossary/term/security_orchestration_automation_and_response
