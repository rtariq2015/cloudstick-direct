"""Isolated positive controls; generated canaries never enter Git."""
import importlib.util
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("native", ROOT / "tools/dev/native_check.py")
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class NativeChecks(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("CLOUDSTICK_NATIVE_CONTROLS") == "1",
                         "native positive controls not selected; no native success evidence")
    def test_shellcheck_positive_controls(self):
        binary = native.tool("shellcheck")
        for text, expected in [("#!/bin/sh\nprintf '%s\\n' \"$1\"\n", 0),
                               ("#!/bin/sh\necho $1\n", 1),
                               ("#!/bin/sh\nif then\n", 1)]:
            p = subprocess.run([binary, "--format=json", "-"], input=text, text=True, capture_output=True, timeout=10, env=native.clean_env())
            self.assertEqual(p.returncode, expected)


if __name__ == "__main__":
    unittest.main()
