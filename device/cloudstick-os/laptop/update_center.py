"""The paired Pi half of Updates. Only main-thread callbacks touch Tk."""
import ipaddress
import time
from queue import Empty, SimpleQueue
from threading import Event
from tkinter import messagebox, ttk

import cloudstick_link as link
import hub_client
import link_upgrade
import pi_login
from appearance import BLUE, GOOD, MUTED, WARNING, box, card, label

STAGES = {
    'queued': 'Accepted by the Pi',
    'checking': 'Checking the release again',
    'waiting': 'Waiting for USB and backups',
    'downloading': 'Downloading from GitHub on the Pi',
    'verifying': 'Checking the update and recovery files',
    'installing': 'Installing on the Pi',
    'testing': 'Checking the new software',
}

RESULTS = {
    'current': 'Your Pi matches this release.',
    'available': 'Update available. Your Pi downloads it directly from GitHub.',
    'missing': 'This Pi needs the newer CloudStick updater before it can use online updates.',
    'unsupported': 'GitHub has no update for this version. Keep your current installation.',
    'confirmed': 'Updated and verified on your Pi.',
    'partial': 'An earlier step finished. Check the installed version before continuing.',
    'recovered': 'The last step failed. The Pi restored the previous working version.',
    'unsafe': 'Wait for backups to finish and safely eject CLOUDSTICK, then check again.',
    'changed': 'The release or the Pi changed. Check again before installing.',
    'busy': 'Another update is in progress. Check again when it finishes.',
    'offline': 'The Pi could not reach GitHub. Check its internet connection.',
    'rejected': 'The Pi could not verify the GitHub release. Wait for a verified release.',
    'blocked': 'The Pi could not confirm a safe update. Check installation and recovery status.',
    'space': 'Free some space on the Pi before updating.',
    'unavailable': 'Result unknown. Use Check result when the Pi is available.',
    'interrupted': 'Completion was not confirmed. Check the installed version before continuing.',
    'recovery': 'Check recovery on the Pi. Leave power connected and check the result again.',
}


