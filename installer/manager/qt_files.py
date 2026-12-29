"""Native Files presentation. Only explicit actions enqueue backend operations.

Creation and local reads run outside Qt. A closing owner is retained until wait(0)
confirms termination; no UI callback waits for transport or filesystem I/O.
"""
import os
import posixpath
import queue
import threading
from copy import deepcopy
from datetime import datetime

from PySide6.QtCore import QObject, Property, QStandardPaths, QTimer, QUrl, Signal, Slot

from qt_preferences import PrivateSettings
from PySide6.QtGui import QDesktopServices

from device_integration import LOCAL_ERRORS, SessionRoute
from ssh_auth import CHOICES, KEY, PASSWORD
from sftp_policy import USB_ROOT, absolute


CONNECTION_ERROR = ('SSH/SFTP connection or sign-in failed or is unavailable. '
                    'Check the selected route, key/password sign-in method and verified enrolled identity.')


def _backend_create(*args, **kwargs):
    from sftp_session import FileSession
    return FileSession.create(*args, **kwargs)


def _local_listing(path):
    from sftp_session import local_listing
    return local_listing(path)


def _retire(owner):
    owner.close()
    # This dedicated cleanup owner survives window/controller destruction.
    while not owner.wait(0):
        threading.Event().wait(.05)


def _display(entry):
    item = dict(entry)
    size, stamp = item.get('size'), item.get('mtime')
    item['sizeText'] = 'Unknown' if size is None else f'{size:,} B'
    try:
        item['dateText'] = (datetime.fromtimestamp(stamp).astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
                            if stamp is not None else 'Unknown')
    except (ValueError, OSError, OverflowError):
        item['dateText'] = 'Unknown'
    item['permissionsText'] = item.get('permissions') or 'Unknown'
    return item


