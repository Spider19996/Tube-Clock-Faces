"""The program on the computer: the page of web/ in an own window, with the Python of this computer behind it.

The page talks to a small server that only this computer can reach and that asks for a secret only the window
knows. The window is made by pywebview. Without it, a Chromium browser shows the page as a window of its own,
without tabs and address bar.
"""
import http.server
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import webbrowser

import tubesmith as ts
from tubesmith import say

from . import Studio, x11icon

TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".png": "image/png"}
MAX_REQUEST = 1 << 29
BROWSERS = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "brave-browser",
            "microsoft-edge", "vivaldi")


def serve(studio, token):
    """Start the server, returns it. Only the files of the page and the logo are given out."""
    lock = threading.Lock()         # one action after the other, like in the browser version
    web = os.path.join(ts.HOME, "web")

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, data=b"", kind="text/plain"):
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8" if kind.startswith("text") else kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def local(self):
            """A web page elsewhere must not reach this server with a name of its own that points here."""
            return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

        def do_GET(self):
            path = self.path.partition("?")[0]
            if path == "/docs/tubesmith.png":
                file = ts.LOGO
            else:
                name = path[len("/web/"):] or "index.html"
                file = os.path.normpath(os.path.join(web, name)) if path.startswith("/web/") else ""
                if not file.startswith(web + os.sep):
                    file = ""
            kind = TYPES.get(os.path.splitext(file)[1])
            if not self.local() or not kind or not os.path.isfile(file):
                return self.send(404)
            with open(file, "rb") as content:
                return self.send(200, content.read(), kind)

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            given = self.headers.get("X-Token", "")
            if not (self.local() and self.path == "/call" and secrets.compare_digest(given.encode(), token.encode())
                    and 0 < length <= MAX_REQUEST):
                return self.send(403)
            request = json.loads(self.rfile.read(length))
            with lock:
                answer = studio.call(request.get("action", ""), request.get("args"))
            return self.send(200, json.dumps(answer).encode(), "application/json")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def desktop_dialogs(studio):
    """File dialogs of the desktop on Linux, for a window that has none of its own."""
    def run(command):
        try:
            done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError:
            return None
        return [row for row in os.fsdecode(done.stdout).splitlines() if row]

    def pick(kind, start):
        command = ts.pick_on_linux(start, kind) if sys.platform.startswith("linux") else None
        return run(command) if command else None        # None: the page shows its own dialog

    def save(start, name):
        command = ts.pick_on_linux(start, "save", name) if sys.platform.startswith("linux") else None
        chosen = run(command) if command else None
        if chosen is None:
            return os.path.join(start, name)
        return chosen[0] if chosen else None

    studio.pick_dialog, studio.save_dialog = pick, save


def window_dialogs(studio, webview, window):
    """File dialogs of the window of pywebview."""
    modern = getattr(webview, "FileDialog", None)

    def pick(kind, start):
        if kind == "folder":
            chosen = window.create_file_dialog(modern.FOLDER if modern else webview.FOLDER_DIALOG, directory=start)
        else:
            title, extensions = ts.FILE_KINDS[kind]
            # pywebview takes only letters, digits and spaces in the name of a filter
            name, every = (re.sub(r"[^\w ]", " ", text) for text in (say(title), say("All files")))
            types = (f"{name} ({';'.join('*' + ext for ext in extensions)})", f"{every} (*.*)")
            chosen = window.create_file_dialog(modern.OPEN if modern else webview.OPEN_DIALOG, directory=start,
                                               allow_multiple=kind == "image", file_types=types)
        return [chosen] if isinstance(chosen, str) else list(chosen or ())

    def save(start, name):
        chosen = window.create_file_dialog(modern.SAVE if modern else webview.SAVE_DIALOG, directory=start,
                                           save_filename=name)
        return chosen if isinstance(chosen, str) or not chosen else chosen[0]

    studio.pick_dialog, studio.save_dialog = pick, save


def own_window(studio, address):
    """A window of pywebview. Returns False if there is no such window on this computer."""
    try:
        import webview
    except ImportError:
        return False
    window = webview.create_window("Tubesmith", address, width=960, height=980, min_size=(480, 480))
    window_dialogs(studio, webview, window)

    def closing():
        if not studio.do_unsaved():
            return True
        # The page asks and closes the window itself. It cannot be asked from here, the window waits for us
        threading.Thread(target=lambda: window.evaluate_js("app.askClose && app.askClose()"), daemon=True).start()
        return False

    def close():
        studio.state["unsaved"] = False
        window.destroy()

    studio.close_window = close
    window.events.closing += closing
    try:
        webview.start(**({"icon": ts.LOGO} if sys.platform.startswith("linux") else {}))
    except Exception as error:      # no toolkit for the window, the errors of pywebview have no common type
        print(f"No own window possible ({error}), using a browser.")
        return False
    return True


def browser_window(studio, address):
    """A window of a Chromium browser without tabs and address bar. Returns False if there is none."""
    desktop_dialogs(studio)
    found = next(filter(None, map(shutil.which, BROWSERS)), None)
    if os.name == "nt" and not found:
        found = next((path for path in (os.path.join(os.environ.get(variable, ""), "Microsoft", "Edge", "Application",
                                                     "msedge.exe") for variable in ("PROGRAMFILES(X86)",
                                                                                    "PROGRAMFILES"))
                      if os.path.isfile(path)), None)
    if not found:
        return False
    # An own profile, so that the browser stays a program of its own that ends with the window
    profile = os.path.join(os.path.dirname(ts.settings_file()), "window")
    os.makedirs(profile, exist_ok=True)
    command = [found, f"--app={address}", f"--user-data-dir={profile}", "--window-size=960,1000",
               "--no-first-run", "--no-default-browser-check"]
    # On Wayland the taskbar would show the icon of the browser. Through X11 the window takes the one of the page
    x11 = sys.platform.startswith("linux") and os.environ.get("DISPLAY")
    if x11:
        if os.environ.get("WAYLAND_DISPLAY"):
            command.append("--ozone-platform=x11")
        command.append("--class=Tubesmith")
    browser = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if x11:
        x11icon.keep(lambda: browser.poll() is None)
    browser.wait()
    return True


def run(options, paths):
    """Open the window and wait until it is closed."""
    if not os.path.isfile(os.path.join(ts.HOME, "web", "index.html")):
        raise RuntimeError("the folder web with the page is missing")
    studio = Studio(desktop=True, options=options)
    studio.close_window = None
    if options.font:
        studio.call("open", {"paths": [ts.find_font(options.font)]})
    else:
        studio.call("open", {"paths": paths, "quiet": not options.paths})
    studio.history.clear()
    studio.state["unsaved"] = False
    token = secrets.token_urlsafe(24)
    server = serve(studio, token)
    address = f"http://127.0.0.1:{server.server_port}/web/index.html#desktop={token}"
    try:
        if not own_window(studio, address) and not browser_window(studio, address):
            desktop_dialogs(studio)
            print(f"Tubesmith runs at {address}\nPress Ctrl+C to end it.")
            webbrowser.open(address)
            threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
    return 0
