#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."

echo "===== PAYLOAD INTEGRITY ====="
python3 -B installer/install.py verify

echo "===== PROVISIONING ====="
python3 -B installer/test_provision.py

echo "===== CONFIGURATION ====="
python3 -B installer/setup/wizard.py --self-test

echo "===== COMPATIBILITY ====="
python3 -B installer/setup/engine.py self-test

echo "===== DEPENDENCIES ====="
python3 -B installer/setup/dependencies.py self-test

echo "===== EXECUTOR ====="
python3 -B installer/setup/executor.py self-test

echo "===== WORKFLOW ====="
python3 -B installer/setup/workflow.py self-test

echo "===== PACKAGE INSTALLATION ====="
python3 -B installer/setup/package_install.py self-test

echo "===== ADMINISTRATOR BOUNDARY ====="
python3 -B installer/setup/admin.py self-test

echo "===== GRAPHICAL INTEGRATION ====="

xvfb-run -a python3 -B - <<'PY'
import sys
sys.path.insert(0, "installer/setup")

import tkinter as tk
from wizard import Wizard, PAGES

root = tk.Tk()

try:
    app = Wizard(root)

    for i, page in enumerate(PAGES):
        app.index = i
        app.render()
        root.update()
        print("PASS: " + page)

    app.index = 0
    app.render()

    for i in range(1, len(PAGES)):
        app.next()
        root.update()
        assert app.index == i

    print("PASS: Forward navigation")

    app.remote.set(True)
    app.filen.set(True)
    app.run_simulation()

    assert app.simulation_result["simulation_completed"]
    assert not app.simulation_result["installation_performed"]
    assert len(app.simulation_result["results"]) == 19
    assert float(app.install_progress["value"]) == 100

    print("PASS: Complete graphical simulation")

    app.remote.set(False)
    app.filen.set(False)
    app.run_simulation()

    assert len(app.simulation_result["results"]) == 11

    print("PASS: Optional components")

    for i in range(len(PAGES)-2, -1, -1):
        app.back()
        root.update()
        assert app.index == i

    print("PASS: Backward navigation")

finally:
    root.destroy()
PY

echo "===== USB BOOT CONFIGURATION ====="
python3 -B installer/setup/boot_config.py self-test

echo "===== RECOVERY CHECKPOINTS ====="
python3 -B installer/setup/recovery.py self-test

echo "===== PROVISIONING BRIDGE ====="
python3 -B installer/setup/provision_bridge.py self-test

echo "===== FILEN VERIFICATION ====="
python3 -B installer/setup/filen_install.py self-test

echo "===== FILEN BACKUP SERVICE ====="
python3 -B installer/setup/filen_service.py self-test

echo "===== FILEN DEPLOYMENT ====="
python3 -B installer/setup/filen_deploy.py self-test

echo "===== FILEN PROFILE ====="
python3 -B installer/setup/filen_profile.py self-test

echo "===== FILEN AUTHENTICATION ====="
python3 -B installer/setup/filen_auth.py self-test

echo "===== TAILSCALE INTEGRATION ====="
python3 -B installer/setup/tailscale_setup.py self-test

echo "===== INSTALLATION HELPER ====="
python3 -B installer/setup/admin_helper.py self-test

echo "===== PRIVILEGED HELPER ====="
python3 -I -B installer/setup/privileged_helper.py self-test

echo "===== PRIVILEGED SECURITY TESTS ====="
python3 -B installer/setup/test_privileged_helper.py

echo "===== CORE INSTALLATION ====="
python3 -B installer/setup/test_core_install.py

echo "===== DEPENDENCY DISPATCH ====="
python3 -B installer/setup/test_dependency_dispatch.py

echo "===== USB BOOT FILE WRITING ====="
python3 -B installer/setup/boot_writer.py

echo "===== FAT32 INTEGRATION ====="
bash installer/setup/test_fat32.sh

echo "===== TAILSCALE REPOSITORY ====="
python3 -B installer/setup/tailscale_repository.py self-test

echo "===== TAILSCALE INSTALLATION ====="
python3 -B installer/setup/tailscale_install.py self-test

echo "===== TAILSCALE DISPATCH ====="
python3 -B installer/setup/test_tailscale_dispatch.py

echo "===== LOCAL INSTALLATION SEQUENCE ====="
python3 -B installer/setup/local_install.py self-test

