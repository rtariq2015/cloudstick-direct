"""Use only temporary files, with assertions disabled in the verifier."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ProductCheck(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = root / 'source'
        self.target = root / 'target'
        for tree in (self.source, self.target):
            (tree / 'nested').mkdir(parents=True)
            (tree / 'nested/sample').write_bytes(b'abc')
        self.sample = self.target / 'nested/sample'

    def check(self, expected=None):
        result = subprocess.run([sys.executable, '-IBO', str(Path(__file__).with_name('verify_product.py')),
                                 str(self.source), str(self.target)], capture_output=True, text=True,
                                timeout=90, check=False)
        if expected:
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, '')
            self.assertIn(expected, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('Verified 1 product', result.stdout)

    def test_match(self):
        self.check()

    def test_missing(self):
        self.sample.unlink()
        self.check('Missing 1')

    def test_changed(self):
        self.sample.write_bytes(b'abd')
        self.check('changed 1')

    def test_extra(self):
        (self.target / 'extra').touch()
        self.check('extra 1')

    def test_link(self):
        self.sample.unlink()
        self.sample.symlink_to(self.source / 'nested/sample')
        self.check('Unexpected product link')

    def test_empty(self):
        for tree in (self.source, self.target):
            (tree / 'nested/sample').unlink()
        self.check('No product files')


if __name__ == '__main__':
    unittest.main()
