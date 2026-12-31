"""Offline Link USB tests. Synthetic system bus and isolated pairing only."""
import json
import os
import subprocess
import unittest
from unittest.mock import Mock, patch

import build_eject_permission as builder
import usb_eject as usb

D = usb.ROOT + '/drives/test'
B = usb.ROOT + '/block_devices/sdz'
PIN = {'user': 'fixture', 'uuid': 'ABCD-1234', 'bytes': 32 << 30, 'pi': 'A' * 64}
MOUNT = '/media/fixture/CLOUDSTICK'


def snapshot(mounted=False, empty=False):
    size = 0 if empty else PIN['bytes']
    drive = {'ConnectionBus': 'usb', 'Vendor': 'Linux', 'Model': 'File-Stor Gadget',
                 'Ejectable': True, 'Removable': True, 'MediaRemovable': True,
                 'MediaAvailable': not empty, 'Size': size, 'Optical': False}
    dev = {'Device': b'/dev/sdz\0', 'Drive': D, 'DeviceNumber': os.makedev(65, 144),
               'HintSystem': False, 'HintIgnore': False, 'ReadOnly': False, 'Size': size,
               'IdType': 'vfat', 'IdUsage': 'filesystem', 'IdLabel': 'CLOUDSTICK', 'IdUUID': PIN['uuid']}
    result = {D: {usb.DRIVE: drive}, B: {usb.BLOCK: dev}}
    if not empty:
        result[B][usb.FS] = {'MountPoints': [(MOUNT + '\0').encode()] if mounted else []}
    return result


class Eject(unittest.TestCase):
    def setUp(self):
        self.seq = self.enterContext(patch.object(usb, 'sequence', return_value='31'))
        self.mounts = self.enterContext(patch.object(usb, 'mounts', return_value=[]))
        self.enterContext(patch.object(usb.time, 'sleep'))
        self.disks = Mock()
        self.verify = Mock()
        self.ready = usb.identify(snapshot(), PIN)
        self.mounted = usb.replace(self.ready, mounted=True)

    def test_mounted_unmounts_without_force_then_confirms_media_change(self):
        self.mounts.side_effect = [[MOUNT], [], []]
        self.disks.objects.side_effect = [snapshot(True), snapshot(), snapshot(empty=True)]
        usb.eject(self.disks, PIN, self.mounted, self.verify)
        self.assertEqual(self.disks.release.call_count, 2)
        self.assertEqual([i.kwargs['unmount'] for i in self.disks.release.call_args_list], [True, False])
        self.assertEqual(self.verify.call_count, 2)

    def test_unmounted_no_redundant_unmount(self):
        self.disks.objects.side_effect = [snapshot(), snapshot(), snapshot(empty=True)]
        usb.eject(self.disks, PIN, self.ready, self.verify)
        self.disks.release.assert_called_once_with(self.ready, unmount=False)

    def test_ejected_or_unplugged(self):
        self.assertIsNone(usb.identify(snapshot(empty=True), PIN))
        with self.assertRaises(usb.Stop):
            usb.identify({}, PIN)

    def test_busy_unmount_stops_without_eject(self):
        self.disks.objects.return_value = snapshot(True)
        self.mounts.return_value = [MOUNT]
        self.disks.release.side_effect = usb.Stop(usb.BUSY)
        with self.assertRaisesRegex(usb.Stop, 'open files'):
            usb.eject(self.disks, PIN, self.mounted, self.verify)
        self.disks.release.assert_called_once_with(self.mounted, unmount=True)

    def test_changed_mounts_and_ambiguous_devices(self):
        cases = []
        for key, value in [('IdUUID', '1111-1111'), ('IdLabel', 'DATA'), ('HintSystem', True),
                           ('Size', 123), ('IdType', 'ext4'), ('Device', b'/dev/nvme0n1\0'),
                           ('HintIgnore', True), ('ReadOnly', True), ('IdUsage', 'crypto')]:
            data = snapshot()
            data[B][usb.BLOCK][key] = value
            cases.append(data)
        for key, value in [('Removable', False), ('Ejectable', False), ('ConnectionBus', 'ata'),
                           ('Model', 'USB Flash Drive'), ('Vendor', 'Other'), ('Optical', True)]:
            data = snapshot()
            data[D][usb.DRIVE][key] = value
            cases.append(data)
        cases.extend([snapshot(True), {**snapshot(), D + '2': snapshot()[D]},
                      {**snapshot(), B + '1': snapshot()[B]},
                      {**snapshot(), B + '2': {usb.BLOCK: {'Drive': 'other', 'IdUUID': PIN['uuid']}}}])
        for n, data in enumerate(cases):
            with self.subTest(n=n), self.assertRaises(usb.Stop):
                self.disks.objects.return_value = data
                usb.eject(self.disks, PIN, self.ready, self.verify)
        self.disks.release.assert_not_called()

    def test_drive_swap_after_unmount_and_remount_stop(self):
        for swap in ('disk', 'mount', 'pair'):
            with self.subTest(swap=swap):
                self.disks.reset_mock()
                self.verify.side_effect = [None, usb.Stop('changed') if swap == 'pair' else None]
                self.mounts.side_effect = [[MOUNT], [MOUNT] if swap == 'mount' else []]
                self.seq.side_effect = ['31', '32' if swap == 'disk' else '31']
                self.disks.objects.side_effect = [snapshot(True), snapshot(swap == 'mount')]
                with self.assertRaises(usb.Stop):
                    usb.eject(self.disks, PIN, self.mounted, self.verify)
                self.disks.release.assert_called_once_with(self.mounted, unmount=True)

    def test_stale_device_before_unmount(self):
        self.seq.return_value = '77'
        self.disks.objects.return_value = snapshot()
        with self.assertRaises(usb.Stop):
            usb.eject(self.disks, PIN, self.ready, self.verify)
        self.disks.release.assert_not_called()

    def test_no_replay_after_uncertain_eject(self):
        self.disks.objects.return_value = snapshot()
        with self.assertRaisesRegex(usb.Stop, 'confirmed'):
            usb.eject(self.disks, PIN, self.ready, self.verify)
        self.disks.release.assert_called_once_with(self.ready, unmount=False)

    def test_mount_uses_only_selected_block_no_prompt_and_known_type(self):
        from gi.repository import GLib
        instance = usb.Disks.__new__(usb.Disks)
        instance.glib = GLib
        with patch.object(instance, 'call', return_value=(MOUNT,)) as call:
            self.assertEqual(instance.mount(self.ready), MOUNT)
        call.assert_called_once()
        self.assertEqual(call.call_args.args[:3], (B, usb.FS, 'Mount'))
        self.assertEqual(call.call_args.args[3].unpack(), ({'auth.no_user_interaction': True, 'fstype': 'vfat'},))
        self.assertEqual(call.call_args.args[4], '(s)')

    def test_no_password_or_force_on_bus(self):
        from gi.repository import GLib
        instance = usb.Disks.__new__(usb.Disks)
        instance.glib = GLib
        with patch.object(instance, 'call') as call:
            instance.release(self.mounted, unmount=True)
            instance.release(self.ready, unmount=False)
        self.assertEqual([c.args[:3] for c in call.call_args_list],
                         [(B, usb.FS, 'Unmount'), (D, usb.DRIVE, 'Eject')])
        for c in call.call_args_list:
            self.assertEqual(c.args[3].unpack(), ({'auth.no_user_interaction': True},))

    def test_pi_and_local_interlocks(self):
        target, profile = Mock(), {'cert': 'test'}
        with (patch.object(usb.link, 'read', return_value=profile),
              patch.object(usb.link, 'profile_lock', return_value=unittest.mock.MagicMock()),
              patch.object(usb, 'enrollment', return_value=PIN),
              patch.object(usb, 'Disks', return_value=self.disks),
              patch.object(usb.remote, 'inspect') as inspect,
              patch.object(usb.delivery, 'install_hold') as hold):
            hold.return_value = 'uncertain'
            self.assertFalse(usb.run(target, profile, self.ready)[2])
            inspect.assert_not_called()
            hold.return_value = ''
            for monitor, status, task in [('Stopped', True, None), ('Running', False, None),
                                          ('Running', True, Mock(open=True))]:
                inspect.return_value = ({'USB monitor': monitor}, {usb.remote.STATUS} if status else set(), task)
                self.assertFalse(usb.run(target, profile, self.ready)[2])
            self.disks.release.assert_not_called()

    def test_mountinfo_checks(self):
        # Use the original implementation captured at import.
        for extra in ['8 9 65:144 / /also rw', '8 9 8:1 / ' + MOUNT + '/sub rw']:
            with (patch.object(usb.Path, 'read_text', return_value='7 8 65:144 / '+MOUNT+' rw\n'+extra),
                  self.assertRaises(usb.Stop)):
                actual_mounts(os.makedev(65, 144))


