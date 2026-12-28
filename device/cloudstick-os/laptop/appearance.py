"""Resizable desktop components using the Manager's light palette and local artwork."""
import tkinter as tk
from pathlib import Path
from tkinter import font, ttk

PAPER = '#f4f6fa'
PANE = '#eaf0fa'
INK = '#182230'
BLUE = '#165dbf'
MUTED = '#495d74'
GOOD = '#107455'
WARNING = '#9c3a20'
WHITE = '#ffffff'


def label(parent, text, *, size=14, bold=False, color=INK, **options):
    item = tk.Label(parent, text=text, bg=parent['bg'], fg=color, anchor='w', justify='left',
                    font=(parent.winfo_toplevel().face, -size, 'bold' if bold else 'normal'),
                    padx=0, pady=0, **options)
    item.typeface = (size, bold)
    return item


def box(parent, *, bg=WHITE, **kwargs):
    return tk.Frame(parent, bg=bg, **kwargs)


def card(parent, x=18, y=12):
    frame = ttk.Frame(parent, style='Surface.TFrame', padding=(x, y))
    body = box(frame)
    body.pack(fill='both', expand=True)
    return frame, body


def picture(parent, name):
    return tk.Label(parent, bg=parent['bg'], image=parent.winfo_toplevel().art[name],
                    borderwidth=0, padx=0, pady=0)


def panel_image(root, source, border):
    """Keep the rounded corners and cache a larger repeating center for ttk."""
    # The artwork leaves a 4 x 4 center. Tiling that over a large panel
    # costs thousands of draw calls on every repaint, especially on the Pi.
    span = 128
    extent = 2 * border + span
    image = tk.PhotoImage(master=root, width=extent, height=extent)

    def strips(length):
        return ((0, border, 0, border),
                (border, length - border, border, extent - border),
                (length - border, length, extent - border, extent))

    for x1, x2, left, right in strips(source.width()):
        for y1, y2, top, bottom in strips(source.height()):
            root.tk.call(str(image), 'copy', str(source), '-from', x1, y1, x2, y2,
                         '-to', left, top, right, bottom)
    return image


def prepare(root):
    if hasattr(root, 'art'):
        return
    root.art = {path.stem: tk.PhotoImage(master=root, file=str(path))
                for path in sorted(Path(__file__).with_name('art').glob('*.png'))}
    root.iconphoto(True, root.art['logo'])
    families = set(font.families(root))
    root.face = next(f for f in ('Segoe UI', 'Inter', 'Noto Sans', 'DejaVu Sans', 'Sans')
                     if f == 'Sans' or f in families)
    theme = ttk.Style(root)
    theme.theme_use('clam')
    theme.configure('.', font=(root.face, -15))
    theme.configure('TFrame', background=WHITE)
    theme.configure('TLabel', background=WHITE, foreground=INK, font=(root.face, -15))
    theme.configure('TEntry', padding=10, bordercolor='#a7b7cb', fieldbackground=WHITE)
    theme.map('TEntry', bordercolor=[('focus', BLUE)])
    source = root.art['card']
    root.art['card'] = panel_image(root, source, 11)
    theme.element_create('surface.border', 'image', root.art['card'], border=11,
                         width=source.width(), height=source.height(), sticky='nsew')
    theme.configure('Surface.TFrame', background=PAPER)
    theme.layout('Surface.TFrame', [('surface.border', {'sticky': 'nsew', 'children': [
        ('Frame.padding', {'sticky': 'nsew'})]})])
    for style, key, fg, hover, focus in [
        ('TButton', 'light', INK, 'light-hover', 'light-focus'),
        ('Action.TButton', 'primary', WHITE, 'primary-hover', 'primary-focus'),
        ('Nav.TButton', 'nav', INK, 'nav-hover', 'nav-focus'),
        ('Selected.TButton', 'current', '#174d9e', 'current', 'nav-focus')
    ]:
        element = key+'.border'
        nav = style in ('Nav.TButton', 'Selected.TButton')
        theme.element_create(element, 'image', root.art[key], ('disabled', root.art['disabled']),
                             ('focus', root.art[focus]), ('active', root.art[hover]), border=7, sticky='nsew')
        theme.layout(style, [(element, {'sticky': 'nsew', 'children': [
            ('Button.padding', {'sticky': 'nsew', 'children': [
                ('Button.label', {'sticky': 'nsew'})]})]})])
        theme.configure(style, font=(root.face, -14, 'normal' if key == 'nav' else 'bold'),
                        foreground=fg, background=PANE if nav else WHITE, padding=(9, 5), anchor='w' if nav else 'center', width=0)
        theme.map(style, background=[('active', PANE if nav else WHITE), ('!active', PANE if nav else WHITE)],
                  foreground=[('disabled', '#626f80')])


def side(root):
    panel = box(root, bg=PANE, width=220)
    panel.pack(side='left', fill='y')
    panel.pack_propagate(False)
    brand = box(panel, bg=PANE)
    brand.pack(fill='x', padx=16, pady=(25, 29))
    picture(brand, 'logo').pack(side='left')
    label(brand, 'CloudStick Link', size=17, bold=True).pack(side='left', padx=(9, 0))
    picture(panel, 'landscape').pack(side='bottom')
    return panel


def scale_content(container, large):
    root = container.winfo_toplevel()
    for widget in container.winfo_children():
        if hasattr(widget, 'typeface'):
            size, bold = widget.typeface
            widget.configure(font=(root.face, -round(size * (1.26 if large else 1)), 'bold' if bold else 'normal'))
        elif widget.winfo_children():
            scale_content(widget, large)
