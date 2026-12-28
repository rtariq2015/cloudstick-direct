"""Small GTK 3 surface using the same runtime as NetSurf on Raspberry Pi OS Lite."""
import ctypes as c
from pathlib import Path

LOCAL = Path('/usr/share/cloudstick-card/panel.py').is_file()
HERE = Path(__file__).resolve().parent
gtk = c.CDLL('libgtk-3.so.0')
svg = c.CDLL('librsvg-2.so.2')
P, S, I = c.c_void_p, c.c_char_p, c.c_int
Click = c.CFUNCTYPE(None, P, P)
Timer = c.CFUNCTYPE(I, P)


def bind(name, result, *args, lib=gtk):
    fn = getattr(lib, name)
    fn.restype, fn.argtypes = result, args
    return fn


init = bind('gtk_init_check', I, P, P)
window = bind('gtk_window_new', P, I)
title = bind('gtk_window_set_title', None, P, S)
size = bind('gtk_window_set_default_size', None, P, I, I)
fullscreen = bind('gtk_window_fullscreen', None, P)
new_box = bind('gtk_box_new', P, I, I)
pack = bind('gtk_box_pack_start', None, P, P, I, I, c.c_uint)
add = bind('gtk_container_add', None, P, P)
label = bind('gtk_label_new', P, S)
text = bind('gtk_label_set_text', None, P, S)
left = bind('gtk_label_set_xalign', None, P, c.c_float)
button = bind('gtk_button_new_with_label', P, S)
name = bind('gtk_widget_set_name', None, P, S)
show = bind('gtk_widget_show_all', None, P)
display = bind('gtk_widget_show', None, P)
hide = bind('gtk_widget_hide', None, P)
provider = bind('gtk_css_provider_new', P)
load_css = bind('gtk_css_provider_load_from_data', I, P, S, c.c_ssize_t, P)
screen = bind('gdk_screen_get_default', P)
style = bind('gtk_style_context_add_provider_for_screen', None, P, P, c.c_uint)
connect = bind('g_signal_connect_data', c.c_ulong, P, S, Click, P, P, I)
timeout = bind('g_timeout_add', c.c_uint, c.c_uint, Timer, P)
loop = bind('gtk_main', None)
quit_loop = bind('gtk_main_quit', None)
read_svg = bind('rsvg_handle_new_from_file', P, S, P, lib=svg)
pixbuf = bind('rsvg_handle_get_pixbuf', P, P, lib=svg)
image = bind('gtk_image_new_from_pixbuf', P, P)
unref = bind('g_object_unref', None, P)
homogeneous = bind('gtk_box_set_homogeneous', None, P, I)
align = bind('gtk_widget_set_valign', None, P, I)

CSS = b"""
* {font-family: 'DejaVu Sans';font-size:14px;color:#103940;}
window {background:#edf5f3;}
#splash {background-image:linear-gradient(135deg,#092939,#10534e);}
#splash label {color:#a5e9d8;letter-spacing:1px;}
#splash #logo {font-size:38px;font-weight:bold;color:#fff;letter-spacing:-1px;}
#page {padding:18px 28px;}
#brand {font-size:19px;font-weight:bold;}
#hero {background-image:linear-gradient(105deg,#0c333f,#12575a);border-radius:18px 18px 0 18px;}
#intro {padding:18px 0 18px 22px;}
#hero label {color:#b5e6df;}
#hero #device {font-size:28px;font-weight:bold;color:white;}
#tile {background:#fff;padding:17px;border-radius:14px;}
#reading {font-size:19px;font-weight:bold;}
#hint {color:#456467;font-size:13px;}
button {background:#d6eae6;border:none;border-radius:12px;box-shadow:none;text-shadow:none;
        padding:10px 16px;font-weight:bold;min-height:22px;}
button:hover {background:#c2e6dd;}
button:focus {outline:2px solid #197465;outline-offset:-4px;}
#primary {background:#08776b;} #primary label {color:white;}
#primary:hover {background:#09655d;}
#primary:focus {outline-color:white;}
"""


def place(parent, widget, key='', grow=False, fill=True):
    if key:
        name(widget, key.encode())
    pack(parent, widget, grow, fill, 0)
    return widget


def artwork(filename):
    handle = read_svg(str(HERE / filename).encode(), None)
    if not handle:
        raise RuntimeError('Missing desktop artwork')
    pixels = pixbuf(handle)
    widget = image(pixels)
    unref(pixels)
    unref(handle)
    return widget


