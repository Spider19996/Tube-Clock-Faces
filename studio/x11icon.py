"""A sharp icon for the window of a Chromium browser on X11.

The browser gives its window only a 16 x 16 icon of the page, which looks blocky in a taskbar. This puts the logo
in several sizes on the window, with the libX11 of the system.
"""
import contextlib
import ctypes
import ctypes.util
import time

import tubesmith as ts

SIZES = (128, 64, 48, 32)       # the largest first, it tells if the icon is still ours
CARDINAL = 6
REPLACE = 0


class ClassHint(ctypes.Structure):
    _fields_ = [("name", ctypes.c_void_p), ("group", ctypes.c_void_p)]


def load():
    """libX11 with the types of the functions used here."""
    x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
    window, atom, pointer = ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p
    long, ulong, number = ctypes.c_long, ctypes.c_ulong, ctypes.c_int
    x.XOpenDisplay.restype, x.XOpenDisplay.argtypes = pointer, [ctypes.c_char_p]
    x.XDefaultRootWindow.restype, x.XDefaultRootWindow.argtypes = window, [pointer]
    x.XInternAtom.restype, x.XInternAtom.argtypes = atom, [pointer, ctypes.c_char_p, number]
    x.XQueryTree.argtypes = [pointer, window, ctypes.POINTER(window), ctypes.POINTER(window),
                             ctypes.POINTER(ctypes.POINTER(window)), ctypes.POINTER(ctypes.c_uint)]
    x.XGetClassHint.argtypes = [pointer, window, ctypes.POINTER(ClassHint)]
    x.XGetWindowProperty.argtypes = [pointer, window, atom, long, long, number, atom, ctypes.POINTER(atom),
                                     ctypes.POINTER(number), ctypes.POINTER(ulong), ctypes.POINTER(ulong),
                                     ctypes.POINTER(ctypes.POINTER(ulong))]
    x.XChangeProperty.argtypes = [pointer, window, atom, atom, number, number, pointer, number]
    x.XFree.argtypes = [pointer]
    x.XFlush.argtypes = x.XCloseDisplay.argtypes = [pointer]
    return x


def icon_data():
    """The logo as _NET_WM_ICON wants it: width, height and one ARGB number per pixel, size after size."""
    logo = ts.Image.open(ts.LOGO).convert("RGBA")
    values = []
    for size in SIZES:
        data = logo.resize((size, size), ts.Image.Resampling.LANCZOS).tobytes()
        values += [size, size]
        values += [data[i + 3] << 24 | data[i] << 16 | data[i + 1] << 8 | data[i + 2] for i in range(0, len(data), 4)]
    return (ctypes.c_ulong * len(values))(*values)


def windows(x, display, window, group):
    """All windows of a WM_CLASS group below a window."""
    root, parent, count = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_uint()
    children = ctypes.POINTER(ctypes.c_ulong)()
    if not x.XQueryTree(display, window, ctypes.byref(root), ctypes.byref(parent), ctypes.byref(children),
                        ctypes.byref(count)):
        return
    found = [children[i] for i in range(count.value)]
    if children:
        x.XFree(children)
    for child in found:
        hint = ClassHint()
        if x.XGetClassHint(display, child, ctypes.byref(hint)):
            same = hint.group and ctypes.string_at(hint.group) == group
            for text in (hint.name, hint.group):
                if text:
                    x.XFree(text)
            if same:
                yield child
        yield from windows(x, display, child, group)


def first_width(x, display, window, icon):
    """The width of the first icon of a window, 0 if it has none."""
    kind, form = ctypes.c_ulong(), ctypes.c_int()
    items, rest = ctypes.c_ulong(), ctypes.c_ulong()
    data = ctypes.POINTER(ctypes.c_ulong)()
    if x.XGetWindowProperty(display, window, icon, 0, 1, 0, CARDINAL, ctypes.byref(kind), ctypes.byref(form),
                            ctypes.byref(items), ctypes.byref(rest), ctypes.byref(data)):
        return 0
    width = data[0] if data and items.value else 0
    if data:
        x.XFree(data)
    return width


def keep(running, group=b"Tubesmith"):
    """Set the icon on the windows of group, as long as running() is true. Does nothing without X11."""
    with contextlib.suppress(Exception):        # only the look of the icon depends on it
        x = load()
        display = x.XOpenDisplay(None)
        if not display:
            return
        # A window can close while it is looked at, the default handler of X11 would end the program then
        handler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(lambda *args: 0)
        x.XSetErrorHandler(handler)
        icon = x.XInternAtom(display, b"_NET_WM_ICON", 0)
        values = icon_data()
        while running():
            for window in windows(x, display, x.XDefaultRootWindow(display), group):
                # Only a window that has an icon already, the browser would replace one that was set before its own
                if first_width(x, display, window, icon) not in (0, SIZES[0]):
                    x.XChangeProperty(display, window, icon, CARDINAL, 32, REPLACE, values, len(values))
            x.XFlush(display)
            time.sleep(1)
        x.XCloseDisplay(display)
