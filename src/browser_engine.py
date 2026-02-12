"""Core browser engine using pywebview with native WKWebView."""

import logging
import webview
from typing import Optional, Any

logger = logging.getLogger(__name__)


class NativeBrowser:
    """Embed WKWebView via pywebview for native macOS browser control."""

    def __init__(self, debug: bool = False, title: str = "OpenClaw Browser"):
        """
        Initialize native browser.

        Args:
            debug: Enable WebKit Inspector and verbose logging
            title: Window title
        """
        self.debug = debug
        self.title = title
        self.window: Optional[Any] = None
        self._js_api = JSBridge()
        self.logger = logging.getLogger(__name__)

        if debug:
            self.logger.setLevel(logging.DEBUG)
        else:
            self.logger.setLevel(logging.INFO)

        self._start_window()

    def _start_window(self):
        """Start the WKWebView window."""
        try:
            self.window = webview.create_window(
                self.title,
                'about:blank',
                js_api=self._js_api,
                background_color='#FFFFFF'
            )
            self.window.events.closed += self._on_close
            self.logger.info(f"Browser window created: {self.title}")
        except Exception as e:
            self.logger.error(f"Failed to create browser window: {e}")
            raise

    def load_url(self, url: str) -> None:
        """Load a URL in the browser."""
        try:
            # Ensure HTTPS
            if not url.startswith(('http://', 'https://')):
                url = f'https://{url}'

            if self.window:
                self.window.load_url(url)
                self.logger.info(f"Loaded URL: {url}")
            else:
                self.logger.error("Window not initialized")
        except Exception as e:
            self.logger.error(f"Failed to load URL {url}: {e}")
            raise

    def execute_js(self, code: str) -> Any:
        """Execute JavaScript and return result."""
        try:
            if not self.window:
                raise RuntimeError("Window not initialized")

            result = self.window.evaluate_js(code)
            self.logger.debug(f"JS executed: {code[:50]}... → {result}")
            return result
        except Exception as e:
            self.logger.error(f"JS execution failed: {code[:50]}... → {e}")
            raise

    def get_dom(self, selector: str) -> str:
        """Get HTML of a DOM element."""
        try:
            js_code = f"""
            (function() {{
                const el = document.querySelector('{selector}');
                return el ? el.innerHTML : null;
            }})()
            """
            result = self.execute_js(js_code)
            self.logger.info(f"DOM fetched: {selector}")
            return result or ""
        except Exception as e:
            self.logger.error(f"Failed to get DOM {selector}: {e}")
            raise

    def screenshot(self) -> bytes:
        """Capture page screenshot (PNG)."""
        try:
            if not self.window:
                raise RuntimeError("Window not initialized")

            # pywebview screenshot API (if available)
            # Fallback: use execute_js with canvas
            js_code = """
            (function() {
                return new Promise((resolve) => {
                    html2canvas(document.body).then(canvas => {
                        resolve(canvas.toDataURL('image/png'));
                    });
                });
            })()
            """
            self.logger.warning("Screenshot requires html2canvas library")
            return b""
        except Exception as e:
            self.logger.error(f"Screenshot failed: {e}")
            raise

    def get_title(self) -> str:
        """Get page title."""
        try:
            return self.execute_js('document.title')
        except Exception as e:
            self.logger.error(f"Failed to get title: {e}")
            return ""

    def get_url(self) -> str:
        """Get current URL."""
        try:
            return self.execute_js('window.location.href')
        except Exception as e:
            self.logger.error(f"Failed to get URL: {e}")
            return ""

    def is_alive(self) -> bool:
        """Check if window is alive."""
        return self.window is not None

    def close(self) -> None:
        """Close the browser window."""
        try:
            if self.window:
                self.window.destroy()
                self.logger.info("Browser window closed")
        except Exception as e:
            self.logger.error(f"Failed to close window: {e}")

    def _on_close(self):
        """Handle window close event."""
        self.logger.info("Browser window closed by user")
        self.window = None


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
