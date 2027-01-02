"""The web candidate may change the listing but must leave the server intact."""
import ast
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BUILD = runpy.run_path(str(Path(__file__).with_name("build.py")))["build"]


class ListingTests(unittest.TestCase):
    def test_update_is_limited_to_script_literal(self):
        base = BUILD.__globals__["BASE"].read_text()
        candidate = BUILD()
        self.assertNotEqual(base, candidate)

        def server(text):
            script, = [n.value for n in ast.parse(text).body if isinstance(n, ast.Assign)
                       and getattr(n.targets[0], "id", None) == "SCRIPT"]
            return text.replace(ast.get_source_segment(text, script), "SCRIPT_FIXTURE", 1)

        self.assertEqual(server(base), server(candidate))
        self.assertEqual(candidate, BUILD())

    def test_unrecognized_server_stops_before_conversion(self):
        with tempfile.TemporaryDirectory() as tmp:
            other = Path(tmp, "example.py")
            other.write_text("SCRIPT = 0")
            with patch.dict(BUILD.__globals__, BASE=other), self.assertRaises(ValueError):
                BUILD()
