"""Fixed, local reboot admission for both Guardian and CloudStick Link."""
import re
import socket
import subprocess

import radio_recovery as radio
import usb_reconnect_pi as usb


def medium(w):
    """An attached cable is OK only after a real, captured host eject."""
    reading = w.read_port()
    # Detached is only a cable state. A loaded LUN could accept writes at
    # any time, including between the last check and power down.
    usb.require(not reading.suspended and not reading.loaded, 'drive')
    usb.require(reading.state in ('configured', 'not attached'), 'drive')
    usb.require(reading.status in ('ejected', 'detached-ejected'), 'drive')
    path = w.RUN / 'handoff'
    ticket_stat = usb.protected(path)
    ticket = path.read_text()
    usb.require(re.fullmatch(usb.TICKET, ticket), 'drive')
    usb.require(usb.released(w, ticket, ticket_stat, detached=reading.state == 'not attached')
                == (reading.controller, reading.instance), 'drive')
    return (reading.controller, reading.instance, reading.state, ticket)


def check_worker(w, peer, instances):
    usb.require(usb.service_instances(w) == instances, 'backup')
    peer.setblocking(False)
    try:
        peer.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
    except BlockingIOError:
        return
    raise usb.Blocked('backup')


def admission(w, manual, reserve, connection):
    with usb.exclusive(usb.UPDATE / 'lock'), usb.exclusive(usb.INSTALLER):
        usb.check_update()
        w.check_unit()
        before = medium(w)
        image = w.check_mount()
        instances = usb.service_instances(w)
        if not manual:
            usb.require(connection() == 'down', 'changed')
        # Acquire handoff and operation locks only after the final scan is done.
        # radio.admission owns the storage, refresh, installation, dpkg and
        # service admission locks. Do not recursively lock via w.admission.
        with usb.clean_scan(w, restart=True) as peer, radio.admission(), w.capture_lock():
            w.check_unit()
            usb.require(w.check_mount() == image, 'drive')
            usb.require(medium(w) == before, 'drive')
            usb.check_update()
            usb.require(radio.command(radio.CTL, 'show', '--property=SystemState',
                                      '--value') in ('running', 'degraded'), 'busy')
            if not manual:
                usb.require(connection() == 'down', 'changed')
            check_worker(w, peer, instances)
            usb.require(medium(w) == before, 'drive')
            # Saving intent can take time on a slow card. The LUN stays
            # unloaded and the capture, reload and service gates stay locked.
            try:
                reserve()
                usb.require(medium(w) == before, 'drive')
                if not manual:
                    usb.require(connection() == 'down', 'changed')
                check_worker(w, peer, instances)
            except (usb.Blocked, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                raise usb.Blocked('not_started') from None
            radio.reboot()


def restart(manual, reserve, connection):
    try:
        admission(usb.monitor(), manual, reserve, connection)
    except radio.NotSubmitted:
        return 'not_started'
    except usb.Blocked as exc:
        return str(exc)
    except BlockingIOError:
        return 'busy'
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.SubprocessError):
        return 'blocked'
    return None
