# OpenClaw Native Browser

Openclaw's browser relay/tool breaks often. Here is my attempt to fix that.

A real native browser (WKWebView) for OpenClaw agents. Opens a visible window with tab management, URL bar, and login helpers — every website works, including Perplexity, Grok, Claude, and ChatGPT.

## Install Prompt

Copy-paste this entire block to your OpenClaw agent to auto-install:

````python
Install the OpenClaw native browser skill:

1. Clone the repo:
```bash
git clone https://github.com/yungookim/openclaw-browser.git ~/clawd/openclaw-browser
```

2. Install the only dependency:
```bash
git clone https://github.com/yungookim/openclaw-browser.git
cd openclaw-browser
pip install -e .
```

## OpenClaw Gateway Configuration

By default, the OpenClaw gateway uses the **Brave Search API** for its built-in `web_search` tool. This requires a paid API key and is **not needed** when using openclaw-browser, which can search the web and interact with web apps directly through a native browser.

To avoid `missing_brave_api_key` errors and ensure OpenClaw always routes web tasks through openclaw-browser, **disable the built-in web tools** in your gateway config:

### Disable Built-in Web Search

Edit `~/.openclaw/openclaw.json` and set the `tools.web` section to:

```json
{
  "tools": {
    "web": {
      "search": {
        "enabled": false
      },
      "fetch": {
        "enabled": false
      }
    }
  }
}
```

Or run:

```bash
openclaw configure --section tools
```

and disable both `web.search` and `web.fetch`.

### Why Disable It?

| | Built-in web tools (Brave API) | openclaw-browser |
|---|---|---|
| **Requires API key** | Yes (Brave Search, paid) | No |
| **Can interact with web apps** | No (search only) | Yes (click, type, login, scrape) |
| **Authenticated sessions** | No | Yes (persistent cookies, multi-site) |
| **JavaScript execution** | No | Yes |
| **Screenshot capture** | No | Yes |

With the built-in web tools disabled, OpenClaw agents will use openclaw-browser for all web interactions — searching, browsing, and interacting with authenticated web apps like Perplexity, Claude, ChatGPT, and Grok.

## Quick Start

### Python Usage

```python
from src.skill_interface import NativeBrowserSkill

skill = NativeBrowserSkill()
skill.load('https://example.com')
result = skill.execute_js('document.title')
print(result)  # → "Example Domain"
```

3. Verify installation:
```bash
python -c "import sys; sys.path.insert(0, '/Users/$USER/clawd/openclaw-browser'); from src import OpenClawBrowserSkill, __version__; print(f'openclaw-browser v{__version__} ready')"
```

4. Usage — add this to your toolbox:
```python
import sys
sys.path.insert(0, '/Users/<username>/clawd/openclaw-browser')
from src import OpenClawBrowserSkill

skill = OpenClawBrowserSkill()

# Load any website (native WKWebView — all sites work)
skill.load('https://perplexity.ai')

# Read page content
title = skill.get_title()
html = skill.get_dom('body')

# Execute JavaScript
result = skill.execute_js('document.title')

# Interact with page
skill.click('button.submit')
skill.type_text('input[name="query"]', 'Hello world')

# Tab management
tab_id = skill.browser.new_tab('https://example.com')
skill.browser.switch_tab(tab_id)
skill.browser.close_tab(tab_id)

# Close when done
skill.close()
```

Remember: The browser is a singleton — calling OpenClawBrowserSkill() again reuses the same window. Use new_tab() for additional pages.
````

## What It Does

- **Native WKWebView** — real macOS browser engine, every website works (no headless quirks)
- **Two-window architecture** — frameless toolbar (tab bar + URL bar) + native content windows per tab
- **Singleton browser** — one instance, reused across calls, with tab management
- **Login helpers** — built-in flows for Perplexity, Grok, Claude, ChatGPT
- **Subprocess isolation** — browser runs in a child process so it never blocks your agent

## Architecture

```
OpenClaw Agent
    │
    ▼
OpenClawBrowserSkill  (skill_wrapper.py)
    │  - lazy init, login helpers, convenience methods
    ▼
NativeBrowser  (browser_engine.py, singleton)
    │  - IPC over stdin/stdout JSON
    ▼
Child Process  (pywebview main thread)
    ├── Toolbar Window  (frameless, always-on-top, chrome_ui.py)
    │     Tab bar │ URL bar │ nav buttons
    └── Content Windows  (one native WKWebView per tab)
          load_url() │ execute_js() │ get_dom()
```

## API Reference

| Method | Description |
|--------|-------------|
| `skill.load(url, wait=2.0)` | Load URL in active tab |
| `skill.execute_js(code)` | Run JavaScript, return result |
| `skill.get_dom(selector)` | Get innerHTML of element |
| `skill.get_title()` | Page title |
| `skill.get_url()` | Current URL |
| `skill.snapshot()` | Full page HTML + metadata dict |
| `skill.click(selector, wait=1.0)` | Click element |
| `skill.type_text(selector, text)` | Type into input |
| `skill.wait_for_element(selector, timeout=10)` | Wait for element to appear |
| `skill.scroll_to_bottom()` | Scroll to page bottom |
| `skill.scroll_to_element(selector)` | Scroll element into view |
| `skill.get_cookies()` / `skill.set_cookie(name, value)` | Cookie access |
| `skill.login_perplexity(email, pw)` | Login to Perplexity.ai |
| `skill.login_grok(user, pw)` | Login to Grok (X.com) |
| `skill.login_claude(email, pw)` | Login to Claude.ai |
| `skill.login_chatgpt(email, pw)` | Login to ChatGPT |
| `skill.browser.new_tab(url)` | Open new tab |
| `skill.browser.switch_tab(id)` | Switch to tab |
| `skill.browser.close_tab(id)` | Close tab |
| `skill.browser.get_tabs()` | List all tabs |
| `skill.close()` | Close browser |

## Manual Install (for developers)

```bash
git clone https://github.com/yungookim/openclaw-browser.git
cd openclaw-browser
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

Run the browser standalone:

```bash
python -m src                          # blank window
python -m src https://example.com      # open URL
python -m src --debug                  # with WebKit inspector
```

## Testing

```bash
# GUI test suite (9 tests, needs display)
python test_gui_browser.py

# pytest suite
pytest tests/ -v
```

## Requirements

- macOS 10.14+ (Mojave or later)
- Python 3.12+
- `pywebview >= 5.1` (the only dependency)

## License

MIT — see [LICENSE](LICENSE).
