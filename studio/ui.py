# -*- coding: utf-8 -*-
"""Local dashboard: python studio/make.py ROOT ui [PORT]
Lists every story.py under ROOT, runs voice/check/stills/video with live progress, shows the preview sheet and plays the video.
Only listens on 127.0.0.1 (this computer). Python standard library only."""
import json, os, re, subprocess, sys, threading, time, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from progress import read as read_status, describe as describe_status

SKIP = {"build", "out", "backgrounds", "venv", ".git", "node_modules", "__pycache__", "studio", "engine", "assets", "tools"}
CMDS = ("voice", "check", "stills", "video")
_jobs = {}          # story path -> Popen


def find_stories(root, depth=4):
    out = []
    root = os.path.abspath(root)
    for d, dirs, files in os.walk(root):
        rel = os.path.relpath(d, root)
        if rel != "." and rel.count(os.sep) >= depth:
            dirs[:] = []
            continue
        dirs[:] = sorted(x for x in dirs if x not in SKIP and not x.startswith("."))
        if "story.py" in files:
            out.append(os.path.join(d, "story.py"))
    return out


def project_info(root, path):
    d = os.path.dirname(path)
    name = os.path.basename(d)
    st = read_status(os.path.join(d, "build"))
    job = _jobs.get(path)
    busy = job is not None and job.poll() is None
    if st and st.get("state") == "running" and not busy and job is not None:
        st["stale"] = True                  # our process ended without writing done/failed
    text = describe_status(st)
    if not st:
        text = ("video ready" if os.path.exists(os.path.join(d, name + ".mp4")) else "preview ready" if os.path.exists(os.path.join(d, "out", "sheet.png"))
                else "voice ready: next, Check or Preview" if os.path.exists(os.path.join(d, "build", "timing.json")) else "new: press Voice to start")
    return dict(id=os.path.relpath(path, root).replace(os.sep, "/"), name=name,
                sheet=os.path.exists(os.path.join(d, "out", "sheet.png")),
                video=os.path.exists(os.path.join(d, name + ".mp4")),
                voiced=os.path.exists(os.path.join(d, "build", "timing.json")),
                busy=busy, status=st, text=text,
                mtime=max((os.path.getmtime(os.path.join(d, f)) for f in (name + ".mp4", "out/sheet.png") if os.path.exists(os.path.join(d, f))), default=0))


class App:
    def __init__(self, root):
        self.root = os.path.abspath(root)

    def stories(self):
        return {os.path.relpath(p, self.root).replace(os.sep, "/"): p for p in find_stories(self.root)}

    def run(self, path, cmd):
        if cmd not in CMDS:
            return "unknown command"
        j = _jobs.get(path)
        if j is not None and j.poll() is None:
            return "already running"
        d = os.path.dirname(path)
        os.makedirs(os.path.join(d, "build"), exist_ok=True)
        log = open(os.path.join(d, "build", "job.log"), "w", encoding="utf-8")
        log.write("$ make.py %s %s\n" % (os.path.basename(d), cmd))
        log.flush()
        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
        _jobs[path] = subprocess.Popen([sys.executable, os.path.join(HERE, "make.py"), path, cmd], cwd=self.root,
                                       stdout=log, stderr=subprocess.STDOUT, env=env)
        return "started"


