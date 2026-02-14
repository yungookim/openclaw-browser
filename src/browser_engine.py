"""Core browser engine using pywebview with native WKWebView.

On macOS, pywebview requires webview.start() on the main thread (Cocoa event
loop).  To provide a non-blocking API, NativeBrowser launches a child process
whose main thread hosts the GUI loop.  The parent communicates with it over
stdin/stdout using newline-delimited JSON.

Two-window architecture (v0.4.0):
  - Toolbar window: small frameless always-on-top window with tab bar + URL bar
  - Content windows: one native pywebview window per tab (load_url works on all sites)
"""

import atexit
import base64
import json
import logging
import os
import subprocess
import sys
import tempfile
import threading
from typing import Any, Dict, List, Optional

from .chrome_ui import CHROME_HTML

logger = logging.getLogger(__name__)

_IPC_TIMEOUT = 30  # seconds

# ---------------------------------------------------------------------------
# Worker script (runs in child process, main thread hosts Cocoa event loop).
# ---------------------------------------------------------------------------
_WORKER_CODE = """\
import base64
import json
import sys
import time
import threading


def _send(obj):
    sys.stdout.write(json.dumps(obj) + "\\n")
    sys.stdout.flush()


def _js_escape(s):
    \"\"\"Escape a string for safe embedding inside a JS single-quoted string.\"\"\"
    return s.replace("\\\\", "\\\\\\\\").replace("'", "\\\\'").replace("\\n", "\\\\n").replace("\\r", "\\\\r")


def _normalize_url(url):
    \"\"\"Add https:// if no scheme present.\"\"\"
    url = url.strip()
    if url.startswith(("http://", "https://", "about:", "data:", "file://")):
        return url
    # Looks like a domain (has dot, no spaces)
    import re
    if re.match(r'^[^\\s]+\\.[^\\s]+$', url):
        return "https://" + url
    # Treat as search
    from urllib.parse import quote
    return "https://www.google.com/search?q=" + quote(url)


# -- Global state --
_tabs = {}           # tab_id -> webview window
_tab_order = []      # ordered list of tab_ids
_tab_titles = {}     # tab_id -> title string
_active_tab = None   # current tab_id
_toolbar = None      # toolbar window ref
_next_id = 1
_debug = False
_webview = None      # webview module ref


def _get_tabs_info():
    \"\"\"Build tab metadata list for toolbar.\"\"\"
    result = []
    for tid in _tab_order:
        if tid in _tabs:
            result.append({
                "id": tid,
                "title": _tab_titles.get(tid, "New Tab"),
                "active": tid == _active_tab,
            })
    return result


def _update_toolbar():
    \"\"\"Push current tab state to toolbar UI.\"\"\"
    if _toolbar is None:
        return
    try:
        tabs_json = json.dumps(_get_tabs_info())
        _toolbar.evaluate_js("updateTabs('" + _js_escape(tabs_json) + "')")
    except Exception:
        pass


def _update_toolbar_url():
    \"\"\"Push active tab URL to toolbar.\"\"\"
    if _toolbar is None or _active_tab is None:
        return
    win = _tabs.get(_active_tab)
    if win is None:
        return
    try:
        url = win.get_current_url() or ""
        _toolbar.evaluate_js("updateUrl('" + _js_escape(url) + "')")
    except Exception:
        pass


def _create_tab(url=None):
    \"\"\"Create a new content window tab.\"\"\"
    global _next_id, _active_tab

    tab_id = _next_id
    _next_id += 1

    title = "New Tab"
    _tab_titles[tab_id] = title

    win = _webview.create_window(
        title,
        url=url or "about:blank",
        width=1200,
        height=728,
    )

    # Subscribe to loaded event to track title/URL changes
    def _on_loaded():
        try:
            t = win.evaluate_js("document.title") or "New Tab"
            _tab_titles[tab_id] = t
            try:
                win.set_title(t)
            except Exception:
                pass
        except Exception:
            pass
        _update_toolbar()
        if tab_id == _active_tab:
            _update_toolbar_url()

    try:
        win.events.loaded += _on_loaded
    except Exception:
        pass

    _tabs[tab_id] = win
    _tab_order.append(tab_id)

    # Hide all other windows, show this one
    _switch_tab(tab_id)

    return tab_id


def _switch_tab(tab_id):
    \"\"\"Switch to the given tab, showing its window and hiding others.\"\"\"
    global _active_tab
    if tab_id not in _tabs:
        return

    _active_tab = tab_id

    for tid, win in _tabs.items():
        try:
            if tid == tab_id:
                win.show()
            else:
                win.hide()
        except Exception:
            pass

    _update_toolbar()
    _update_toolbar_url()


def _close_tab(tab_id):
    \"\"\"Close a tab and its content window.\"\"\"
    global _active_tab
    if tab_id is None:
        tab_id = _active_tab
    if tab_id not in _tabs:
        return
    if len(_tabs) <= 1:
        return  # don't close last tab

    win = _tabs.pop(tab_id)
    _tab_order.remove(tab_id)
    _tab_titles.pop(tab_id, None)

    try:
        win.destroy()
    except Exception:
        pass

    # Switch to another tab if we closed the active one
    if _active_tab == tab_id and _tab_order:
        _switch_tab(_tab_order[-1])
    else:
        _update_toolbar()


class Api:
    \"\"\"Exposed to toolbar JS via pywebview js_api.\"\"\"

    def navigate(self, url):
        \"\"\"User typed URL in toolbar and pressed Enter.\"\"\"
        url = _normalize_url(url)
        if _active_tab and _active_tab in _tabs:
            _tabs[_active_tab].load_url(url)

    def new_tab(self, url=None):
        \"\"\"User clicked + or Cmd+T.\"\"\"
        _create_tab(url)

    def close_tab(self, tab_id=None):
        \"\"\"User clicked x on a tab.\"\"\"
        _close_tab(tab_id)

    def switch_tab(self, tab_id=None):
        \"\"\"User clicked a tab.\"\"\"
        if tab_id is not None:
            _switch_tab(int(tab_id))

    def go_back(self):
        \"\"\"User clicked back button.\"\"\"
        if _active_tab and _active_tab in _tabs:
            try:
                _tabs[_active_tab].evaluate_js("history.back()")
            except Exception:
                pass

    def go_forward(self):
        \"\"\"User clicked forward button.\"\"\"
        if _active_tab and _active_tab in _tabs:
            try:
                _tabs[_active_tab].evaluate_js("history.forward()")
            except Exception:
                pass

    def reload_tab(self):
        \"\"\"User clicked reload button.\"\"\"
        if _active_tab and _active_tab in _tabs:
            try:
                _tabs[_active_tab].evaluate_js("location.reload()")
            except Exception:
                pass


def _handle(action, cmd):
    \"\"\"Handle an IPC command from the parent process.\"\"\"
    if action == "load_url":
        url = cmd["url"]
        if _active_tab and _active_tab in _tabs:
            _tabs[_active_tab].load_url(url)
        return None

    if action == "load_html":
        b64 = cmd["html_b64"]
        html = base64.b64decode(b64).decode("utf-8")
        if _active_tab and _active_tab in _tabs:
            _tabs[_active_tab].load_html(html)
        return None

    if action == "evaluate_js":
        b64 = cmd["code_b64"]
        code = base64.b64decode(b64).decode("utf-8")
        if _active_tab and _active_tab in _tabs:
            return _tabs[_active_tab].evaluate_js(code)
        return None

    if action == "get_dom":
        selector = cmd["selector"]
        js = "document.querySelector('" + _js_escape(selector) + "') ? document.querySelector('" + _js_escape(selector) + "').innerHTML : null"
        if _active_tab and _active_tab in _tabs:
            return _tabs[_active_tab].evaluate_js(js)
        return None

    if action == "get_title":
        if _active_tab and _active_tab in _tabs:
            return _tabs[_active_tab].evaluate_js("document.title")
        return ""

    if action == "get_url":
        if _active_tab and _active_tab in _tabs:
            return _tabs[_active_tab].get_current_url() or ""
        return ""

    if action == "new_tab":
        url = cmd.get("url")
        tab_id = _create_tab(url)
        return tab_id

    if action == "close_tab":
        tab_id = cmd.get("tab_id")
        _close_tab(tab_id)
        return None

    if action == "switch_tab":
        tab_id = cmd["tab_id"]
        _switch_tab(int(tab_id))
        return None

    if action == "get_tabs":
        return _get_tabs_info()

    if action == "is_alive":
        return True

    raise ValueError(f"Unknown action: {action}")


def _read_commands(ready_event):
    ready_event.wait(timeout=15)
    _send({"type": "ready", "success": ready_event.is_set()})
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            cmd = json.loads(line)
        except json.JSONDecodeError:
            _send({"success": False, "error": "Invalid JSON"})
            continue
        action = cmd.get("action")
        if action == "quit":
            # Destroy all content windows, then toolbar
            for tid in list(_tabs.keys()):
                try:
                    _tabs[tid].destroy()
                except Exception:
                    pass
            try:
                if _toolbar:
                    _toolbar.destroy()
            except Exception:
                pass
            return
        try:
            result = _handle(action, cmd)
            _send({"success": True, "result": result})
        except Exception as exc:
            _send({"success": False, "error": str(exc)})


def main():
    global _toolbar, _debug, _webview

    params = json.loads(sys.argv[1])
    _debug = params.get("debug", False)
    toolbar_html_path = params["toolbar_html_path"]
    width = params.get("width", 1200)
    height = params.get("height", 728)

    import webview
    _webview = webview

    api = Api()

    # Create toolbar window (small, frameless, always on top)
    _toolbar = webview.create_window(
        "OpenClaw",
        url="file://" + toolbar_html_path,
        width=width,
        height=72,
        on_top=True,
        frameless=True,
        js_api=api,
    )

    # Create initial content window
    first_win = webview.create_window(
        "New Tab",
        url="about:blank",
        width=width,
        height=height,
    )

    _tabs[1] = first_win
    _tab_order.append(1)
    _tab_titles[1] = "New Tab"
    global _active_tab, _next_id
    _active_tab = 1
    _next_id = 2

    ready_event = threading.Event()

    def on_loaded():
        try:
            t = first_win.evaluate_js("document.title") or "New Tab"
            _tab_titles[1] = t
            try:
                first_win.set_title(t)
            except Exception:
                pass
        except Exception:
            pass
        _update_toolbar()
        if _active_tab == 1:
            _update_toolbar_url()

    try:
        first_win.events.loaded += on_loaded
    except Exception:
        pass

    def start_io():
        # Wait for toolbar to be ready
        _toolbar.events.shown.wait(15)
        _toolbar.events.loaded.wait(15)
        # Brief pause for JS bridge to initialize
        import time
        time.sleep(0.5)
        # Push initial tab state to toolbar
        _update_toolbar()
        ready_event.set()
        _read_commands(ready_event)

    webview.start(func=start_io, debug=_debug)


if __name__ == "__main__":
    main()
"""

