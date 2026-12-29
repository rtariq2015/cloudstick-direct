"""Check the fresh-image SSH policy with synthetic units in a disposable systemd root."""
import itertools
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

UNITS = {'ssh.service': 'multi-user.target', 'ssh.socket': 'sockets.target'}
POLICY = '00-cloudstick-ssh.preset'


class Presets(unittest.TestCase):
    def trial(self, policy, starting):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            systemd = root / 'usr/lib/systemd'
            presets = systemd / 'system-preset'
            presets.mkdir(parents=True)
            (presets / '90-site.preset').write_text('enable *\n')
            if policy is not None:
                (presets / POLICY).write_bytes(policy)
            units = systemd / 'system'
            units.mkdir()
            links = {}
            for name, target in {**UNITS, 'sample.socket': 'sockets.target'}.items():
                unit = units / name
                unit.write_text(f'[Unit]\nDescription=Inert test unit\n[Install]\nWantedBy={target}\n')
                link = root / 'etc/systemd/system' / (target + '.wants') / name
                links[name] = link
                link.parent.mkdir(parents=True, exist_ok=True)
                if name in starting:
                    link.symlink_to('/usr/lib/systemd/system/' + name)
            # --root and --no-reload limit the operation to the disposable tree.
            subprocess.run(['/usr/bin/systemctl', '--root', directory, '--no-reload',
                            '--quiet', 'preset-all'], check=True, capture_output=True,
                           timeout=10, env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
            self.assertTrue(links.pop('sample.socket').is_symlink())
            return {name for name, path in links.items() if path.is_symlink()}

    def test_control_and_owner_choices(self):
        policy = Path(sys.argv[1]).read_bytes()
        self.assertEqual(policy, b'ignore ssh.service\nignore ssh.socket\n')
        self.assertEqual(self.trial(None, set()), set(UNITS))
        for flags in itertools.product((False, True), repeat=2):
            starting = {unit for unit, enabled in zip(UNITS, flags) if enabled}
            with self.subTest(starting=starting):
                self.assertEqual(self.trial(policy, starting), starting)


if __name__ == '__main__':
    if len(sys.argv) != 2 or os.geteuid() == 0 or Path(sys.argv[1]).name != POLICY:
        raise SystemExit('Run without privileges and supply the staged 00-cloudstick-ssh.preset')
    unittest.main(argv=[sys.argv[0]])