class PiPanel:
    def __init__(self, pane, parent, view):
        self.parent, self.view = parent, view
        self.running = self.submitting = False
        self.timer = None
        self.stop = Event()
        self.events = SimpleQueue()
        self.offer = None
        frame, body = card(pane, x=16, y=12)
        frame.pack(fill='x', pady=(12, 0))
        top = box(body)
        top.pack(fill='x')
        label(top, 'CloudStick OS', size=18, bold=True).pack(side='left')
        network = 'Tailscale' if ipaddress.IPv4Address(view.profile['ip']) in link.TAIL else 'Local network'
        label(top, f"{network}  ·  {view.profile['ip']}", color=MUTED).pack(side='right')
        self.versions = label(body, 'Installed on Pi  —       Latest compatible  —', color=BLUE, bold=True, wraplength=465)
        self.versions.pack(anchor='w', pady=(6, 3))
        self.detail = label(body, '', color=MUTED, height=2, wraplength=462)
        self.detail.pack(anchor='w')
        row = box(body)
        row.pack(fill='x', pady=(6, 0))
        self.stage = label(row, '', color=BLUE, wraplength=285)
        self.stage.pack(side='left')
        self.install = ttk.Button(row, text='Update Pi', style='Action.TButton', command=self.confirm)
        self.action = ttk.Button(row, command=self.check)
        self.action.pack(side='right')
        self.idle()
        self.detail.configure(text='Read the result of your last request.' if self.pending else
                              'Check what’s installed and what GitHub offers for this Pi.')

    def controls(self, enabled):
        for button in (self.install, self.action):
            button.state(['!disabled' if enabled else 'disabled'])

    def idle(self):
        try:
            self.pending = bool(hub_client.pending(self.view.target))
        except link.FAILURES:
            self.pending = True
        self.action.configure(text='Check result' if self.pending else 'Check Pi', state='normal')
        self.install.pack_forget()
        self.stage.configure(text='')
        self.running = self.submitting = False

    def confirm(self):
        if self.running or self.parent.running or not self.offer:
            return
        offer = self.offer
        pair = offer.reply
        if time.monotonic() >= offer.expires:
            self.offer = None
            self.idle()
            self.detail.configure(text='This check expired. Check Pi again.', fg=WARNING)
            return
        prompt = (f"Update the Pi at {self.view.profile['ip']} from {link_upgrade.display(pair.desktop)} "
                  f"to {link_upgrade.display(pair.target)}?\n\n"
                  "The Pi downloads from GitHub. Eject CLOUDSTICK first and leave power on. "
                  "USB, backups and the website may pause briefly.\n\n"
                  "The SD card stays intact. The Pi can continue if Link disconnects.")
        if messagebox.askyesno('Update Pi', prompt, parent=self.parent.win, default='no'):
            self.check(offer)

    def check(self, offer=None):
        if self.running or self.parent.running or self.parent.exit_required or self.parent.busy():
            return
        if offer or self.pending:
            # Do not revive pre-install controls on close, even after a lost reply.
            if self.view.timer is not None:
                self.view.root.after_cancel(self.view.timer)
                self.view.timer = None
            self.view.clear('Check Pi update status')
            self.view.note.configure(text='Review the result in Updates before using the Pi controls.')
        self.offer = None
        self.running = True
        self.submitting = offer is not None
        self.install.pack_forget()
        self.action.state(['disabled'])
        self.parent.action.state(['disabled'])
        if self.submitting:
            self.parent.cancel.state(['disabled'])
        self.stage.configure(text='Contacting your Pi…', fg=BLUE)
        self.detail.configure(text=('Using your saved Pi login.' if pi_login.enabled(self.view.target)
                                    else 'Use the laptop terminal to sign in when asked.'), fg=MUTED)
        if not offer:
            self.versions.configure(text='Installed on Pi  —       Latest compatible  —')
        self.events = SimpleQueue()
        self.poll()
        target, profile, progress, stop = self.view.target, self.view.profile, self.events.put, self.stop

        def request():
            try:
                return hub_client.run(target, profile, offer, progress, stop)
            except hub_client.IdentityUnavailable:
                return 'Verify the SSH identity for this card in Connection details on the Pi.'
            except hub_client.SignInStopped:
                return 'Sign-in stopped. Check SSH on the Pi and your Pi login in Link.'
            except pi_login.Unavailable:
                return 'Open Pi login in Link to check your saved password.'

        link.background(self.parent.root, request, self.finish, lambda: self.finish(None))

    def poll(self):
        if self.stop.is_set() or not self.running:
            return
        try:
            while True:
                update = self.events.get_nowait()
                self.submitting = False
                self.parent.cancel.state(['!disabled'])
                self.stage.configure(text=STAGES[update.state])
                self.detail.configure(text='The Pi is handling this update. You can close Link and check the result later.')
        except Empty:
            self.timer = self.parent.win.after(200, self.poll)

    def cancel_poll(self):
        if self.timer is not None:
            self.parent.win.after_cancel(self.timer)
            self.timer = None

    def finish(self, offer):
        if self.stop.is_set():
            return
        self.cancel_poll()
        self.idle()
        self.parent.action.state(['!disabled'])
        self.parent.cancel.state(['!disabled'])
        if isinstance(offer, str):
            self.detail.configure(text=offer, fg=WARNING)
            return
        if not offer:
            self.detail.configure(text=('Connection lost. Use Check result to see what happened on the Pi.'
                                        if self.pending else 'Check pairing, Pi login, SSH and your private connection.'),
                                  fg=WARNING)
            return
        result = offer.reply
        current, helper, latest = (link_upgrade.display(v) if v != '-' else '—'
                                   for v in (result.desktop, result.helper, result.target))
        if result.state in ('confirmed', 'current'):
            latest = current
        elif result.state == 'unsupported':
            latest = 'None offered'
        self.versions.configure(text=f'Installed on Pi  {current}    ·    Latest compatible  {latest}')
        if result.helper != '-':
            self.stage.configure(text=f'Setup software  {helper}', fg=MUTED)
        self.detail.configure(text=RESULTS[result.state],
                              fg=GOOD if result.state in ('available', 'confirmed', 'current') else WARNING)
        if result.state == 'confirmed':
            # Reuse the existing paired, read-only status refresh after an install.
            self.view.begin('Update verified. Checking services…')
            self.view.root.after(2500, self.view.after_install)
        elif result.state == 'available':
            self.offer = offer
            self.install.pack(side='right', before=self.action, padx=(8, 0))
