"""USB gadget startup safety guard."""
import fcntl
import json
from pathlib import Path

PAUSED = Path('/var/lib/cloudstick-desktop/paused')
RETURN_PERMIT = Path('/run/cloudstick-desktop-return')


def service_start_allowed(root=Path('/')):
    """A paused start requires a permit still locked by its live transition.

    Process death releases flock in the kernel, even when SIGKILL leaves the
    private permit file behind. File existence alone never authorizes a start.
    """
    root = Path(root)
    marker = root / str(PAUSED).lstrip('/')
    permit = root / str(RETURN_PERMIT).lstrip('/')
    if not marker.exists():
        return True
    try:
        if permit.is_symlink():
            return False
        with permit.open('rb') as stream:
            if json.load(stream) != json.loads(marker.read_text()):
                return False
            try:
                # Probes must coexist: only the transition's exclusive lock
                # may cause contention, never another startup checker.
                fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            return False
    except (OSError, ValueError, TypeError):
        return False


if __name__ == '__main__':
    import sys
    if sys.argv[1:] != ['--allow-service-start']:
        raise SystemExit(2)
    raise SystemExit(0 if service_start_allowed() else 1)
