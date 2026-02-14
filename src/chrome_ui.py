"""Browser toolbar UI — tab bar + URL bar (no content area).

This HTML is loaded in a small frameless always-on-top toolbar window.
Content windows are separate native pywebview windows managed by the worker.
The toolbar communicates with the worker via pywebview's js_api (Api class).
Python updates the toolbar via evaluate_js() calls to updateTabs/updateUrl.
"""

CHROME_HTML = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>OpenClaw</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body { height: 100%; overflow: hidden; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 13px; background: #dee1e6; }

body { display: flex; flex-direction: column; }

/* ---- Tab bar ---- */
#tab-bar {
  display: flex; align-items: flex-end; height: 36px; padding: 4px 8px 0;
  background: #dee1e6; flex-shrink: 0; user-select: none; -webkit-user-select: none;
  -webkit-app-region: drag;
}
#tabs-container {
  display: flex; align-items: flex-end; flex: 1; overflow-x: auto; overflow-y: hidden;
}
#tabs-container::-webkit-scrollbar { display: none; }
.tab {
  display: flex; align-items: center; height: 30px; max-width: 240px; min-width: 60px;
  padding: 0 8px; margin-right: 1px; border-radius: 8px 8px 0 0;
  background: #c8ccd3; color: #5f6368; cursor: pointer; flex-shrink: 0;
  -webkit-app-region: no-drag; transition: background 0.1s;
}
.tab:hover { background: #d5d8dd; }
.tab.active { background: #ffffff; color: #202124; }
.tab-title { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 12px; }
.tab-close {
  width: 16px; height: 16px; margin-left: 4px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center; font-size: 14px;
  color: #5f6368; flex-shrink: 0;
}
.tab-close:hover { background: rgba(0,0,0,0.1); color: #202124; }
#new-tab-btn {
  width: 28px; height: 28px; display: flex; align-items: center; justify-content: center;
  border-radius: 50%; cursor: pointer; font-size: 18px; color: #5f6368;
  -webkit-app-region: no-drag; flex-shrink: 0; margin-left: 2px;
}
#new-tab-btn:hover { background: rgba(0,0,0,0.08); }

/* ---- URL bar ---- */
#url-bar {
  display: flex; align-items: center; height: 36px; padding: 4px 8px;
  background: #ffffff; flex-shrink: 0;
}
.nav-btn {
  width: 28px; height: 28px; display: flex; align-items: center; justify-content: center;
  border-radius: 50%; cursor: pointer; font-size: 16px; color: #5f6368;
  flex-shrink: 0; user-select: none; -webkit-user-select: none;
}
.nav-btn:hover { background: rgba(0,0,0,0.06); }
#url-input {
  flex: 1; height: 28px; margin: 0 6px; padding: 0 10px;
  border: none; border-radius: 14px; background: #f1f3f4; color: #202124;
  font-size: 13px; outline: none;
}
#url-input:focus { background: #fff; box-shadow: 0 0 0 2px #a8c7fa; }
</style>
</head>
<body>

<div id="tab-bar">
  <div id="tabs-container"></div>
  <div id="new-tab-btn" onclick="_doNewTab()" title="New Tab">+</div>
</div>

<div id="url-bar">
  <div class="nav-btn" id="btn-back" onclick="_doBack()" title="Back">&#9664;</div>
  <div class="nav-btn" id="btn-fwd" onclick="_doForward()" title="Forward">&#9654;</div>
  <div class="nav-btn" id="btn-reload" onclick="_doReload()" title="Reload">&#8635;</div>
  <input type="text" id="url-input" placeholder="Search or enter URL" spellcheck="false">
</div>

<script>
// ---- State (updated from Python via updateTabs/updateUrl) ----
var _tabs = [];    // [{id, title, active}, ...]
var _currentUrl = '';

// ---- Render ----
function _renderTabs() {
  var c = document.getElementById('tabs-container');
  c.innerHTML = '';
  for (var i = 0; i < _tabs.length; i++) {
    var t = _tabs[i];
    var div = document.createElement('div');
    div.className = 'tab' + (t.active ? ' active' : '');
    div.setAttribute('data-id', t.id);

    var title = document.createElement('span');
    title.className = 'tab-title';
    title.textContent = t.title || 'New Tab';
    div.appendChild(title);

    if (_tabs.length > 1) {
      var close = document.createElement('span');
      close.className = 'tab-close';
      close.textContent = '\\u00d7';
      close.setAttribute('data-id', t.id);
      close.onclick = function(e) { e.stopPropagation(); _doCloseTab(parseInt(this.getAttribute('data-id'))); };
      div.appendChild(close);
    }

    div.onclick = (function(id) { return function() { _doSwitchTab(id); }; })(t.id);
    c.appendChild(div);
  }
}

// ---- Python calls these to update toolbar state ----
function updateTabs(tabsJson) {
  _tabs = (typeof tabsJson === 'string') ? JSON.parse(tabsJson) : tabsJson;
  _renderTabs();
}

function updateUrl(url) {
  _currentUrl = url || '';
  document.getElementById('url-input').value = _currentUrl;
}

// ---- User actions call pywebview.api.* ----
function _doNewTab() {
  if (window.pywebview && window.pywebview.api) {
    window.pywebview.api.new_tab();
  }
}

function _doCloseTab(id) {
  if (window.pywebview && window.pywebview.api) {
    window.pywebview.api.close_tab(id);
  }
}

function _doSwitchTab(id) {
  if (window.pywebview && window.pywebview.api) {
    window.pywebview.api.switch_tab(id);
  }
}

function _doBack() {
  if (window.pywebview && window.pywebview.api) {
    window.pywebview.api.go_back();
  }
}

function _doForward() {
  if (window.pywebview && window.pywebview.api) {
    window.pywebview.api.go_forward();
  }
}

function _doReload() {
  if (window.pywebview && window.pywebview.api) {
    window.pywebview.api.reload_tab();
  }
}

// ---- URL bar ----
document.getElementById('url-input').addEventListener('keydown', function(e) {
  if (e.key === 'Enter') {
    var val = this.value.trim();
    if (!val) return;
    if (window.pywebview && window.pywebview.api) {
      window.pywebview.api.navigate(val);
    }
    this.blur();
  }
});

// ---- Keyboard shortcuts ----
document.addEventListener('keydown', function(e) {
  var isMeta = e.metaKey || e.ctrlKey;
  if (isMeta && e.key === 't') { e.preventDefault(); _doNewTab(); }
  if (isMeta && e.key === 'w') { e.preventDefault(); _doCloseTab(null); }
  if (isMeta && e.key === 'l') { e.preventDefault(); document.getElementById('url-input').focus(); document.getElementById('url-input').select(); }
});
</script>
</body>
</html>
"""
