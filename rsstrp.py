#!/usr/bin/env python3
"""
RSSTRP Browser - Full Web & Markdown Browser for the GitHub Internet
Usage: python rsstrp-v4.py
       (opens a single unified browser window)

Maps rsstrp://<site>.tar.go/<file> to raw GitHub content.
Supports full HTML5, CSS3, JavaScript, online CDNs, and Markdown.
"""

import os
import json
import html
import threading
import urllib.request
import urllib.parse
import webbrowser
import markdown
import webview

# ── Config ─────────────────────────────────────────────────────────

CONFIG_DIR = os.path.expanduser("~/.rsstrp")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
RAW_BASE = "https://raw.githubusercontent.com/{user}/{repo}/{branch}/sites/{site}/"

os.makedirs(CONFIG_DIR, exist_ok=True)

def load_config():
    if not os.path.exists(CONFIG_FILE):
        default = {"default_node": None, "nodes": {}, "bookmarks": [], "history": []}
        save_config(default)
        return default
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_config(config):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)

# ── Fetching & Routing ──────────────────────────────────────────────

def parse_rsstrp(url):
    url = url.strip()
    if url.startswith("rsstrp://"):
        url = url[9:]
    parts = url.split("/", 1)
    site_part = parts[0]
    page = parts[1].strip("/") if len(parts) > 1 and parts[1].strip("/") else ""
    if not site_part.endswith(".tar.go"):
        site_part += ".tar.go"
    return site_part, page

def fetch_raw(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "RSSTRP-Browser/3.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8", errors="replace"), resp.status
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, 404
        return f"HTTP Error {e.code}: {e.reason}", e.code
    except Exception as e:
        return f"Error: {e}", 0

def resolve_github_page(base_url, page):
    """
    Fetches exact filenames without blindly appending .md.
    - Root site (no page): tries index.html, then index.md.
    - Explicit filename with extension (e.g. page.html, readme.md, script.js): fetches exact file.
    - Extensionless path: tries exact filename first, then .html, then .md.
    """
    if not page:
        candidates = ["index.html", "index.md"]
    elif "." in os.path.basename(page):
        candidates = [page]
    else:
        candidates = [page, f"{page}.html", f"{page}.md"]

    last_status = 404
    last_err = None

    for candidate in candidates:
        target_url = base_url + candidate
        content, status = fetch_raw(target_url)
        if status == 200 and content is not None:
            return content, 200, candidate, target_url
        last_status = status
        last_err = content

    return last_err, last_status, candidates[0], base_url + candidates[0]

# ── Markdown & HTML Styling ─────────────────────────────────────────

GITHUB_DARK_CSS = """
<style>
    body {
        background-color: #0d1117;
        color: #c9d1d9;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
        font-size: 15px;
        line-height: 1.6;
        padding: 28px 40px;
        margin: 0 auto;
        max-width: 960px;
    }
    h1, h2, h3, h4 {
        margin-top: 24px;
        margin-bottom: 12px;
        font-weight: 600;
        line-height: 1.25;
    }
    h1 { font-size: 2em; color: #58a6ff; border-bottom: 1px solid #30363d; padding-bottom: 8px; }
    h2 { font-size: 1.5em; color: #7ee787; border-bottom: 1px solid #21262d; padding-bottom: 6px; }
    h3 { font-size: 1.25em; color: #d2a8ff; }
    h4 { font-size: 1em; color: #79c0ff; }
    a { color: #58a6ff; text-decoration: none; }
    a:hover { text-decoration: underline; }
    code {
        font-family: Consolas, "Liberation Mono", Menlo, monospace;
        background-color: #161b22;
        color: #79c0ff;
        padding: 2px 6px;
        border-radius: 4px;
        font-size: 0.9em;
    }
    pre {
        background-color: #161b22;
        border: 1px solid #30363d;
        border-radius: 6px;
        padding: 14px;
        overflow-x: auto;
    }
    pre code {
        background-color: transparent;
        padding: 0;
        color: #c9d1d9;
    }
    blockquote {
        margin: 12px 0;
        padding: 4px 16px;
        color: #8b949e;
        border-left: 4px solid #30363d;
        background-color: #161b22;
    }
    ul, ol { padding-left: 24px; }
    li { margin: 4px 0; }
    hr { border: 0; border-top: 1px solid #30363d; margin: 20px 0; }
    table {
        border-collapse: collapse;
        width: 100%;
        margin: 16px 0;
    }
    th, td {
        border: 1px solid #30363d;
        padding: 8px 12px;
        text-align: left;
    }
    th { background-color: #161b22; color: #f0f6fc; }
    tr:nth-child(even) { background-color: #161b22; }
    img { max-width: 100%; border-radius: 6px; }
    .error-box {
        border: 1px solid #f85149;
        background-color: #161b22;
        padding: 24px;
        border-radius: 8px;
        color: #f85149;
        margin-top: 20px;
    }
    .error-box h2 {
        color: #f85149;
        border-bottom: 1px solid #30363d;
        margin-top: 0;
    }
</style>
"""

