"""Synthetic selector main() regressions; every child process is intercepted."""
import contextlib
import io
import json
from pathlib import Path
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SELECTOR = ROOT / 'installer/payload/opt/cloudstick-guardian/wifi_selection.py'


class WifiSelection(unittest.TestCase):
    def observe(self, profiles, scan):
        module = types.ModuleType('synthetic_selector')
        exec(compile(SELECTOR.read_text(), str(SELECTOR), 'exec'), module.__dict__)
        commands = {
            ('nmcli', '-t', '-f', 'UUID,TYPE', 'connection', 'show'):
                '\n'.join(f'{uuid}:{kind}' for uuid, kind, ssid, auto in profiles),
            ('nmcli', '-t', '-f', 'IN-USE,SSID,SIGNAL', 'device', 'wifi',
             'list', 'ifname', 'wlan0', '--rescan', 'no'): scan,
        }
        for uuid, kind, ssid, auto in profiles:
            if kind in ('wifi', '802-11-wireless'):
                for field, value in [('802-11-wireless.ssid', ssid),
                                     ('connection.autoconnect', auto)]:
                    commands[('nmcli', '-g', field, 'connection', 'show', uuid)] = value

        def fake_output(args, **kwargs):
            self.assertEqual(kwargs, {'text': True, 'timeout': 20})
            self.assertIn(args, commands, 'Unexpected command; no real process allowed')
            return commands.pop(args)

        output = io.StringIO()
        with patch.object(module.subprocess, 'check_output', side_effect=fake_output), \
                patch.object(module.subprocess, 'Popen', side_effect=AssertionError('No processes')), \
                contextlib.redirect_stdout(output):
            module.main()
        self.assertEqual(commands, {}, 'All expected queries must be exercised')
        result = json.loads(output.getvalue())
        self.assertEqual(set(result), {'mode', 'current', 'eligible_networks',
                                      'strongest_candidate', 'automatic_switching'})
        self.assertEqual(result['mode'], 'OBSERVATION_ONLY')
        self.assertIs(result['automatic_switching'], False)
        return result

    def test_ambiguous_stronger_does_not_crowd_valid_weaker(self):
        result = self.observe([
            ('synthetic-a', 'wifi', 'Synthetic-Strong', 'yes'),
            ('synthetic-b', '802-11-wireless', 'Synthetic-Strong', 'yes'),
            ('synthetic-c', 'wifi', 'Synthetic-Valid', 'yes'),
        ], ':Synthetic-Strong:95\n:Synthetic-Valid:40')
        self.assertEqual(result['eligible_networks'], [{'ssid': 'Synthetic-Valid', 'signal': 40}])
        self.assertEqual(result['strongest_candidate'], result['eligible_networks'][0])

    def test_all_ambiguous_preserves_current_without_candidate(self):
        result = self.observe([
            ('synthetic-a', 'wifi', 'Synthetic-Duplicate', 'yes'),
            ('synthetic-b', 'wifi', 'Synthetic-Duplicate', 'yes'),
        ], '*:Synthetic-Duplicate:80')
        self.assertEqual(result['current'], {'ssid': 'Synthetic-Duplicate', 'signal': 80})
        self.assertEqual(result['eligible_networks'], [])
        self.assertIsNone(result['strongest_candidate'])

    def test_unique_accepted_disabled_duplicate_and_nonwifi_ignored(self):
        result = self.observe([
            ('synthetic-a', 'wifi', 'Synthetic-Unique', 'yes'),
            ('synthetic-b', 'wifi', 'Synthetic-Unique', 'no'),
            ('synthetic-c', 'ethernet', 'Synthetic-Unique', 'yes'),
            ('synthetic-d', 'wifi', 'Synthetic-Disabled', 'no'),
            ('synthetic-e', 'ethernet', 'Synthetic-Wired', 'yes'),
        ], ':Synthetic-Wired:99\n:Synthetic-Disabled:98\n:Synthetic-Unique:55')
        self.assertEqual(result['eligible_networks'], [{'ssid': 'Synthetic-Unique', 'signal': 55}])

    def test_repeated_aps_ranking_and_escaped_ssid(self):
        result = self.observe([
            ('synthetic-a', 'wifi', 'Synthetic:Lab\\Room', 'yes'),
            ('synthetic-b', 'wifi', 'Synthetic-Other', 'yes'),
        ], r':Synthetic\:Lab\\Room:20' + '\n:Synthetic-Other:50\n' +
           r'*:Synthetic\:Lab\\Room:75' + '\n' + r':Synthetic\:Lab\\Room:30')
        self.assertEqual(result['eligible_networks'], [
            {'ssid': 'Synthetic:Lab\\Room', 'signal': 75},
            {'ssid': 'Synthetic-Other', 'signal': 50}])
        self.assertEqual(result['current'], result['strongest_candidate'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
