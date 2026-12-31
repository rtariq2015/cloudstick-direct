"""Build a private, removable laptop permission package. Never ship it in a release."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path


def policy(user, uuid):
    # UDisks passes the underlying block's filesystem details to polkit for Drive.Eject.
    # No wildcard users, system drives, power-off or unmount-other-user rights.
    if (not re.fullmatch('[a-z_][a-z0-9_-]{0,31}', user) or user == 'root'
            or not re.fullmatch('[0-9A-F]{4}-[0-9A-F]{4}', uuid) or uuid == '0000-0000'):
        raise ValueError('Invalid account or volume ID')
    return f"""// Private CloudStick eject permission. Remove cloudstick-link-eject to revoke.
polkit.addRule(function(action, subject) {{
    if (action.id === "org.cloudstick.link.hold" &&
        subject.user === {json.dumps(user)} &&
        action.lookup("program") === "/usr/lib/cloudstick-link/usb-hold") {{
        return polkit.Result.YES;
    }}
    if ((action.id === "org.freedesktop.udisks2.filesystem-mount" ||
         action.id === "org.freedesktop.udisks2.filesystem-mount-other-seat" ||
         action.id === "org.freedesktop.udisks2.eject-media-other-seat" ||
         action.id === "org.freedesktop.udisks2.eject-media") &&
        subject.user === {json.dumps(user)} &&
        action.lookup("drive.removable") === "true" &&
        action.lookup("drive.removable.bus") === "usb" &&
        action.lookup("drive.vendor") === "Linux" &&
        action.lookup("drive.model") === "File-Stor Gadget" &&
        action.lookup("id.usage") === "filesystem" &&
        action.lookup("id.type") === "vfat" &&
        action.lookup("id.label") === "CLOUDSTICK" &&
        action.lookup("id.uuid") === {json.dumps(uuid)}) {{
        return polkit.Result.YES;
    }}
    return polkit.Result.NOT_HANDLED;
}});
"""


def build(out, *, user, uuid, capacity, fingerprint):
    """Use the confirmed device record, never a name inferred from an attached disk."""
    rule = policy(user, uuid)
    if (type(capacity) is not int or capacity <= 0
            or not re.fullmatch('[0-9A-F]{64}', fingerprint) or out.exists() or out.is_symlink()):
        raise ValueError('Check the device record and output path')
    binding = {'user': user, 'uuid': uuid, 'bytes': capacity, 'pi': fingerprint}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        control = root / 'DEBIAN/control'
        data = root / 'usr/share/cloudstick-link-eject/drive.json'
        rules = root / 'usr/share/polkit-1/rules.d/48-cloudstick-link-eject.rules'
        hold = root / 'usr/lib/cloudstick-link/usb-hold'
        action = root / 'usr/share/polkit-1/actions/org.cloudstick.link.hold.policy'
        for file in (control, data, rules, hold, action):
            file.parent.mkdir(parents=True)
        control.write_text("""Package: cloudstick-link-eject
Version: 1.1
Architecture: all
Section: utils
Priority: optional
Maintainer: CloudStick <build@localhost>
Depends: cloudstick-link (>= 0.7.1~rc42.16~dev20.10), polkitd, pkexec, udisks2
Description: Local mount and eject permission for one account and one CloudStick volume
""")
        hold.write_bytes(Path(__file__).with_name('usb_hold.py').read_bytes())
        action.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<policyconfig>
  <action id="org.cloudstick.link.hold">
    <description>Keep the enrolled USB drive attached to a mount request</description>
    <message>CloudStick Link needs its local USB permission.</message>
    <defaults>
      <allow_any>no</allow_any>
      <allow_inactive>no</allow_inactive>
      <allow_active>no</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">/usr/lib/cloudstick-link/usb-hold</annotate>
  </action>
</policyconfig>
""")
        data.write_text(json.dumps(binding, sort_keys=True) + '\n')
        rules.write_text(rule)
        for item in [root, *root.rglob('*')]:
            item.chmod(0o755 if item.is_dir() else 0o644)
        hold.chmod(0o755)
        subprocess.run(['/usr/bin/dpkg-deb', '--root-owner-group', '--build', root, out],
                       check=True, env=dict(os.environ, SOURCE_DATE_EPOCH='1798384500'))
        out.chmod(0o600)
