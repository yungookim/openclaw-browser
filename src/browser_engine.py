"""Core browser engine using pywebview with native WKWebView.

On macOS, pywebview requires webview.start() to run on the main thread (Cocoa
event loop).  To provide a non-blocking API, NativeBrowser launches a child
*process* (src/_browser_process.py) whose main thread hosts the GUI loop.
The parent communicates with it over stdin/stdout using newline-delimited JSON.
"""

import json
import logging
import os
import subprocess
import sys
import threading
from typing import Any, Optional

logger = logging.getLogger(__name__)

_IPC_TIMEOUT = 30  # seconds
_BROWSER_SCRIPT = os.path.join(os.path.dirname(__file__), "_browser_process.py")


class NativeBrowser:
    """Embed WKWebView via pywebview for native macOS browser control.

    Runs pywebview in a child process so the Cocoa GUI event loop can occupy
    the child's main thread without blocking the caller.
    """

    def __init__(self, debug: bool = False, title: str = "OpenClaw Browser"):
        self.debug = debug
        self.title = title
        self.logger = logging.getLogger(__name__)
        self._js_api = JSBridge()
        self._alive = False
        self._proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()

        if debug:
            self.logger.setLevel(logging.DEBUG)
        else:
            self.logger.setLevel(logging.INFO)

        self._start_window()

    def _start_window(self):
        """Launch the browser subprocess and wait for it to become ready."""
        cmd = [sys.executable, _BROWSER_SCRIPT]
        if self.debug:
            cmd.append("--debug")

        self._proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL if not self.debug else None,
            text=True,
            bufsize=1,  # line-buffered
        )
        self.logger.info(f"Browser process started (PID: {self._proc.pid})")

        # Wait for the "ready" message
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
    # Public API (unchanged signatures)
    # ------------------------------------------------------------------

    def load_url(self, url: str) -> None:
        """Load a URL in the browser."""
        if not url.startswith(("http://", "https://", "about:", "data:", "file:")):
            url = f"https://{url}"
        self._send("load_url", url=url)
        self.logger.info(f"Loaded URL: {url}")

    def execute_js(self, code: str) -> Any:
        """Execute JavaScript and return result."""
        result = self._send("evaluate_js", code=code)
        self.logger.debug(f"JS executed: {code[:50]}... → {result}")
        return result

    def get_dom(self, selector: str) -> str:
        """Get HTML of a DOM element."""
        result = self._send("get_dom", selector=selector)
        self.logger.info(f"DOM fetched: {selector}")
        return result or ""

    def screenshot(self) -> bytes:
        """Capture page screenshot (PNG). Not yet implemented."""
        self.logger.warning("Screenshot requires html2canvas library")
        return b""

    def get_title(self) -> str:
        """Get page title."""
        try:
            return self.execute_js("document.title")
        except Exception as e:
            self.logger.error(f"Failed to get title: {e}")
            return ""

    def get_url(self) -> str:
        """Get current URL."""
        try:
            return self.execute_js("window.location.href")
        except Exception as e:
            self.logger.error(f"Failed to get URL: {e}")
            return ""

    def is_alive(self) -> bool:
        """Check if browser is alive."""
        return self._alive and self._proc is not None and self._proc.poll() is None

    def close(self) -> None:
        """Close the browser."""
        try:
            self._cleanup()
            self.logger.info("Browser window closed")
        except Exception as e:
            self.logger.error(f"Failed to close window: {e}")

    # Backwards-compat: channels.py checks ``self.browser.window is not None``
    @property
    def window(self):
        return self if self._alive else None

    def _on_close(self):
        """Handle window close event."""
        self.logger.info("Browser window closed by user")
        self._alive = False


class JSBridge:
    """JavaScript bridge for two-way communication."""

    def __init__(self):
        self.callbacks = {}

    def register_callback(self, name: str, callback):
        """Register a Python callback for JS to call."""
        self.callbacks[name] = callback

    def call_callback(self, name: str, *args, **kwargs):
        """Call a registered callback."""
        if name in self.callbacks:
            return self.callbacks[name](*args, **kwargs)
        else:
            raise ValueError(f"Callback {name} not registered")