def make_handler(app):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json", extra=None):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode()
            elif isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _story(self, q):
            sid = (q.get("p") or [""])[0]
            return app.stories().get(sid)

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if u.path == "/":
                return self._send(200, PAGE, "text/html; charset=utf-8")
            if u.path == "/api/projects":
                items = [project_info(app.root, p) for p in app.stories().values()]
                items.sort(key=lambda x: (-(x["status"] or {}).get("updated", x["mtime"]), x["name"]))
                return self._send(200, dict(root=app.root, projects=items))
            path = self._story(q)
            if not path:
                return self._send(404, dict(error="unknown story"))
            d = os.path.dirname(path)
            if u.path == "/api/project":
                info = project_info(app.root, path)
                lp = os.path.join(d, "build", "job.log")
                lines = open(lp, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(lp) else []
                lines = [l for l in lines if not re.match(r"^\[\w+\]\s+\d+%", l)]       # progress lines -> bar instead
                info["log"] = "\n".join(lines[-60:])
                info["story"] = open(path, encoding="utf-8").read()
                return self._send(200, info)
            if u.path == "/file":
                kind = (q.get("f") or [""])[0]
                name = os.path.basename(d)
                fp = {"sheet": os.path.join(d, "out", "sheet.png"), "video": os.path.join(d, name + ".mp4")}.get(kind)
                if not fp or not os.path.exists(fp):
                    return self._send(404, dict(error="no file yet"))
                return self._file(fp, "image/png" if kind == "sheet" else "video/mp4")
            return self._send(404, dict(error="not found"))

        def _file(self, fp, ctype):
            size = os.path.getsize(fp)
            rng = self.headers.get("Range")
            start, end = 0, size - 1
            m = re.match(r"bytes=(\d*)-(\d*)", rng or "")
            if m:
                if m.group(1):
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                else:
                    start = size - int(m.group(2))
                end = min(end, size - 1)
            n = end - start + 1
            self.send_response(206 if m else 200)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(n))
            self.send_header("Cache-Control", "no-store")
            if m:
                self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
            self.end_headers()
            with open(fp, "rb") as f:
                f.seek(start)
                left = n
                try:
                    while left > 0:
                        chunk = f.read(min(1 << 16, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
                except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                    pass

        def do_POST(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if self.headers.get("Origin") not in (None, "http://127.0.0.1:%d" % self.server.server_port,
                                                  "http://localhost:%d" % self.server.server_port):
                return self._send(403, dict(error="forbidden"))
            path = self._story(q)
            if u.path == "/api/run" and path:
                return self._send(200, dict(result=app.run(path, (q.get("cmd") or [""])[0])))
            return self._send(404, dict(error="not found"))
    return H


def serve(root, port=8765):
    app = App(root)
    for p in range(port, port + 20):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), make_handler(app))
            break
        except OSError:
            continue
    else:
        sys.exit("no free port near %d" % port)
    url = "http://127.0.0.1:%d/" % srv.server_port
    print("ReelMaker dashboard:", url, "(stories under %s). Press Ctrl+C to stop." % app.root, flush=True)
    if not os.environ.get("REELMAKER_NO_BROWSER"):
        threading.Timer(.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


PAGE = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>ReelMaker</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#f6f5f2;--panel:#fff;--ink:#1d1b19;--mute:#77716a;--line:#e4e0d9;--acc:#d8442c;--ok:#2f8a4c;--bad:#c0392b}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:14px 22px;border-bottom:1px solid var(--line);background:var(--panel);display:flex;gap:12px;align-items:baseline}
header b{font-size:18px}header span{color:var(--mute);font-size:13px}
main{display:grid;grid-template-columns:280px 1fr;min-height:calc(100vh - 54px)}
nav{border-right:1px solid var(--line);background:var(--panel);overflow:auto}
.item{padding:12px 18px;border-bottom:1px solid var(--line);cursor:pointer}
.item:hover{background:#faf8f5}.item.sel{background:#fdf0ec;border-left:3px solid var(--acc);padding-left:15px}
.item .n{font-weight:600}.item .s{font-size:12px;color:var(--mute);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;background:#ccc}
.dot.running{background:#e6a100;animation:p 1s infinite}.dot.done{background:var(--ok)}.dot.failed{background:var(--bad)}
@keyframes p{50%{opacity:.3}}
section{padding:22px 28px;overflow:auto}
h2{margin:0 0 4px}.sub{color:var(--mute);font-size:13px;margin-bottom:16px}
.steps{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px}
button{font:inherit;padding:8px 16px;border-radius:8px;border:1px solid var(--line);background:var(--panel);cursor:pointer}
button:hover{border-color:var(--ink)}button.main{background:var(--acc);border-color:var(--acc);color:#fff}
button:disabled{opacity:.45;cursor:default}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin-bottom:16px}
.bar{height:12px;background:#eee9e2;border-radius:6px;overflow:hidden;margin:8px 0 6px}
.bar i{display:block;height:100%;background:var(--acc);transition:width .4s}
.state{font-weight:600}.state.failed{color:var(--bad)}.state.done{color:var(--ok)}
pre{margin:0;white-space:pre-wrap;font:12px/1.4 ui-monospace,Consolas,monospace;max-height:260px;overflow:auto;color:#333}
.media{display:flex;gap:18px;flex-wrap:wrap;align-items:flex-start}
.media img{max-width:520px;width:100%;border-radius:8px;border:1px solid var(--line)}
.media video{width:300px;border-radius:8px;background:#000}
.empty{color:var(--mute);padding:40px}
details summary{cursor:pointer;color:var(--mute);font-size:13px}
</style></head><body>
<header><b>ReelMaker</b><span id="root"></span></header>
<main><nav id="list"></nav><section id="view"><div class="empty">Pick a video on the left.<br><br>New video: ask Claude to write <code>videos/NAME/story.py</code>; it shows up here.</div></section></main>
<script>
let sel=null, info=null, timer=null;
const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function stateOf(p){const s=p.status;if(!s)return'';if(s.stale)return'failed';return s.state}
async function loadList(){
  const r=await (await fetch('/api/projects')).json();$('#root').textContent=r.root;
  $('#list').innerHTML=r.projects.map(p=>`<div class="item ${p.id===sel?'sel':''}" onclick="pick('${esc(p.id)}')">
   <div class="n"><span class="dot ${stateOf(p)}"></span>${esc(p.name)}</div><div class="s">${esc(p.text)}</div></div>`).join('')||'<div class="empty">No story.py found yet.</div>';
  if(!sel&&r.projects.length)pick(r.projects[0].id);
}
async function pick(id){sel=id;await refresh();loadList()}
async function refresh(){
  if(!sel)return;info=await (await fetch('/api/project?p='+encodeURIComponent(sel))).json();render();
  clearTimeout(timer);timer=setTimeout(()=>{refresh();loadList()},info.busy||(info.status&&info.status.state==='running'&&!info.status.stale)?1200:5000);
}
async function run(cmd){await fetch('/api/run?p='+encodeURIComponent(sel)+'&cmd='+cmd,{method:'POST'});setTimeout(refresh,300)}
let shown=null, mediaKey=null, storyKey=null;
function render(){
  const s=info.status||{}, st=s.stale?'failed':s.state, running=info.busy||(st==='running');
  const pct=st==='done'?100:(s.pct||0), q=encodeURIComponent(sel);
  if(shown!==sel){shown=sel;mediaKey=storyKey=null;
    $('#view').innerHTML=`<h2>${esc(info.name)}</h2><div class="sub">${esc(info.id)}</div>
    <div class="steps">
     <button data-c="voice" onclick="run('voice')">1 &nbsp;Voice</button>
     <button data-c="check" onclick="run('check')">2 &nbsp;Check</button>
     <button data-c="stills" onclick="run('stills')">3 &nbsp;Preview</button>
     <button data-c="video" class="main" onclick="run('video')">4 &nbsp;Make video</button></div>
    <div class="card" id="stat"></div><div class="media" id="media"></div>
    <details style="margin-top:14px"><summary>story.py</summary><pre id="story"></pre></details>`;}
  document.querySelectorAll('.steps button').forEach(b=>b.disabled=running||(b.dataset.c!=='voice'&&!info.voiced));
  const logOpen=$('#stat details')?$('#stat details').open:(st==='failed');
  $('#stat').innerHTML=`<div class="state ${st||''}">${esc(info.text)}</div>
   ${s.job?`<div class="bar"><i style="width:${st==='failed'?100:pct}%;${st==='failed'?'background:var(--bad)':st==='done'?'background:var(--ok)':''}"></i></div>
   <div class="sub" style="margin:0">${st==='running'?esc((s.phase||'')+(s.note?' · '+s.note:'')):''}</div>`:''}
   ${info.log?`<details ${logOpen||st==='failed'?'open':''}><summary>log</summary><pre>${esc(info.log)}</pre></details>`:''}`;
  const mk=[info.video,info.sheet,info.mtime].join('|');
  if(mk!==mediaKey&&(!running||mediaKey===null)){mediaKey=mk;
    $('#media').innerHTML=`${info.video?`<video controls src="/file?f=video&p=${q}&t=${info.mtime}"></video>`:''}
     ${info.sheet?`<img src="/file?f=sheet&p=${q}&t=${info.mtime}">`:''}`;}
  if(info.story!==storyKey){storyKey=info.story;$('#story').textContent=info.story;}
}
loadList();setInterval(loadList,8000);
</script></body></html>"""