actual_mounts = usb.mounts


class Rule(unittest.TestCase):
    def test_invalid_values_cannot_be_embedded(self):
        for user, uuid in [('root', PIN['uuid']), ('bad"\n', PIN['uuid']),
                           ('fixture', 'wrong'), ('fixture', '0000-0000')]:
            with self.assertRaises(ValueError):
                builder.policy(user, uuid)

    def test_only_matching_account_and_scoped_usb_actions(self):
        program = """const polkit={Result:{YES:1,NOT_HANDLED:0},addRule:fn=>global.check=fn};
""" + builder.policy('fixture', PIN['uuid']) + """
const p=JSON.parse(require('fs').readFileSync(0,'utf8'));
const run=(action,user,fields)=>check({id:'org.freedesktop.udisks2.'+action,lookup:k=>fields[k]},{user});
const hold=(account,file)=>check({id:'org.cloudstick.link.hold',lookup:k=>k==='program'?file:null},{user:account});
if (hold('fixture','/usr/lib/cloudstick-link/usb-hold')!==1 ||
    hold('other','/usr/lib/cloudstick-link/usb-hold')!==0 || hold('fixture','/usr/bin/python3')!==0) process.exit(5);
for (const a of ['eject-media','eject-media-other-seat','filesystem-mount','filesystem-mount-other-seat']) {
 if (run(a,'fixture',p)!==1 || run(a,'other',p)!==0) process.exit(1);
 for (const key of Object.keys(p)) {
   if (run(a,'fixture',{...p,[key]:'other'})!==0) process.exit(2);
   const clone={...p};delete clone[key];if (run(a,'fixture',clone)!==0) process.exit(3);
 }
}
for (const a of ['eject-media-system','filesystem-unmount-others','power-off-drive','filesystem-mount-system','modify-device','open-device']) {
 if (run(a,'fixture',p)!==0) process.exit(4);
}
"""
        details = {'drive.removable': 'true', 'drive.removable.bus': 'usb',
                   'drive.vendor': 'Linux', 'drive.model': 'File-Stor Gadget',
                   'id.usage': 'filesystem', 'id.type': 'vfat', 'id.label': 'CLOUDSTICK', 'id.uuid': PIN['uuid']}
        subprocess.run(['/usr/bin/node', '-e', program], check=True, timeout=8,
                       input=json.dumps(details).encode(), env={'PATH': '/usr/bin'})