# Injected into rendered pages so relative & rsstrp:// links navigate inside the browser
LINK_INTERCEPTOR_JS = """
<script>
document.addEventListener('click', function(e) {
    const anchor = e.target.closest('a');
    if (!anchor) return;
    const href = anchor.getAttribute('href');
    if (!href || href.startsWith('#') || href.startsWith('javascript:')) return;

    e.preventDefault();
    if (window.parent && window.parent !== window) {
        window.parent.postMessage({ type: 'rsstrp-link', href: href }, '*');
    }
}, true);
</script>
"""

# ── Unified Browser Shell UI (HTML/CSS/JS) ──────────────────────────

SHELL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>RSSTRP Browser</title>
<style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body, html {
        height: 100%;
        width: 100%;
        background: #0d1117;
        color: #c9d1d9;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
        display: flex;
        flex-direction: column;
        overflow: hidden;
    }
    #toolbar {
        height: 46px;
        background: #161b22;
        border-bottom: 1px solid #30363d;
        display: flex;
        align-items: center;
        padding: 0 10px;
        gap: 6px;
        flex-shrink: 0;
    }
    .btn {
        background: #21262d;
        color: #c9d1d9;
        border: 1px solid #30363d;
        border-radius: 6px;
        height: 32px;
        padding: 0 11px;
        font-size: 13px;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .btn:hover { background: #30363d; }
    .btn-go {
        background: #238636;
        border-color: #2ea043;
        color: #ffffff;
        font-weight: 600;
        padding: 0 16px;
    }
    .btn-go:hover { background: #2ea043; }
    #addr {
        flex: 1;
        height: 32px;
        background: #0d1117;
        color: #c9d1d9;
        border: 1px solid #30363d;
        border-radius: 6px;
        padding: 0 12px;
        font-family: Consolas, "Liberation Mono", Menlo, monospace;
        font-size: 13px;
        outline: none;
    }
    #addr:focus { border-color: #58a6ff; }
    #viewport {
        flex: 1;
        width: 100%;
        border: none;
        background: #0d1117;
    }
    #statusbar {
        height: 24px;
        background: #010409;
        border-top: 1px solid #21262d;
        color: #8b949e;
        font-family: Consolas, monospace;
        font-size: 11px;
        display: flex;
        align-items: center;
        padding: 0 12px;
        flex-shrink: 0;
    }
    /* Dropdown Menu */
    #menu-dropdown {
        position: absolute;
        top: 44px;
        right: 10px;
        background: #161b22;
        border: 1px solid #30363d;
        border-radius: 8px;
        width: 200px;
        box-shadow: 0 8px 24px rgba(0,0,0,0.6);
        display: none;
        flex-direction: column;
        padding: 6px 0;
        z-index: 1000;
    }
    #menu-dropdown.open { display: flex; }
    .menu-item {
        padding: 8px 14px;
        font-size: 13px;
        cursor: pointer;
        color: #c9d1d9;
    }
    .menu-item:hover { background: #238636; color: #fff; }
    .menu-sep { height: 1px; background: #30363d; margin: 4px 0; }

    /* Modal Overlay */
    #modal-overlay {
        position: fixed;
        inset: 0;
        background: rgba(1, 4, 9, 0.75);
        display: none;
        align-items: center;
        justify-content: center;
        z-index: 2000;
    }
    #modal-overlay.open { display: flex; }
    #modal-box {
        background: #161b22;
        border: 1px solid #30363d;
        border-radius: 10px;
        width: 420px;
        max-width: 92vw;
        padding: 20px;
        box-shadow: 0 12px 32px rgba(0,0,0,0.7);
    }
    #modal-title { font-size: 16px; font-weight: 600; margin-bottom: 14px; color: #f0f6fc; }
    .field { margin-bottom: 12px; }
    .field label { display: block; font-size: 12px; color: #8b949e; margin-bottom: 4px; }
    .field input {
        width: 100%;
        height: 32px;
        background: #0d1117;
        border: 1px solid #30363d;
        border-radius: 6px;
        color: #c9d1d9;
        padding: 0 10px;
        font-family: Consolas, monospace;
        font-size: 13px;
    }
    .modal-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 16px; }
    .list-item {
        padding: 8px 10px;
        border-bottom: 1px solid #21262d;
        font-family: Consolas, monospace;
        font-size: 12px;
        cursor: pointer;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .list-item:hover { background: #21262d; }
    .list-scroll { max-height: 260px; overflow-y: auto; border: 1px solid #30363d; border-radius: 6px; }
</style>
</head>
<body>
    <div id="toolbar">
        <button class="btn" onclick="pywebview.api.go_back()" title="Back">◀</button>
        <button class="btn" onclick="pywebview.api.go_home()" title="Home">🏠</button>
        <input id="addr" type="text" placeholder="rsstrp://welcome.tar.go" onkeydown="if(event.key==='Enter') go()">
        <button class="btn btn-go" onclick="go()">Go</button>
        <button class="btn" onclick="pywebview.api.bookmark_current()" title="Bookmark this page">★</button>
        <button class="btn" onclick="toggleMenu(event)" title="Menu">☰</button>
    </div>

    <div id="menu-dropdown">
        <div class="menu-item" onclick="openAddNodeModal()">➕ Add GitHub Node</div>
        <div class="menu-item" onclick="openNodesModal()">📁 Manage Nodes</div>
        <div class="menu-item" onclick="openBookmarksModal()">🔖 Bookmarks</div>
        <div class="menu-item" onclick="openHistoryModal()">🕐 History</div>
        <div class="menu-sep"></div>
        <div class="menu-item" onclick="openAboutModal()">ℹ️ About RSSTRP</div>
    </div>

    <iframe id="viewport" sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-modals"></iframe>

    <div id="statusbar">Ready</div>

    <div id="modal-overlay" onclick="if(event.target===this) closeModal()">
        <div id="modal-box">
            <div id="modal-title">Modal</div>
            <div id="modal-body"></div>
        </div>
    </div>

<script>
    function go() {
        const val = document.getElementById('addr').value.trim();
        if (val) pywebview.api.navigate(val);
    }

    function setAddress(url) {
        document.getElementById('addr').value = url;
    }

    function setStatus(msg) {
        document.getElementById('statusbar').textContent = msg;
    }

    function loadPageHtml(htmlContent) {
        const frame = document.getElementById('viewport');
        frame.srcdoc = htmlContent;
    }

    function toggleMenu(e) {
        e.stopPropagation();
        document.getElementById('menu-dropdown').classList.toggle('open');
    }

    document.addEventListener('click', () => {
        document.getElementById('menu-dropdown').classList.remove('open');
    });

    window.addEventListener('message', (event) => {
        if (event.data && event.data.type === 'rsstrp-link') {
            pywebview.api.handle_link(event.data.href);
        }
    });

    function openModal(title, bodyHtml) {
        document.getElementById('modal-title').textContent = title;
        document.getElementById('modal-body').innerHTML = bodyHtml;
        document.getElementById('modal-overlay').classList.add('open');
    }

    function closeModal() {
        document.getElementById('modal-overlay').classList.remove('open');
    }

    function openAddNodeModal() {
        openModal('Add GitHub Node', `
            <div class="field"><label>Node Name</label><input id="n-name" value="mynet"></div>
            <div class="field"><label>GitHub Username</label><input id="n-user" placeholder="octocat"></div>
            <div class="field"><label>Repository Name</label><input id="n-repo" placeholder="rsstrp-sites"></div>
            <div class="field"><label>Branch</label><input id="n-branch" value="main"></div>
            <div class="modal-actions">
                <button class="btn" onclick="closeModal()">Cancel</button>
                <button class="btn btn-go" onclick="submitNode()">Save & Connect</button>
            </div>
        `);
    }

    function submitNode() {
        const name = document.getElementById('n-name').value.trim();
        const user = document.getElementById('n-user').value.trim();
        const repo = document.getElementById('n-repo').value.trim();
        const branch = document.getElementById('n-branch').value.trim() || 'main';
        if (name && user && repo) {
            closeModal();
            pywebview.api.add_node(name, user, repo, branch);
        }
    }

    async function openNodesModal() {
        const data = await pywebview.api.get_state();
        const nodes = data.nodes || {};
        const defNode = data.default_node;
        const keys = Object.keys(nodes);
        if (!keys.length) {
            openModal('Nodes', '<p style="color:#8b949e;font-size:13px;">No nodes configured yet.</p><div class="modal-actions"><button class="btn btn-go" onclick="openAddNodeModal()">Add Node</button></div>');
            return;
        }
        let rows = keys.map(k => {
            const info = nodes[k];
            const active = k === defNode ? ' <span style="color:#7ee787;">(active)</span>' : '';
            return `<div class="list-item" onclick="pywebview.api.set_default_node('${k}'); closeModal();">
                <div><strong>${k}</strong>${active}<br><span style="color:#8b949e;">github.com/${info.user}/${info.repo} (${info.branch || 'main'})</span></div>
            </div>`;
        }).join('');
        openModal('Select Active Node', `<div class="list-scroll">${rows}</div><div class="modal-actions"><button class="btn" onclick="closeModal()">Close</button></div>`);
    }

    async function openBookmarksModal() {
        const data = await pywebview.api.get_state();
        const bms = data.bookmarks || [];
        if (!bms.length) {
            openModal('Bookmarks', '<p style="color:#8b949e;font-size:13px;">No bookmarks saved yet. Click ★ in the toolbar to bookmark a page.</p><div class="modal-actions"><button class="btn" onclick="closeModal()">Close</button></div>');
            return;
        }
        let rows = bms.map(b => `<div class="list-item" onclick="pywebview.api.navigate('${b}'); closeModal();">${b}</div>`).join('');
        openModal('Bookmarks', `<div class="list-scroll">${rows}</div><div class="modal-actions"><button class="btn" onclick="closeModal()">Close</button></div>`);
    }

    async function openHistoryModal() {
        const data = await pywebview.api.get_state();
        const hist = (data.history || []).slice(0, 25);
        if (!hist.length) {
            openModal('History', '<p style="color:#8b949e;font-size:13px;">No history yet.</p><div class="modal-actions"><button class="btn" onclick="closeModal()">Close</button></div>');
            return;
        }
        let rows = hist.map(h => `<div class="list-item" onclick="pywebview.api.navigate('${h}'); closeModal();">${h}</div>`).join('');
        openModal('History', `<div class="list-scroll">${rows}</div><div class="modal-actions"><button class="btn" onclick="closeModal()">Close</button></div>`);
    }

    function openAboutModal() {
        openModal('About RSSTRP Browser v3.0', `
            <p style="font-size:13px;line-height:1.6;color:#c9d1d9;">
                <strong>Remote Secure Send Transfer Receive Protocol</strong><br><br>
                Full HTML5, CSS3, JavaScript, CDN & Markdown browser powered by GitHub repositories.<br><br>
                Address format:<br>
                <code style="background:#0d1117;padding:3px 6px;border-radius:4px;">rsstrp://&lt;site&gt;.tar.go/&lt;file&gt;</code>
            </p>
            <div class="modal-actions"><button class="btn btn-go" onclick="closeModal()">OK</button></div>
        `);
    }

    window.addEventListener('pywebviewready', () => {
        pywebview.api.on_ready();
    });
</script>
</body>
</html>
"""

# ── Python Backend API ──────────────────────────────────────────────

class RSSTRPApi:
    def __init__(self):
        self.window = None
        self.config = load_config()
        self.current_site = ""
        self.current_page = ""
        self.back_stack = []

    def attach(self, window):
        self.window = window

    def js_call(self, code):
        if self.window:
            self.window.evaluate_js(code)

    def set_status(self, text):
        self.js_call(f"setStatus({json.dumps(text)})")

    def set_address(self, url):
        self.js_call(f"setAddress({json.dumps(url)})")

    def render_html_to_viewport(self, full_html):
        self.js_call(f"loadPageHtml({json.dumps(full_html)})")

    def on_ready(self):
        if not self.config.get("default_node"):
            self.js_call("openAddNodeModal()")
            self.render_error("No GitHub node configured yet. Add a node to start browsing.")
        else:
            self.navigate("welcome.tar.go")

    def get_state(self):
        return self.config

    def add_node(self, name, user, repo, branch="main"):
        self.config["nodes"][name] = {"user": user, "repo": repo, "branch": branch}
        self.config["default_node"] = name
        save_config(self.config)
        self.set_status(f"Node added: {name}")
        self.navigate("welcome.tar.go")

    def set_default_node(self, name):
        if name in self.config.get("nodes", {}):
            self.config["default_node"] = name
            save_config(self.config)
            self.set_status(f"Switched to node: {name}")
            self.navigate("welcome.tar.go")

    def bookmark_current(self):
        if not self.current_site:
            return
        url = f"rsstrp://{self.current_site}/{self.current_page}".rstrip("/")
        bms = self.config.setdefault("bookmarks", [])
        if url not in bms:
            bms.insert(0, url)
            save_config(self.config)
            self.set_status(f"Bookmarked {url}")
        else:
            self.set_status(f"Already bookmarked: {url}")

    def go_back(self):
        if self.back_stack:
            prev = self.back_stack.pop()
            self.navigate(prev, record_history=False)

    def go_home(self):
        self.navigate("welcome.tar.go")

    def navigate(self, url, record_history=True):
        url = (url or "").strip()
        if not url:
            return

        site, page = parse_rsstrp(url)

        if record_history and self.current_site:
            curr_full = f"rsstrp://{self.current_site}/{self.current_page}".rstrip("/")
            next_full = f"rsstrp://{site}/{page}".rstrip("/")
            if curr_full != next_full:
                self.back_stack.append(curr_full)

        node = self.config.get("default_node")
        if not node or node not in self.config.get("nodes", {}):
            self.js_call("openAddNodeModal()")
            return

        node_info = self.config["nodes"][node]
        user = node_info["user"]
        repo = node_info["repo"]
        branch = node_info.get("branch", "main")
        base_url = RAW_BASE.format(user=user, repo=repo, branch=branch, site=site)

        req_display = f"rsstrp://{site}/{page}" if page else f"rsstrp://{site}"
        self.set_address(req_display)
        self.set_status(f"Fetching {req_display} ...")

        def worker():
            content, status, resolved_file, raw_url = resolve_github_page(base_url, page)
            self._finish_navigation(content, status, site, resolved_file, raw_url, user, repo, branch)

        threading.Thread(target=worker, daemon=True).start()

    def _finish_navigation(self, content, status, site, resolved_file, raw_url, user, repo, branch):
        self.current_site = site
        self.current_page = resolved_file
        display_url = f"rsstrp://{site}/{resolved_file}"
        self.set_address(display_url)

        if status == 200 and content is not None:
            hist = self.config.setdefault("history", [])
            if display_url not in hist:
                hist.insert(0, display_url)
                self.config["history"] = hist[:50]
                save_config(self.config)

            self.render_page(content, resolved_file, user, repo, branch, site)
            self.set_status(f"Loaded {display_url}  |  github.com/{user}/{repo} ({branch})")
        elif status == 404:
            self.render_error(
                f"404: File not found\n\n"
                f"Requested: {display_url}\n"
                f"GitHub URL: {raw_url}\n\n"
                f"Make sure the file exists inside sites/{site}/ in your repository."
            )
            self.set_status("404 Not Found")
        else:
            self.render_error(f"Failed to load\n\n{content or 'Unknown error'}")
            self.set_status("Error loading page")

    def render_page(self, content, filename, user, repo, branch, site):
        base_url = RAW_BASE.format(user=user, repo=repo, branch=branch, site=site)
        lower_name = filename.lower()
        stripped = content.lstrip().lower()

        is_html = (
            lower_name.endswith((".html", ".htm"))
            or stripped.startswith("<!doctype")
            or stripped.startswith("<html")
            or "<script" in stripped
            or "<style" in stripped
        )

        if is_html:
            # Inject <base href="..."> so relative CSS, JS, images, and online CDNs load cleanly
            if "<head>" in content.lower():
                idx = content.lower().find("<head>") + 6
                final_html = content[:idx] + f'\n<base href="{base_url}">\n' + content[idx:]
            else:
                final_html = (
                    f'<!DOCTYPE html><html><head><meta charset="utf-8">'
                    f'<base href="{base_url}"></head><body>{content}</body></html>'
                )
            final_html += LINK_INTERCEPTOR_JS
        else:
            html_body = markdown.markdown(
                content,
                extensions=["fenced_code", "tables", "nl2br", "sane_lists"]
            )
            final_html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <base href="{base_url}">
    {GITHUB_DARK_CSS}
</head>
<body>
    {html_body}
    {LINK_INTERCEPTOR_JS}
</body>
</html>"""

        if self.window:
            self.window.set_title(f"RSSTRP — {site}/{filename}")
        self.render_html_to_viewport(final_html)

    def handle_link(self, url):
        if url.startswith("rsstrp://"):
            self.navigate(url)
        elif url.startswith(("http://", "https://")):
            webbrowser.open(url)
        else:
            current_dir = os.path.dirname(self.current_page)
            joined = urllib.parse.urljoin(f"{current_dir}/" if current_dir else "", url).lstrip("/")
            self.navigate(f"rsstrp://{self.current_site}/{joined}")

    def render_error(self, msg):
        escaped = html.escape(msg).replace("\n", "<br>")
        err_html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    {GITHUB_DARK_CSS}
</head>
<body>
    <div class="error-box">
        <h2>✗ Error</h2>
        <p>{escaped}</p>
    </div>
</body>
</html>"""
        self.render_html_to_viewport(err_html)

# ── Main ────────────────────────────────────────────────────────────

def main():
    api = RSSTRPApi()
    window = webview.create_window(
        "RSSTRP Browser",
        html=SHELL_HTML,
        width=1060,
        height=760,
        js_api=api
    )
    api.attach(window)
    webview.start()

if __name__ == "__main__":
    main()
