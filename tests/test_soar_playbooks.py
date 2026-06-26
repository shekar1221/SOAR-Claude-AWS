import importlib.util
from pathlib import Path

PLAYBOOKS_PATH = Path(__file__).parents[1] / "src" / "lambda" / "soar_claude" / "playbooks.py"
spec = importlib.util.spec_from_file_location("soar_playbooks", PLAYBOOKS_PATH)
module = importlib.util.module_from_spec(spec)
if spec.loader is None:
    raise RuntimeError(f"Unable to load {PLAYBOOKS_PATH}")
spec.loader.exec_module(module)


def test_select_iam_compromise_playbook():
    key, playbook = module.select_playbook(
        {
            "title": "UnauthorizedAccess:IAMUser/InstanceCredentialExfiltration",
            "description": "API calls from unusual IP",
            "finding_type": "CredentialAccess",
        }
    )
    assert key == "iam_access_key_compromise"
    assert playbook["severity"] == "critical"


def test_select_generic_playbook():
    key, playbook = module.select_playbook({"title": "Unmapped finding"})
    assert key == "generic_cloud_security_finding"
    assert playbook["severity"] == "medium"
