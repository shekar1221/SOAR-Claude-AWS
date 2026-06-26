import json
import sys
from pathlib import Path

try:
    import hcl2
except ImportError:
    hcl2 = None

try:
    import yaml
except ImportError:
    yaml = None


REQUIRED_PATHS = [
    "README.md",
    "docs/SOAR_CLAUDE_AWS.md",
    "docs/SOAR_SCENARIOS.md",
    "terraform/main.tf",
    "terraform/modules/soar_claude/main.tf",
    "src/lambda/soar_claude/index.py",
    "src/lambda/soar_claude/playbooks.py",
    "samples/soar/guardduty-ec2-c2.json",
    "samples/soar/securityhub-iam-key-compromise.json",
    "samples/soar/custom-s3-public.json",
]

SKIP_PARTS = {".git", ".terraform", "__pycache__", "tmp", ".pytest_cache", ".ruff_cache", "dist"}


def iter_files(root):
    for path in root.rglob("*"):
        if path.is_file() and not SKIP_PARTS.intersection(path.parts):
            yield path


def validate_required(root):
    missing = [path for path in REQUIRED_PATHS if not (root / path).exists()]
    if missing:
        raise AssertionError(f"Missing required paths: {', '.join(missing)}")


def validate_ascii(root):
    offenders = []
    for path in iter_files(root):
        try:
            path.read_bytes().decode("ascii")
        except UnicodeDecodeError:
            offenders.append(str(path))
    if offenders:
        raise AssertionError(f"Non-ASCII files detected: {', '.join(offenders)}")


def validate_json(root):
    parsed = []
    for path in (root / "samples").rglob("*.json"):
        json.loads(path.read_text(encoding="utf-8"))
        parsed.append(str(path))
    return parsed


def validate_yaml(root):
    if yaml is None:
        return "skipped: PyYAML not installed"
    parsed = []
    for path in (root / ".github").rglob("*.yml"):
        list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
        parsed.append(str(path))
    return parsed


def validate_hcl(root):
    if hcl2 is None:
        return "skipped: python-hcl2 not installed"
    parsed = []
    for path in (root / "terraform").rglob("*.tf"):
        with path.open("r", encoding="utf-8") as handle:
            hcl2.load(handle)
        parsed.append(str(path))
    return parsed


def main():
    root = Path(".").resolve()
    report = {"root": str(root), "checks": {}}
    try:
        validate_required(root)
        validate_ascii(root)
        report["checks"]["json"] = validate_json(root)
        report["checks"]["yaml"] = validate_yaml(root)
        report["checks"]["hcl"] = validate_hcl(root)
    except Exception as exc:
        report["status"] = "failed"
        report["error"] = str(exc)
        print(json.dumps(report, indent=2))
        return 1
    report["status"] = "passed"
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
