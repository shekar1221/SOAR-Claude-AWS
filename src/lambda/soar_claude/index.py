import datetime as dt
import hashlib
import json
import os
import urllib.error
import urllib.request

import boto3
from playbooks import select_playbook

REGION = os.environ.get("AWS_REGION_NAME") or os.environ.get("AWS_REGION", "us-east-1")
EVIDENCE_BUCKET = os.environ["EVIDENCE_BUCKET"]
SNS_TOPIC_ARN = os.environ["SNS_TOPIC_ARN"]
ANTHROPIC_SECRET_ARN = os.environ["ANTHROPIC_API_KEY_SECRET_ARN"]
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
AUTO_REMEDIATION_ENABLED = os.environ.get("AUTO_REMEDIATION_ENABLED", "false").lower() == "true"
ANTHROPIC_VERSION = "2023-06-01"

s3 = boto3.client("s3", region_name=REGION)
sns = boto3.client("sns", region_name=REGION)
secretsmanager = boto3.client("secretsmanager", region_name=REGION)
securityhub = boto3.client("securityhub", region_name=REGION)


def now_iso():
    return dt.datetime.now(dt.UTC).isoformat()


def stable_incident_id(payload):
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def get_secret_value(secret_arn):
    response = secretsmanager.get_secret_value(SecretId=secret_arn)
    value = response.get("SecretString", "")
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError:
        return value
    return decoded.get("api_key") or decoded.get("ANTHROPIC_API_KEY") or value


def normalize_securityhub(event):
    finding = event.get("detail", {}).get("findings", [{}])[0]
    resources = finding.get("Resources", [])
    return {
        "incident_id": finding.get("Id") or stable_incident_id(event),
        "source": "aws.securityhub",
        "account_id": finding.get("AwsAccountId") or event.get("account"),
        "region": finding.get("Region") or event.get("region"),
        "title": finding.get("Title", "Security Hub finding"),
        "description": finding.get("Description", ""),
        "severity": finding.get("Severity", {}).get("Label", "UNKNOWN"),
        "finding_type": ",".join(finding.get("Types", [])),
        "resources": resources,
        "raw_event": event,
        "created_at": now_iso(),
    }


def normalize_guardduty(event):
    detail = event.get("detail", {})
    resource = detail.get("resource", {})
    return {
        "incident_id": detail.get("id") or stable_incident_id(event),
        "source": "aws.guardduty",
        "account_id": event.get("account"),
        "region": event.get("region"),
        "title": detail.get("title", "GuardDuty finding"),
        "description": detail.get("description", ""),
        "severity": str(detail.get("severity", "UNKNOWN")),
        "finding_type": detail.get("type", ""),
        "resources": [resource] if resource else [],
        "raw_event": event,
        "created_at": now_iso(),
    }


def normalize_custom(event):
    detail = event.get("detail", event)
    return {
        "incident_id": detail.get("incident_id") or detail.get("id") or stable_incident_id(event),
        "source": event.get("source", "custom.soar"),
        "account_id": detail.get("account_id") or event.get("account"),
        "region": detail.get("region") or event.get("region") or REGION,
        "title": detail.get("title", "Custom SOAR event"),
        "description": detail.get("description", ""),
        "severity": detail.get("severity", "MEDIUM"),
        "finding_type": detail.get("finding_type", ""),
        "resources": detail.get("resources", []),
        "raw_event": event,
        "created_at": now_iso(),
    }


def normalize_event(event):
    source = event.get("source", "")
    if source == "aws.securityhub":
        incident = normalize_securityhub(event)
    elif source == "aws.guardduty":
        incident = normalize_guardduty(event)
    else:
        incident = normalize_custom(event)

    playbook_key, playbook = select_playbook(incident)
    incident["playbook_key"] = playbook_key
    incident["playbook"] = playbook
    return incident


def claude_prompt(incident):
    return (
        "You are a senior SOC analyst and SOAR engineer. Analyze this AWS security incident. "
        "Return only valid JSON with keys: executive_summary, confidence, severity, likely_root_cause, "
        "business_impact, recommended_actions, containment_steps, evidence_to_collect, false_positive_checks, "
        "ticket_title, ticket_description.\n\n"
        f"Incident:\n{json.dumps(incident, indent=2, default=str)}"
    )


