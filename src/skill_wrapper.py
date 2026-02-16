"""OpenClaw Skill Wrapper for persistent browser automation.

This module provides a high-level, OpenClaw-friendly API for browser automation
with automatic session persistence and login helpers for common sites.
"""

import logging
import time
from typing import Any, Dict, Optional
from .browser_engine import NativeBrowser

logger = logging.getLogger(__name__)


class OpenClawBrowserSkill:
    """High-level browser skill for OpenClaw agents.

    Uses the singleton NativeBrowser — only one browser instance exists.
    Multiple calls to OpenClawBrowserSkill() reuse the same browser window.
    Use new_tab() to open additional pages.
    """

    def __init__(self, debug: bool = False):
        """
        Initialize OpenClaw browser skill.

        Args:
            debug: Enable debug logging

        Example:
            skill = OpenClawBrowserSkill()
            skill.load('https://perplexity.ai')
            result = skill.execute_js('document.title')
        """
        self.debug = debug
        self.browser: Optional[NativeBrowser] = None

        if debug:
            logging.basicConfig(level=logging.DEBUG)

        logger.info("OpenClawBrowserSkill initialized")

    def _ensure_browser(self):
        """Lazy initialization: start browser on first use (singleton)."""
        if self.browser is None or not self.browser.is_alive():
            logger.info("Auto-launching browser...")
            self.browser = NativeBrowser(debug=self.debug)
            logger.info("Browser ready")

    def load(self, url: str, wait: float = 2.0) -> None:
        """
        Load a URL in the browser.

        Args:
            url: URL to load (http/https)
            wait: Seconds to wait after loading (default 2.0)

        Example:
            skill.load('https://perplexity.ai')
        """
        self._ensure_browser()
        self.browser.load_url(url)

        if wait > 0:
            time.sleep(wait)

    def execute_js(self, code: str) -> Any:
        """
        Execute JavaScript and return result.

        Args:
            code: JavaScript code to execute

        Returns:
            Result from JS evaluation

        Example:
            title = skill.execute_js('document.title')
            links = skill.execute_js('Array.from(document.querySelectorAll("a")).map(a => a.href)')
        """
        self._ensure_browser()
        return self.browser.execute_js(code)

    def get_dom(self, selector: str = "body") -> str:
        """
        Get HTML of a DOM element.

        Args:
            selector: CSS selector (default: "body" for full page)

        Returns:
            Inner HTML of element

        Example:
            html = skill.get_dom('body')
            article = skill.get_dom('article')
        """
        self._ensure_browser()
        return self.browser.get_dom(selector)

    def snapshot(self) -> Dict[str, Any]:
        """
        Get full page snapshot (HTML + metadata).

        Returns:
            Dict with keys: html, title, url, readyState

        Example:
            snap = skill.snapshot()
            print(f"Title: {snap['title']}, URL: {snap['url']}")
        """
        self._ensure_browser()
        js_code = """
        (function() {
            return {
                html: document.documentElement.outerHTML,
                title: document.title,
                url: window.location.href,
                readyState: document.readyState
            };
        })()
        """
        return self.browser.execute_js(js_code)

    def screenshot(self) -> bytes:
        """
        Capture page screenshot (PNG).

        Returns:
            PNG image bytes

        Example:
            png = skill.screenshot()
            with open('screenshot.png', 'wb') as f:
                f.write(png)
        """
        self._ensure_browser()
        return self.browser.screenshot()

    def get_title(self) -> str:
        """
        Get page title.

        Returns:
            Page title text

        Example:
            title = skill.get_title()
        """
        self._ensure_browser()
        return self.browser.get_title()

    def get_url(self) -> str:
        """
        Get current URL.

        Returns:
            Current page URL

        Example:
            url = skill.get_url()
        """
        self._ensure_browser()
        return self.browser.get_url()

    def get_cookies(self) -> str:
        """
        Get all cookies.

        Returns:
            Cookie string

        Example:
            cookies = skill.get_cookies()
        """
        self._ensure_browser()
        return self.browser.execute_js("document.cookie")

    def set_cookie(self, name: str, value: str) -> None:
        """
        Set a cookie.

        Args:
            name: Cookie name
            value: Cookie value

        Example:
            skill.set_cookie('session', 'abc123')
        """
        self._ensure_browser()
        escaped_value = value.replace("'", "\\'")
        self.browser.execute_js(f"document.cookie = '{name}={escaped_value}'")

    def is_alive(self) -> bool:
        """
        Check if browser is alive.

        Returns:
            True if browser is running

        Example:
            if skill.is_alive():
                print("Browser is running")
        """
        return self.browser is not None and self.browser.is_alive()

    def close(self) -> None:
        """
        Close the browser and clean up resources.

        Example:
            skill.close()
        """
        if self.browser:
            self.browser.close()
            self.browser = None
            logger.info("Browser closed")

    # Convenience methods for common tasks

    def click(self, selector: str, wait: float = 1.0) -> None:
        """
        Click an element by CSS selector.

        Args:
            selector: CSS selector
            wait: Seconds to wait after clicking

        Example:
            skill.click('button.submit')
        """
        js_code = f"""
        (function() {{
            const el = document.querySelector('{selector}');
            if (el) el.click();
        }})()
        """
        self.execute_js(js_code)

        if wait > 0:
            time.sleep(wait)

    def type_text(self, selector: str, text: str, wait: float = 0.5) -> None:
        """
        Type text into an input element.

        Args:
            selector: CSS selector for input
            text: Text to type
            wait: Seconds to wait after typing

        Example:
            skill.type_text('input[name="query"]', 'Hello world')
        """
        escaped_text = text.replace("'", "\\'").replace('"', '\\"')
        js_code = f"""
        (function() {{
            const el = document.querySelector('{selector}');
            if (el) {{
                el.focus();
                el.value = '{escaped_text}';
                el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            }}
        }})()
        """
        self.execute_js(js_code)

        if wait > 0:
            time.sleep(wait)

    def wait_for_element(self, selector: str, timeout: int = 10) -> bool:
        """
        Wait for an element to appear.

        Args:
            selector: CSS selector
            timeout: Maximum seconds to wait

        Returns:
            True if element appeared, False if timeout

        Example:
            if skill.wait_for_element('.result'):
                print("Results loaded")
        """
        start_time = time.time()
        while time.time() - start_time < timeout:
            js_code = f"!!document.querySelector('{selector}')"
            if self.execute_js(js_code):
                return True
            time.sleep(0.5)
        return False

    def scroll_to_bottom(self, wait: float = 1.0) -> None:
        """
        Scroll to page bottom.

        Args:
            wait: Seconds to wait after scrolling

        Example:
            skill.scroll_to_bottom()
        """
        js_code = "window.scrollTo(0, document.body.scrollHeight)"
        self.execute_js(js_code)

        if wait > 0:
            time.sleep(wait)

    def scroll_to_element(self, selector: str, wait: float = 0.5) -> None:
        """
        Scroll to a specific element.

        Args:
            selector: CSS selector
            wait: Seconds to wait after scrolling

        Example:
            skill.scroll_to_element('#bottom-section')
        """
        js_code = f"""
        (function() {{
            const el = document.querySelector('{selector}');
            if (el) el.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
        }})()
        """
        self.execute_js(js_code)

        if wait > 0:
            time.sleep(wait)

    # Login helpers for common sites

    def login_perplexity(self, email: str, password: str) -> bool:
        """
        Login to Perplexity.ai

        Args:
            email: User email
            password: User password

        Returns:
            True if login successful

        Example:
            if skill.login_perplexity('user@example.com', 'password123'):
                print("Logged in to Perplexity")
        """
        try:
            logger.info("Logging into Perplexity...")

            # Load Perplexity
            self.load('https://perplexity.ai')
            time.sleep(2)

            # Click login button
            self.click('button[aria-label="Sign in"]', wait=1)

            # Fill in email
            self.type_text('input[type="email"]', email, wait=0.5)

            # Fill in password
            self.type_text('input[type="password"]', password, wait=0.5)

            # Submit
            self.click('button[type="submit"]', wait=3)

            # Verify login (check for user menu or profile element)
            logged_in = self.wait_for_element('[data-testid="user-menu"]', timeout=10)

            if logged_in:
                logger.info("Successfully logged in to Perplexity")
            else:
                logger.warning("Login may have failed (user menu not found)")

            return logged_in

        except Exception as e:
            logger.error(f"Perplexity login failed: {e}")
            return False

    def login_grok(self, username: str, password: str) -> bool:
        """
        Login to Grok (X.com/Twitter)

        Args:
            username: Twitter username or email
            password: Twitter password

        Returns:
            True if login successful

        Example:
            if skill.login_grok('username', 'password123'):
                print("Logged in to Grok")
        """
        try:
            logger.info("Logging into Grok (X.com)...")

            # Load Grok
            self.load('https://grok.x.com')
            time.sleep(2)

            # May redirect to X login
            if 'x.com/login' in self.get_url() or 'twitter.com/login' in self.get_url():
                # Fill in username
                self.type_text('input[autocomplete="username"]', username, wait=0.5)

                # Click Next
                self.click('div[role="button"]:has-text("Next")', wait=1)

                # Fill in password
                self.type_text('input[name="password"]', password, wait=0.5)

                # Click Login
                self.click('div[role="button"]:has-text("Log in")', wait=3)

            # Verify login
            logged_in = self.wait_for_element('[data-testid="grok-chat"]', timeout=10)

            if logged_in:
                logger.info("Successfully logged in to Grok")
            else:
                logger.warning("Login may have failed")

            return logged_in

        except Exception as e:
            logger.error(f"Grok login failed: {e}")
            return False

    def login_claude(self, email: str, password: str) -> bool:
        """
        Login to Claude.ai

        Args:
            email: User email
            password: User password

        Returns:
            True if login successful

        Example:
            if skill.login_claude('user@example.com', 'password123'):
                print("Logged in to Claude")
        """
        try:
            logger.info("Logging into Claude...")

            # Load Claude
            self.load('https://claude.ai')
            time.sleep(2)

            # Click login/Continue with Email
            self.click('button:has-text("Continue with Email")', wait=1)

            # Fill in email
            self.type_text('input[type="email"]', email, wait=0.5)

            # Click Continue
            self.click('button[type="submit"]', wait=2)

            # Fill in password
            self.type_text('input[type="password"]', password, wait=0.5)

            # Submit
            self.click('button[type="submit"]', wait=3)

            # Verify login
            logged_in = self.wait_for_element('[data-testid="chat-input"]', timeout=10)

            if logged_in:
                logger.info("Successfully logged in to Claude")
            else:
                logger.warning("Login may have failed")

            return logged_in

        except Exception as e:
            logger.error(f"Claude login failed: {e}")
            return False

    def login_chatgpt(self, email: str, password: str) -> bool:
        """
        Login to ChatGPT (OpenAI)

        Args:
            email: User email
            password: User password

        Returns:
            True if login successful

        Example:
            if skill.login_chatgpt('user@example.com', 'password123'):
                print("Logged in to ChatGPT")
        """
        try:
            logger.info("Logging into ChatGPT...")

            # Load ChatGPT
            self.load('https://chat.openai.com')
            time.sleep(2)

            # Click login
            self.click('button:has-text("Log in")', wait=1)

            # Fill in email
            self.type_text('input[name="username"]', email, wait=0.5)

            # Click Continue
            self.click('button[type="submit"]', wait=1)

            # Fill in password
            self.type_text('input[type="password"]', password, wait=0.5)

            # Submit
            self.click('button[type="submit"]', wait=3)

            # Verify login
            logged_in = self.wait_for_element('textarea[placeholder*="Message"]', timeout=10)

            if logged_in:
                logger.info("Successfully logged in to ChatGPT")
            else:
                logger.warning("Login may have failed")

            return logged_in

        except Exception as e:
            logger.error(f"ChatGPT login failed: {e}")
            return False

    def __enter__(self):
        """Context manager support."""
        self._ensure_browser()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager cleanup."""
        self.close()
        return False

    def __del__(self):
        """Destructor: ensure browser is closed."""
        try:
            self.close()
        except Exception:
            pass


# Convenience alias
BrowserSkill = OpenClawBrowserSkill
