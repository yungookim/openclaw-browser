"""Standalone browser process for pywebview.

This script runs as a subprocess. Its main thread hosts the Cocoa GUI event
loop via webview.start().  The parent process communicates with it over
stdin/stdout using newline-delimited JSON.

Protocol:
  Parent  -> Child  :  {"action": "evaluate_js", "code": "2+2"}
  Child   -> Parent :  {"success": true, "result": 4}
  Special messages   :  {"type": "ready"}  (child -> parent, on startup)
"""

import json
import sys
import time
import threading


def _read_commands(window, ready_event):
    """Read JSON commands from stdin and execute them on the pywebview window."""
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
            try:
                window.destroy()
            except Exception:
                pass
            return

        try:
            result = _handle(window, action, cmd)
            _send({"success": True, "result": result})
        except Exception as exc:
            _send({"success": False, "error": str(exc)})


def _handle(window, action, cmd):
    if action == "load_url":
        window.load_url(cmd["url"])
        return None

    if action == "load_html":
        window.load_html(cmd["html"])
        return None

    if action == "evaluate_js":
        return window.evaluate_js(cmd["code"])

    if action == "get_dom":
        selector = cmd["selector"]
        js = (
            "(function(){"
            f"var el=document.querySelector('{selector}');"
            "return el?el.innerHTML:null;"
            "})()"
        )
        return window.evaluate_js(js)

    if action == "is_alive":
        return True

    raise ValueError(f"Unknown action: {action}")


def _send(obj):
    """Write a JSON line to stdout (parent reads it)."""
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def main():
    title = "OpenClaw Browser"
    debug = "--debug" in sys.argv

    import webview

    window = webview.create_window(title, "about:blank", background_color="#FFFFFF")

    ready_event = threading.Event()

    def on_ready():
        # Wait for pywebview internal readiness
        for _ in range(100):
            if window.events._pywebviewready.is_set():
                break
            time.sleep(0.1)
        ready_event.set()

    def start_io():
        on_ready()
        _read_commands(window, ready_event)

    webview.start(func=start_io, debug=debug)


if __name__ == "__main__":
    main()
