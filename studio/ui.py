# -*- coding: utf-8 -*-
"""Local dashboard: python studio/make.py ROOT ui [PORT]
Lists every story.py under ROOT; runs voice / check / preview / video / "make everything" with live progress and a Stop button;
shows pipeline state (and what is outdated), problems from the check, a storyboard with sharp frames, the video player, the log and the
story file; creates new stories; shows a system check. Listens on 127.0.0.1 only. Python standard library only.
The page itself lives in studio/ui_page.html."""
import importlib.util, json, os, re, signal, statistics, subprocess, sys, threading, time, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from progress import Progress, read as read_status, describe as describe_status

SKIP = {"build", "out", "backgrounds", "venv", ".git", "node_modules", "__pycache__", "studio", "engine", "assets", "tools"}
CMDS = ("voice", "check", "stills", "video", "all")
JOB_STEP = {"voice": "voice", "check": "check", "stills": "preview", "video": "video"}
_jobs = {}                      # story path -> Popen started by this dashboard
_lock = threading.Lock()
_ratio = [0.0, 3.4]             # cache time, seconds of rendering per second of video (learned)


# ================================================================ helpers
def _mt(p):
    try:
        return os.path.getmtime(p)
    except OSError:
        return 0.0


def _load(p, default=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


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


OVERHEAD = 20.0                 # seconds every render spends starting up (sound mix, workers, encoder)


def video_estimate(root, total):
    """expected render seconds for a video of `total` seconds: fixed start-up cost + per-second cost learned from past renders"""
    if time.time() - _ratio[0] > 30:
        per = []
        for p in find_stories(root):
            for h in _load(os.path.join(os.path.dirname(p), "build", "history.json"), []):
                if h.get("job") == "video" and h.get("video_len"):
                    per.append(max(.5, (h["elapsed"] - OVERHEAD) / h["video_len"]))
        _ratio[0], _ratio[1] = time.time(), (statistics.median(per[-15:]) if per else 3.4)
    return OVERHEAD + _ratio[1] * total


_dur_cache = {}


def video_duration(mp4):
    """length in seconds, read from the file itself (cached by modification time)"""
    key = (mp4, _mt(mp4))
    if key not in _dur_cache:
        secs = None
        try:
            import imageio_ffmpeg
            out = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", mp4], capture_output=True, text=True, timeout=20).stderr
            m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
            if m:
                secs = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        except Exception:
            pass
        _dur_cache[key] = secs
    return _dur_cache[key]


def _fmt(s):
    s = int(round(s))
    return "%d s" % s if s < 60 else "%d min %02d s" % (s // 60, s % 60)


# ================================================================ per-story state
def compute_steps(d, name, st, rep, running, story_m):
    """-> (steps, next). step states: done todo running failed stale blocked"""
    build, out = os.path.join(d, "build"), os.path.join(d, "out")
    voiced = os.path.exists(os.path.join(build, "timing.json"))
    narr_changed = bool(rep and any("narration changed" in e for e in rep.get("errors", [])))
    rep_ok = bool(rep and rep.get("ok"))
    sheet_m, mp4 = _mt(os.path.join(out, "sheet.png")), os.path.join(d, name + ".mp4")
    video_m = _mt(mp4)
    total = rep.get("total") if rep else None

    if narr_changed:
        v = ("stale", "narration changed: record again")
    elif voiced:
        v = ("done", ("%d shots" % len(rep["shots"])) if rep and rep.get("shots") else "recorded")
    else:
        v = ("todo", "record the narration")
    if not voiced or narr_changed:
        c = ("blocked", "needs the voice first")
    elif rep is None:
        c = ("todo", "validate the story")
    elif story_m > rep["time"] + 2:
        c = ("stale", "story edited since")
    elif rep_ok:
        nw = len(rep["warnings"])
        c = ("done", "OK" + ((" · " + _fmt(total)) if total else "") + ((" · %d warning%s" % (nw, "" if nw == 1 else "s")) if nw else ""))
    else:
        ne = len(rep["errors"])
        c = ("failed", "%d problem%s" % (ne, "" if ne == 1 else "s"))
    if sheet_m:
        p = ("stale", "story edited since") if story_m > sheet_m + 2 else ("done", "frames ready")
    else:
        p = ("todo", "see every shot") if rep_ok else ("blocked", "needs a passing check")
    if video_m:
        size = os.path.getsize(mp4)
        v4 = ("stale", "story edited since") if story_m > video_m + 2 else ("done", "%.1f MB" % (size / 1e6) + ((" · " + _fmt(total)) if total else ""))
    else:
        v4 = ("todo", "render the mp4") if rep_ok else ("blocked", "needs a passing check")
    steps = [dict(id=i, label=l, state=s[0], hint=s[1]) for i, l, s in
             (("voice", "Voice", v), ("check", "Check", c), ("preview", "Preview", p), ("video", "Video", v4))]
    if st:                                            # the live job overrides its own step
        sid = JOB_STEP.get(st.get("job"))
        art = {"voice": _mt(os.path.join(build, "timing.json")), "check": 0, "preview": sheet_m, "video": video_m}
        for s in steps:
            if s["id"] == sid:
                if running:
                    s["state"], s["hint"] = "running", (st.get("phase") or "working")
                elif st.get("state") == "failed" and st.get("updated", 0) > art[sid] and s["state"] != "failed":
                    s["state"], s["hint"] = "failed", "see the log"
                elif st.get("state") == "stopped" and s["state"] == "todo":
                    s["hint"] = "stopped by you"
    nxt = None
    for s in steps:
        if s["state"] in ("todo", "stale"):
            nxt = s["id"]
            break
        if s["state"] in ("failed", "running"):
            break
    return steps, nxt


def project_info(app, path, full=False):
    d = os.path.dirname(path)
    name = os.path.basename(d)
    build = os.path.join(d, "build")
    st = read_status(build)
    job = _jobs.get(path)
    alive = job is not None and job.poll() is None
    if st and st.get("state") == "running" and job is not None and not alive:
        st["stale"] = True                       # our process ended without writing done/failed
    running = alive or bool(st and st.get("state") == "running" and not st.get("stale"))
    rep = _load(os.path.join(build, "report.json"))
    story_m = _mt(path)
    steps, nxt = compute_steps(d, name, st, rep, running, story_m)
    mp4 = os.path.join(d, name + ".mp4")
    out = os.path.join(d, "out")
    frames = sorted(f[2:-4] for f in os.listdir(out) if re.match(r"^f-\d+-\d\.jpg$", f)) if os.path.isdir(out) else []
    total = (rep.get("total") if rep else None) or (video_duration(mp4) if os.path.exists(mp4) else None)
    info = dict(id=os.path.relpath(path, app.root).replace(os.sep, "/"), name=name, running=running, status=st, steps=steps, next=nxt,
                text=describe_status(st), frames=frames, total=total, mtime=story_m,
                video=os.path.exists(mp4), video_m=_mt(mp4), video_size=os.path.getsize(mp4) if os.path.exists(mp4) else 0,
                frames_m=_mt(os.path.join(out, "sheet.png")),
                updated=max(story_m, (st or {}).get("updated", 0)),
                est_video=round(video_estimate(app.root, total)) if total else None,
                errors=len(rep["errors"]) if rep else 0, warnings=len(rep["warnings"]) if rep else 0)
    if full:
        lp = os.path.join(build, "job.log")
        lines = open(lp, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(lp) else []
        info["log"] = "\n".join(l for l in lines if not re.match(r"^\[\w+\]\s+\d+%", l))[-12000:]
        info["story"] = open(path, encoding="utf-8", errors="replace").read()
        info["report"] = rep
        info["abs_dir"] = d
        info["video_path"] = mp4
    return info


# ================================================================ actions
def kill_tree(pid):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.killpg(os.getpgid(pid), signal.SIGTERM)
        except Exception:
            try:
                os.kill(pid, signal.SIGTERM)
            except Exception:
                pass


class App:
    def __init__(self, root):
        self.root = os.path.abspath(root)

    def stories(self):
        return {os.path.relpath(p, self.root).replace(os.sep, "/"): p for p in find_stories(self.root)}

    def run(self, path, cmd):
        if cmd not in CMDS:
            return False, "unknown command"
        with _lock:
            for p, j in _jobs.items():
                if j.poll() is None:
                    return False, "Another job is running (%s). Wait for it or press Stop." % os.path.basename(os.path.dirname(p))
            if project_info(self, path)["running"]:
                return False, "This video already has a job running."
            d = os.path.dirname(path)
            os.makedirs(os.path.join(d, "build"), exist_ok=True)
            log = open(os.path.join(d, "build", "job.log"), "w", encoding="utf-8")
            log.write("$ make.py %s %s   (%s)\n" % (os.path.basename(d), cmd, time.strftime("%H:%M:%S")))
            log.flush()
            env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
            env.pop("REELMAKER_STEP", None)
            env["REELMAKER_FROM_UI"] = "1"
            kw = {} if os.name == "nt" else {"start_new_session": True}
            _jobs[path] = subprocess.Popen([sys.executable, os.path.join(HERE, "make.py"), path, cmd], cwd=self.root,
                                           stdout=log, stderr=subprocess.STDOUT, env=env, **kw)
        return True, "started"

    def stop(self, path):
        build = os.path.join(os.path.dirname(path), "build")
        st = read_status(build)
        job = _jobs.get(path)
        if job is not None and job.poll() is None:
            pid = job.pid
        elif st and st.get("state") == "running" and not st.get("stale") and st.get("pid"):
            pid = st["pid"]
        else:
            return False, "nothing is running"
        kill_tree(pid)
        time.sleep(.5)
        for f in os.listdir(os.path.dirname(path)):               # half-written video from the killed render
            if f.endswith(".part.mp4"):
                try:
                    os.remove(os.path.join(os.path.dirname(path), f))
                except OSError:
                    pass
        Progress(build, (st or {}).get("job", "job"), {"x": 1}).stopped()
        return True, "stopped"

    def new_story(self, name):
        slug = re.sub(r"[^a-z0-9_-]+", "-", (name or "").lower()).strip("-")[:40]
        if not slug:
            return False, "Give the video a name (letters and numbers)."
        d = os.path.join(self.root, slug)
        p = os.path.join(d, "story.py")
        if os.path.exists(p):
            return False, "A video called '%s' already exists." % slug
        import make
        os.makedirs(d, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(make.TEMPLATE)
        return True, os.path.relpath(p, self.root).replace(os.sep, "/")


def open_path(path, reveal=False):
    path = os.path.normpath(path)
    folder = os.path.dirname(path) if os.path.isfile(path) else path
    if os.name == "nt":
        if reveal and os.path.isfile(path):
            subprocess.Popen(["explorer", "/select," + path])
        else:
            os.startfile(folder)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path] if reveal and os.path.isfile(path) else ["open", folder])
    else:
        subprocess.Popen(["xdg-open", folder])


def health():
    """system check for the header badge"""
    items = []

    def add(ok, label, detail="", fix=""):
        items.append(dict(ok=bool(ok), label=label, detail=detail, fix=fix))
    add(sys.version_info >= (3, 10), "Python %d.%d.%d" % sys.version_info[:3], sys.executable, "ReelMaker needs Python 3.10 or newer.")
    fixpip = "Run studio/setup.py (or: pip install -r requirements.txt)."
    for mod, label, req in (("PIL", "Pillow (drawing)", 1), ("numpy", "numpy (sound and drawing)", 1), ("imageio_ffmpeg", "ffmpeg (video encoder)", 1),
                            ("kokoro_onnx", "Kokoro voice engine", 1), ("soundfile", "soundfile (audio files)", 1),
                            ("edge_tts", "Edge voice (optional, testing only)", 0)):
        ok = importlib.util.find_spec(mod) is not None
        add(ok or not req, label, "installed" if ok else ("not installed" + ("" if req else " (optional)")), "" if ok or not req else fixpip)
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        add(os.path.exists(ff), "ffmpeg program found", ff, fixpip)
    except Exception:
        add(False, "ffmpeg program found", "imageio-ffmpeg is missing", fixpip)
    for f in ("ComicNeue-Bold.ttf", "Anton-Regular.ttf"):
        add(os.path.exists(os.path.join(HERE, "fonts", f)), "Font " + f, "bundled", "The studio/fonts folder is incomplete: download ReelMaker again.")
    try:
        import tts
        have = [n for n in tts.FILES if os.path.exists(os.path.join(tts.MODEL_DIR, n))]
        add(len(have) == len(tts.FILES), "Offline voice model (Kokoro)", tts.MODEL_DIR if have else "not downloaded yet (about 340 MB, one time)",
            "Press Voice on any video: it downloads the model the first time.")
    except Exception as e:
        add(False, "Offline voice model (Kokoro)", str(e), fixpip)
    return dict(ok=all(i["ok"] for i in items), items=items)


# ================================================================ HTTP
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
            return app.stories().get((q.get("p") or [""])[0])

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if u.path == "/":
                try:
                    page = open(os.path.join(HERE, "ui_page.html"), encoding="utf-8").read()
                except OSError:
                    return self._send(500, "ui_page.html is missing", "text/plain")
                return self._send(200, page, "text/html; charset=utf-8")
            if u.path == "/api/projects":
                items = [project_info(app, p) for p in app.stories().values()]
                items.sort(key=lambda x: (not x["running"], -x["updated"], x["name"]))
                return self._send(200, dict(root=app.root, projects=items))
            if u.path == "/api/health":
                return self._send(200, health())
            path = self._story(q)
            if not path:
                return self._send(404, dict(error="unknown story"))
            d = os.path.dirname(path)
            name = os.path.basename(d)
            if u.path == "/api/project":
                return self._send(200, project_info(app, path, full=True))
            if u.path == "/file":
                kind = (q.get("f") or [""])[0]
                if kind == "frame":
                    n = (q.get("n") or [""])[0]
                    fp = os.path.join(d, "out", "f-%s.jpg" % n) if re.match(r"^\d+-\d$", n) else None
                    ctype = "image/jpeg"
                else:
                    fp = {"sheet": os.path.join(d, "out", "sheet.png"), "video": os.path.join(d, name + ".mp4")}.get(kind)
                    ctype = "image/png" if kind == "sheet" else "video/mp4"
                if not fp or not os.path.exists(fp):
                    return self._send(404, dict(error="no file yet"))
                dl = kind == "video" and (q.get("dl") or [""])[0]
                return self._file(fp, ctype, {"Content-Disposition": 'attachment; filename="%s.mp4"' % name} if dl else None)
            return self._send(404, dict(error="not found"))

        def _file(self, fp, ctype, extra=None):
            size = os.path.getsize(fp)
            m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
            start, end = 0, size - 1
            if m:
                if m.group(1):
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                elif m.group(2):
                    start = max(0, size - int(m.group(2)))
                end = min(end, size - 1)
            n = max(0, end - start + 1)
            self.send_response(206 if m else 200)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(n))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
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
            port = self.server.server_port
            if self.headers.get("Origin") not in (None, "http://127.0.0.1:%d" % port, "http://localhost:%d" % port):
                return self._send(403, dict(ok=False, message="forbidden"))
            if u.path == "/api/new":
                ok, msg = app.new_story((q.get("name") or [""])[0])
                return self._send(200, dict(ok=ok, message=msg, id=msg if ok else None))
            path = self._story(q)
            if not path:
                return self._send(404, dict(ok=False, message="unknown story"))
            if u.path == "/api/run":
                ok, msg = app.run(path, (q.get("cmd") or [""])[0])
            elif u.path == "/api/stop":
                ok, msg = app.stop(path)
            elif u.path == "/api/open":
                d = os.path.dirname(path)
                what = (q.get("what") or [""])[0]
                target = os.path.join(d, os.path.basename(d) + ".mp4") if what == "video" else d
                try:
                    open_path(target, reveal=(what == "video"))
                    ok, msg = True, "opened"
                except Exception as e:
                    ok, msg = False, "could not open: %s" % e
            else:
                return self._send(404, dict(ok=False, message="not found"))
            return self._send(200, dict(ok=ok, message=msg))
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
