"""Local desktop approval for the optional private diagnostic listener."""
import math
import os
import secrets
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))

import link_state as state
import maintenance
from appearance import (
    BLUE,
    GOOD,
    INK,
    MUTED,
    PANE,
    PAPER,
    WARNING,
    box,
    card,
    label,
    picture,
    prepare,
    scale_content,
)
from cloudstick_link import (
    PORT,
    background,
    fingerprint,
    fingerprint_lines,
    home_message,
)

ERRORS = (ValueError, OSError, KeyError, subprocess.SubprocessError)


def start(code=None, until=None):
    if code and (until is None or state.expired(until)):
        raise ValueError('Expired invitation')
    proc = subprocess.Popen(['/usr/bin/python3', '-ISB', str(HERE / 'direct_server.py'),
                             '--pair' if code else '--resume'], start_new_session=True,
                            stdin=subprocess.PIPE if code else subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if code:
        proc.stdin.write(f'{code} {until!r}\n'.encode('ascii'))
        proc.stdin.close()
    return proc


class Access:
    def __init__(self, root):
        self.root = root
        self.setup = sys.argv[1:] == ['--setup']
        self.approved = False
        self.proc = self.current = self.code = None
        self.until = 0
        root.title('CloudStick · AI access')
        self.busy = self.cancelled = self.saving = False
        self.working = False
        self.warning = None
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.build()
        self.run(self.discover)
        self.tick()

    def build(self):
        root = self.root
        prepare(root)
        root.configure(bg=PAPER)
        root.minsize(710, 400)
        width = min(1120, max(710, root.winfo_screenwidth() - 60))
        height = min(690, max(400, root.winfo_screenheight() - 80))
        root.geometry(f'{width}x{height}')
        self.status = tk.StringVar()
        self.notice = tk.StringVar()
        self.address = tk.StringVar()
        self.digits = tk.StringVar()
        self.countdown = tk.StringVar()
        self.detail = tk.StringVar()

        self.main = box(root, bg=PAPER)
        self.main.columnconfigure(0, weight=1)
        self.main.rowconfigure(2, weight=1)
        top = box(self.main, bg=PAPER)
        top.grid(row=0, column=0, sticky='ew')
        picture(top, 'logo').pack(side='left')
        label(top, 'CloudStick   /   AI access', size=16, bold=True).pack(side='left', padx=10)
        self.badge = label(top, '', textvariable=self.status, color=BLUE, bold=True)
        self.badge.pack(side='right')
        self.heading = label(self.main, 'Connect your laptop', size=26, bold=True)
        self.heading.grid(row=1, column=0, sticky='w', pady=(10, 8))

        self.choose, body = card(self.main)
        self.choose.grid(row=2, column=0, sticky='nsew')
        self.art = picture(body, 'device')
        self.art.pack(side='right', padx=(0, 6))
        self.steps = steps = box(body)
        steps.pack(side='left', anchor='center', expand=True, fill='x')
        label(steps, '1    Open CloudStick Link on your laptop', size=17, bold=True).pack(anchor='w')
        label(steps, 'Backups work even if you skip this.', color=MUTED).pack(anchor='w', padx=26, pady=5)
        label(steps, '2    Choose how to connect', size=17, bold=True).pack(anchor='w', pady=(9, 4))
        row = box(steps)
        row.pack(anchor='w', padx=26)
        theme = ttk.Style(root)
        theme.map('TCombobox', fieldbackground=[('readonly', PAPER)], selectbackground=[('readonly', PAPER)],
                  selectforeground=[('readonly', INK)])
        self.options = ttk.Combobox(row, state='readonly', width=29, font=(root.face, -15))
        self.options.pack(side='left', ipady=4)
        self.refresh_button = ttk.Button(row, text='Refresh', command=lambda: self.run(self.discover))
        self.refresh_button.pack(side='left', padx=8)
        label(steps, '3    Select Pair laptop to get a code', size=17, bold=True).pack(anchor='w', pady=(14, 0))

        self.info, body = card(self.main, x=18, y=8)
        self.info.grid(row=2, column=0, sticky='nsew')
        self.info.grid_remove()
        body.rowconfigure((0, 2), weight=1)
        body.columnconfigure(0, weight=1)
        numbers = box(body)
        numbers.grid(row=0, column=0, sticky='ew')
        for index, (title, var, size, color) in enumerate((
                ('1    Address', self.address, 24, INK),
                ('2    8-digit code', self.digits, 28, BLUE),
                ('Time left', self.countdown, 24, INK))):
            field = box(numbers)
            field.pack(side='left', expand=True, fill='x')
            if index == 1:
                self.code_field = field
            if index == 2:
                self.clock_field = field
            caption = label(field, title, bold=True, color=MUTED)
            caption.pack(anchor='w')
            if index == 0:
                self.address_title = caption
            label(field, '', textvariable=var, size=size, bold=True, color=color).pack(anchor='w', pady=(3, 0))
        box(body, bg=PANE, height=2).grid(row=1, column=0, sticky='ew', pady=4)
        verify = box(body)
        verify.grid(row=2, column=0, sticky='ew')
        self.compare = label(verify, 'Check both lines before you choose Yes on the laptop', size=16, bold=True)
        self.compare.pack(anchor='w')
        self.mark = label(verify, '', textvariable=self.detail)
        self.mark.pack(anchor='w', pady=(5, 0))

        self.help = label(self.main, '', textvariable=self.notice, color=MUTED, wraplength=640)
        self.help.grid(row=3, column=0, sticky='ew', pady=10)
        footer = box(self.main, bg=PAPER)
        footer.grid(row=4, column=0, sticky='ew')
        footer.columnconfigure(1, weight=1)
        self.back = ttk.Button(footer, text='Back to Home', command=self.close)
        self.back.grid(row=0, column=0)
        for column, (key, text, fn) in enumerate((
                ('remove', 'Revoke', self.remove), ('pause', 'Pause', self.toggle),
                ('restart', 'Restart', self.restart), ('review', 'Review', self.review),
                ('pair', 'Pair laptop', self.pair)), 2):
            button = ttk.Button(footer, text=text, command=lambda action=fn: self.run(action),
                                style='Action.TButton' if key in ('pair', 'review') else 'TButton')
            button.grid(row=0, column=column, padx=(8, 0))
            button.grid_remove()
            setattr(self, key + '_button', button)
        self.large = None
        root.bind('<Configure>', self.layout)

    def layout(self, event):
        if event.widget != self.root:
            return
        width, height = min(event.width, 1140), min(event.height, 720)
        margin = 14 if height < 515 else 32
        self.main.place(relx=.5, rely=.5, anchor='center', width=width-2*margin, height=height-2*margin)
        large = width >= 970 and height >= 610
        if large != self.large:
            self.large = large
            scale_content(self.main, large)
            self.mark.configure(font=('DejaVu Sans Mono', -23 if large else -18))
            self.art.configure(image=self.root.art['device-wide' if large else 'device'])
        if width < 875:
            self.art.pack_forget()
        elif not self.art.winfo_manager():
            self.art.pack(side='right', padx=(0, 6), before=self.steps)
        self.help.configure(wraplength=width-2*margin-8)

    def controls(self, current, paired, stopped):
        if current:
            self.choose.grid_remove()
            self.info.grid()
        else:
            self.info.grid_remove()
            self.choose.grid()
        for button, visible in ((self.pair_button, not current), (self.remove_button, current and not self.code),
                                (self.pause_button, paired), (self.restart_button, stopped),
                                (self.review_button, not self.review_button.instate(['disabled']))):
            if visible:
                button.grid()
            else:
                button.grid_remove()
        self.address_title.configure(text='1    Address' if self.digits.get() else 'Address')
        if self.digits.get():
            self.code_field.pack(side='left', expand=True, fill='x')
            self.clock_field.pack(side='left', expand=True, fill='x')
        else:
            self.code_field.pack_forget()
            self.clock_field.pack_forget()

    def hide_code(self):
        self.digits.set('')
        self.countdown.set('')

    def run(self, action):
        try:
            action()
            if action in (self.toggle, self.remove, self.restart):
                self.update()
        except ERRORS:
            self.hide_code()
            self.detail.set('')
            self.notice.set('Action failed. Check the network and access settings, then refresh.')

    def close(self):
        if self.saving:
            return
        if self.busy:
            self.cancelled = True
            self.notice.set('Cancelling…')
        elif self.code:
            self.run(lambda: self.cancel_pair(self.current))
        else:
            self.root.destroy()

    def cancel_pair(self, expected):
        # Relinquish this invitation before the save races with an approval.
        # A failed cancellation must leave the window open for review.
        self.code = None
        self.forget(expected, cancelled=True)

    def forget(self, expected, *, cancelled=False):
        def removed(_):
            self.code = None
            self.current = None
            self.notice.set('Pairing cancelled.' if cancelled else
                            'Access revoked. Forget the pairing on the laptop before pairing again.')

        self.begin(lambda: state.revoke(expected), removed,
                   'Cancelling pairing…' if cancelled else 'Revoking access… Waiting for any pending save.',
                   saving=True, control='Cancel' if cancelled else 'Revoke')

    def begin(self, work, done, message, *, saving=False, control=None):
        if self.busy:
            return
        self.hide_code()
        self.busy = True
        self.saving = saving
        self.warning = None
        self.cancelled = False
        self.notice.set(message)
        self.back.configure(text='Saving…' if saving else 'Cancel', state='disabled' if saving else 'normal')
        for widget in (self.options, self.refresh_button, self.pair_button, self.pause_button,
                       self.restart_button, self.remove_button, self.review_button):
            widget.configure(state='disabled')

        def finish(action):
            self.busy = self.saving = False
            self.options.configure(state='readonly')
            self.back.configure(text='Back to Home', state='normal')
            self.run(action)
            self.run(self.update)

        def failed():
            if saving:
                self.warning = ('Access changed or cancellation failed. Choose Revoke to stop access.'
                                if control == 'Cancel' else
                                'Access changed or save failed. Check the status and revoke if needed.')
                self.notice.set(self.warning)
            else:
                self.notice.set('Action failed. Check the network and refresh.')

        timed_out = object()

        def perform():
            try:
                return work()
            except TimeoutError:
                if not control:
                    raise
                return timed_out

        def complete(value):
            if value is timed_out:
                self.warning = (f'{control} unconfirmed. Access may still be enabled. '
                                + ('Choose Revoke to stop access.' if control == 'Cancel' else
                                   'Check the status and retry after saving finishes.'))
                self.notice.set(self.warning)
            else:
                done(value)

        background(self.root, perform, lambda value: finish(lambda: complete(value)), lambda: finish(failed))

    def discover(self):
        self.begin(state.interfaces, self.discovered, 'Checking network addresses…')

    def discovered(self, interfaces):
        if self.cancelled:
            self.notice.set('Refresh cancelled.')
            return
        networks = {'wlan0': 'Wi-Fi', 'eth0': 'Ethernet'}
        choices = [f'{ip}  ' + ('Tailscale · remote' if dev == 'tailscale0' else 'Local · ' + networks.get(dev, dev))
                   for ip, dev in interfaces.items()]
        self.options.configure(values=choices)
        self.options.set(choices[0] if choices else '')
        self.notice.set('Choose Local on the same network. Choose Tailscale if you use it away from home.'
                        if choices else 'Connect to private Wi-Fi or Tailscale, then refresh.')

    def pair(self):
        ip = self.options.get().split(' ')[0]
        if not ip or not messagebox.askyesno(
                'CloudStick Link', 'Let one laptop check this Pi?',
                detail=f'Use a network you trust. This opens a private connection at {ip}:{PORT}.\n\n'
                'The paired laptop can read status reports. You approve each change here. '
                'Access starts again when you sign in until you pause or revoke it.',
                default='no', parent=self.root):
            return
        self.begin(lambda: state.create(ip), self.created, 'Preparing a private connection…')

    def created(self, current):
        if self.cancelled:
            self.cancel_pair(current)
            return
        self.current = current
        self.code = f'{secrets.randbelow(100000000):08d}'
        self.until = time.monotonic() + 300
        self.proc = start(self.code, self.until)
        self.notice.set('Starting the connection…')

    def restart(self):
        if (self.current['enabled'] and self.current['digest'] and not state.active()
                and state.grant() == self.current):
            self.proc = start()

    def toggle(self):
        expected = self.current
        enable = not expected['enabled']

        def saved(updated):
            self.current = updated
            if enable and state.grant() == updated:
                self.proc = start()

        self.begin(lambda: state.change(expected, enabled=enable), saved,
                   'Resuming access…' if enable else 'Pausing access… Waiting for any pending save.',
                   saving=True, control=None if enable else 'Pause')

    def remove(self):
        expected = self.current
        if messagebox.askyesno('Revoke access?', 'Forget this laptop and close the connection?', default='no'):
            self.forget(expected)

    def review(self):
        if self.busy or self.working:
            return
        expected = self.current
        item = maintenance.current(expected)
        if item and item['status'] == 'interrupted':
            if messagebox.askyesno('Review interrupted request',
                    'Unfinished task · ' + maintenance.ACTIONS[item['action']].rstrip('?') +
                    '\n\nThe Pi lost the result. Check what happened before continuing. '
                    'Mark this request as unknown and allow new requests? This will not run it again.',
                    default='no'):
                self.begin(lambda: maintenance.acknowledge(expected, item), lambda _: None,
                           'Saving your decision…', saving=True)
            return
        if not item or item['status'] != 'pending':
            return
        allow = messagebox.askyesno('One request from your paired laptop',
                                    maintenance.ACTIONS[item['action']] + '\n\nAllow this once?', default='no')
        if not allow:
            self.begin(lambda: maintenance.decide(expected, item, False), lambda _: None,
                       'Declining…', saving=True)
            return

        # Do not hold the access controls for the lifetime of an adapter.
        self.working = True
        self.warning = None
        self.review_button.configure(state='disabled')
        self.notice.set('Approved. Pause and Revoke remain available.')

        def finished(failed):
            self.working = False
            if failed and not self.busy and self.current == expected:
                self.warning = 'Result unconfirmed. Check the Pi before retrying.'
            self.run(self.update)

        background(self.root, lambda: maintenance.decide(expected, item, True),
                   lambda _: finished(False), lambda: finished(True))

    def update(self):
        if self.busy:
            return
        if self.proc and self.proc.poll() is not None:
            self.proc = None
        current = state.grant()
        previous = self.current
        # Only the digest may change when this window's invitation is accepted.
        accepted = (self.code and previous and not previous['digest'] and previous.get('generation')
                    and current and current['digest'] and current == dict(previous, digest=current['digest']))
        if current != previous:
            if self.code and current and not accepted:
                self.warning = 'Pairing changed in another window. Check the laptop or choose Revoke.'
            self.code = None
            self.hide_code()
        self.current = current
        running = state.active()
        paired = bool(current and current['digest'])
        enabled = paired and current['enabled']
        self.status.set(('Enabled' if running else 'Stopped · auto-start enabled') if enabled else 'Paused' if paired
                        else 'Pairing' if current else 'Off')
        self.back.configure(text='Cancel pairing' if self.code else 'Back to setup' if self.setup else 'Back to Home')
        self.options.configure(state='disabled' if current else 'readonly')
        self.refresh_button.configure(state='disabled' if current else 'normal')
        self.restart_button.configure(state='normal' if enabled and not running else 'disabled')
        self.pair_button.configure(state='disabled' if current or running or not self.options.get() else 'normal')
        self.remove_button.configure(state='normal' if current else 'disabled')
        self.pause_button.configure(text='Pause' if enabled else 'Resume',
                                    state='normal' if paired and (enabled or not running) else 'disabled')
        item = maintenance.current(current)
        interrupted = bool(item and item['status'] == 'interrupted')
        self.review_button.configure(state='normal' if interrupted and not self.working else 'disabled')
        self.badge.configure(fg=GOOD if enabled and running else BLUE)
        self.help.configure(fg=WARNING if self.warning else MUTED)
        if not current:
            self.controls(False, False, False)
            self.heading.configure(text='Connect your laptop')
            self.hide_code()
            if interrupted:
                self.notice.set('Access is off. Choose Review to check the unfinished task.')
            elif previous:
                self.warning = None
                self.notice.set('Access is off. Choose Pair laptop to start again.')
            self.detail.set('')
            return
        self.address.set(current['ip'])
        if self.setup and accepted and enabled and running and not self.warning:
            self.approved = True
            self.root.destroy()
            return
        if paired:
            self.code = None
            self.hide_code()
            self.heading.configure(text='Laptop access')
            self.notice.set('Approved on this Pi. Check the laptop for confirmation. If unsure, revoke access.'
                            if enabled and running else 'Restart now or Pause to prevent automatic access at sign-in.'
                            if enabled else 'Access stays paused across sign-ins until you choose Resume.')
        else:
            left = max(0, math.ceil(self.until - time.monotonic()))
            if self.code and running and left:
                self.heading.configure(text='Enter these in CloudStick Link on your laptop')
                self.digits.set(self.code)
                self.countdown.set(f'{left // 60}:{left % 60:02d}')
                self.notice.set('Already see a saved Pi? Choose Enter a code on the laptop. '
                                'Keep the code private. You have two tries.')
            elif running and not self.code:
                self.hide_code()
                self.heading.configure(text='Pairing is already open')
                self.notice.set('A code from another window may still work. Choose Revoke to cancel it, '
                                'then Pair laptop for a new code.')
            else:
                self.hide_code()
                waiting = self.code and left and self.proc
                expired = self.code and not left
                self.status.set('Starting' if waiting else 'Expired' if expired else 'Stopped')
                self.heading.configure(text='Getting your code…' if waiting else
                                       'Your code expired' if expired else 'Pairing stopped')
                reset = 'Cancel pairing' if self.code else 'Revoke'
                self.notice.set('Keep this window open.' if waiting else
                                f'Choose {reset}, then Pair laptop to get a new code.')
        self.compare.configure(text='Pi fingerprint  ·  SHA-256' if paired or not self.digits.get() else
                               'Check both lines before you choose Yes on the laptop')
        if interrupted or (enabled and running):
            if self.working:
                self.notice.set('Maintenance in progress. Pause or Revoke stops future access.')
            elif item and item['status'] == 'interrupted':
                self.review_button.configure(state='normal')
                self.notice.set('The last request stopped before saving its result. Choose Review to continue.')
            elif item and item['status'] == 'pending':
                self.review_button.configure(state='normal')
                self.notice.set('Maintenance request waiting. Select Review to allow or decline.')
            elif item and 'home_revision' in item:
                self.notice.set(home_message(item))
            elif item:
                self.notice.set('Last request · ' + item['status'].replace('_', ' ') + '. Check the laptop for pairing confirmation.')
        if self.warning and not interrupted:
            self.notice.set(self.warning)
        self.controls(True, paired, enabled and not running)
        mark = fingerprint(state.CERT.read_text())
        self.detail.set(fingerprint_lines(mark))

    def tick(self):
        self.run(self.update)
        if not self.approved:
            self.root.after(800, self.tick)


if __name__ == '__main__':
    if os.geteuid() != 1000 or not sys.flags.isolated or sys.argv[1:] not in ([], ['--setup']):
        raise SystemExit(2)
    os.umask(0o077)
    root = tk.Tk()
    app = Access(root)
    root.mainloop()
    if app.approved:
        raise SystemExit(10)
