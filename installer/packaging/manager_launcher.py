"""Installed Manager entry: local preferences first, SSH only on explicit action.

Reuse the selected Qt runtime or offer the supported graphical setup on Linux.
No automatic download, installation or SSH readiness probe occurs.
"""
import argparse
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path


def registered_agent_context(selection=None):
    """Lazy adapter of the existing launcher's saved-agent validation.

    Reuse its registered_context API and readiness helper without running its
    GUI entry. No agent discovery, inherited-agent substitution or key mutation.
    """
    import launch_manager

    try:
        saved = launch_manager.registered_context()
        if selection and selection[0] != saved:
            raise RuntimeError('Saved SSH agent changed; restart Manager after review')
        environment = os.environ.copy()
        environment['SSH_AUTH_SOCK'] = saved[0]
        result = subprocess.run(
            [sys.executable, '-I', '-B', str(launch_manager.READINESS), '--check'],
            env=environment, stdin=subprocess.DEVNULL, capture_output=True,
            timeout=10, check=False,
        )
        ready = json.loads(result.stdout)
        if (result.returncode != 0 or not isinstance(ready, dict)
                or ready.get('status') != 'ready' or ready.get('source') != 'inherited'
                or type(ready.get('identity_count')) is not int
                or ready['identity_count'] <= 0
                or launch_manager.registered_context() != saved):
            raise RuntimeError('Saved SSH agent unavailable')
        if selection is not None and not selection:
            selection.append(saved)
        return saved[0], 'user_manager'
    except (launch_manager.ssh_context.ContextError, OSError, ValueError, UnicodeError,
            RecursionError, subprocess.SubprocessError):
        raise RuntimeError('Saved SSH agent unavailable') from None


def run_dashboard(dashboard, *, installation=False):
    """Adapt installed navigation and explicit key checks without startup probes."""
    original = dashboard.load_window
    original_bridge = dashboard.ManagerBridge

    class InstalledManagerBridge(original_bridge):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._saved_agent_selection = []

        @dashboard.Slot(str)
        def check(self, kind):
            # Match the original no-op guard before resolving any local context.
            if hasattr(self, 'update_controller') and self.update_controller.operationsBlocked:
                return
            if (self.closed or self.busy or not self.name()
                    or kind not in ('monitoring', 'connection', 'compatibility', 'diagnostics')):
                return
            if self.authentication == dashboard.KEY:
                try:
                    socket, _source = registered_agent_context(self._saved_agent_selection)
                except RuntimeError:
                    self.status = 'Saved SSH agent unavailable or changed. No connection was made.'
                    self.changed.emit()
                    return
                # Application process only. Existing fixed probes inherit this socket.
                os.environ['SSH_AUTH_SOCK'] = socket
            return super().check(kind)

    def load_window(*args, **kwargs):
        kwargs['agent_resolver'] = registered_agent_context
        window = original(*args, **kwargs)
        if installation and window is not None and not window.property('updateBlocked'):
            window.setProperty('selectedPage', 'Installation')
        return window

    dashboard.load_window = load_window
    dashboard.ManagerBridge = InstalledManagerBridge
    try:
        return dashboard.main()
    finally:
        dashboard.load_window = original
        dashboard.ManagerBridge = original_bridge


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--check-runtime', action='store_true',
                        help='Import the installed UI without opening a window or connecting.')
    parser.add_argument('--installation', action='store_true',
                        help='Open the Installation page in the existing Qt Manager.')
    args = parser.parse_args(argv)
    if os.getuid() == 0 or os.geteuid() == 0:
        print('Run CloudStick Manager as your regular user.', file=sys.stderr)
        return 1
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root / 'manager'))
    selected = os.environ.get('CLOUDSTICK_MANAGER_PYTHON')
    if not selected and not os.environ.get('CLOUDSTICK_RUNTIME_REEXEC'):
        try:
            from runtime_preferences import saved_runtime
            selected = saved_runtime(Path.home() / '.cloudstick-manager')
        except (OSError, ValueError, TypeError):
            selected = None
    if selected:
        runtime = Path(selected)
        if not runtime.is_absolute() or not runtime.is_file() or not os.access(runtime, os.X_OK):
            print('CLOUDSTICK_MANAGER_PYTHON must name an existing absolute Python executable.',
                  file=sys.stderr)
            return 2
        if os.path.abspath(selected) != os.path.abspath(sys.executable):
            try:
                os.environ['CLOUDSTICK_RUNTIME_REEXEC'] = '1'
                os.execv(str(runtime), [str(runtime), '-I', '-B', str(Path(__file__).resolve()),
                                       *(sys.argv[1:] if argv is None else argv)])
            except OSError:
                print('Selected Manager Python could not start.', file=sys.stderr)
                return 2
    for relative in ('.', 'setup', 'agent', 'manager', 'tools'):
        sys.path.insert(0, str(root / relative))
    import desktop_runtime
    folder = Path.home() / '.cloudstick-desktop'
    system = Path(sys.executable) in (Path('/usr/bin/python3'), Path('/usr/bin/python3.12'))
    if system and not desktop_runtime.load_existing(folder):
        try:
            importlib.import_module('PySide6.QtQuickControls2')
            if (importlib.import_module('PySide6').__version__ != '6.12.1'
                    or importlib.import_module('paramiko').__version__ != '5.1.0'):
                raise ImportError
        except (ImportError, OSError):
            if args.check_runtime:
                return 2
            try:
                if not desktop_runtime.graphical_setup(folder):
                    return 2
            except (ImportError, OSError):
                print('Use the Linux desktop installer to finish setup.', file=sys.stderr)
                return 2
            # Start clean, without a partially imported distribution library.
            os.execv('/usr/bin/python3', ['/usr/bin/python3', '-I', '-B', str(Path(__file__).resolve()),
                                         *(sys.argv[1:] if argv is None else argv)])
    try:
        dashboard = importlib.import_module('qt_dashboard')
    except (ImportError, OSError):
        print('Manager could not start. Check your Linux desktop installation.', file=sys.stderr)
        return 2
    if args.check_runtime:
        print('PASS: Installed Manager imports; no GUI or connection started')
        return 0
    if os.getuid() == 0 or os.geteuid() == 0:
        print('Run CloudStick Manager as your regular user.', file=sys.stderr)
        return 1
    return run_dashboard(dashboard, installation=args.installation)


if __name__ == '__main__':
    raise SystemExit(main())
