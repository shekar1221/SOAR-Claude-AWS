# SOAR Scenario Playbook Details

## Scenario 1: IAM Access Key Compromise

Trigger: GuardDuty or Security Hub reports suspicious IAM user activity, such as API calls from unusual infrastructure or exposed instance credentials.

Why it matters: An exposed IAM key can allow an attacker to enumerate resources, escalate privileges, exfiltrate data, create persistence, or launch crypto mining infrastructure.

Workflow:

1. EventBridge receives the finding.
2. Step Functions starts the SOAR workflow.
3. Lambda extracts principal, access key, region, account, source IP, finding type, and affected resources.
4. Claude summarizes likely attack path and confidence.
5. Lambda creates a response plan.
6. Evidence is stored in S3.
7. SNS notifies the analyst.

Evidence to collect:

- CloudTrail events for the IAM principal.
- `GetAccessKeyLastUsed` output.
- IAM policy attachments and recent changes.
- Source IP, ASN, geolocation, user agent.
- Any created users, roles, keys, policies, or access tokens.

Recommended response:

- Disable or rotate the access key after approval.
- Revoke sessions where possible.
- Review recent IAM changes.
- Check for persistence.
- Notify account owner and incident commander.

Automation level: notify and recommend by default. Disable keys only after approval, with account allowlists and rollback process.

## Scenario 2: EC2 Command And Control

Trigger: GuardDuty reports EC2 communication with a known malicious domain or IP.

Why it matters: Command and control traffic can indicate malware, credential theft, lateral movement, or data exfiltration.

Workflow:

1. GuardDuty finding enters EventBridge.
2. SOAR workflow normalizes instance details.
3. Claude creates analyst summary and containment checklist.
4. Lambda prepares quarantine plan.
5. Evidence bundle is written to S3.

Evidence to collect:

- Instance ID, AMI, tags, owner, IAM instance profile.
- Security groups and NACLs.
- VPC Flow Logs.
- CloudTrail events around instance creation or role use.
- EBS volume snapshots for forensics.
- DNS query logs if available.

Recommended response:

- Isolate the instance with a quarantine security group.
- Snapshot EBS volumes.
- Preserve logs.
- Rotate secrets on the host.
- Rebuild from a trusted image.

Automation level: generate plan only by default. Approved automation can tag the instance, change security group, or start snapshot workflow.

## Scenario 3: S3 Public Exposure

Trigger: Security Hub, AWS Config, or custom scanner detects public bucket policy or ACL exposure.

Why it matters: Public S3 access can expose sensitive customer, financial, log, model, or feature data.

Workflow:

1. EventBridge receives Security Hub or custom event.
2. Lambda identifies bucket and exposure type.
3. Claude assesses impact and false-positive checks.
4. SOAR creates remediation guidance.
5. Evidence is stored for audit.

Evidence to collect:

- Bucket policy and ACLs.
- S3 Block Public Access settings.
- Recent CloudTrail `PutBucketPolicy`, `PutBucketAcl`, and `PutPublicAccessBlock` events.
- Object classification and ownership.
- S3 access logs or CloudTrail data events.

Recommended response:

- Enable S3 Block Public Access where approved.
- Remove public policy statements.
- Notify data owner.
- Review access logs for external downloads.
- Create post-incident preventive policy.

Automation level: notify and prepare exact remediation by default. Approved automation can enable Block Public Access for non-approved public buckets.

## Scenario 4: EKS Suspicious Workload

Trigger: Security tooling detects privileged pods, unapproved images, crypto mining, suspicious service account use, or Kubernetes audit anomalies.

Why it matters: A compromised Kubernetes workload can access service account tokens, cloud IAM roles, secrets, cluster networking, and internal services.

Workflow:

1. Security finding enters SOAR as custom event or Security Hub finding.
2. Lambda extracts namespace, pod, image, service account, node, and IAM role.
3. Claude maps the incident to Kubernetes containment steps.
4. SOAR notifies platform and workload owners.
5. Evidence is stored in S3.

Evidence to collect:

- Pod spec and image digest.
- Kubernetes events and audit logs.
- Argo CD sync history.
- Kyverno or admission controller reports.
- IAM role assumptions through IRSA.
- Node and container runtime logs.

Recommended response:

- Scale down suspicious deployment after approval.
- Block image digest through Kyverno.
- Rotate secrets and service account permissions.
- Review GitOps source for unauthorized changes.
- Patch admission policies.

Automation level: recommend and notify by default. Approved automation can create a Kyverno policy PR or scale only approved namespaces.

## Scenario 5: Phishing Email

Trigger: User reports suspicious email or email security system emits alert.

Why it matters: Phishing can lead to credential theft, malware, business email compromise, and cloud account takeover.

Workflow:

1. Email alert enters SOAR through custom event or SIEM integration.
2. Lambda extracts sender, recipients, URLs, attachments, and authentication results.
3. Claude creates a summary and triage checklist.
4. SOAR prepares quarantine and block indicators.
5. Evidence is stored and analyst is notified.

Evidence to collect:

- Email headers.
- Sender domain and SPF/DKIM/DMARC result.
- URLs and redirect chain.
- Attachment hashes.
- Recipient list.
- Click or credential-submission telemetry.

Recommended response:

- Quarantine matching messages.
- Block malicious URLs, domains, or hashes.
- Reset passwords for impacted users.
- Search for similar messages.
- Send user awareness notification.

Automation level: prepare analyst package by default. Approved automation can quarantine matching emails and block known malicious indicators.

## Scenario 6: Generic Cloud Security Finding

Trigger: Any Security Hub or custom event that does not match a specific playbook.

Workflow:

1. Normalize finding.
2. Use generic cloud security playbook.
3. Claude creates triage summary.
4. SOAR stores evidence and notifies analyst.

Recommended response:

- Assign owner.
- Validate false positive.
- Remediate according to severity SLA.
- Document root cause.
- Add preventive control.

## Scenario Severity And SLA

| Severity | Example | Recommended SLA |
|---|---|---|
| Critical | IAM key compromise, active malware C2 | Start response within 15 minutes |
| High | Public sensitive S3 bucket, suspicious EKS workload | Start response within 1 hour |
| Medium | Misconfiguration without confirmed exposure | Start response within 1 business day |
| Low | Informational control gap | Track in backlog |

## Metrics To Track

- Alert volume by source.
- Time to triage.
- Time to notify owner.
- Time to containment.
- False-positive rate.
- Number of manual steps removed.
- Number of findings reopened.
- Incidents by AWS account and resource type.
