"""OpenClaw skill interface for native browser automation."""

import logging
from typing import Any, Optional
from src.channels import ChannelRouter

logger = logging.getLogger(__name__)


class NativeBrowserSkill:
    """OpenClaw skill for native browser control via multi-channel router."""

    def __init__(self, config_path: str = "channels.json", debug: bool = False):
        """
        Initialize the skill.

        Args:
            config_path: Path to channels.json configuration
            debug: Enable debug logging
        """
        self.debug = debug
        self.router = ChannelRouter(config_path=config_path, debug=debug)
        logger.info("NativeBrowserSkill initialized")

    def load(self, url: str) -> None:
        """
        Load a URL in the browser.

        Args:
            url: URL to load (http/https)

        Example:
            skill.load('https://example.com')
        """
        self.router.execute("load_url", [url])

    def execute_js(self, code: str) -> Any:
        """
        Execute JavaScript and return result.

        Args:
            code: JavaScript code to execute

        Returns:
            Result from JS evaluation

        Example:
            title = skill.execute_js('document.title')
        """
        return self.router.execute("execute_js", [code])

    def get_dom(self, selector: str) -> str:
        """
        Get HTML of a DOM element.

        Args:
            selector: CSS selector

        Returns:
            Inner HTML of element

        Example:
            html = skill.get_dom('h1')
        """
        return self.router.execute("get_dom", [selector])

    def screenshot(self) -> bytes:
        """
        Capture page screenshot (PNG).

        Returns:
            PNG image bytes

        Example:
            png = skill.screenshot()
        """
        return self.router.execute("screenshot")

    def get_title(self) -> str:
        """
        Get page title.

        Returns:
            Page title text

        Example:
            title = skill.get_title()
        """
        return self.router.execute("get_title")

    def get_url(self) -> str:
        """
        Get current URL.

        Returns:
            Current page URL

        Example:
            url = skill.get_url()
        """
        return self.router.execute("get_url")

    def is_alive(self) -> bool:
        """
        Check if browser is alive.

        Returns:
            True if browser window exists

        Example:
            if skill.is_alive():
                print("Browser is running")
        """
        return self.router.execute("is_alive")

    def close(self) -> None:
        """
        Close the browser.

        Example:
            skill.close()
        """
        self.router.close()

    # Convenience methods for common tasks

    def click(self, selector: str) -> None:
        """Click an element by CSS selector."""
        js_code = f"""
        (function() {{
            const el = document.querySelector('{selector}');
            if (el) el.click();
        }})()
        """
        self.execute_js(js_code)

    def type_text(self, selector: str, text: str) -> None:
        """Type text into an input element."""
        # Escape quotes in text
        escaped_text = text.replace("'", "\\'")
        js_code = f"""
        (function() {{
            const el = document.querySelector('{selector}');
            if (el) {{
                el.focus();
                el.value = '{escaped_text}';
                el.dispatchEvent(new Event('input', {{ bubbles: true }}));
            }}
        }})()
        """
        self.execute_js(js_code)

    def wait_for_element(self, selector: str, timeout: int = 10) -> bool:
        """Wait for an element to appear."""
        js_code = f"""
        (function() {{
            return new Promise((resolve) => {{
                const startTime = Date.now();
                const checkInterval = setInterval(() => {{
                    const el = document.querySelector('{selector}');
                    if (el || Date.now() - startTime > {timeout * 1000}) {{
                        clearInterval(checkInterval);
                        resolve(!!el);
                    }}
                }}, 100);
            }});
        }})()
        """
        return self.execute_js(js_code)

    def scroll_to_bottom(self) -> None:
        """Scroll to page bottom."""
        js_code = "window.scrollTo(0, document.body.scrollHeight)"
        self.execute_js(js_code)

    def set_cookie(self, name: str, value: str) -> None:
        """Set a cookie."""
        escaped_value = value.replace("'", "\\'")
        js_code = f"document.cookie = '{name}={escaped_value}'"
        self.execute_js(js_code)

    def get_cookies(self) -> str:
        """Get all cookies."""
        return self.execute_js("document.cookie")
