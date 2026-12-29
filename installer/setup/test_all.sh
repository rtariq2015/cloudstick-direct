#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."

# Optional integration capabilities.
# Full qualification requires all capabilities.

GUI_AVAILABLE=0
FAT_AVAILABLE=1
OPTIONAL_SKIPS=0

if command -v xvfb-run >/dev/null 2>&1 &&
   command -v Xvfb >/dev/null 2>&1 &&
   command -v xauth >/dev/null 2>&1 &&
   python3 -B -c 'import tkinter' >/dev/null 2>&1
then
    GUI_AVAILABLE=1
fi

for tool in mkfs.fat fsck.fat mcopy
do
    if ! command -v "$tool" >/dev/null 2>&1
    then
        FAT_AVAILABLE=0
    fi
done

# Explicit development option to exercise
# the headless test-runner path.

if [ "${CLOUDSTICK_HEADLESS_TEST:-0}" = "1" ]
then
    GUI_AVAILABLE=0
fi

if [ "${CLOUDSTICK_NO_FAT_TEST:-0}" = "1" ]
then
    FAT_AVAILABLE=0
fi

run_gui_test() {
    if [ "$GUI_AVAILABLE" = "1" ]
    then
        xvfb-run -a "$@"
    else
        echo "SKIP: GUI dependencies unavailable or disabled"
        OPTIONAL_SKIPS=$((OPTIONAL_SKIPS + 1))
    fi
}

echo "===== SOURCE PROVENANCE ====="
python3 -B tests/test_provenance.py

echo "===== BACKUP CATALOG ====="
python3 -B tests/test_backup_catalog.py


echo "===== PAYLOAD INTEGRITY ====="
python3 -B installer/install.py verify

echo "===== PROVISIONING ====="
python3 -B installer/test_provision.py

echo "===== CONFIGURATION ====="
python3 -B installer/setup/wizard.py --self-test

echo "===== UNIFIED INSTALLATION PLAN AND AUTHENTICATED STAGING ====="
python3 -B installer/setup/test_unified_install.py

echo "===== SIMPLE CHECKSUM RELEASES AND FIXED GITHUB DOWNLOADS ====="
python3 -B installer/agent/test_release_checksum.py
python3 -B installer/agent/test_github_release.py
python3 -B installer/setup/test_unified_checksum.py

echo "===== SELECTED SD CARD AND NATIVE STARTUP PROVISIONING ====="
SD_TEST_PYTHON="${CLOUDSTICK_SD_TEST_PYTHON:-python3}"
PYTHONPATH=installer/setup:installer/agent "$SD_TEST_PYTHON" -B -m unittest \
    test_sd_target test_sd_install test_sd_firstboot test_sd_image
if "$SD_TEST_PYTHON" -B -c 'import hypothesis' >/dev/null 2>&1; then
    PYTHONPATH=installer/setup:installer/agent "$SD_TEST_PYTHON" -B -m unittest test_sd_properties
else
    echo "SKIP: SD property-test runtime unavailable; no dependency installed"
    OPTIONAL_SKIPS=$((OPTIONAL_SKIPS + 1))
fi
python3 -B installer/manager/test_sd_media.py
python3 -B tests/test_sd_installer_package.py

echo "===== SIMPLE INSTALLED PACKAGE CHECKSUM WORKFLOW ====="
python3 -B tests/test_simple_installer_package.py
python3 -B tests/test_simple_installer_https.py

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

if [ "$GUI_AVAILABLE" = "1" ]; then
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
else
    echo "SKIP: graphical integration unavailable"
    OPTIONAL_SKIPS=$((OPTIONAL_SKIPS + 1))
fi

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
if [ "$FAT_AVAILABLE" = "1" ]; then
    bash installer/setup/test_fat32.sh
else
    echo "SKIP: FAT32 integration dependencies unavailable"
    OPTIONAL_SKIPS=$((OPTIONAL_SKIPS + 1))
fi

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
run_gui_test python3 -B installer/setup/test_install_gui.py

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
run_gui_test python3 -B installer/setup/test_cloud_gui.py

echo "===== WEBSITE ORIGIN INTEGRATION ====="
python3 -B installer/setup/test_origin_integration.py