class FilesController(QObject):
    changed = Signal()

    def __init__(self, routes, *, session_factory=None, local_reader=None,
                 agent_resolver=None, password_guard=lambda: False, parent=None):
        super().__init__(parent)
        self.routes = routes
        self.factory = session_factory or _backend_create
        self.local_reader = local_reader or _local_listing
        self.agent_resolver, self.password_guard = agent_resolver, password_guard
        self.theme = 'Light'
        self.preferences = PrivateSettings(routes.registry.directory / 'files.ini')
        self.download_folder = self.preferences.value('downloads', QStandardPaths.writableLocation(
            QStandardPaths.DownloadLocation) or os.path.expanduser('~'), type=str)
        self.last_download = ''
        self.usb = False
        self.closed = False
        self.creation_lock = threading.Lock()
        self.epoch = 0
        self.initial_attempt = None
        self.initial_list_pending = False
        self.owner = None
        self.creating = False
        self.auth = KEY
        self.route_plan = None
        self.selection_epoch = lambda: 0
        self.device = self.route = ''
        self.connection = 'disconnected'
        self.connection_error = False
        self.writable = False
        self.workspace = self.home = ''
        self.message = 'Choose a device and explicitly Connect. Local browsing is available offline.'
        self.pending = {}
        self.plan = {}
        self.plan_request = None
        self.plan_abandoned = False
        self.plan_payload = {}
        self.jobs = {}
        self.results = queue.Queue(maxsize=8)
        self.local_busy = False
        self.local_token = 0
        self.panes = {side: dict(path=os.path.expanduser('~') if side == 'local' else '',
                                entries=[], selection=[], anchor='', history=[], cursor=-1,
                                filter='', sort='name', descending=False, loading=False)
                      for side in ('local', 'remote')}
        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.poll)
        self.timer.start()

    def _pane(self, side):
        pane = self.panes[side]
        entries = [dict(_display(e), selected=e['path'] in pane['selection'])
                   for e in pane['entries'] if pane['filter'].casefold() in e['name'].casefold()]
        key = pane['sort']
        entries.sort(key=lambda e: (e.get(key) is None, e.get(key) if e.get(key) is not None else
                                    (0 if key in ('size', 'mtime') else '')), reverse=pane['descending'])
        return dict(pane, entries=entries, canBack=pane['cursor'] > 0,
                    canForward=pane['cursor'] + 1 < len(pane['history']))

    def can_write_here(self):
        path = self.panes['remote']['path']
        return bool(self.writable and self.workspace and
                    (path == self.workspace or path.startswith(self.workspace + '/')))

    @Property('QVariantMap', notify=changed)
    def state(self):
        return dict(folderError=self.preferences.failed, downloadFolder=QUrl.fromLocalFile(self.download_folder),
                    folderLabel=os.path.basename(self.download_folder), downloaded=bool(self.last_download),
                    atRoot=self.panes['remote']['path'] in ('', USB_ROOT), usb=self.usb,
                    local=self._pane('local'), remote=self._pane('remote'),
                    connection=self.connection, locked=self.creating or self.owner is not None,
                    ready=self.connection == 'ready', writable=self.writable, canWriteHere=self.can_write_here(),
                    workspace=self.workspace, home=self.home, device=self.device, route=self.route,
                    authentication=self.auth, authChoices=list(CHOICES), message=self.message,
                    plan=self.plan, jobs=list(self.jobs.values()), creating=self.creating)

    def connection_failure(self):
        if self.usb:
            return ('Could not open USB files. Check power and your network, then use Devices to check '
                    'the saved connection and sign-in method.')
        return CONNECTION_ERROR

    def password_busy(self):
        return (self.creating and self.auth == PASSWORD) or bool(
            self.owner is not None and self.owner.password_busy())

    @Slot(str, result=bool)
    def validStartFolder(self, path):
        try:
            absolute(path)
        except (ValueError, UnicodeError):
            return False
        return True

    @Slot(str, str, str)
    def openUsb(self, name, route, authentication):
        if not self.creating and self.owner is None:
            self.usb = True
        self.connectDevice(name, route, authentication, USB_ROOT, usb=True)

    @Slot(QUrl)
    def chooseDownloads(self, url):
        folder = url.toLocalFile()
        if url.isLocalFile() and not url.host() and self.validStartFolder(folder):
            if self.preferences.setValue('downloads', folder):
                self.download_folder = folder
            else:
                self.message = 'Could not save the download location. Check application storage.'
        else:
            self.message = 'Choose a folder on this computer.'
        self.changed.emit()

    @Slot()
    def openDownloaded(self):
        if self.last_download and not QDesktopServices.openUrl(QUrl.fromLocalFile(self.last_download)):
            self.message = 'Could not open the download folder. Check your file manager.'
            self.changed.emit()

    @Slot(str, str, str, str)
    def connectDevice(self, name, route, authentication, initial_path, *, usb=False):
        if getattr(self, "operation_guard", lambda: False)():
            self.message = "Review the interrupted laptop update before connecting a device."
            self.changed.emit()
            return
        if self.closed or self.owner is not None or self.creating:
            return
        if not name or route not in ('automatic', 'local', 'tailscale') or authentication not in CHOICES:
            self.message = 'Choose a registered device, route and sign-in method.'
        elif not self.validStartFolder(initial_path):
            self.message = 'Enter a nonempty normalized absolute remote Start folder. No connection started.'
        elif authentication == PASSWORD and self.password_guard():
            self.message = 'Finish the existing monitoring, Terminal or Files password session first.'
        elif authentication == KEY and self.factory is _backend_create and self.agent_resolver is None:
            self.message = 'Your saved key is unavailable. Choose password sign-in in Devices.'
        else:
            try:
                plan = self.route_plan = (SessionRoute(self.routes, name, route, authentication, self.theme)
                                          if route == 'automatic' else None)
            except LOCAL_ERRORS:
                self.message = 'Check the saved device and connection settings in Devices.'
                self.changed.emit()
                return
            self.start_selection = self.selection_epoch()
            self.epoch += 1
            epoch = self.epoch
            self.usb = usb
            self.last_download = ''
            self.panes['remote']['filter'] = ''
            self.initial_attempt = (epoch, name, route, authentication, initial_path)
            self.initial_list_pending = True
            self.device, self.route, self.auth = name, route, authentication
            self.creating, self.connection = True, 'connecting'
            self.connection_error = False
            self.jobs.clear()
            self.pending.clear()
            self.plan, self.plan_payload = {}, {}
            self.plan_request = None
            self.plan_abandoned = False
            self.writable = False
            self.workspace = self.home = ''
            self.panes['remote'].update(path='', entries=[], selection=[], anchor='',
                                        history=[], cursor=-1, loading=False)
            self.panes['local'].update(selection=[], anchor='')
            self.message = f'Opening USB files on {name}…' if usb else f'Connecting to {name} · {route} · {authentication}'
            theme = self.theme

            def create():
                try:
                    resolver = self.agent_resolver
                    if plan and authentication == KEY and resolver:
                        agent = resolver()
                        if not agent:
                            raise RuntimeError('Saved sign-in key unavailable')
                        resolved = plan.resolve(agent)
                        # The session revalidates this exact selection before connecting.
                        first = [agent]

                        def frozen_resolver():
                            return first.pop() if first else self.agent_resolver()

                        resolver = frozen_resolver
                    else:
                        resolved = plan.resolve() if plan else route
                    owner = self.factory(self.routes, name, mode=resolved, authentication=authentication,
                                         approved=True, agent_resolver=resolver, theme=theme)
                    with self.creation_lock:
                        closed = self.closed
                        if not closed:
                            self.results.put(('created', epoch, (owner, resolved)))
                    if closed:
                        _retire(owner)
                except Exception:
                    self.results.put(('create-error', epoch, None))
            threading.Thread(target=create, name='files-create', daemon=False).start()
        self.changed.emit()

    @Slot()
    def disconnectSession(self):
        if self.route_plan:
            self.route_plan.cancel()
        self.epoch += 1
        self.plan = {}
        self.pending.clear()
        self.writable = False
        self.panes['remote'].update(entries=[], selection=[], history=[], cursor=-1, path='')
        self.plan_request = None
        self.plan_abandoned = False
        self.connection = 'closing' if self.owner is not None or self.creating else 'disconnected'
        if self.owner is not None:
            self.owner.revoke_writes()
            self.owner.close()
        self.message = 'Disconnect requested. In-flight outcomes may remain unknown until acknowledged.'
        self.changed.emit()

    def _request(self, action, **payload):
        if getattr(self, "operation_guard", lambda: False)():
            self.message = "Review the interrupted laptop update before file operations."
            self.changed.emit()
            return
        if self.owner is None or self.connection != 'ready':
            return None
        request = self.owner.request(action, **payload)
        if request is None:
            self.message = 'Request queue is full or session unavailable. Nothing was replayed.'
        return request

    @Slot(str, str)
    def navigate(self, side, path):
        if self.closed or side not in self.panes:
            return
        pane = self.panes[side]
        if pane['loading']:
            return
        if side == 'remote':
            if self.usb and not (path == USB_ROOT or path.startswith(USB_ROOT + '/')):
                return
            request = self._request('list', path=path)
            if request:
                self.pending[request] = ('list', path)
                pane['loading'] = True
        elif not self.local_busy:
            self.local_busy = pane['loading'] = True
            self.local_token += 1
            token = self.local_token
            def read():
                try:
                    result = self.local_reader(path)
                except Exception:
                    result = None
                self.results.put(('local', token, result))
            threading.Thread(target=read, name='files-local-read', daemon=False).start()
        self.changed.emit()

    def _listing(self, side, result):
        pane = self.panes[side]
        path = result['path']
        pane.update(path=path, entries=result['entries'], selection=[], anchor='', loading=False)
        if pane['cursor'] < 0 or pane['history'][pane['cursor']] != path:
            pane['history'] = pane['history'][:pane['cursor'] + 1] + [path]
            pane['cursor'] += 1

    @Slot(str, int)
    def history(self, side, delta):
        pane = self.panes[side]
        index = pane['cursor'] + delta
        if not pane['loading'] and 0 <= index < len(pane['history']):
            pane['cursor'] = index
            self.navigate(side, pane['history'][index])

    @Slot(str)
    def parentDirectory(self, side):
        self.navigate(side, posixpath.dirname(self.panes[side]['path'].rstrip('/')) or '/')

    @Slot(str, str)
    def setFilter(self, side, value):
        self.panes[side]['filter'] = value
        self.changed.emit()

    @Slot(str, str)
    def sort(self, side, column):
        if column not in ('name', 'size', 'mtime', 'type', 'permissions'):
            return
        pane = self.panes[side]
        pane['descending'] = not pane['descending'] if pane['sort'] == column else False
        pane['sort'] = column
        self.changed.emit()

    @Slot(str, str, bool, bool)
    def select(self, side, path, additive, span):
        pane = self.panes[side]
        visible = [e['path'] for e in self._pane(side)['entries'] if e.get('selectable')]
        if path not in visible:
            return
        if span and pane['anchor'] in visible:
            a, b = sorted((visible.index(path), visible.index(pane['anchor'])))
            chosen = visible[a:b + 1]
            pane['selection'] = list(dict.fromkeys(pane['selection'] + chosen)) if additive else chosen
        elif additive:
            pane['selection'] = ([p for p in pane['selection'] if p != path] if path in pane['selection']
                                 else pane['selection'] + [path])
            pane['anchor'] = path
        else:
            pane['selection'], pane['anchor'] = [path], path
        self.changed.emit()

    @Slot(str)
    def clearSelection(self, side):
        self.panes[side]['selection'] = []
        self.changed.emit()

    @Slot(str, str, str)
    def propose(self, operation, name='', conflict='ask'):
        if self.usb and (operation != 'download' or not self.panes['remote']['selection']
                         or self.panes['remote']['loading'] or not self.owner):
            return
        if self.plan_request or self.plan or operation not in ('authorize', 'upload', 'download', 'mkdir', 'rename', 'delete'):
            return
        if operation in ('upload', 'mkdir', 'rename', 'delete') and not self.can_write_here():
            self.message = 'Writes require a separate grant and a location inside the exact private workspace.'
            self.changed.emit()
            return
        side = 'local' if operation == 'upload' else 'remote'
        sources = list(self.panes[side]['selection']) if operation not in ('authorize', 'mkdir') else []
        if operation in ('rename', 'delete') and len(sources) != 1:
            self.message = 'Select exactly one remote file or folder. Delete supports files and empty folders only.'
            self.changed.emit()
            return
        destination = self.panes['local' if operation == 'download' else 'remote']['path']
        if self.usb:
            destination = self.download_folder
            self.message = 'Checking the selected files and download folder…'
        self.plan_payload = dict(operation=operation, sources=sources,
                                 destination=destination, name=name, conflict=conflict)
        self.plan_request = self._request('plan', **self.plan_payload)
        self.plan_abandoned = False
        self.changed.emit()

    @Slot(str)
    def chooseConflict(self, conflict):
        if not self.plan or conflict not in ('skip', 'keep-both', 'replace'):
            return
        if not self._request('discard', plan_id=self.plan['plan_id']):
            self.changed.emit()
            return
        self.plan = {}
        self.plan_payload = dict(self.plan_payload, conflict=conflict)
        self.plan_request = self._request('plan', **self.plan_payload)
        self.changed.emit()

    @Slot(bool)
    def confirm(self, overwrite):
        if (self.plan and not (self.plan.get('conflicts') and self.plan.get('conflict') == 'ask')
                and (not self.plan.get('requires_overwrite') or overwrite)):
            request = self._request('confirm', plan_id=self.plan['plan_id'], approved=True, overwrite=overwrite)
            if request:
                # Accepted enqueue is not transfer acknowledgement. Freeze exactly
                # what the user reviewed; actual owner events replace this row.
                plan = deepcopy(self.plan)
                self.jobs[request] = dict(job_id=request, batch_id=request, role='batch',
                    generation=self.owner.generation, request_id=request,
                    operation=plan['operation'], name=plan['summary'], state='queued',
                    bytes=0, total=plan.get('total_bytes'), speed_bps=None,
                    verification='pending', detail='Request accepted; no transfer acknowledged yet.',
                    plan=plan)
                self.plan = {}
            self.changed.emit()

    @Slot()
    def dismissPlan(self):
        if self.plan and not self._request('discard', plan_id=self.plan['plan_id']):
            self.changed.emit()
            return
        self.plan = {}
        # A dismissed in-flight plan must still be discarded when it arrives.
        self.plan_abandoned = self.plan_request is not None
        self.changed.emit()

    @Slot(str)
    def cancel(self, job_id):
        if self.owner is not None:
            self.owner.cancel(job_id)

    @Slot()
    def poll(self):
        if self.closed:
            return
        dirty = False
        for _ in range(8):
            try:
                kind, token, result = self.results.get_nowait()
            except queue.Empty:
                break
            dirty = True
            if kind == 'local':
                self.local_busy = self.panes['local']['loading'] = False
                if result is not None and token == self.local_token:
                    self._listing('local', result)
                elif result is None:
                    self.message = 'Local directory unavailable. No files changed.'
            elif kind == 'created':
                self.creating = False
                result, self.route = result
                if (token != self.epoch or (self.route_plan and
                        (self.start_selection != self.selection_epoch() or not self.route_plan.current()))):
                    self.message = 'Connection stopped. Check the selected CloudStick before continuing.'
                    self.owner = result
                    self.connection = 'closing'
                    result.close()
                else:
                    self.owner = result
                    self.initial_attempt = (token, self.device, self.route, self.auth, self.initial_attempt[4])
                    if not result.start():
                        self.connection = 'error'
                        self.connection_error = True
                        self.message = self.connection_failure()
            elif kind == 'create-error':
                self.creating = False
                self.connection = 'error' if token == self.epoch else 'disconnected'
                self.connection_error = True
                self.message = self.connection_failure()
        if self.owner is not None:
            for event in self.owner.events():
                if event.get('generation') != self.owner.generation:
                    continue
                dirty = True
                kind = event.get('event')
                if self.connection == 'closing':
                    if kind == 'job' and (event['job_id'] in self.jobs or event.get('batch_id') in self.jobs):
                        self.jobs[event['job_id']] = dict(self.jobs.get(event['job_id'], {}), **event)
                    continue
                if kind == 'state':
                    first = self.connection != 'ready' and event['state'] == 'ready'
                    self.connection = event['state']
                    self.writable = event.get('writable', False)
                    self.workspace, self.home = event.get('workspace', ''), event.get('home', '')
                    if self.connection == 'error':
                        self.connection_error = True
                        self.message = self.connection_failure()
                    elif not (self.connection_error and self.connection in ('closing', 'disconnected')):
                        self.message = f'{self.device} · {self.route} · {self.connection}'
                    if first and self.initial_list_pending:
                        self.initial_list_pending = False
                        if self.initial_attempt and self.initial_attempt[0] == self.epoch:
                            self.navigate('remote', self.initial_attempt[4])
                elif kind == 'listing' and event.get('request_id') in self.pending:
                    self.pending.pop(event['request_id'])
                    self._listing('remote', event)
                    if self.usb:
                        self.message = 'USB files are read-only. Select files to save a copy.'
                elif kind == 'plan' and event.get('request_id') == self.plan_request:
                    self.plan_request = None
                    self.plan = dict(event, sources=list(self.plan_payload.get('sources', [])),
                                     conflict=self.plan_payload.get('conflict', 'ask'))
                    if self.plan_abandoned:
                        self.dismissPlan()
                    self.plan_abandoned = False
                elif kind == 'job':
                    if (event.get('operation') == 'download' and event.get('state') == 'complete'
                            and event.get('verification') == 'sha256-local-reread'):
                        batch = self.jobs.get(event.get('batch_id'), {})
                        self.last_download = batch.get('plan', {}).get('destination', '')
                        self.message = 'Downloaded and verified. See Transfers for each file.'
                    self.jobs[event['job_id']] = dict(self.jobs.get(event['job_id'], {}), **event)
                elif kind == 'error':
                    self.message = event.get('message', 'SFTP request failed.')
                    request = event.get('request_id')
                    if request == self.plan_request:
                        self.plan_request = None
                        self.plan_abandoned = False
                    if request in self.pending:
                        if self.usb:
                            self.message = 'USB files unavailable. Check that the drive is ready on the CloudStick, then reopen it.'
                        self.pending.pop(request)
                        self.panes['remote']['loading'] = False
            if self.owner.wait(0):
                dirty = True
                for job in self.jobs.values():
                    if job['state'] in ('queued', 'transferring', 'verifying', 'committing'):
                        job.update(state='unknown', verification='unverified', speed_bps=None,
                                   detail='Transport ended without a conclusive outcome. Inspect before restarting.')
                self.owner = None
                self.creating = False
                self.plan, self.plan_payload = {}, {}
                self.plan_request = None
                self.plan_abandoned = False
                self.writable = False
                self.connection = 'disconnected'
                self.panes['remote']['loading'] = False
        elif self.connection == 'closing' and not self.creating:
            dirty = True
            self.connection = 'disconnected'
        if dirty:
            self.changed.emit()

    @Slot()
    def close(self):
        if self.closed:
            return
        with self.creation_lock:
            self.closed = True
        if self.route_plan:
            self.route_plan.cancel()
        self.timer.stop()
        self.epoch += 1
        if self.owner is not None:
            owner, self.owner = self.owner, None
            owner.revoke_writes()
            threading.Thread(target=_retire, args=(owner,), name='files-cleanup', daemon=False).start()
        # Drain any owner that completed creation just before close; in-flight
        # creation also observes closed and retains its own cleanup ownership.
        while True:
            try:
                kind, _, result = self.results.get_nowait()
            except queue.Empty:
                break
            if kind == 'created':
                threading.Thread(target=_retire, args=(result[0],), daemon=False).start()
