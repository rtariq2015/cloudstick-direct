#!/usr/bin/python3 -IB
"""CloudStick Link on Linux. The desktop and Orca use the same pairing."""
import ipaddress
import os
import queue
import sys
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

if __name__ == '__main__':
    if os.geteuid() == 0 or not sys.flags.isolated or sys.argv[1:]:
        raise SystemExit(2)
    os.umask(0o077)
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloudstick_link as link
import delivery
import link_update_ui
import pi_login
import remote
import restart_pi
import usb_eject
import usb_reconnect
import wifi_events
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
    side,
)

COMMAND = '/usr/bin/cloudstick-link-mcp'


def show(root, target):
    for child in root.winfo_children():
        child.destroy()
    root.title('CloudStick Link')
    root.configure(bg=PAPER)
    prepare(root)
    root.resizable(True, True)
    root.minsize(770, 550)
    root.geometry(f'{min(1090, max(770, root.winfo_screenwidth()-80))}x'
                  f'{min(720, max(550, root.winfo_screenheight()-90))}')
    root.protocol('WM_DELETE_WINDOW', root.destroy)
    if not os.path.lexists(target):
        pairing(root, target)
        return

    # A second window can change the pairing while this one is open.
    original = link.revision(target)

    def forget(*, new_code=False):
        question = ('Forget the saved Pi and enter a new code?' if new_code
                    else 'Remove the saved connection from this laptop?')
        detail = ('Link saves one Pi at a time. Choose No to keep it. If you still have the old Pi, '
                  'choose Revoke in AI access there first.\n\n'
                  'Yes removes the pairing and any saved Pi login on this laptop and opens the code boxes. '
                  'You’ll need a new code to reconnect.')
        if not messagebox.askyesno('CloudStick Link', question, detail=detail, default='no', parent=root):
            return
        try:
            if pi_login.enabled(target):
                pi_login.forget(target, original, remove_profile=True)
            else:
                link.forget_profile(target, original)
        except pi_login.Unavailable:
            messagebox.showerror('CloudStick Link', 'Could not clear the Pi login. Unlock your laptop password '
                                 'manager and try again. Your pairing is still here.', parent=root)
            return
        except link.LinkWindowOpen:
            messagebox.showerror('CloudStick Link', link.WINDOW_NOTICE, parent=root)
            return
        except link.ProfileChanged:
            messagebox.showerror('CloudStick Link', 'The saved pairing changed or is in use. Reopen Link to check it.',
                                 parent=root)
            return
        except OSError:
            # unlink may have succeeded before the directory sync failed.
            # Discard the old dashboard and reread the actual profile once.
            show(root, target)
            messagebox.showerror('CloudStick Link', 'Removal could not be confirmed. '
                                 'Check the refreshed screen. To stop access, choose Revoke on the Pi.',
                                 parent=root)
            return
        show(root, target)
    try:
        profile = remote.profile(target)
    except link.FAILURES:
        link_update_ui.button(side(root), target)
        body = box(root, bg=PAPER, padx=28, pady=40)
        body.pack(fill='both', expand=True)
        label(body, 'Check the saved pairing', size=25, bold=True).pack(anchor='w')
        label(body, 'Link cannot use this pairing. Check AI access on your Pi. Revoke access there '
              'before forgetting it here and pairing again.', wraplength=465).pack(anchor='w', pady=16)
        ttk.Button(body, text='Enter a code', style='Action.TButton',
                   command=lambda: forget(new_code=True)).pack(anchor='w', pady=6)
        ttk.Button(body, text='Forget pairing', command=forget).pack(anchor='w')
        return
    return Dashboard(root, target, profile, forget)


def pairing(root, target):
    # Keep all pairing, cancellation and identity checks in the shared panel.
    def review_saved():
        view = show(root, target)
        if view is not None:
            view.clear('Check the saved pairing', WARNING)
            view.note.configure(text='Pairing was not confirmed. To start over, choose Revoke on the Pi, '
                                'then Forget pairing here and get a new code.')

    ip, code, pair, _, note = link.pairing_panel(root, target, review_saved=review_saved)
    root.title('CloudStick Link')
    panel = ip.master
    panel.pack_forget()
    rail = side(root)
    label(rail, 'Connect a laptop', size=17, bold=True).pack(anchor='w', padx=18)
    for n, text in enumerate(('On the Pi, open AI access and choose Pair laptop.',
                              'Type the address and 8 digits here, then choose Pair this laptop.',
                              'Compare both lines on both screens. Only choose Yes if every group matches.')):
        line = box(rail, bg=PANE)
        line.pack(fill='x', padx=18, pady=(20, 0))
        label(line, str(n+1), color=BLUE, bold=True).pack(side='left', anchor='n')
        label(line, text, wraplength=155, color=MUTED).pack(side='left', padx=(10, 0))
    link_update_ui.button(rail, target, lambda: pair.instate(['disabled']))
    parent = box(root, bg=PAPER)
    parent.pack(fill='both', expand=True)
    frame, body = card(parent, x=10, y=10)
    frame.place(relx=.5, rely=.5, anchor='center', width=510, height=435)
    panel.place(in_=body, relwidth=1, relheight=1)
    panel.lift()
    for widget in panel.winfo_children():
        if isinstance(widget, ttk.Button) and widget['text'] == 'Forget local pairing':
            widget.pack_forget()
        elif isinstance(widget, ttk.Label) and widget['text'] == 'Private IPv4 address displayed on the Pi':
            widget.configure(text='1    Address shown on the Pi', font=(root.face, -15, 'bold'))
        elif isinstance(widget, ttk.Label) and widget['text'] == 'Eight-digit pairing code':
            widget.configure(text='2    8-digit code shown on the Pi', font=(root.face, -15, 'bold'))
        elif isinstance(widget, ttk.Label) and widget['text'] == 'Connect a CloudStick':
            widget.configure(text='Enter your pairing code', font=(root.face, -24, 'bold'))
    note.set('Keep your code private. If time runs out, cancel pairing on the Pi and choose Pair laptop again.')
    for entry in (ip, code):
        entry.configure(font=(root.face, -18))
    ip.bind('<Return>', lambda _: code.focus_set())
    code.bind('<Return>', lambda _: pair.invoke())
    pair.configure(style='Action.TButton')
    ip.focus_set()

    def saved(*_):
        if note.get().startswith('Paired.') and target.exists():
            def connected():
                view = show(root, target)
                if view is not None:
                    view.refresh()
            root.after_idle(connected)
    note.trace_add('write', saved)


