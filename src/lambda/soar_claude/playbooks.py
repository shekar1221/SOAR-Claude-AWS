PLAYBOOKS = {
    "iam_access_key_compromise": {
        "name": "IAM access key compromise",
        "severity": "critical",
        "signals": ["UnauthorizedAccess:IAMUser", "AnomalousBehavior", "CredentialAccess"],
        "triage_steps": [
            "Identify IAM principal and access key ID.",
            "Check last-used service, source IP, and affected AWS region.",
            "Review CloudTrail events for privilege escalation and persistence.",
            "Confirm whether the activity matches an approved change window.",
        ],
        "manual_response": [
            "Disable or rotate the suspected access key.",
            "Revoke active sessions where possible.",
            "Review IAM policy changes made by the principal.",
            "Open an incident ticket and notify account owner.",
        ],
        "automation_candidates": [
            "iam:UpdateAccessKey to Inactive when confidence is high and break-glass approval exists.",
            "Security Hub finding workflow update.",
            "Evidence bundle creation in S3.",
        ],
    },
    "ec2_malware_or_command_control": {
        "name": "EC2 malware or command and control",
        "severity": "critical",
        "signals": ["Backdoor", "Trojan", "CryptoCurrency", "Command and Control"],
        "triage_steps": [
            "Identify instance ID, VPC, subnet, security groups, and IAM instance profile.",
            "Check GuardDuty finding type and remote IP/domain reputation.",
            "Collect recent VPC Flow Logs, CloudTrail, and instance metadata.",
            "Determine business owner and workload criticality.",
        ],
        "manual_response": [
            "Isolate the instance by moving it to a quarantine security group.",
            "Snapshot attached volumes for forensic analysis.",
            "Preserve logs and memory evidence according to policy.",
            "Rebuild from trusted image after containment.",
        ],
        "automation_candidates": [
            "EC2 tagging for quarantine workflow.",
            "Security group ingress and egress restriction with approval.",
            "SNS notification to incident commander.",
        ],
    },
    "s3_public_exposure": {
        "name": "S3 public exposure",
        "severity": "high",
        "signals": ["S3 Bucket Public", "Policy allows public access", "BlockPublicAccess disabled"],
        "triage_steps": [
            "Identify bucket name, account, region, and public access path.",
            "Check whether data classification allows public exposure.",
            "Review bucket policy, ACLs, and recent CloudTrail PutBucketPolicy events.",
            "Estimate data sensitivity and external exposure window.",
        ],
        "manual_response": [
            "Enable S3 Block Public Access where approved.",
            "Remove public ACLs or policy statements.",
            "Notify data owner and privacy/security teams.",
            "Run object inventory and access-log review.",
        ],
        "automation_candidates": [
            "Create evidence bundle and owner notification.",
            "Prepare remediation command for analyst approval.",
            "Security Hub workflow update.",
        ],
    },
    "eks_suspicious_workload": {
        "name": "EKS suspicious workload",
        "severity": "high",
        "signals": ["Kubernetes", "EKS", "container escape", "privileged pod", "crypto mining"],
        "triage_steps": [
            "Identify namespace, pod, service account, node, and image digest.",
            "Check admission policy violations and recent Argo CD syncs.",
            "Review Kubernetes audit logs and CloudTrail AssumeRoleWithWebIdentity events.",
            "Assess whether the image and deployment are approved.",
        ],
        "manual_response": [
            "Scale down or cordon workload after owner approval.",
            "Block image with Kyverno or admission policy.",
            "Rotate service account credentials or IAM role trust if abused.",
            "Create post-incident policy update.",
        ],
        "automation_candidates": [
            "Create Kyverno policy recommendation.",
            "Notify platform team and workload owner.",
            "Attach evidence to incident record.",
        ],
    },
    "phishing_email": {
        "name": "Phishing email triage",
        "severity": "medium",
        "signals": ["phishing", "suspicious attachment", "credential harvesting"],
        "triage_steps": [
            "Extract sender, recipients, subject, URLs, attachments, and authentication results.",
            "Check URL reputation and attachment hashes.",
            "Determine whether users clicked or submitted credentials.",
            "Search for similar messages across mailboxes.",
        ],
        "manual_response": [
            "Quarantine matching emails.",
            "Block sender, domains, URLs, or file hashes.",
            "Reset credentials for impacted users.",
            "Send awareness notice if needed.",
        ],
        "automation_candidates": [
            "Generate analyst summary.",
            "Prepare mail-search indicators.",
            "Create ServiceNow/SOC ticket payload.",
        ],
    },
    "generic_cloud_security_finding": {
        "name": "Generic cloud security finding",
        "severity": "medium",
        "signals": ["default"],
        "triage_steps": [
            "Identify affected account, resource, severity, and finding source.",
            "Gather current resource configuration and recent change events.",
            "Determine business impact and whether it is a false positive.",
            "Assign owner and recommended SLA.",
        ],
        "manual_response": [
            "Open ticket with owner and evidence.",
            "Apply approved remediation.",
            "Verify finding is resolved.",
            "Document root cause and preventive control.",
        ],
        "automation_candidates": [
            "Evidence storage.",
            "SNS notification.",
            "Security Hub workflow status update.",
        ],
    },
}


def select_playbook(incident):
    text = " ".join(
        [
            incident.get("title", ""),
            incident.get("description", ""),
            incident.get("finding_type", ""),
            incident.get("source", ""),
        ]
    ).lower()

    for key, playbook in PLAYBOOKS.items():
        if key == "generic_cloud_security_finding":
            continue
        if any(signal.lower() in text for signal in playbook["signals"]):
            return key, playbook

    return "generic_cloud_security_finding", PLAYBOOKS["generic_cloud_security_finding"]
