"""Headless packaging and resource-policy tests; no mode changes."""
import subprocess
import sys
import unittest
from pathlib import Path
from operating_mode import assess_environment
from operation_store import OperationBlocked

ROOT = Path(__file__).resolve().parents[1]


class ModeDependencyTests(unittest.TestCase):
    def test_unqualified_memory_not_admitted(self):
        for mode in ("preserve", "headless", "desktop"):
            with self.subTest(mode=mode):
                report = assess_environment(mode, "multi-user.target", True, 250*1024**2)
                self.assertEqual(report["memory_status"], "MEMORY_QUALIFICATION_REQUIRED")
                self.assertFalse(report["memory_admission_passed"])
                self.assertFalse(report["execution_authorized"])

    def test_zero_memory_unknown(self):
        report = assess_environment("headless", "multi-user.target", False, 0,
                                    qualified_minimum_bytes=100)
        self.assertEqual(report["memory_status"], "MEMORY_UNAVAILABLE")
        self.assertFalse(report["memory_admission_passed"])

    def test_supplied_threshold_boundaries(self):
        # Synthetic numbers only; these are not recommended Pi thresholds.
        for available, expected in ((99, False), (100, True), (101, True)):
            with self.subTest(available=available):
                report = assess_environment("desktop", "multi-user.target", True,
                                            available, qualified_minimum_bytes=100)
                self.assertEqual(report["memory_admission_passed"], expected)
                self.assertFalse(report["execution_authorized"])
                self.assertFalse(report["changes_performed"])

    def test_invalid_threshold(self):
        for value in (0, -1, True, "100", 2**63):
            with self.subTest(value=value):
                with self.assertRaises(OperationBlocked):
                    assess_environment("preserve", "multi-user.target", False, 100,
                                       qualified_minimum_bytes=value)

    def test_out_of_range_memory(self):
        with self.assertRaises(OperationBlocked):
            assess_environment("headless", "multi-user.target", False, 2**63)

    def test_core_dependency_plan_excludes_tk(self):
        code = """
import sys
sys.path.insert(0, sys.argv[1])
from dependencies import REQUIRED_PACKAGES, build_plan
from executor import dependency_commands
assert "python3-tk" not in REQUIRED_PACKAGES
assert "openssh-client" in REQUIRED_PACKAGES
plan = build_plan([], set())
assert "python3-tk" not in plan["debian_packages"]
assert "openssh-client" in plan["debian_packages"]
assert "openssh-client" in dependency_commands(plan["debian_packages"])[-1]
"""
        subprocess.run([sys.executable, "-I", "-B", "-c", code,
                        str(ROOT / "setup")], check=True, timeout=30)

    def test_core_dependency_plan_preserves_desktop(self):
        code = """
import sys
sys.path.insert(0, sys.argv[1])
from dependencies import REQUIRED_PACKAGES, build_plan
from executor import dependency_commands
installed = set(REQUIRED_PACKAGES) | {"python3-tk"}
assert not build_plan([], installed)["missing_packages"]
assert not dependency_commands([])
"""
        subprocess.run([sys.executable, "-I", "-B", "-c", code,
                        str(ROOT / "setup")], check=True, timeout=30)


if __name__ == "__main__":
    unittest.main(verbosity=2)
