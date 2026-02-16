#!/usr/bin/env python3
"""GUI browser test — verifies visible window, tabs, URL bar, JS execution.

Works offline (no network required). Uses load_html() to inject content
into iframe-based tabs.

Run:
    cd /private/tmp/openclaw-browser
    source .venv/bin/activate
    python test_gui_browser.py
"""

import sys
import os
import time

# Ensure src is importable
sys.path.insert(0, os.path.dirname(__file__))

TEST_HTML = """\
<!DOCTYPE html>
<html>
<head><title>OpenClaw Test Page</title></head>
<body>
  <h1>Hello from OpenClaw</h1>
  <p id="content">This is test content.</p>
</body>
</html>
"""


def main():
    results = []

    def report(name, passed, detail=""):
        status = "\u2713 PASS" if passed else "\u2717 FAIL"
        msg = f"  {status}: {name}"
        if detail:
            msg += f" \u2014 {detail}"
        print(msg, flush=True)
        results.append(passed)

    print("=" * 60, flush=True)
    print("OpenClaw GUI Browser Test (v0.4.0 — Two-Window Architecture)", flush=True)
    print("=" * 60, flush=True)

    # ---- 1. Import ----
    print("\n[1/9] Importing...", flush=True)
    try:
        from src.browser_engine import NativeBrowser
        report("Import NativeBrowser", True)
    except Exception as e:
        report("Import NativeBrowser", False, str(e))
        print("\nCannot continue without imports.")
        sys.exit(1)

    # ---- 2. Create browser (visible window should appear) ----
    print("\n[2/9] Creating browser (window should appear)...", flush=True)
    browser = None
    try:
        browser = NativeBrowser(debug=True)
        alive = browser.is_alive()
        report("Create browser", alive, f"PID: {browser._proc.pid}")
    except Exception as e:
        report("Create browser", False, str(e))
        print("\nCannot continue without browser.")
        sys.exit(1)

    # ---- 3. Load HTML via load_html() ----
    print("\n[3/9] Loading test HTML via load_html()...", flush=True)
    try:
        browser.load_html(TEST_HTML)
        time.sleep(2)  # let content window settle
        title = browser.get_title()
        report("Load HTML", title == "OpenClaw Test Page", f"Title: '{title}'")
    except Exception as e:
        report("Load HTML", False, str(e))

    # ---- 4. Execute JavaScript in tab ----
    print("\n[4/9] Executing JavaScript in tab...", flush=True)
    try:
        result = browser.execute_js("2 + 2")
        report("Execute JS", result == 4, f"2+2 = {result}")
    except Exception as e:
        report("Execute JS", False, str(e))

    # ---- 5. Get DOM content from tab ----
    print("\n[5/9] Getting DOM content from tab...", flush=True)
    try:
        dom = browser.get_dom("body")
        length = len(dom)
        has_content = "Hello from OpenClaw" in dom
        preview = dom[:100].replace("\n", " ").strip()
        report("Get DOM", has_content, f"{length} chars \u2014 {preview}...")
    except Exception as e:
        report("Get DOM", False, str(e))

    # ---- 6. Create new tab ----
    print("\n[6/9] Creating new tab...", flush=True)
    try:
        new_id = browser.new_tab()
        time.sleep(1)  # multi-window coordination
        tabs = browser.get_tabs()
        report("New tab", len(tabs) == 2, f"Tab count: {len(tabs)}, new ID: {new_id}")
    except Exception as e:
        report("New tab", False, str(e))

    # ---- 7. Switch tab ----
    print("\n[7/9] Switching back to first tab...", flush=True)
    try:
        browser.switch_tab(1)
        time.sleep(1)  # multi-window coordination
        tabs = browser.get_tabs()
        active = [t for t in tabs if t.get("active")]
        active_id = active[0]["id"] if active else None
        report("Switch tab", active_id == 1, f"Active tab ID: {active_id}")
    except Exception as e:
        report("Switch tab", False, str(e))

    # ---- 8. Close tab ----
    print("\n[8/9] Closing second tab...", flush=True)
    try:
        browser.close_tab(new_id)
        time.sleep(1)  # multi-window coordination
        tabs = browser.get_tabs()
        report("Close tab", len(tabs) == 1, f"Tab count: {len(tabs)}")
    except Exception as e:
        report("Close tab", False, str(e))

    # ---- 9. Close browser ----
    print("\n[9/9] Closing browser...", flush=True)
    try:
        browser.close()
        time.sleep(1)
        alive = browser.is_alive()
        report("Close browser", not alive,
               "Process terminated" if not alive else "Still running!")
    except Exception as e:
        report("Close browser", False, str(e))

    # ---- Summary ----
    passed = sum(results)
    total = len(results)
    print("\n" + "=" * 60, flush=True)
    print(f"Results: {passed}/{total} passed", flush=True)
    if passed == total:
        print("All tests passed!")
    else:
        print(f"{total - passed} test(s) failed.")
    print("=" * 60, flush=True)

    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