class Dashboard:
    def __init__(self, root, target, profile, forget):
        self.root, self.target, self.profile = root, target, profile
        self.tracking = self.timer = None
        self.watch_until = 0
        self.busy = self.fresh = False
        self.tools = frozenset()
        self.rail = side(root)
        self.pages, self.nav = {}, {}
        self.forget = ttk.Button(self.rail, image=root.art['forget'], text='  Forget pairing', compound='left',
                                 style='Nav.TButton', command=forget)
        self.forget.pack(side='bottom', fill='x', padx=12)
        self.login = ttk.Button(self.rail, text='Pi login', command=self.login_dialog)
        self.login.pack(side='bottom', fill='x', padx=12, pady=6)
        self.viewport = box(root, bg=PAPER)
        self.viewport.pack(fill='both', expand=True)
        self.main = box(self.viewport, bg=PAPER, padx=24, pady=16)
        self.large = False
        self.wrap_width = None
        self.viewport.bind('<Configure>', self.layout)
        bar = box(self.main, bg=PAPER)
        bar.pack(fill='x', pady=(0, 14))
        self.title = label(bar, 'Overview', size=27, bold=True)
        self.title.pack(side='left')
        self.check = ttk.Button(bar, text='Check now', style='Action.TButton', command=self.refresh,
                                image=root.art['refresh'], compound='left', width=12)
        self.check.pack(side='right')
        self.enter_code = ttk.Button(bar, text='Enter a code', command=lambda: forget(new_code=True))
        self.hero, status = card(self.main, y=10)
        self.hero.pack(fill='x', pady=(0, 12))
        self.device = picture(status, 'device')
        self.device.pack(side='right', padx=5)
        self.heading = label(status, 'Pairing saved', size=20, bold=True)
        self.heading.pack(anchor='w')
        ip = profile['ip']
        route = 'Private network' if ipaddress.IPv4Address(ip) in link.TAIL else 'Local network'
        label(status, f'{route}   ·   {ip}', color=MUTED).pack(anchor='w', pady=4)
        self.note = label(status, 'Same Pi? Choose Check now. New Pi or a fresh SD card? Choose Enter a code.',
                          wraplength=435)
        self.note.pack(anchor='w')
        self.overview()
        self.usb_page()
        self.controls()
        self.update_page()
        self.orca_tab()
        self.link_updates = link_update_ui.button(
            self.rail, target, lambda: self.busy or self.tracking or self.sending or self.releasing
            or delivery.hold_reason(self.last_task, self.reviewed_task), view=self)
        self.select('Overview')
        self.main.bind('<Configure>', self.resize)
        self.enable()

    def sign_in_notice(self, manual):
        if not pi_login.enabled(self.target):
            return manual
        return 'Link will use your saved Pi login.' if pi_login.ready(self.target) else pi_login.NOTICE

    def login_dialog(self):
        if self.busy or self.tracking:
            return
        saved = pi_login.enabled(self.target)
        revision = link.revision(self.target)
        win = tk.Toplevel(self.root)
        win.title('CloudStick Link – Pi login')
        win.face = self.root.face
        win.transient(self.root)
        win.resizable(False, False)
        pane = box(win, padx=24, pady=22)
        pane.pack(fill='both', expand=True)
        label(pane, 'Pi login', size=23, bold=True).pack(anchor='w')
        label(pane, 'Use one login for Restart Pi, Reconnect USB, Send only, Install on Pi and Check install. '
              'You still choose when to run each action.', wraplength=408).pack(anchor='w', pady=(8, 16))
        label(pane, 'Pi password for pi at ' + self.profile['ip'], bold=True).pack(anchor='w')
        entry = ttk.Entry(pane, show='•', exportselection=False, width=32)
        entry.pack(fill='x', pady=6)
        note = label(pane, 'Saved in your laptop’s password manager. Other apps with access to it while '
                     'unlocked could use your Pi password.', color=MUTED, wraplength=408)
        note.pack(anchor='w', pady=(4, 12))
        row = box(pane)
        row.pack(fill='x')

        def close():
            entry.delete(0, 'end')
            win.destroy()
            self.enable()

        def change(*, remove=False):
            value = '' if remove else entry.get()
            entry.delete(0, 'end')
            try:
                if remove:
                    pi_login.forget(self.target, revision)
                elif not pi_login.valid(value):
                    note.configure(text='Enter your Pi password. Leave out line breaks.', fg=WARNING)
                    return
                else:
                    pi_login.remember(self.target, self.profile, delivery.destination(self.profile), value)
            except (*link.FAILURES, *delivery.bundle.ERRORS):
                note.configure(text='Could not complete this change. Check your laptop password manager, '
                               'Pi identity and other Link windows.', fg=WARNING)
                return
            finally:
                del value
            close()
            if self.usb_empty:
                self.drive_note.configure(text=self.eject_guide())
            if self.update_status.cget('text') in (delivery.LOGIN_GUIDE, 'Link will use your saved Pi login.',
                                                    pi_login.NOTICE):
                self.update_status.configure(text=self.sign_in_notice(delivery.LOGIN_GUIDE))

        ttk.Button(row, text='Update Pi login' if saved else 'Save Pi login', style='Action.TButton',
                   command=change).pack(side='right')
        if saved:
            ttk.Button(row, text='Forget saved login', command=lambda: change(remove=True)).pack(side='left')
        ttk.Button(row, text='Cancel', command=close).pack(side='right', padx=6)
        win.protocol('WM_DELETE_WINDOW', close)
        win.bind('<Escape>', lambda _: close())
        entry.bind('<Return>', lambda _: change())
        win.update_idletasks()
        win.geometry(f'+{max(0, self.root.winfo_rootx() + (self.root.winfo_width()-win.winfo_width())//2)}'
                     f'+{max(0, self.root.winfo_rooty() + (self.root.winfo_height()-win.winfo_height())//2)}')
        win.grab_set()
        entry.focus_set()

    def eject_guide(self):
        return ('The Pi can check your files. When backups finish, choose Reconnect USB. '
                + self.sign_in_notice('You may need your Pi password.'))

    def layout(self, event):
        # Keep the controls in easy reach even when the window fills a TV.
        width, height = min(1190, event.width), min(890, event.height)
        self.main.place(x=(event.width-width)//2, y=(event.height-height)//3, width=width, height=height)

    def resize(self, event):
        if event.widget != self.main:
            return
        large = event.width >= 970 and event.height >= 780
        # A height-only change inside a breakpoint never changes text wrapping.
        if self.wrap_width == event.width and self.large == large:
            return
        self.wrap_width = event.width
        if self.large != large:
            self.large = large
            scale_content(self.main, large)
            self.device.configure(image=self.root.art['device-wide' if large else 'device'])
        small = event.width < 690
        if small:
            self.device.pack_forget()
        elif not self.device.winfo_manager():
            self.device.pack(side='right', padx=5, before=self.heading)
        width = max(390, event.width-105)
        self.note.configure(wraplength=width if small else width - (310 if large else 225))
        for text in self.wrap:
            text.configure(wraplength=width-14)
        for text in self.details:
            text.configure(wraplength=max(170, width-235))
        for text in self.rows.values():
            text.configure(compound='none' if small else 'left', image='' if small else text.badge)

    def select(self, name):
        if name == 'Overview':
            self.enter_code.pack(side='right', padx=(0, 8))
        else:
            self.enter_code.pack_forget()
        for key, page in self.pages.items():
            self.nav[key].configure(style='Selected.TButton' if key == name else 'Nav.TButton')
            page.pack_forget()
        self.title.configure(text=name)
        self.pages[name].pack(fill='both', expand=True)
        if name == 'USB drive' and not self.busy:
            self.usb_action()

    def tab(self, name, icon):
        button = ttk.Button(self.rail, text='   '+name, image=self.root.art[icon], compound='left',
                            style='Nav.TButton', command=lambda: self.select(name))
        button.pack(fill='x', padx=12, pady=3)
        self.nav[name] = button
        panel = box(self.main, bg=PAPER)
        self.pages[name] = panel
        return panel

    def overview(self):
        page = self.tab('Overview', 'home')
        bar = box(page, bg=PAPER)
        bar.pack(fill='x', pady=(2, 6))
        label(bar, 'Device health', size=17, bold=True).pack(side='left')
        self.health = label(bar, 'Awaiting check', size=13, color=MUTED, bold=True)
        self.health.pack(side='right')
        foot = box(page, bg=PAPER)
        foot.pack(side='bottom', fill='x', pady=(8, 0))
        picture(foot, 'info').pack(side='left')
        self.backup_help = 'Check Filen to confirm individual files.'
        note = self.activity = label(foot, self.backup_help, color=MUTED)
        note.pack(side='left', padx=8)
        self.wrap = [note]
        self.site = ''
        self.site_bar = box(page, bg=PAPER)
        self.site_bar.pack(side='bottom', fill='x', pady=2)
        self.site_label = label(self.site_bar, 'Public website', bold=True, color=INK)
        self.site_label.pack(side='left', padx=(0, 6))
        self.site_open = ttk.Button(self.site_bar, text='Open', width=6, command=self.open_website)
        self.site_copy = ttk.Button(self.site_bar, text='Copy link', width=9, command=self.copy_website)
        self.site_value = label(self.site_bar, 'Check your Pi to see its address.', color=MUTED)
        self.site_value.pack(side='left', fill='x', expand=True)
        grid = box(page, bg=PAPER)
        grid.pack(fill='both', expand=True)
        grid.columnconfigure((0, 1), weight=1, uniform='cards')
        self.rows = {}
        for index, (name, icon) in enumerate([
            ('Wi-Fi', 'wifi'), ('USB access', 'storage'),
            ('Filen backup', 'backup'), ('USB monitor', 'usb'),
            ('Guardian schedule', 'tasks'), ('Guardian last result', 'checkup'),
            ('Local website', 'web'), ('Tailscale service', 'tail')
        ]):
            row, col = divmod(index, 2)
            grid.rowconfigure(row, weight=1, uniform='services')
            frame, tile = card(grid, x=13, y=5)
            frame.grid(row=row, column=col, sticky='nsew', padx=(0, 5) if not col else (5, 0), pady=4)
            picture(tile, icon).pack(side='left', padx=(0, 9))
            content = box(tile)
            content.pack(side='left', fill='x', expand=True)
            label(content, name, bold=True).pack(anchor='w')
            value = label(content, '—', color=MUTED, size=13, compound='left')
            value.badge = self.root.art['unknown']
            value.pack(anchor='w', pady=(2, 0))
            self.rows[name] = value

    def website(self, url='', *, stale=False):
        self.site = url if remote.website_url(url) else ''
        self.site_label.configure(text='Last verified website' if self.site else 'Public website')
        self.site_value.configure(text=self.site or 'On the Pi, open Accounts and check the website.',
                                  fg=BLUE if self.site and not stale else MUTED)
        self.site_copy.configure(text='Copy link')
        for item in (self.site_open, self.site_copy):
            if self.site and not stale:
                item.pack(side='right', padx=(4, 0), before=self.site_value)
            else:
                item.pack_forget()

    def copy_website(self):
        if self.site and self.fresh and not self.busy:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.site)
            self.site_copy.configure(text='Copied')

    def open_website(self):
        if self.site and self.fresh and not self.busy:
            import webbrowser
            if not webbrowser.open(self.site):
                self.note.configure(text='Could not open your browser. Use Copy link instead.')

    def usb_page(self):
        self.usb_disk = None
        self.usb_empty = False
        self.releasing = False
        page = self.tab('USB drive', 'usb')
        frame, pane = card(page, x=18, y=14)
        frame.pack(fill='both', expand=True)
        bar = box(pane)
        bar.pack(fill='x')
        picture(bar, 'storage').pack(side='left', padx=(0, 10))
        label(bar, 'CloudStick on this laptop', size=18, bold=True).pack(side='left')
        guide = label(pane, 'Eject after copying files. When backups finish, Reconnect USB mounts the drive automatically.',
                      color=MUTED, wraplength=410)
        guide.pack(anchor='w', pady=(8, 12))
        area = box(pane, bg=PANE, padx=12, pady=12)
        area.pack(fill='x')
        self.drive_title = label(area, 'Check drive', bold=True, size=16)
        self.drive_title.pack(anchor='w')
        self.drive_note = label(area, '', color=MUTED, wraplength=410)
        self.drive_note.pack(anchor='w', pady=(5, 0))
        self.wrap.extend([guide, self.drive_note])
        buttons = box(pane)
        buttons.pack(side='bottom', fill='x', pady=4)
        self.drive_check = ttk.Button(buttons, text='Check drive', command=self.usb_action)
        self.drive_check.pack(side='left')
        self.drive_eject = ttk.Button(buttons, text='Safely eject', style='Action.TButton',
                                      command=lambda: self.usb_action(release=True))
        self.drive_reconnect = ttk.Button(buttons, text='Reconnect USB', style='Action.TButton',
                                          command=lambda: self.usb_action(reconnect=True))
        self.drive_eject.pack(side='right')
        self.drive_progress = ttk.Progressbar(pane, mode='indeterminate')

    def usb_action(self, *, release=False, reconnect=False):
        if (self.busy or (release and self.drive_eject.instate(['disabled']))
                or (reconnect and self.drive_reconnect.instate(['disabled']))):
            return
        selected = self.usb_disk if release else None
        if release and (not selected or self.tracking or delivery.install_hold(self.target)):
            return
        if reconnect and (not self.usb_empty or self.tracking or delivery.install_hold(self.target)):
            return
        self.busy, self.releasing, self.usb_disk = True, release or reconnect, None
        self.usb_empty = False
        self.enable()
        if reconnect:
            self.drive_title.configure(text='Reconnecting USB…', fg=INK)
            self.drive_note.configure(text=self.sign_in_notice('Sign in to the Pi in the terminal if asked.')
                                      + ' Keep Link open. It can take a minute to check backups. '
                                        'Only the USB drive service will restart.')
        else:
            self.drive_title.configure(text='Safely ejecting…' if release else 'Checking drive…', fg=INK)
            self.drive_note.configure(text='Keep Link open and leave the USB cable connected.')
        self.drive_progress.pack(fill='x', pady=8)
        self.drive_progress.start(15)

        def finish(result):
            self.usb_disk, text, ok = result
            self.releasing = self.busy = False
            self.drive_progress.stop()
            self.drive_progress.pack_forget()
            title = 'USB returned · Check mount' if reconnect and text == usb_reconnect.MOUNT_FAILED else 'Check drive'
            if ok:
                title = 'Ejected' if release else 'USB drive ejected'
                if self.usb_disk:
                    title = 'USB reconnected and mounted' if reconnect else 'CLOUDSTICK  ·  Ready to eject'
                else:
                    self.usb_empty = True
                    text = self.eject_guide()
            self.drive_title.configure(text=title, fg=GOOD if ok and (release or self.usb_disk) else
                                       MUTED if ok else WARNING)
            self.drive_note.configure(text=text)
            self.enable()

        if reconnect:
            link.background(self.root, lambda: usb_reconnect.run(self.target, self.profile),
                            finish, lambda: finish((None, usb_reconnect.UNKNOWN, False)))
        else:
            link.background(self.root, lambda: usb_eject.run(self.target, self.profile, selected),
                            finish, lambda: finish((None, usb_eject.UNKNOWN, False)))

    def controls(self):
        page = self.tab('Remote controls', 'control')
        self.outcome = label(page, 'Check your Pi before sending a request.', color=MUTED, wraplength=440)
        self.outcome.pack(anchor='w', pady=(2, 6))
        self.wrap.append(self.outcome)
        self.restarting = False
        self.history_window = None
        self.reset_recovery()
        footer = box(page, bg=PAPER)
        footer.pack(side='bottom', fill='x', pady=(8, 0))
        self.restart = ttk.Button(footer, text='Restart Pi', command=self.restart_device, width=19)
        self.restart.pack(side='right')
        self.timeline = ttk.Button(footer, text='Recovery history', command=self.history_dialog)
        self.timeline.pack(side='left')
        self.actions, self.details = {}, []
        for key, icon in zip(remote.ACTIONS, ['web', 'wifi', 'update'], strict=True):
            title, explanation = remote.ACTIONS[key]
            frame, row = card(page, x=16, y=9)
            frame.pack(fill='both', expand=True, pady=4)
            picture(row, icon).pack(side='left', padx=(0, 12))
            button = ttk.Button(row, text=title, command=lambda k=key: self.request(k), width=19)
            button.pack(side='right')
            self.actions[key] = button
            detail = label(row, explanation, color=MUTED, wraplength=280)
            detail.pack(side='left', padx=(0, 5))
            self.details.append(detail)

    def reset_recovery(self):
        if self.history_window is not None and self.history_window.winfo_exists():
            self.history_window.destroy()
        self.history_window = None
        self.recovery_rows = []
        self.recovery_checked = None
        self.restart_capability = None

    def history_dialog(self):
        if not self.fresh or self.busy or not self.recovery_checked:
            return
        try:
            if link.read(self.target) != self.profile:
                raise ValueError
        except link.FAILURES:
            self.failed()
            return
        if self.history_window is not None and self.history_window.winfo_exists():
            self.history_window.lift()
            return
        if self.recovery_rows is None:
            messagebox.showwarning('Recovery history', 'Recovery history is unavailable. '
                                   'Choose Check now to try again. If this continues, check the Pi.',
                                   parent=self.root)
            return
        if not self.recovery_rows:
            messagebox.showinfo('Recovery history', 'No recent Wi-Fi recovery events were reported.',
                                parent=self.root)
            return
        self.history_window = win = tk.Toplevel(self.root)
        win.title('CloudStick Link · Recovery history')
        win.face = self.root.face
        win.transient(self.root)
        pane = box(win, bg=PAPER, padx=18, pady=18)
        pane.pack(fill='both', expand=True)
        label(pane, 'Wi-Fi recovery', size=21, bold=True).pack(anchor='w')
        label(pane, 'Checked ' + self.recovery_checked + '   ·   Newest first   ·   Laptop time',
              color=MUTED).pack(anchor='w', pady=(2, 12))
        area = box(pane, bg=PAPER)
        area.pack(fill='both', expand=True)
        log = tk.Text(area, bg=PAPER, fg=INK, relief='flat', wrap='word', width=62,
                      height=14, font='TkDefaultFont', padx=6, pady=4)
        scrollbar = ttk.Scrollbar(area, orient='vertical', command=log.yview)
        log.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        log.pack(side='left', fill='both', expand=True)
        log.tag_configure('date', foreground=BLUE, spacing1=6)
        for stamp, code in reversed(self.recovery_rows):
            log.insert('end', datetime.fromtimestamp(stamp).strftime('%b %d, %Y   %H:%M:%S') + '\n', 'date')
            log.insert('end', wifi_events.EVENTS[code] + '\n')
        log.configure(state='disabled')
        ttk.Button(pane, text='Close', command=win.destroy).pack(anchor='e', pady=(10, 0))

    def restart_device(self):
        if self.busy or not self.fresh or self.tracking or self.restart.instate(['disabled']):
            return
        if not messagebox.askyesno('Restart CloudStick Pi?', 'Restart your paired Raspberry Pi? '
                'Save your work and safely eject CLOUDSTICK first. The Pi checks the drive and backups '
                'before restarting. The website and remote access will pause. You may need local access '
                'if the Pi does not come back online.', parent=self.root, default='no'):
            return
        if not self.fresh or self.busy or self.restart.instate(['disabled']):
            return
        self.restarting = True
        self.begin('Requesting a safe Pi restart…')
        self.outcome.configure(text='Sign in to your Pi if prompted. Keep Link open.')

        def finish(result):
            self.restarting = self.busy = False
            self.clear('Check again after the Pi responds')
            self.outcome.configure(text=result, fg=BLUE if result == restart_pi.QUEUED else WARNING)

        link.background(self.root, lambda: restart_pi.run(self.target, self.profile),
                        finish, lambda: finish(restart_pi.UNKNOWN))

    def update_page(self):
        page = self.tab('Private update', 'update')
        self.selected_update = None
        self.last_task = self.reviewed_task = None
        self.sending = False
        self.installing = None
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        frame, pane = card(page, x=16, y=12)
        frame.pack(fill='both', expand=True)
        label(pane, 'Update your Pi', size=18, bold=True).pack(anchor='w')
        guide = label(pane, 'Choose a signed file. Install from this laptop or send it for approval on the Pi.',
                      color=MUTED, wraplength=410)
        guide.pack(anchor='w', pady=(6, 10))
        previous = delivery.last_transfer(self.target)
        initial = previous or self.sign_in_notice(delivery.LOGIN_GUIDE)
        info = box(pane, bg=PANE, padx=9, pady=8)
        info.pack(fill='x', pady=(2, 4))
        self.update_status = label(info, initial, color=MUTED, wraplength=410)
        self.update_status.pack(anchor='w')
        self.update_hold = label(pane, '', color=WARNING, wraplength=410)
        self.wrap.extend([guide, self.update_status, self.update_hold])
        row = box(pane)
        row.pack(side='bottom', fill='x', pady=3)
        self.pick_update = ttk.Button(row, text='Choose file…', command=self.pick_file)
        self.pick_update.pack(side='left')
        self.install_update = ttk.Button(row, text='Install on Pi', style='Action.TButton',
                                         command=lambda: self.send_file(install=True))
        self.install_update.pack(side='right', padx=(6, 0))
        self.send_update = ttk.Button(row, text='Send only', command=self.send_file)
        self.send_update.pack(side='right')
        self.check_install = ttk.Button(row, text='Check install…', command=self.reconcile)
        self.review_transfer = ttk.Button(row, text='Review transfer…', command=self.check_transfer)
        self.review_task = ttk.Button(row, text='Review last task…', command=self.check_last_task)
        self.update_progress = ttk.Progressbar(pane, mode='indeterminate', length=120)

    def close(self):
        if self.restarting:
            self.select('Remote controls')
            return
        if self.releasing:
            self.select('USB drive')
            return
        if self.sending:
            self.select('Private update')
            self.update_status.configure(text='Please wait for the result. Keep Link and any terminal open.',
                                         fg=WARNING)
            return
        self.root.destroy()

    def reconcile(self):
        if self.busy or not self.fresh or self.tracking or self.check_install.instate(['disabled']):
            return
        try:
            saved = link.read(self.target.with_name('last-delivery.json'))
            question = (f"Check revision {saved['revision']}, file {saved['id']} on your paired Pi?\n\n"
                        + self.sign_in_notice('Sign in through the terminal if asked.') +
                        " Link will only read the administrator’s "
                        "update record. It will not send or install a file.")
        except link.FAILURES:
            self.enable()
            return
        if (not messagebox.askyesno('Check previous install', question, default='no', parent=self.root)
                or not self.fresh or self.busy or self.tracking):
            return
        self.sending = True
        self.selected_update = None

        def checked(value):
            self.sending = False
            ok, text = value
            self.clear('Check services again')
            self.note.configure(text='Choose Check now for a fresh service report.')
            self.update_status.configure(text=text, fg=MUTED if ok else WARNING)

        self.transfer_task('Checking the signed file’s result. ' + self.sign_in_notice(
                               'Sign in through the terminal if asked…'),
                           lambda: delivery.reconcile(self.target, self.profile, saved), checked)

    def check_transfer(self):
        if self.busy or not self.fresh or self.tracking:
            return
        try:
            hold = delivery.install_hold(self.target)
            if hold not in (delivery.REVIEW_TRANSFER, delivery.REVIEW_PAUSE):
                return
            saved = link.read(self.target.with_name('last-delivery.json'))
            if hold == delivery.REVIEW_PAUSE:
                title = 'Review paused update'
                step = delivery.protocol.partial_step(saved['install'], saved['revision'])
                question = (f"File {saved['id']} reached revision {step} of {saved['revision']}.\n\n"
                            "Ready to choose a file? Choose the same file to continue from the verified step, "
                            "or a different signed update to replace this plan. Nothing installs until you approve.")
                acknowledge = delivery.acknowledge_pause
            else:
                title = 'Review last transfer'
                question = (f"Have you checked the Pi’s inbox or update history for file {saved['id']} "
                            "and confirmed it is safe to continue?\n\n"
                            "Choose No if unsure. Yes only records your review. It sends and installs nothing.")
                acknowledge = delivery.acknowledge_transfer
            if (messagebox.askyesno(title, question, default='no', parent=self.root)
                    and self.fresh and not self.busy and not self.tracking):
                acknowledge(self.target, self.profile, saved)
                self.selected_update = None
                self.update_status.configure(text=delivery.last_transfer(self.target), fg=MUTED)
        except link.FAILURES:
            self.update_status.configure(text='Could not record your review. Check the connection and receipt.',
                                         fg=WARNING)
        self.enable()

    def check_last_task(self):
        task = self.last_task
        if self.busy or not self.fresh or not task or task.status != 'unconfirmed':
            return
        detail = (task.label + '\n\nHave you checked the Pi and confirmed it is safe to send a file? '
                  'This will not repeat the task or install anything.')
        checked = messagebox.askyesno('Check the previous task', detail, default='no', parent=self.root)
        if checked and self.fresh and self.last_task == task and not self.busy:
            self.reviewed_task = task
            self.enable()

    def transfer_task(self, text, work, done):
        self.busy = True
        self.enable()
        self.update_progress.pack(side='bottom', fill='x', pady=10)
        self.update_progress.start(15)
        self.update_status.configure(text=text, fg=MUTED)

        def finish(value):
            self.busy = False
            self.update_progress.stop()
            self.update_progress.pack_forget()
            done(value)
            self.enable()

        link.background(self.root, work, finish, lambda: finish((None, 'Request unconfirmed. Check the Pi before retrying.')))

    def pick_file(self):
        if self.pick_update.instate(['disabled']):
            return
        name = filedialog.askopenfilename(parent=self.root, title='Choose a signed CloudStick update',
                                          filetypes=[('CloudStick update', '*.csupdate')])
        if not name or self.busy or self.tracking:
            return
        self.selected_update = None

        def checked(value):
            self.selected_update, text = value
            if self.selected_update:
                _, revision, digest = self.selected_update
                text = (f'Signature verified  ·  {delivery.bundle.label("new", self.selected_update[0])}  ·  Revision {revision}\n'
                        f'File ID  {digest[:16]}  ·  Recovery files included.\n'
                        'Choose Check now if the buttons are unavailable.')
            self.update_status.configure(text=text, fg=GOOD if self.selected_update else WARNING)

        self.transfer_task('Checking signature and recovery files…', lambda: delivery.check_file(Path(name)), checked)

    def send_file(self, *, install=False):
        selected = self.selected_update
        action = self.install_update if install else self.send_update
        if not selected or self.busy or action.instate(['disabled']):
            return
        _, revision, digest = selected
        if install:
            title = 'Install on your paired Pi?'
            detail = (f"Install {delivery.bundle.label('new', selected[0])}, revision {revision} on {self.profile['ip']}?\n"
                      f"File ID  {digest[:16]}\n\n"
                      "On the computer using CloudStick, safely eject the drive. "
                      "Wait for backups to finish. Keep power connected.\n\n"
                      "You can leave the USB data cable plugged in with Pi updater dev19 or later. "
                      "If the cable is connected and the updater is older or unknown, choose No.\n\n"
                      "Backup and USB services may pause. The drive may reappear after the update or rollback. "
                      "Wait for Link’s result before using it.\n\n"
                      "Link uses one SSH connection to send, install and verify. "
                      + self.sign_in_notice('Enter your Pi password only in the laptop terminal.')
                      + ' No restart or formatting.')
        else:
            title = 'Send private update?'
            detail = (f"Send revision {revision} to {self.profile['ip']} in one SSH connection?\n\n"
                      f'File ID  {digest[:16]}\nInstallation requires separate approval on the Pi.\n\n'
                      + self.sign_in_notice(delivery.LOGIN_GUIDE))
        if not messagebox.askyesno(title, detail, default='no', parent=self.root):
            return
        if self.busy or action.instate(['disabled']) or self.selected_update is not selected:
            return
        self.selected_update = None
        reviewed = self.reviewed_task
        self.reviewed_task = None
        self.sending = True
        messages = queue.SimpleQueue()
        self.installing = messages if install else None

        def progress():
            if self.installing is not messages:
                return
            while not messages.empty():
                self.update_status.configure(text=messages.get_nowait(), fg=MUTED)
            self.root.after(100, progress)

        def sent(value):
            self.sending = False
            self.installing = None
            received, text = value
            # The snapshot and acknowledgment applied only to this send.
            self.last_task = None
            self.fresh = False
            if install and received:
                # Allow the Pi's idle listener to resume. Only repeat a status
                # read here, never the transfer, approval or installation.
                self.begin('Update verified. Checking services…')
                self.root.after(2500, self.after_install)
            else:
                self.clear('Check update result' if install else 'Check services again', WARNING)
                self.note.configure(text='Choose Check now for a fresh service report.')
            self.update_status.configure(text=text, fg=GOOD if received else WARNING)

        if install:
            progress()
            self.transfer_task('Checking your Pi before signing in…',
                               lambda: delivery.install(self.target, self.profile, selected,
                                                        reviewed=reviewed, progress=messages.put), sent)
        else:
            self.transfer_task('Checking the paired Pi and sending your file…',
                               lambda: delivery.send(self.target, self.profile, selected, reviewed=reviewed), sent)

    def after_install(self, retry=True):
        if not self.heading.winfo_exists():
            return

        def inspect():
            try:
                return remote.inspect(self.target, self.profile)
            except ConnectionRefusedError:
                # The Pi may be between closing and rebinding the private port.
                # Do not retry a rejected identity or a failed authentication.
                if not retry:
                    raise
                return None

        def report(data):
            if data is None:
                self.root.after(3000, self.after_install, False)
            else:
                self.checked(data)

        def unavailable():
            self.failed()
            self.note.configure(text='The update was verified. Choose Check now when the Pi is reachable again.')

        link.background(self.root, inspect, report, unavailable)

    def orca_tab(self):
        page = self.tab('Orca', 'orca')
        frame, tab = card(page, x=16, y=10)
        frame.pack(fill='both', expand=True)
        label(tab, 'Use Link from Orca', size=18, bold=True).pack(anchor='w', pady=(0, 6))
        def line(text, color=INK):
            widget = label(tab, text, color=color, size=14, wraplength=440)
            widget.pack(anchor='w', pady=4)
            self.wrap.append(widget)
            return widget
        line('In Orca, add a local MCP server. Choose stdio and paste this command. '
             'Leave arguments empty.')
        bar = box(tab, bg=PAPER, padx=8, pady=6)
        bar.pack(fill='x', pady=5)
        label(bar, COMMAND, bold=True, color=BLUE).pack(side='left')
        self.copy = ttk.Button(bar, text='Copy command', command=self.copy_command)
        self.copy.pack(side='right')
        line('Try asking Orca “Did Guardian run on my CloudStick?”')
        self.features = line('Choose Check now to see which tools the Pi offers.', BLUE)
        line('Orca can use Link with this window closed. Approve changes on the Pi.', MUTED)

    def copy_command(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(COMMAND)
        self.copy.configure(text='Copied')

    def enable(self):
        state = 'disabled' if self.busy else 'normal'
        hold = delivery.install_hold(self.target)
        reason = hold or delivery.hold_reason(self.last_task, self.reviewed_task)
        online = hold == delivery.ONLINE_HOLD
        self.link_updates.configure(state='disabled' if self.tracking or (reason and not online) else state)
        ready = (self.fresh and not self.busy and not self.tracking and self.selected_update
                 and remote.STATUS in self.tools and not reason)
        self.send_update.configure(state='normal' if ready else 'disabled')
        remembered = pi_login.enabled(self.target)
        terminal = pi_login.ready(self.target) if remembered else delivery.install_session.available()
        allowed = (self.fresh and self.restart_capability == 'guarded-v1' and not self.busy and not self.tracking
                   and not reason and terminal and remote.STATUS in self.tools)
        self.restart.configure(state='normal' if allowed else 'disabled')
        self.timeline.configure(state=state if self.fresh and self.recovery_checked else 'disabled')
        self.install_update.configure(state='normal' if ready and terminal else 'disabled')
        checkable = hold in (delivery.protocol.RESULTS[tag] for tag in delivery.INSTALL_HOLDS)
        if not terminal and (checkable or not reason):
            reason = pi_login.NOTICE if remembered else delivery.NO_TERMINAL
            if remembered:
                self.send_update.configure(state='disabled')
        if reason and not self.busy and reason not in self.update_status['text']:
            self.update_hold.configure(text=reason)
            self.update_hold.pack(anchor='w', pady=(5, 0))
        else:
            self.update_hold.configure(text=reason)
            self.update_hold.pack_forget()
        self.review_transfer.pack_forget()
        self.check_install.pack_forget()
        if checkable and not self.busy:
            self.send_update.pack_forget()
            self.install_update.pack_forget()
            self.review_task.pack_forget()
            self.check_install.configure(state='normal' if terminal and self.fresh and not self.tracking else 'disabled')
            self.check_install.pack(side='right')
        elif hold in (delivery.REVIEW_TRANSFER, delivery.REVIEW_PAUSE) and not self.busy:
            self.send_update.pack_forget()
            self.install_update.pack_forget()
            self.review_task.pack_forget()
            self.review_transfer.configure(text='Review pause…' if hold == delivery.REVIEW_PAUSE else 'Review transfer…',
                                           state='normal' if self.fresh and not self.tracking else 'disabled')
            self.review_transfer.pack(side='right')
        elif (not hold and reason and self.fresh and self.last_task
              and self.last_task.status == 'unconfirmed' and not self.busy):
            self.send_update.pack_forget()
            self.install_update.pack_forget()
            self.review_task.pack(side='right')
        else:
            self.review_task.pack_forget()
            self.install_update.pack(side='right', padx=(6, 0))
            self.send_update.pack(side='right')
        self.pick_update.configure(state='disabled' if self.busy or self.tracking or hold else 'normal')
        self.drive_check.configure(state=state)
        allowed = self.usb_disk and not self.busy and not self.tracking and not hold
        self.drive_eject.configure(state='normal' if allowed else 'disabled')
        can_connect = self.usb_empty and not self.busy and not self.tracking and not hold and terminal
        self.drive_reconnect.configure(state='normal' if can_connect else 'disabled')
        if not self.busy:
            if self.usb_empty:
                self.drive_eject.pack_forget()
                self.drive_reconnect.pack(side='right')
                if not terminal:
                    self.drive_note.configure(text=pi_login.NOTICE if remembered else 'Reconnect USB needs a terminal on this laptop.')
            else:
                self.drive_reconnect.pack_forget()
                self.drive_eject.pack(side='right')
        if (self.usb_disk or self.usb_empty) and (self.tracking or hold):
            self.drive_note.configure(text='Finish the current task or update before changing USB access.')
        self.check.configure(state=state)
        self.login.configure(text=('Pi login  ✓' if terminal else 'Pi login  ·  Check') if remembered else 'Pi login',
                             state='disabled' if self.tracking else state)
        self.forget.configure(state='disabled' if online else state)
        self.enter_code.configure(state='disabled' if online else state)
        for key, button in self.actions.items():
            ready = not online and self.fresh and not self.busy and not self.tracking and {key, remote.STATUS} <= self.tools
            button.configure(state='normal' if ready else 'disabled')

    def begin(self, heading):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.busy = True
        self.clear(heading)
        self.note.configure(text='Keep Link open while it checks the reply from your paired Pi.')

    def clear(self, heading, color=INK):
        self.reset_recovery()
        self.fresh = False
        self.website(self.site, stale=True)
        self.tools = frozenset()
        self.last_task = self.reviewed_task = None
        self.heading.configure(text=heading, fg=color)
        self.check.configure(text='Check now')
        self.activity.configure(text=self.backup_help)
        self.health.configure(text='Awaiting check', fg=MUTED)
        self.features.configure(text='Choose Check now to see which tools the Pi offers.')
        self.outcome.configure(text='Check your Pi before sending another request.', fg=MUTED)
        for item in self.rows.values():
            item.badge = self.root.art['unknown']
            item.configure(text='—', fg=MUTED, image='')
        self.enable()

    def refresh(self):
        if self.busy or not self.heading.winfo_exists():
            return
        self.begin('Checking your Pi…')
        link.background(self.root, lambda: remote.inspect(self.target, self.profile),
                        self.checked, self.failed)

    def failed(self):
        self.busy = False
        self.clear('Could not verify the Pi', WARNING)
        self.check.configure(text='Try again')
        self.note.configure(text='Check Wi-Fi and AI access on the Pi, then try again. Only use a new code if pairing changed.')
        self.outcome.configure(text='Request status unknown. Check the Pi before trying again.', fg=WARNING)

    def stale(self):
        self.timer = None
        if self.heading.winfo_exists():
            self.clear('Time to check again')
            self.note.configure(text='Refresh to see the latest status and use the controls.')

    def checked(self, data):
        rows, self.tools, last = data
        self.reset_recovery()
        self.recovery_rows = rows.get('recovery')
        self.restart_capability = rows.get('restart_pi')
        self.recovery_checked = datetime.now().strftime('%b %d %H:%M:%S')
        self.last_task, self.reviewed_task = last, None
        self.busy = False
        self.fresh = True
        self.website(rows.get('public_address'))
        self.heading.configure(text='Connected to your Pi', fg=GOOD)
        self.note.configure(text='Checked at ' + datetime.now().strftime('%H:%M:%S')
                            + ' on this laptop. Refresh with Check now.')
        self.check.configure(text='Check now')
        activity = rows.get('activity')
        self.activity.configure(text=('Last backup report  ·  ' + activity + '  ·  Check Filen for individual files.')
                                if activity in remote.ACTIVITIES else self.backup_help)
        attention = uncertain = 0
        for name, item in self.rows.items():
            value = rows[name]
            good = value in ('Running', 'Scheduled', 'Passed', 'Connected', 'Read-only')
            unknown = value in ('Unknown', 'No recent report', 'Starting', 'Checking', 'No completed run', 'Run finished')
            attention += int(not (good or unknown))
            uncertain += int(unknown)
            item.badge = self.root.art['unknown' if unknown else 'good' if good else 'bad']
            item.configure(text=value, fg=MUTED if unknown else GOOD if good else WARNING,
                           image=item.badge if self.main.winfo_width() >= 690 else '', padx=4)
        names = [label for name, label in remote.TOOLS.items() if name in self.tools]
        if attention:
            self.health.configure(text=f'Needs attention  ·  {attention}', fg=WARNING)
        elif uncertain:
            self.health.configure(text=f'{uncertain} unconfirmed', fg=MUTED)
        else:
            self.health.configure(text='All services reporting', fg=GOOD)
        self.features.configure(text='Checks available   ·   ' + ', '.join(names))
        mismatch = self.tracking and not self.tracking.same_as(last)
        self.tracking = last if last and last.open else None
        if self.restart_capability == 'held' and (last or mismatch):
            self.note.configure(text='Restart unconfirmed. Backups may be paused. Check the Pi.')
        if mismatch:
            self.outcome.configure(text='The Pi no longer reports this request. Its result is unknown. '
                                   'Check the Pi before sending another.', fg=WARNING)
            self.fresh = False
        elif last and last.status in ('interrupted', 'review_required'):
            self.fresh = False
            self.outcome.configure(text=last.label, fg=WARNING)
        elif last:
            confirmed = ('home_current', 'available', 'update_available',
                         'website_active', 'scan_requested')
            warn = last.status == 'home_held' or last.home_outcome in ('failed', 'interrupted', 'fallback', 'late')
            color = WARNING if warn else GOOD if last.status in confirmed else MUTED
            self.outcome.configure(text=last.label, fg=color)
        elif self.restart_capability == 'held':
            self.outcome.configure(text='Restart pending or unconfirmed. Backups may be paused. Check the Pi '
                                   'before taking further action.', fg=WARNING)
        elif remote.STATUS not in self.tools or not self.tools.intersection(remote.ACTIONS):
            self.outcome.configure(text='This Pi offers checks only.', fg=MUTED)
        else:
            self.outcome.configure(text='Confirm Restart Pi here on your laptop. For the three actions below, '
                                   'choose AI access → Review on the Pi within two minutes.' if self.restart_capability == 'guarded-v1' else
                                   'Approve tasks in AI access → Review on your Pi within two minutes. '
                                   'Restart Pi needs the Wi-Fi recovery update.', fg=MUTED)
        self.enable()
        if self.tracking and not mismatch and time.monotonic() < self.watch_until:
            self.timer = self.root.after(6000, self.poll)
        else:
            self.timer = self.root.after(90000, self.stale)

    def request(self, key):
        if key not in self.actions or self.actions[key].instate(['disabled']):
            return
        title, detail = remote.ACTIONS[key]
        if not messagebox.askyesno(title, detail + '\n\nSend this request for review on the Pi?',
                                   parent=self.root, default='no'):
            return
        if not self.fresh or self.busy or self.tracking:
            return
        self.begin('Sending request…')
        link.background(self.root, lambda: remote.request(self.target, self.profile, key),
                        self.sent, self.failed)

    def sent(self, pending):
        self.busy = False
        self.tracking = pending
        if not pending:
            self.heading.configure(text='Pi is busy')
            self.note.configure(text='Check the current request on the Pi before sending another.')
            self.outcome.configure(text='No new request accepted. Choose Check now for the latest status.')
        else:
            self.heading.configure(text='Review on your Pi')
            self.note.configure(text='Link will check for your decision while this window stays open.')
            self.outcome.configure(text=pending.label, fg=GOOD)
            self.watch_until = time.monotonic() + 150
            self.timer = self.root.after(6000, self.poll)
        self.enable()

    def poll(self):
        self.timer = None
        if not self.heading.winfo_exists() or self.busy or not self.tracking:
            return
        if time.monotonic() >= self.watch_until:
            self.stale()
            return
        self.busy = True
        self.enable()
        link.background(self.root, lambda: remote.check_request(self.target, self.profile),
                        self.reviewed, self.failed)

    def reviewed(self, last):
        self.busy = False
        matched = self.tracking.same_as(last)
        self.clear('Request status' if matched else 'Result unknown')
        if not matched:
            self.tracking = None
            self.outcome.configure(text='A different request or no request was returned. Check your Pi.', fg=WARNING)
        else:
            self.tracking = last if last.open else None
            self.outcome.configure(text=last.label, fg=INK)
            if last.open:
                self.timer = self.root.after(6000, self.poll)
                self.note.configure(text='Checking the status of this request. Keep Link open.')
                return
        self.watch_until = 0
        self.note.configure(text='Choose Check now to refresh the overview and controls.')


if __name__ == '__main__':
    window = tk.Tk()
    target = link.CLIENT / 'profile.json'
    try:
        with link.profile_lock(target):
            show(window, target)
    except (link.LinkWindowOpen, link.ProfileChanged):
        messagebox.showinfo('CloudStick Link', 'Link is already open or being updated. '
                            'Finish there before opening another window.', parent=window)
        window.destroy()
        raise SystemExit(0)
    window.mainloop()