# Write worker to a temp .py file once at import time
_worker_fd, _WORKER_SCRIPT = tempfile.mkstemp(suffix=".py", prefix="openclaw_browser_")
with os.fdopen(_worker_fd, "w") as _f:
    _f.write(_WORKER_CODE)
atexit.register(os.unlink, _WORKER_SCRIPT)

# Write chrome HTML to a temp .html file once at import time
_chrome_fd, _CHROME_HTML_PATH = tempfile.mkstemp(suffix=".html", prefix="openclaw_chrome_")
with os.fdopen(_chrome_fd, "w") as _f:
    _f.write(CHROME_HTML)
atexit.register(os.unlink, _CHROME_HTML_PATH)


class NativeBrowser:
    """Visible WKWebView browser via pywebview with two-window architecture.

    Singleton — only one browser instance can exist at a time.  Calling
    ``NativeBrowser()`` when a live instance already exists returns that
    instance instead of creating a new window.  Use ``new_tab()`` to open
    additional pages.

    Usage:
        browser = NativeBrowser()
        browser.load_url("https://example.com")
        title = browser.get_title()
        browser.close()

    Or as a context manager:
        with NativeBrowser() as browser:
            browser.load_url("https://example.com")
    """

    _instance: Optional["NativeBrowser"] = None
    _singleton_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._singleton_lock:
            if cls._instance is not None and cls._instance.is_alive():
                return cls._instance
            instance = super().__new__(cls)
            cls._instance = instance
            return instance

    def __init__(
        self,
        debug: bool = False,
        title: str = "OpenClaw Browser",
        width: int = 1200,
        height: int = 800,
    ):
        # Skip re-init if already alive (singleton reuse path)
        if hasattr(self, "_alive") and self._alive:
            return

        self.debug = debug
        self.title = title
        self.width = width
        self.height = height
        self.logger = logging.getLogger(__name__)
        self._alive = False
        self._proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()

        if debug:
            self.logger.setLevel(logging.DEBUG)
        else:
            self.logger.setLevel(logging.INFO)

        self._start_window()

    def _start_window(self):
        """Launch browser subprocess and wait for ready signal."""
        params = json.dumps({
            "title": self.title,
            "debug": self.debug,
            "toolbar_html_path": _CHROME_HTML_PATH,
            "width": self.width,
            "height": self.height,
        })
        cmd = [sys.executable, _WORKER_SCRIPT, params]

        self._proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL if not self.debug else None,
            text=True,
            bufsize=1,  # line-buffered
        )
        self.logger.info(f"Browser process started (PID: {self._proc.pid})")

        try:
            msg = self._read_response(timeout=_IPC_TIMEOUT)
            if msg.get("type") == "ready" and msg.get("success"):
                self._alive = True
                self.logger.info(f"Browser window created: {self.title}")
            else:
                raise RuntimeError("Browser window failed to initialize")
        except Exception as e:
            self.logger.error(f"Failed to start browser: {e}")
            self._cleanup()
            raise

    # ------------------------------------------------------------------
    # IPC helpers
    # ------------------------------------------------------------------

    def _send_command(self, obj: dict) -> None:
        """Write a JSON command to the child's stdin."""
        line = json.dumps(obj) + "\n"
        self._proc.stdin.write(line)
        self._proc.stdin.flush()

    def _read_response(self, timeout: float = _IPC_TIMEOUT) -> dict:
        """Read one JSON line from the child's stdout (blocking with timeout)."""
        import selectors

        sel = selectors.DefaultSelector()
        sel.register(self._proc.stdout, selectors.EVENT_READ)

        ready = sel.select(timeout=timeout)
        sel.close()

        if not ready:
            raise RuntimeError("Timeout reading from browser process")

        line = self._proc.stdout.readline()
        if not line:
            raise RuntimeError("Browser process closed unexpectedly")

        return json.loads(line)

    def _send(self, action: str, **kwargs) -> Any:
        """Send a command and return the result."""
        if not self._alive:
            raise RuntimeError("Browser is not running")

        with self._lock:
            self._send_command({"action": action, **kwargs})
            msg = self._read_response()

        if msg.get("success"):
            return msg.get("result")

        raise RuntimeError(msg.get("error", "Unknown error"))

    def _cleanup(self):
        """Terminate browser process."""
        if self._proc and self._proc.poll() is None:
            try:
                self._send_command({"action": "quit"})
                self._proc.wait(timeout=5)
            except Exception:
                pass
            if self._proc.poll() is None:
                self._proc.kill()
        self._alive = False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load_url(self, url: str) -> None:
        """Load a URL in the active tab."""
        if not url.startswith(("http://", "https://", "about:", "data:", "file:")):
            url = f"https://{url}"
        self._send("load_url", url=url)
        self.logger.info(f"Loaded URL: {url}")

    def load_html(self, html: str) -> None:
        """Load HTML content into the active tab."""
        html_b64 = base64.b64encode(html.encode("utf-8")).decode("ascii")
        self._send("load_html", html_b64=html_b64)
        self.logger.info("Loaded HTML content")

    def execute_js(self, code: str) -> Any:
        """Execute JavaScript in the active tab's content window and return result."""
        code_b64 = base64.b64encode(code.encode("utf-8")).decode("ascii")
        result = self._send("evaluate_js", code_b64=code_b64)
        self.logger.debug(f"JS: {code[:50]}... → {result}")
        return result

    def get_dom(self, selector: str) -> str:
        """Get inner HTML of a DOM element by CSS selector in the active tab."""
        result = self._send("get_dom", selector=selector)
        self.logger.info(f"DOM fetched: {selector}")
        return result or ""

    def screenshot(self) -> bytes:
        """Capture page screenshot (PNG). Not yet implemented."""
        self.logger.warning("Screenshot not yet implemented")
        return b""

    def get_title(self) -> str:
        """Get the active tab's page title."""
        try:
            return self._send("get_title") or ""
        except Exception as e:
            self.logger.error(f"Failed to get title: {e}")
            return ""

    def get_url(self) -> str:
        """Get the active tab's current URL."""
        try:
            return self._send("get_url") or ""
        except Exception as e:
            self.logger.error(f"Failed to get URL: {e}")
            return ""

    def is_alive(self) -> bool:
        """Check if browser is running."""
        return self._alive and self._proc is not None and self._proc.poll() is None

    def close(self) -> None:
        """Close the browser window and terminate process."""
        try:
            self._cleanup()
            with self.__class__._singleton_lock:
                if self.__class__._instance is self:
                    self.__class__._instance = None
            self.logger.info("Browser closed")
        except Exception as e:
            self.logger.error(f"Failed to close: {e}")

    # ------------------------------------------------------------------
    # Tab management
    # ------------------------------------------------------------------

    def new_tab(self, url: Optional[str] = None) -> int:
        """Create a new tab, optionally loading a URL. Returns the tab ID."""
        result = self._send("new_tab", url=url)
        self.logger.info(f"New tab created: {result}")
        return result

    def close_tab(self, tab_id: Optional[int] = None) -> None:
        """Close a tab by ID, or the active tab if None."""
        self._send("close_tab", tab_id=tab_id)
        self.logger.info(f"Closed tab: {tab_id or 'active'}")

    def switch_tab(self, tab_id: int) -> None:
        """Switch to a tab by ID."""
        self._send("switch_tab", tab_id=tab_id)
        self.logger.info(f"Switched to tab: {tab_id}")

    def get_tabs(self) -> List[Dict[str, Any]]:
        """Get list of all tabs: [{id, title, active}, ...]."""
        result = self._send("get_tabs")
        return result or []

    # ------------------------------------------------------------------
    # Compat
    # ------------------------------------------------------------------

    @property
    def window(self):
        """Backwards-compat property."""
        return self if self._alive else None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
