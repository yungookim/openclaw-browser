"""Launch the OpenClaw browser.

Usage:
    python -m src
    python -m src https://example.com
"""

import sys
import time

from .browser_engine import NativeBrowser


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    url = args[0] if args else None
    debug = "--debug" in sys.argv
    browser = NativeBrowser(title="OpenClaw Browser", debug=debug)

    if url:
        browser.load_url(url)

    print("OpenClaw Browser is open. Close the window to exit.")

    while browser.is_alive():
        time.sleep(0.5)

    print("Browser closed.")


if __name__ == "__main__":
    main()
