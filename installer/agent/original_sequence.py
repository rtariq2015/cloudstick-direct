"""Read-only mapping to the original installer, not a privilege grant.

The actual local installer still owns execution, checkpoints, console consent,
USB detachment and host checks. Unsupported remote settings are disclosed
rather than silently applied.
"""
from pathlib import Path
import subprocess
import sys
import json

from installation_plan import PlanStore

ROOT = Path(__file__).resolve().parents[1]


def preview_original_sequence(store, operation_id):
    record = store.get(operation_id)
    if (record["kind"], record["component"], record["state"]) != (
        "INSTALL", "CORE", "QUEUED"
    ):
        raise ValueError("Queued core installation required")
    plan = PlanStore(store).load(operation_id)
    # A fixed isolated subprocess imports the real original stage builder.
    # No callback is executed. Keep setup and agent namespaces separate.
    code = """
import sys,json
sys.path.insert(0,sys.argv[1])
from local_install import installation_stages
def forbidden(*args):
    raise RuntimeError("Preview cannot execute")
stages=installation_stages(sys.argv[2], forbidden, forbidden, forbidden, forbidden)
print(json.dumps([name for name, callback in stages]))
"""
    output = subprocess.run(
        ["/usr/bin/python3", "-I", "-B", "-c", code,
         str(ROOT / "setup"), plan.shared_folder],
        stdin=subprocess.DEVNULL, capture_output=True,
        text=True, timeout=30, check=True,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8"},
    ).stdout
    stages = json.loads(output)
    if stages != ["dependencies", "tailscale", "prepare", "commission"]:
        raise ValueError("Unexpected original installer sequence")

    # Fixed local-console commands only. The helper retains all root,
    # physical console, fresh-host and USB safety checks.
    prefix = ["/usr/bin/sudo", "/usr/bin/python3", "-I", "-B",
              "/usr/lib/cloudstick-installer/setup/privileged_helper.py"]
    mode = "connect" if plan.enable_tailscale else "local"
    core = prefix + ["install-local", "--shared-folder", plan.shared_folder,
                     "--tailscale-mode", mode]
    filen = []
    if plan.enable_filen:
        filen = [
            prefix + ["configure-filen", "--shared-folder", plan.filen_destination],
            prefix + ["authenticate-filen"],
            prefix + ["activate-filen"],
        ]
    return {
        "local_console_core_command": core,
        "local_console_filen_commands": filen,
        "tailscale_mode": mode,
        "mode_change_requires_separate_review": plan.operating_mode != "preserve",
        "status": "ORIGINAL_SEQUENCE_PREVIEW",
        "operation_id": operation_id,
        "plan_digest": plan.digest(),
        "release_sha256": plan.release_sha256,
        "shared_folder": plan.shared_folder,
        "original_core_stages": stages,
        "boot_configuration_required_before_core": True,
        "tailscale_client_required_by_existing_core": True,
        "tailscale_account_selection_applied": False,
        "filen_requested": plan.enable_filen,
        "filen_destination": plan.filen_destination,
        "filen_in_core_sequence": False,
        "operating_mode_requested": plan.operating_mode,
        "operating_mode_applied": False,
        "public_exposure_authorized": False,
        "physical_console_required": True,
        "installation_authorized": False,
        "installation_performed": False,
    }