def call_claude(incident):
    api_key = get_secret_value(ANTHROPIC_SECRET_ARN)
    payload = {
        "model": ANTHROPIC_MODEL,
        "max_tokens": 1400,
        "temperature": 0.1,
        "system": "You produce concise, actionable, auditable SOAR analysis for cloud security incidents.",
        "messages": [{"role": "user", "content": claude_prompt(incident)}],
    }
    request = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "x-api-key": api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        # Fixed HTTPS endpoint for the Claude Messages API.
        with urllib.request.urlopen(request, timeout=45) as response:  # nosec B310
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Claude API error {exc.code}: {error_body}") from exc

    text_blocks = [block.get("text", "") for block in body.get("content", []) if block.get("type") == "text"]
    text = "\n".join(text_blocks).strip()
    try:
        analysis = json.loads(text)
    except json.JSONDecodeError:
        analysis = {"executive_summary": text, "parse_status": "non_json_response"}
    analysis["claude_request_id"] = body.get("id")
    analysis["model"] = body.get("model", ANTHROPIC_MODEL)
    return analysis


def update_securityhub_workflow(incident, status="NOTIFIED"):
    if incident.get("source") != "aws.securityhub":
        return {"updated": False, "reason": "not_securityhub"}

    finding_id = incident.get("incident_id")
    product_arn = None
    finding = incident.get("raw_event", {}).get("detail", {}).get("findings", [{}])[0]
    product_arn = finding.get("ProductArn")
    if not finding_id or not product_arn:
        return {"updated": False, "reason": "missing_finding_id_or_product_arn"}

    securityhub.batch_update_findings(
        FindingIdentifiers=[{"Id": finding_id, "ProductArn": product_arn}],
        Workflow={"Status": status},
        Note={
            "Text": "SOAR + Claude triage completed. Evidence stored in S3.",
            "UpdatedBy": "soar-claude-lambda",
        },
    )
    return {"updated": True, "status": status}


def build_response_plan(incident):
    analysis = incident.get("analysis", {})
    playbook = incident.get("playbook", {})
    response = {
        "auto_remediation_enabled": AUTO_REMEDIATION_ENABLED,
        "recommended_manual_steps": playbook.get("manual_response", []),
        "automation_candidates": playbook.get("automation_candidates", []),
        "claude_recommended_actions": analysis.get("recommended_actions", []),
        "actions_taken": [],
        "requires_approval": True,
    }

    if AUTO_REMEDIATION_ENABLED:
        response["actions_taken"].append("No destructive remediation is executed by default sample code.")
        response["requires_approval"] = True

    incident["response_plan"] = response
    incident["securityhub_update"] = update_securityhub_workflow(incident)
    return incident


def publish_notification(incident):
    analysis = incident.get("analysis", {})
    subject = f"SOAR {incident.get('severity', 'UNKNOWN')}: {incident.get('title', 'Security incident')}"[:100]
    message = {
        "incident_id": incident.get("incident_id"),
        "title": incident.get("title"),
        "source": incident.get("source"),
        "severity": incident.get("severity"),
        "playbook": incident.get("playbook", {}).get("name"),
        "summary": analysis.get("executive_summary"),
        "evidence_s3_uri": incident.get("evidence_s3_uri"),
    }
    sns.publish(TopicArn=SNS_TOPIC_ARN, Subject=subject, Message=json.dumps(message, indent=2, default=str))


def store_evidence(incident):
    incident["completed_at"] = now_iso()
    key = f"soar/incidents/{incident['incident_id']}/evidence.json"
    s3.put_object(
        Bucket=EVIDENCE_BUCKET,
        Key=key,
        Body=json.dumps(incident, indent=2, default=str).encode("utf-8"),
        ContentType="application/json",
    )
    incident["evidence_s3_uri"] = f"s3://{EVIDENCE_BUCKET}/{key}"
    publish_notification(incident)
    return incident


def handler(event, context):
    action = event.get("action", "normalize")

    if action == "normalize":
        return normalize_event(event.get("event", event))

    if action == "analyze":
        incident = event["incident"]
        incident["analysis"] = call_claude(incident)
        return incident

    if action == "respond":
        return build_response_plan(event["incident"])

    if action == "store_evidence":
        return store_evidence(event["incident"])

    raise ValueError(f"Unsupported action: {action}")