echo "===== CONFIGURATION PERSISTENCE ====="
run_gui_test python3 -B installer/setup/test_configuration_persistence.py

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

echo "===== AUTHENTICATED RELEASES ====="
python3 -B installer/agent/test_release_auth.py

echo "===== PROTECTED PACKAGE TRANSFER ====="
python3 -B installer/manager/test_package_transfer.py

echo "===== SIGNED INSTALLATION APPROVAL ====="
python3 -B installer/agent/test_install_approval.py

echo "===== BACKGROUND PREFLIGHT ====="
python3 -B installer/agent/test_background_worker.py

echo "===== SYSTEMD PREFLIGHT DISPATCH ====="
python3 -B installer/agent/test_systemd_worker.py

echo "===== ORIGINAL INSTALLATION SEQUENCE ====="
python3 -B installer/agent/test_original_sequence.py

echo "===== CONFIGURED LOCAL INSTALLATION ====="
python3 -B installer/setup/test_configured_local_install.py

echo "===== HEADLESS DEPENDENCIES AND MEMORY ====="
python3 -B installer/agent/test_mode_dependencies.py

echo "===== REVIEWED RECOVERY CONTINUATION ====="
python3 -B installer/agent/test_continuation.py

echo "===== LOCAL INSTALLATION POSTCONDITIONS ====="
python3 -B installer/setup/test_local_postconditions.py

echo "===== INDEPENDENT DEVICE TRUST ====="
python3 -B installer/agent/test_device_trust.py

echo "===== INDEPENDENTLY SIGNED INSTALLATION REQUEST ====="
python3 -B installer/agent/test_trusted_request.py

echo "===== DURABLE SIGNED JOB ADMISSION ====="
python3 -B installer/agent/test_job_admission.py

echo "===== DURABLE BACKGROUND LIFECYCLE ====="
python3 -B installer/agent/test_admitted_worker.py

echo "===== GRAPHICAL CLOUD CONFIGURATION ====="
run_gui_test python3 -B installer/setup/test_cloud_configuration.py

echo "===== DESKTOP AND HEADLESS SELECTION ====="
run_gui_test python3 -B installer/setup/test_boot_mode_selection.py

echo "===== REGISTERED-AGENT MANAGER LAUNCH ====="
python3 -B tests/test_manager_launcher.py

echo "===== VERIFIED INTERACTIVE SESSIONS ====="
python3 -B installer/manager/test_remote_session.py

echo "===== OWNED INTERACTIVE TERMINAL TRANSPORT ====="
python3 -B installer/manager/test_terminal_session.py
# Actual disposable loopback SSH; Paramiko is fixture-only, never installed here.
/usr/bin/python3 -B installer/manager/test_terminal_transport_e2e.py
/usr/bin/python3 -B installer/manager/test_terminal_apps.py

echo "===== RESTRICTED SERVICE MANAGEMENT ====="
python3 -B installer/manager/test_service_control.py

echo "===== AUTHENTICATED RELEASE HISTORY ====="
python3 -B installer/agent/test_release_history.py

echo "===== GRAPHICAL MANAGER DASHBOARD ====="
run_gui_test python3 -B installer/manager/test_dashboard.py

echo "===== MODERN MANAGER LAYOUT AND RENDERING ====="
run_gui_test python3 -B installer/manager/test_dashboard_layout.py

echo "===== MANAGER APPEARANCE AND RESPONSIVE REFINEMENT ====="
run_gui_test python3 -B installer/manager/test_dashboard_refinement.py

echo "===== FUNCTIONAL DEVICE ENROLLMENT AND MANAGEMENT ====="
run_gui_test python3 -B installer/manager/test_device_integration.py

echo "===== EXPLICIT PASSWORD SIGN-IN CONTRACTS ====="
python3 -B installer/manager/test_password_login.py

# Paramiko is a test-only fixture. Missing system binding is reported as skipped.
/usr/bin/python3 -B installer/manager/test_password_e2e.py
run_gui_test python3 -B installer/manager/test_password_gui.py

