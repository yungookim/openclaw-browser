"""OpenClaw Native Browser — persistent GUI browser via pywebview/WKWebView."""

__version__ = "0.4.0"
__author__ = "Dave Yungoo Kim"
__license__ = "MIT"

from .browser_engine import NativeBrowser
from .skill_wrapper import OpenClawBrowserSkill, BrowserSkill

__all__ = ["NativeBrowser", "OpenClawBrowserSkill", "BrowserSkill"]