echo "===== LOCAL INSTALLATION DISPATCH ====="
python3 -B installer/setup/test_local_dispatch.py

echo "===== INTEGRATED INSTALLATION RECOVERY ====="
python3 -B installer/setup/test_install_recovery.py

echo "===== RECOVERY COLLISION TESTS ====="
python3 -B installer/setup/test_recovery_collision.py

echo "===== RECOVERY GUARD ====="
python3 -B installer/setup/test_recovery_guard.py

echo "===== USB BOOT READINESS ====="
python3 -B installer/setup/boot_readiness.py

echo "===== USB BOOT INTEGRATION ====="
python3 -B installer/setup/test_boot_integration.py

echo "===== PROTECTED BOOT INSTALLATION ====="
python3 -B installer/setup/test_boot_install.py

echo "===== ACTUAL INSTALLATION GUI ====="
xvfb-run -a python3 -B installer/setup/test_install_gui.py

echo "===== POST-INSTALL QUALIFICATION ====="
python3 -B installer/setup/test_post_install.py

echo "===== NATIVE FILEN INSTALLATION ====="
python3 -B installer/setup/test_filen_activate.py

echo "===== FILEN AUTHENTICATION CONTINUATION ====="
python3 -B installer/setup/test_filen_resume.py

echo "===== NATIVE FILEN SERVICE ACTIVATION ====="
python3 -B installer/setup/test_filen_enable.py

echo "===== NATIVE TAILSCALE ACTIVATION ====="
python3 -B installer/setup/test_tailscale_activate.py

echo "===== PROTECTED FUNNEL ACTIVATION ====="
python3 -B installer/setup/test_funnel_activate.py

echo "===== OPTIONAL CLOUD GUI ====="
xvfb-run -a python3 -B installer/setup/test_cloud_gui.py

echo "===== WEBSITE ORIGIN INTEGRATION ====="
python3 -B installer/setup/test_origin_integration.py

echo "===== CONFIGURATION PERSISTENCE ====="
xvfb-run -a python3 -B installer/setup/test_configuration_persistence.py

echo "===== RESTRICTED CONSOLE LAUNCHER ====="
python3 -B installer/setup/test_console_launcher.py

echo "===== FOUNDATION CORRECTIONS ====="
python3 -B installer/setup/test_foundation_corrections.py

echo "===== PROVISIONER USB BOOT SAFETY ====="
python3 -B installer/setup/test_provision_boot.py

echo "===== REMOTE MANAGER SSH ====="
python3 -B installer/manager/test_ssh_connection.py

echo "===== REMOTE DEVICE DISCOVERY ====="
python3 -B installer/manager/test_discovery.py

echo "===== VERIFIED DEVICE REGISTRATION ====="
python3 -B installer/manager/test_device_registry.py

echo "===== REMOTE COMPATIBILITY ====="
python3 -B installer/manager/test_compatibility.py

echo "===== PERSISTENT OPERATION STORE ====="
python3 -B installer/agent/test_operation_store.py

echo "===== MODULAR EXECUTION COORDINATOR ====="
python3 -B installer/agent/test_coordinator.py

echo "===== STRUCTURED ERROR DIAGNOSTICS ====="
python3 -B installer/agent/test_diagnostics.py

echo "===== CONTROLLED RECOVERY ENGINE ====="
python3 -B installer/agent/test_recovery_engine.py

echo "===== PERSISTENT INSTALLATION PLANS ====="
python3 -B installer/agent/test_installation_plan.py

echo "===== INSTALLATION PACKAGE INTEGRITY ====="
python3 -B installer/agent/test_package_integrity.py

echo "===== PROTECTED PACKAGE STAGING ====="
python3 -B installer/agent/test_package_staging.py

echo "===== DESKTOP AND HEADLESS POLICY ====="
python3 -B installer/agent/test_operating_mode.py

echo "===== REMOTE SYSTEM MONITORING ====="
python3 -B installer/manager/test_system_monitor.py

echo "===== PRIVATE CONNECTION ROUTES ====="
python3 -B installer/manager/test_connection_routes.py

echo "===== GIT VALIDATION ====="
git diff --check

echo "========================================"
echo "SUCCESS: Consolidated installer checks passed"
echo "No installation operations performed"
echo "========================================"
