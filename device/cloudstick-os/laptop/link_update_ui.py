"""Link and paired Pi updates. Keep all network and installer work off Tk."""
import tkinter as tk
from tkinter import ttk

import cloudstick_link as link
import delivery
from appearance import BLUE, GOOD, INK, MUTED, PAPER, WARNING, box, card, label, picture


def button(rail, target, busy=lambda: False, *, view=None):
    # Keep the extra laptop action visible on short screens. The shared Pi
    # theme and its existing installation checksums must stay unchanged.
    image = str(rail.winfo_toplevel().art['landscape'])
    for child in rail.winfo_children():
        if isinstance(child, tk.Label) and str(child['image']) == image:
            rail.bind('<Configure>', lambda event, art=child:
                      art.configure(height=max(1, min(150, event.height - 510))), add='+')
            break

    def open_dialog():
        root = rail.winfo_toplevel()
        if busy() or root.grab_current() or getattr(root, 'link_update', None):
            return
        UpdateWindow(root, target, busy, view)

    item = ttk.Button(rail, text='   Updates' if view else '   Update Link', style='Nav.TButton', image=rail.winfo_toplevel().art['update'],
                      compound='left', command=open_dialog)
    item.pack(fill='x', padx=12, pady=3)
    return item


class UpdateWindow:
    def __init__(self, root, target, busy, view=None):
        # Keep GitHub release and package parsing off the main startup path.
        import link_upgrade as upgrade
        self.upgrade = upgrade
        self.root, self.target, self.busy = root, target, busy
        self.offer = None
        self.running = self.installing = self.exit_required = False
        win = self.win = tk.Toplevel(root, bg=PAPER)
        win.withdraw()
        win.face = root.face
        win.art = root.art
        win.title('CloudStick updates' if view else 'Update CloudStick Link')
        win.resizable(False, False)
        win.transient(root)
        win.protocol('WM_DELETE_WINDOW', self.close)
        win.bind('<Escape>', lambda event: self.close())
        pane = box(win, bg=PAPER, padx=22, pady=20)
        pane.pack(fill='both', expand=True)
        title = box(pane, bg=PAPER)
        title.pack(fill='x')
        picture(title, 'logo').pack(side='left', padx=(0, 12))
        label(title, 'Updates' if view else 'CloudStick Link', size=23, bold=True).pack(side='left')
        current = 'This laptop  ·  ' + upgrade.display(upgrade.VERSION)
        if not view:
            label(title, current, color=BLUE, bold=True).pack(side='right')
        self.pi = None
        if view:
            from update_center import PiPanel
            self.pi = PiPanel(pane, self, view)
        frame, area = card(pane, x=16, y=12)
        frame.pack(fill='x', pady=(18, 12))
        if view:
            top = box(area)
            top.pack(fill='x', pady=(0, 5))
            label(top, 'CloudStick Link', size=18, bold=True).pack(side='left')
            label(top, current, color=MUTED).pack(side='right')
        self.title = label(area, 'Laptop updates', size=14 if view else 18, bold=True, wraplength=450)
        if view:
            self.title.configure(text='Check for a newer version of Link', fg=BLUE)
        self.title.pack(anchor='w')
        self.detail = label(area, 'Check GitHub for a verified installer. Your Pi and saved pairing stay as they are.',
                            size=15, color=MUTED, wraplength=450)
        self.detail.pack(anchor='w', pady=(8, 2))
        self.progress = ttk.Progressbar(area, mode='indeterminate')
        hint = 'Each update is separate. Only the Pi downloads its software.' if view else (
            'You choose when to install. No Pi connection is needed.')
        self.hint = label(pane, hint, color=MUTED,
                          wraplength=480)
        self.hint.pack(anchor='w', pady=(0, 18))
        row = box(pane, bg=PAPER, width=490, height=38)
        row.pack(fill='x')
        row.pack_propagate(False)
        self.action = ttk.Button(row, text='Check Link' if view else 'Check for updates', style='Action.TButton', command=self.start)
        self.action.pack(side='right')
        self.cancel = ttk.Button(row, text='Close', command=self.close)
        self.cancel.pack(side='right', padx=(0, 8))
        self.previous_close = root.protocol('WM_DELETE_WINDOW')
        root.link_update = self
        root.protocol('WM_DELETE_WINDOW', self.close)
        win.update_idletasks()
        x = root.winfo_rootx() + (root.winfo_width() - win.winfo_reqwidth()) // 2
        y = root.winfo_rooty() + (root.winfo_height() - win.winfo_reqheight()) // 2
        win.geometry(f'+{max(x, 0)}+{max(y - 10, 0)}')
        win.deiconify()
        win.grab_set()
        self.action.focus_set()

    def close(self):
        if self.installing or (self.pi and self.pi.submitting):
            return
        if self.pi:
            self.pi.stop.set()
            self.pi.cancel_poll()
            self.pi.view.enable()
        if self.exit_required:
            self.root.destroy()
            return
        self.root.protocol('WM_DELETE_WINDOW', self.previous_close)
        self.root.link_update = None
        self.progress.stop()
        self.win.destroy()

    def show(self, heading, detail, color=INK):
        self.title.configure(text=heading, fg=color)
        self.detail.configure(text=detail)

    def start(self):
        if self.running or self.exit_required or (self.pi and self.pi.running):
            return
        approved = self.offer
        if self.busy() or (approved and delivery.install_hold(self.target)):
            self.show('Finish your current task', 'Check any earlier Pi update or transfer first.', WARNING)
            return
        self.running = True
        if self.pi:
            self.pi.controls(False)
        self.installing = approved is not None
        self.offer = None
        self.action.state(['disabled'])
        self.progress.pack(fill='x', pady=(12, 0))
        self.progress.start(14)
        if approved:
            self.cancel.state(['disabled'])
            self.show('Updating Link…', 'Checking the download again. Approve the laptop’s software prompt when it appears.')
            self.hint.configure(text='Keep Link open until you see the result.')
        else:
            self.show('Checking GitHub…', 'Verifying the release and the laptop installer. This can take a minute.')
        upgrade = self.upgrade

        def work():
            try:
                return upgrade.install(self.target, approved) if approved else upgrade.check()
            except upgrade.Unavailable as exc:
                return exc
            except (link.ProfileChanged, link.LinkWindowOpen):
                return upgrade.Unavailable('Finish any work in other Link windows, then close them and try again.')

        link.background(self.root, work, self.finish, lambda: self.finish(None))

    def finish(self, result):
        if getattr(self.root, 'link_update', None) is not self:
            return
        upgrade = self.upgrade
        installing = self.installing
        self.running = self.installing = False
        self.progress.stop()
        self.progress.pack_forget()
        self.action.state(['!disabled'])
        self.cancel.state(['!disabled'])
        if self.pi and not installing:
            self.pi.controls(True)
        self.action.configure(text='Check Link' if self.pi else 'Check again')
        if result is None or isinstance(result, upgrade.Unavailable):
            self.show('Update not confirmed' if installing else 'Check unavailable',
                      str(result) if result else 'Check your connection and laptop software installer.', WARNING)
            if installing:
                self.end_session('Reopen Link before another attempt. Check the version shown on this laptop.')
            return
        if installing:
            self.show('Link is updated', f'Installed {upgrade.display(result)}. Reopen CloudStick Link from Applications.',
                      GOOD)
            self.end_session('Restart the Orca connector if you use it. Your pairing stays saved.')
            return
        offer, available = result
        version = upgrade.display(offer.version)
        if available:
            self.offer = offer
            self.show('A new version is ready', f'Link {version}  ·  {offer.size / 1024:.0f} KB\n'
                      'Verified on GitHub. Install this version on your laptop?', GOOD)
            self.hint.configure(text='Your laptop may ask for administrator approval. Reopen Link after the update.')
            self.action.configure(text='Update Link' if self.pi else 'Install update')
            self.cancel.focus_set()
        else:
            self.show('No update needed', f'The latest public download is {version}. '
                      'Your copy is already current or newer.', GOOD)

    def end_session(self, text):
        self.exit_required = True
        self.action.pack_forget()
        self.cancel.configure(text='Close Link')
        self.hint.configure(text=text)
        self.cancel.focus_set()