echo "===== QT MANAGER FUNCTIONAL AND GRAPHICAL INTEGRATION ====="
# Reuse an explicitly selected Qt environment; never install a dependency here.
QT_TEST_PYTHON="${CLOUDSTICK_QT_PYTHON:-python3}"
if "$QT_TEST_PYTHON" -B -c 'from PySide6 import QtCore, QtQml, QtQuick, QtTest' >/dev/null 2>&1; then
    for qt_test in installer/manager/test_qt_manager*.py installer/manager/test_qt_installation.py \
                   installer/manager/test_qt_sd_installation.py; do
        if [ ! -f "$qt_test" ]; then
            echo "FAIL: Qt Manager tests are missing"
            exit 1
        fi
        QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QSG_RHI_BACKEND=software \
            "$QT_TEST_PYTHON" -B "$qt_test"
    done
    echo "===== UNIFIED PRODUCT PACKAGE INTEGRATION ====="
    CLOUDSTICK_TEST_QT_PYTHON="$QT_TEST_PYTHON" \
        python3 -B tests/test_unified_package.py
    echo "===== GRAPHICAL SFTP POLICY, TRANSFERS AND QT INTEGRATION ====="
    if "$QT_TEST_PYTHON" -B -c 'import paramiko; from paramiko import SFTPClient' >/dev/null 2>&1; then
        # Explicit approved runtime only; no install or system-package fallback.
        for sftp_test in installer/manager/test_sftp_policy.py installer/manager/test_sftp_session.py \
                         installer/manager/test_sftp_transfer.py installer/manager/test_sftp_e2e.py \
                         installer/manager/test_sftp_errors.py installer/manager/test_sftp_security.py; do
            "$QT_TEST_PYTHON" -B -m unittest discover -s installer/manager -p "${sftp_test##*/}"
        done
        for files_test in installer/manager/test_qt_files.py installer/manager/test_qt_files_e2e.py; do
            run_gui_test env QT_QUICK_BACKEND=software \
                CLOUDSTICK_REAL_FILES_QT=1 \
                "$QT_TEST_PYTHON" -B -m unittest discover -s installer/manager -p "${files_test##*/}"
        done
    else
        echo "SKIP: Approved SFTP runtime unavailable; no packages installed"
        OPTIONAL_SKIPS=$((OPTIONAL_SKIPS + 1))
    fi
    echo "===== EMBEDDED TERMINAL RENDERER AND QT INTEGRATION ====="
    if "$QT_TEST_PYTHON" -B -c 'from PySide6 import QtWebEngineQuick, QtWebChannel' >/dev/null 2>&1; then
        # Authenticated Xvfb; Chromium sandbox remains enabled. No public server.
        for terminal_test in installer/manager/test_qt_terminal.py installer/manager/test_qt_terminal_e2e.py; do
            run_gui_test env QT_QUICK_BACKEND=software QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu \
                CLOUDSTICK_REAL_TERMINAL_QT=1 \
                "$QT_TEST_PYTHON" -B "$terminal_test"
        done
    else
        echo "SKIP: Approved Qt WebEngine/WebChannel environment unavailable"
        OPTIONAL_SKIPS=$((OPTIONAL_SKIPS + 1))
    fi
elif [ -n "${CLOUDSTICK_QT_PYTHON:-}" ]; then
    echo "FAIL: Selected Qt test environment is unavailable"
    exit 1
else
    echo "SKIP: Qt environment unavailable; select CLOUDSTICK_QT_PYTHON for full coverage"
    OPTIONAL_SKIPS=$((OPTIONAL_SKIPS + 1))
fi

echo "===== GIT VALIDATION ====="
git diff --check

echo "========================================"
if [ "$OPTIONAL_SKIPS" -gt 0 ]; then
    echo "SUCCESS: Available installer checks passed"
    echo "INCOMPLETE: Optional integration skips: $OPTIONAL_SKIPS"

    if [ "${CLOUDSTICK_REQUIRE_FULL:-0}" = "1" ]; then
        echo "FAIL: Full test coverage required"
        exit 1
    fi
else
    echo "SUCCESS: Consolidated installer checks passed"
    echo "All optional integration groups executed"
fi

echo "Review individual unittest skips separately"
echo "No installation operations performed"
echo "========================================"
