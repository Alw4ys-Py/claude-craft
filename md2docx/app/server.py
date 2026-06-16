"""md2docx — 本地 HTTP API 服务器"""

import os
import sys
import json
import uuid
import shutil
import threading
import tempfile
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from io import BytesIO

_gui_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _gui_root not in sys.path:
    sys.path.insert(0, _gui_root)

from app.core import check_dependencies, convert_md_to_docx, ConversionOptions


PORT = 18920
TEMP_DIR = Path(tempfile.gettempdir()) / "md2docx_uploads"
TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR = Path(__file__).parent / "output"


class APIHandler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        pass  # suppress logs

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html: str):
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, filepath: str):
        if not os.path.isfile(filepath):
            self._send_json({"error": "File not found"}, 404)
            return
        with open(filepath, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self.send_header("Content-Disposition", f'attachment; filename="{os.path.basename(filepath)}"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return b""
        return self.rfile.read(length)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        if path == "/" or path == "":
            self._send_html(_get_html())

        elif path == "/api/check-deps":
            missing = check_dependencies()
            self._send_json({"ok": len(missing) == 0, "missing": missing})

        elif path.startswith("/api/download/"):
            fid = path.split("/")[-1]
            filepath = TEMP_DIR / f"{fid}.docx"
            self._send_file(str(filepath))

        else:
            self._send_json({"error": "Not found"}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        if path == "/api/convert":
            body = self._read_body()
            try:
                data = json.loads(body.decode("utf-8"))
            except Exception:
                self._send_json({"error": "Invalid JSON"}, 400)
                return

            files_b64 = data.get("files", [])
            opts = data.get("opts", {})

            toc = opts.get("toc", True)
            toc_depth = int(opts.get("tocDepth", 3))
            highlight = opts.get("highlight", "tango")
            page_num = opts.get("pageNum", True)
            output_dir = opts.get("outputDir", str(OUTPUT_DIR))

            conversion_opts = ConversionOptions(
                toc=toc, toc_depth=toc_depth,
                highlight_style=highlight,
                add_page_num=page_num,
            )

            results = []
            for fdata in files_b64:
                name = fdata.get("name", "untitled.md")
                content_b64 = fdata.get("content", "")
                import base64
                try:
                    content = base64.b64decode(content_b64).decode("utf-8")
                except Exception:
                    results.append({"name": name, "error": "Failed to decode file"})
                    continue

                # Save temp .md
                md_path = TEMP_DIR / f"{uuid.uuid4().hex}.md"
                with open(md_path, "w", encoding="utf-8") as f:
                    f.write(content)

                # Convert
                stem = os.path.splitext(name)[0]
                docx_path = TEMP_DIR / f"{uuid.uuid4().hex}.docx"
                fid = docx_path.stem

                logs = []
                err = convert_md_to_docx(
                    str(md_path), str(docx_path),
                    opts=conversion_opts,
                    callback=lambda m: logs.append(m),
                )

                # Also copy to output dir if successful
                if not err:
                    try:
                        os.makedirs(output_dir, exist_ok=True)
                        shutil.copy2(str(docx_path), os.path.join(output_dir, f"{stem}.docx"))
                    except Exception:
                        pass

                # Cleanup temp md
                try:
                    os.remove(md_path)
                except Exception:
                    pass

                if err:
                    results.append({"name": name, "error": err, "logs": logs})
                else:
                    file_size = os.path.getsize(str(docx_path)) if os.path.exists(str(docx_path)) else 0
                    results.append({
                        "name": name,
                        "success": True,
                        "downloadId": fid,
                        "size": file_size,
                        "logs": logs,
                        "outputPath": os.path.join(output_dir, f"{stem}.docx"),
                    })

            self._send_json({"results": results})

        else:
            self._send_json({"error": "Not found"}, 404)


def start_server():
    server = HTTPServer(("127.0.0.1", PORT), APIHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def open_browser():
    webbrowser.open(f"http://127.0.0.1:{PORT}/")


# ════════════════════════════════════════════════
#  HTML 界面（内嵌）
# ════════════════════════════════════════════════

def _get_html() -> str:
    return r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>md2docx — Markdown 转 Word</title>
<style>
:root {
  --bg0: #1C1C1E;
  --bg1: #232326;
  --bg2: #2C2C2E;
  --bg3: #3A3A3C;
  --text: #F5F5F0;
  --text-sec: #98989D;
  --text-tert: #636366;
  --accent: #5EACFF;
  --btn-pri: #4A7CF7;
  --btn-sec-bg: #333336;
  --btn-sec-border: #444446;
  --btn-sec-text: #C7C7CC;
  --success: #6BAF8D;
  --danger: #D97A7A;
  --border: #38383A;
  --radius: 10px;
  --radius-sm: 8px;
}

* { margin: 0; padding: 0; box-sizing: border-box; }
body {
  font-family: -apple-system, 'SF Pro Display', 'SF Pro Text', 'PingFang SC', 'Helvetica Neue', sans-serif;
  background: var(--bg0); color: var(--text);
  min-height: 100vh; display: flex; flex-direction: column;
  -webkit-font-smoothing: antialiased;
  padding: 32px;
}

/* ── 布局 ── */
.app { max-width: 880px; width: 100%; margin: 0 auto; flex: 1; display: flex; flex-direction: column; }
.header { margin-bottom: 14px; }
.header h1 { font-size: 26px; font-weight: 700; }
.header p { font-size: 12px; color: var(--text-sec); margin-top: 2px; }
.sep { height: 1px; background: var(--border); margin: 14px 0; }

.body { display: flex; gap: 24px; flex: 1; }
.col-left { flex: 1; display: flex; flex-direction: column; }
.col-right { width: 290px; flex-shrink: 0; }

/* ── 拖放区 ── */
.drop-zone {
  background: var(--bg1); border: 1.5px dashed var(--border); border-radius: 12px;
  min-height: 200px; display: flex; flex-direction: column; align-items: center; justify-content: center;
  cursor: pointer; transition: all 0.2s ease; position: relative;
}
.drop-zone:hover { border-color: var(--accent); background: var(--bg2); }
.drop-zone.dragover { border: 2px solid var(--accent); background: #2A2A3C; }
.dz-icon { font-size: 28px; color: var(--text-sec); margin-bottom: 4px; }
.dz-title { font-size: 13px; font-weight: 600; }
.dz-sub { font-size: 11px; color: var(--text-sec); margin-top: 3px; }
.dz-files { font-size: 10px; color: var(--accent); margin-top: 8px; text-align: center; line-height: 1.8; }
#file-input { display: none; }

.file-queue { font-size: 10px; color: var(--text-sec); line-height: 1.8; margin-top: 8px; }

/* ── 卡片 ── */
.card { background: var(--bg1); border-radius: 12px; padding: 18px; }
.card-title { font-size: 14px; font-weight: 600; margin-bottom: 4px; }
.card-sep { height: 1px; background: var(--border); margin: 10px 0; }

.tog-row { display: flex; align-items: center; justify-content: space-between; padding: 4px 0; }
.tog-row label { font-size: 13px; cursor: pointer; }
.toggle { position: relative; width: 51px; height: 31px; flex-shrink: 0; cursor: pointer; }
.toggle input { opacity: 0; width: 0; height: 0; }
.tog-track { position: absolute; inset: 0; border-radius: 16px; background: #636366; transition: 0.25s; }
.toggle input:checked + .tog-track { background: var(--accent); }
.tog-dot { position: absolute; top: 2px; left: 2px; width: 27px; height: 27px; border-radius: 50%;
           background: white; transition: transform 0.25s; }
.toggle input:checked ~ .tog-dot { transform: translateX(20px); }

.field-row { display: flex; align-items: center; justify-content: space-between; padding: 6px 0; }
.field-label { font-size: 11px; color: var(--text-sec); }
.field-value { width: 56px; height: 28px; border-radius: var(--radius-sm); border: 1px solid var(--border);
               background: var(--bg3); color: var(--text); text-align: center; font-size: 12px; outline: none; }
.field-value:focus { border-color: var(--accent); }

.select-wrap { display: flex; align-items: center; justify-content: space-between; padding: 8px 0; }
.select-wrap select { width: 130px; height: 28px; border-radius: var(--radius-sm); border: 1px solid var(--border);
                      background: var(--bg3); color: var(--text); font-size: 11px; outline: none;
                      -webkit-appearance: none; appearance: none; padding: 0 8px; cursor: pointer;
                      background-image: url("data:image/svg+xml,%3Csvg width='10' height='6' viewBox='0 0 10 6' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M1 1l4 4 4-4' stroke='%2398989D' fill='none' stroke-width='1.5'/%3E%3C/svg%3E");
                      background-repeat: no-repeat; background-position: right 8px center; }
.select-wrap select:focus { border-color: var(--accent); }

.output-label { font-size: 11px; color: var(--text-sec); margin-bottom: 4px; }
.output-row { display: flex; gap: 6px; }
.output-input { flex: 1; height: 32px; border-radius: var(--radius-sm); border: 1px solid var(--border);
                background: var(--bg3); color: var(--text); font-size: 11px; padding: 0 10px; outline: none; }
.output-input:focus { border-color: var(--accent); }
.btn-browse { height: 32px; padding: 0 12px; border-radius: var(--radius-sm); border: 1px solid var(--btn-sec-border);
              background: var(--btn-sec-bg); color: var(--btn-sec-text); font-size: 11px; cursor: pointer; white-space: nowrap; }
.btn-browse:hover { background: var(--bg2); }

/* ── 按钮组 ── */
.btn-card { background: var(--bg1); border-radius: 12px; padding: 14px 0; margin: 12px 0 0; }
.btn-row { display: flex; align-items: center; justify-content: center; gap: 10px; }
.btn-sec { height: 30px; padding: 0 12px; border-radius: var(--radius-sm); border: 1px solid var(--btn-sec-border);
           background: var(--btn-sec-bg); color: var(--btn-sec-text); font-size: 11px; cursor: pointer; transition: 0.15s; }
.btn-sec:hover { background: var(--bg2); }
.btn-pri { height: 30px; padding: 0 24px; border-radius: var(--radius-sm); border: none;
           background: var(--btn-pri); color: #FFF; font-size: 12px; font-weight: 600; cursor: pointer; transition: 0.15s; }
.btn-pri:hover { opacity: 0.88; }
.btn-pri:disabled { background: var(--bg3); color: var(--text-tert); cursor: not-allowed; opacity: 1; }

/* ── 进度 ── */
.prog-section { margin-top: 12px; }
.prog-bar { width: 100%; height: 4px; background: var(--border); border-radius: 2px; overflow: hidden; }
.prog-fill { height: 100%; width: 0%; background: var(--accent); border-radius: 2px; transition: width 0.4s ease-out; }
.status-text { font-size: 10px; color: var(--text-sec); margin-top: 4px; }

/* ── 结果 ── */
.res-card { background: var(--bg1); border-radius: 12px; margin-top: 12px; flex: 1; display: flex; flex-direction: column; }
.res-card .card-title { padding: 14px 18px 0; }
.res-list { padding: 8px 4px; overflow-y: auto; max-height: 220px; flex: 1; }
.res-item { display: flex; align-items: center; gap: 8px; padding: 5px 14px; margin: 1px 8px;
            border-radius: var(--radius-sm); font-size: 11px; font-family: 'SF Mono', Menlo, monospace; }
.res-item:hover { background: var(--bg2); }
.res-item .icon { width: 18px; text-align: center; }
.res-item.ok .icon { color: var(--success); }
.res-item.err .icon { color: var(--danger); }
.res-item .fname { flex: 1; }
.res-item .meta { color: var(--text-tert); font-size: 10px; }

.dep-bar { font-size: 9px; padding: 6px 0 4px; }
.dep-bar.ok { color: var(--success); }
.dep-bar.err { color: var(--danger); }

/* ── 滚动条 ── */
::-webkit-scrollbar { width: 4px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--bg3); border-radius: 2px; }
</style>
</head>
<body>
<div class="app" id="app">

  <!-- Header -->
  <div class="header">
    <h1>md2docx</h1>
    <p>Markdown → Word 转换工具</p>
  </div>
  <div class="sep"></div>

  <!-- Body -->
  <div class="body">

    <!-- Left: Drop zone -->
    <div class="col-left">
      <div class="drop-zone" id="dropZone" onclick="document.getElementById('file-input').click()">
        <div class="dz-icon">📄</div>
        <div class="dz-title">拖放 Markdown 文件到此处</div>
        <div class="dz-sub">或点击选择文件</div>
        <div class="dz-files" id="dzFiles"></div>
        <input type="file" id="file-input" multiple accept=".md,.markdown" onchange="handleFiles(this.files)">
      </div>
      <div class="file-queue" id="fileQueue"></div>
    </div>

    <!-- Right: Options -->
    <div class="col-right">
      <div class="card">
        <div class="card-title">转换选项</div>
        <div class="card-sep"></div>

        <div class="tog-row">
          <label>生成目录</label>
          <label class="toggle"><input type="checkbox" id="optToc" checked><span class="tog-track"></span><span class="tog-dot"></span></label>
        </div>

        <div class="field-row">
          <span class="field-label">目录深度</span>
          <input class="field-value" type="number" id="optDepth" min="1" max="6" value="3">
        </div>

        <div class="tog-row">
          <label>添加页码</label>
          <label class="toggle"><input type="checkbox" id="optPage" checked><span class="tog-track"></span><span class="tog-dot"></span></label>
        </div>

        <div class="select-wrap">
          <span class="field-label">代码高亮</span>
          <select id="optHL">
            <option>tango</option><option>pygments</option><option>monochrome</option>
            <option>espresso</option><option>breezedark</option><option>haddock</option><option>kate</option><option>zenburn</option>
          </select>
        </div>

        <div class="card-sep"></div>

        <div class="output-label">输出到 app/output/ 文件夹</div>
      </div>
    </div>
  </div>

  <!-- Buttons -->
  <div class="btn-card">
    <div class="btn-row">
      <button class="btn-sec" onclick="checkDeps()">检查依赖</button>
      <button class="btn-sec" onclick="clearAll()">清空</button>
      <button class="btn-pri" id="btnConvert" onclick="startConvert()">开始转换</button>
    </div>
  </div>

  <!-- Progress -->
  <div class="prog-section">
    <div class="prog-bar"><div class="prog-fill" id="progFill"></div></div>
    <div class="status-text" id="statusText">就绪</div>
  </div>

  <!-- Results -->
  <div class="res-card">
    <div class="card-title">转换结果</div>
    <div class="res-list" id="resList"></div>
  </div>

  <!-- Dep indicator -->
  <div class="dep-bar" id="depBar"></div>
</div>

<script>
const API = 'http://127.0.0.1:18920';
let selectedFiles = [];
let converting = false;

// ── Drop zone ──
const dz = document.getElementById('dropZone');
dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('dragover'); });
dz.addEventListener('dragleave', () => dz.classList.remove('dragover'));
dz.addEventListener('drop', e => {
  e.preventDefault();
  dz.classList.remove('dragover');
  if (e.dataTransfer.files.length) handleFiles(e.dataTransfer.files);
});

function handleFiles(files) {
  selectedFiles = Array.from(files).filter(f => f.name.endsWith('.md') || f.name.endsWith('.markdown'));
  updateFileList();
}

function updateFileList() {
  const dzF = document.getElementById('dzFiles');
  const fq = document.getElementById('fileQueue');
  if (selectedFiles.length === 0) {
    dzF.textContent = ''; fq.textContent = '';
    document.getElementById('btnConvert').disabled = true;
    document.getElementById('btnConvert').textContent = '开始转换';
    return;
  }
  if (selectedFiles.length === 1) {
    dzF.textContent = '✓ ' + selectedFiles[0].name;
  } else {
    dzF.textContent = '✓ 已选择 ' + selectedFiles.length + ' 个文件';
  }
  fq.textContent = selectedFiles.map(f => '  • ' + f.name).slice(0, 5).join('\n')
    + (selectedFiles.length > 5 ? '\n  …及另外 ' + (selectedFiles.length-5) + ' 个文件' : '');
  document.getElementById('btnConvert').disabled = false;
  document.getElementById('btnConvert').textContent = '转换 ' + selectedFiles.length + ' 个文件';
}

// ── API ──
async function checkDeps() {
  const r = await fetch(API + '/api/check-deps');
  const d = await r.json();
  const bar = document.getElementById('depBar');
  if (d.ok) {
    bar.textContent = '✓ 所有依赖已就绪';
    bar.className = 'dep-bar ok';
  } else {
    bar.textContent = '⚠ 缺少: ' + d.missing.join(', ');
    bar.className = 'dep-bar err';
  }
}

async function startConvert() {
  if (converting || selectedFiles.length === 0) return;
  converting = true;
  const btn = document.getElementById('btnConvert');
  btn.disabled = true; btn.textContent = '转换中…';
  document.getElementById('resList').innerHTML = '';
  document.getElementById('progFill').style.width = '0%';
  setStatus('正在读取文件…');

  // Read files
  const filesData = [];
  for (const f of selectedFiles) {
    const buf = await f.arrayBuffer();
    const bytes = new Uint8Array(buf);
    let binary = '';
    for (const b of bytes) binary += String.fromCharCode(b);
    filesData.push({ name: f.name, content: btoa(binary) });
  }

  setStatus('正在转换…');

  const r = await fetch(API + '/api/convert', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      files: filesData,
      opts: {
        toc: document.getElementById('optToc').checked,
        tocDepth: parseInt(document.getElementById('optDepth').value) || 3,
        highlight: document.getElementById('optHL').value,
        pageNum: document.getElementById('optPage').checked,
      }
    })
  });
  const d = await r.json();
  const list = document.getElementById('resList');
  let ok = 0;
  d.results.forEach((res, i) => {
    const div = document.createElement('div');
    div.className = 'res-item ' + (res.success ? 'ok' : 'err');
    div.innerHTML = '<span class="icon">' + (res.success ? '✓' : '✗') + '</span>'
      + '<span class="fname">' + res.name.replace(/\.md$/, '.docx') + '</span>'
      + '<span class="meta">' + (res.success ? formatSize(res.size) : '失败') + '</span>';
    list.appendChild(div);
    if (res.success) ok++;
    document.getElementById('progFill').style.width = ((i+1)/d.results.length*100) + '%';
  });
  setStatus('转换完成 — ' + ok + '/' + d.results.length + ' 个成功');
  btn.textContent = '开始转换';
  btn.disabled = false;
  converting = false;
}

function clearAll() {
  selectedFiles = [];
  document.getElementById('file-input').value = '';
  updateFileList();
  document.getElementById('resList').innerHTML = '';
  document.getElementById('progFill').style.width = '0%';
  setStatus('已清空');
}

function setStatus(msg) {
  document.getElementById('statusText').textContent = msg;
}

function formatSize(bytes) {
  if (bytes < 1024) return bytes + ' B';
  if (bytes < 1048576) return (bytes/1024).toFixed(1) + ' KB';
  return (bytes/1048576).toFixed(1) + ' MB';
}

// Init
checkDeps();
</script>
</body>
</html>'''
