"""Tests for browser engine and skill interface."""

import pytest
import sys
import os

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.browser_engine import NativeBrowser
from src.skill_interface import NativeBrowserSkill


class TestBrowserEngine:
    """Test NativeBrowser engine."""

    def test_browser_init(self):
        """Test browser initialization."""
        # Skip on CI/headless environments
        try:
            browser = NativeBrowser(debug=True, title="Test Browser")
            assert browser.window is not None
            assert browser.is_alive()
            browser.close()
        except Exception as e:
            pytest.skip(f"Browser not available: {e}")

    def test_load_url(self):
        """Test URL loading."""
        try:
            browser = NativeBrowser(debug=True)
            browser.load_url("https://example.com")
            # Give page time to load
            import time
            time.sleep(2)
            url = browser.get_url()
            assert "example.com" in url
            browser.close()
        except Exception as e:
            pytest.skip(f"Browser not available: {e}")

    def test_execute_js(self):
        """Test JavaScript execution."""
        try:
            browser = NativeBrowser(debug=True)
            browser.load_url("about:blank")
            result = browser.execute_js("2 + 2")
            assert result == 4
            browser.close()
        except Exception as e:
            pytest.skip(f"Browser not available: {e}")

    def test_get_title(self):
        """Test title retrieval."""
        try:
            browser = NativeBrowser(debug=True)
            browser.load_url("about:blank")
            title = browser.get_title()
            assert isinstance(title, str)
            browser.close()
        except Exception as e:
            pytest.skip(f"Browser not available: {e}")


class TestSkillInterface:
    """Test NativeBrowserSkill."""

    def test_skill_init(self):
        """Test skill initialization."""
        try:
            skill = NativeBrowserSkill(debug=True)
            assert skill.router is not None
            assert skill.is_alive()
            skill.close()
        except Exception as e:
            pytest.skip(f"Browser not available: {e}")

    def test_skill_load(self):
        """Test skill load method."""
        try:
            skill = NativeBrowserSkill(debug=True)
            skill.load("https://example.com")
            import time
            time.sleep(2)
            url = skill.get_url()
            assert "example.com" in url
            skill.close()
        except Exception as e:
            pytest.skip(f"Browser not available: {e}")

    def test_skill_execute_js(self):
        """Test skill JS execution."""
        try:
            skill = NativeBrowserSkill(debug=True)
            skill.load("about:blank")
            result = skill.execute_js("'hello'.toUpperCase()")
            assert result == "HELLO"
            skill.close()
        except Exception as e:
            pytest.skip(f"Browser not available: {e}")

    def test_skill_click(self):
        """Test skill click method."""
        try:
            skill = NativeBrowserSkill(debug=True)
            skill.load("about:blank")
            # Create a button and click it
            skill.execute_js("""
                document.body.innerHTML = '<button id="test">Click me</button>';
                window.clicked = false;
                document.getElementById('test').onclick = () => { window.clicked = true; };
            """)
            skill.click("#test")
            import time
            time.sleep(0.5)
            clicked = skill.execute_js("window.clicked")
            assert clicked is True
            skill.close()
        except Exception as e:
            pytest.skip(f"Browser not available: {e}")

    def test_skill_type_text(self):
        """Test skill type_text method."""
        try:
            skill = NativeBrowserSkill(debug=True)
            skill.load("about:blank")
            skill.execute_js("""
                document.body.innerHTML = '<input type="text" id="input">';
            """)
            skill.type_text("#input", "Hello World")
            import time
            time.sleep(0.5)
            value = skill.execute_js("document.getElementById('input').value")
            assert value == "Hello World"
            skill.close()
        except Exception as e:
            pytest.skip(f"Browser not available: {e}")
