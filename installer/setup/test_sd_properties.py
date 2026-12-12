"""Bounded pure properties with the existing developer Hypothesis runtime."""
import copy
import unittest

from hypothesis import given, settings, strategies as st

from sd_install import bootstrap_inventory, BOOTSTRAP_FILES
from sd_target import SDRejected, targets, validate_target
from test_sd_install import originals
from test_sd_target import metadata


class BindingProperties(unittest.TestCase):
    @settings(max_examples=30, database=None, deadline=None)
    @given(st.text(alphabet="abcdef0123456789", min_size=1, max_size=64))
    def test_partition_identity_change_cannot_keep_target(self, value):
        data = metadata()
        target, = targets(data)
        changed = copy.deepcopy(data)
        changed["blockdevices"][1]["children"][1]["partuuid"] = value
        with self.assertRaises(SDRejected):
            validate_target(target, changed)

    @settings(max_examples=30, database=None, deadline=None)
    @given(st.text(alphabet="abcdef0123456789", min_size=1, max_size=30))
    def test_arbitrary_bootstrap_inventory_cannot_add_modules(self, name):
        import json
        admission = {"schema": 1, "files": {n: {"mode": 0o644, "sha256": "a"*64} for n in BOOTSTRAP_FILES}}
        admission["files"][name] = {"mode": 0o644, "sha256": "b"*64}
        with self.assertRaises(SDRejected): bootstrap_inventory(json.dumps(admission))


if __name__ == "__main__": unittest.main()