def caption(parent, value, key='', grow=False):
    item = place(parent, label(value.encode()), key, grow)
    left(item, 0)
    return item


class Home:
    def __init__(self, device, finished):
        if not init(None, None):
            raise RuntimeError('Graphical session unavailable')
        sheet = provider()
        if not load_css(sheet, CSS, -1, None):
            raise RuntimeError('Desktop stylesheet unavailable')
        style(screen(), sheet, 600)
        unref(sheet)
        self.window = window(0)
        size(self.window, 800, 480)
        title(self.window, b'CloudStick Home')
        fullscreen(self.window)
        root = self.root = new_box(1, 0)
        add(self.window, root)
        self.splash = place(root, new_box(1, 0), 'splash', True)
        center = place(self.splash, new_box(1, 12), grow=True, fill=False)
        place(center, artwork('cloud.svg'))
        place(center, label(b'CloudStick'), 'logo')
        place(center, label(b'Starting your desktop'))
        self.page = place(root, new_box(1, 14), 'page', True)
        top = place(self.page, new_box(0, 12))
        caption(top, 'CloudStick Home', 'brand', True)
        self.exit = place(top, button(b'Pi desktop'))
        hero = place(self.page, new_box(0, 0), 'hero', True)
        intro = place(hero, new_box(1, 7), 'intro', True, True)
        align(intro, 3)
        caption(intro, 'MY DEVICE')
        self.device = caption(intro, '', 'device')
        bind('gtk_label_set_ellipsize', None, P, I)(self.device, 3)
        caption(intro, 'Manage accounts and Wi-Fi here.' if LOCAL else 'Check backups in CloudStick Manager.')
        align(place(hero, artwork('hills.svg')), 2)
        tiles = place(self.page, new_box(0, 12))
        homogeneous(tiles, True)
        self.readings = []
        for title_text in ('Wi-Fi', 'USB source', 'File service'):
            card = place(tiles, new_box(1, 7), 'tile', True)
            caption(card, title_text, 'hint')
            self.readings.append(caption(card, 'Checking…', 'reading'))
        row = place(self.page, new_box(0, 12))
        self.setup = place(row, button(b'Setup & accounts' if LOCAL else b'Continue setup'), 'primary')
        self.portal = place(row, button(b'Wi-Fi sign-in'), 'primary')
        self.refresh = place(row, button(b'Refresh status'))
        self.note = caption(self.page, '', 'hint')
        self.update_name(device, finished)
        self.callbacks = []

    def message(self, value):
        text(self.note, value.encode())

    def update_name(self, device, finished):
        text(self.device, device.encode())
        self.needs_setup = LOCAL or finished is False
        if finished is None:
            self.message('Setup record unavailable. Keep it in place and check Manager.')
        else:
            self.message('Choose Wi-Fi on the Pi desktop, then use Wi-Fi sign-in for guest networks.')
        if not self.needs_setup:
            hide(self.setup)

    def values(self, values):
        for item, value in zip(self.readings, values, strict=True):
            text(item, value.encode())

    def visible(self, visible):
        if visible:
            self.reveal()
            display(self.window)
        else:
            hide(self.window)

    def reveal(self):
        hide(self.splash)
        show(self.page)
        if not self.needs_setup:
            hide(self.setup)

    def start(self, open_app, tick, autostart):
        def on(widget, signal, fn):
            callback = Click(lambda *_: fn())
            self.callbacks.append(callback)
            connect(widget, signal, callback, None, None, 0)

        on(self.window, b'destroy', quit_loop)
        on(self.exit, b'clicked', quit_loop)
        on(self.setup, b'clicked', lambda: open_app('setup'))
        on(self.refresh, b'clicked', lambda: open_app('refresh'))
        on(self.portal, b'clicked', lambda: open_app('portal'))

        def periodic(_):
            try:
                tick()
            except Exception:
                self.values(('Unknown',) * 3)
                self.message('Status unavailable. Return to the Pi desktop and reopen CloudStick Home.')
                self.visible(True)
                return 0
            return 1

        def begin(_):
            if periodic(None):
                timeout(1000, refresh, None)
            return 0

        show(self.splash)
        display(self.root)
        display(self.window)
        refresh, launch = Timer(periodic), Timer(begin)
        timeout(2200 if autostart else 1, launch, None)
        loop()
