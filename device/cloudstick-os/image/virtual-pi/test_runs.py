"""Check that an incomplete or recovered run cannot silently receive a clean pass."""
import tempfile
import unittest
from pathlib import Path

from check_runs import PROFILE, check_log, compare_drive


class ResultTests(unittest.TestCase):
    def setUp(self):
        self.success = f'{PROFILE}\nfirst\nsecond\n[ 120.00] reboot: Power down\n'

    def test_ordered_only(self):
        self.assertEqual(check_log(self.success, ['first', 'second']), {'result': 'passed'})
        for markers in (['second', 'first'], ['first', 'missing']):
            with self.assertRaises(ValueError):
                check_log(self.success, markers)

    def test_failed_or_partial_guests(self):
        for bad in ('LAB_INSPECT', 'OBSERVATION_ERROR', 'TEST_FAILED_AT_LINE 4', 'CHECK_FAILED', 'Kernel panic'):
            with self.assertRaises(ValueError):
                check_log(bad + '\n' + self.success, ['first'])
        for bad in ('Power down', PROFILE):
            with self.assertRaises(ValueError):
                check_log(self.success.replace(bad, ''), ['first'])

    def test_recovered_inventory_is_a_distinct_result(self):
        lines = ('INVENTORY_JOB_FINISHED\n'
                 'ExecMainStartTimestampMonotonic=1000\nExecMainExitTimestampMonotonic=15801000\n'
                 'CATALOG_TIMING 15001000 103\nLOCAL_INVENTORY_FRESH')
        run = self.success.replace('second', lines)
        markers = ['INVENTORY_JOB_FINISHED', 'LOCAL_INVENTORY_FRESH']
        result = check_log('FIRST_INVENTORY_JOB_FAILED\n' + run, markers)
        self.assertEqual(result, {'result': 'recovered after a failure', 'inventory_seconds': 15.8,
                                  'before_catalog_seconds': 15, 'catalog_ms': 103})
        later = run.replace('FRESH\n', 'FRESH\nFailed to start Inventory Publisher\n')
        self.assertEqual(check_log(later, markers)['result'], 'passed')
        for sample in ('', 'CATALOG_TIMING 1 0', 'CATALOG_TIMING 15001000 801',
                       'CATALOG_TIMING 15001000 -1', 'CATALOG_TIMING 1000 0\nCATALOG_TIMING 1000 1'):
            with self.assertRaises(ValueError):
                check_log(run.replace('CATALOG_TIMING 15001000 103', sample), markers)

    def test_changed_or_truncated_drive_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            standard = '17179869184 ' + '1' * 64 + '\n'
            (root / 'drive-before.sha256').write_text(standard)
            (root / 'drive-after.sha256').write_text(standard)
            compare_drive(root)
            for changed in (standard[:-2] + '2\n', 'short\n'):
                (root / 'drive-after.sha256').write_text(changed)
                with self.assertRaises(ValueError):
                    compare_drive(root)
