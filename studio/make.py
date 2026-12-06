# -*- coding: utf-8 -*-
"""One command for a whole video:
  python studio/make.py STORY.py voice            narration mp3s + word timings (Edge TTS)
  python studio/make.py STORY.py check            validate the story (cue words, moods, poses, backgrounds...)
  python studio/make.py STORY.py stills [N t ..]  contact sheet: 3 stills per shot (or shot N at times t..) -> out/sheet.png
  python studio/make.py STORY.py audio            music + sfx + voice -> build/mix.wav
  python studio/make.py STORY.py video [OUT.mp4]  check + audio + full render (~1 min per 8 s of video)
  python studio/make.py STORY.py all              voice (if needed) + preview + video in one go
  python studio/make.py STORY.py status           what is running / done / failed for this story (percent, time left)
  python studio/make.py STORY.py new              start a new story file from the template
  python studio/make.py ROOT ui                   open the dashboard in the browser for all stories under ROOT
  python studio/make.py - backgrounds             list built-in backgrounds
  python studio/make.py - doctor                  check the install (packages, fonts, ffmpeg, voice model)"""
import os, sys, json, time, asyncio, subprocess, multiprocessing as mp
sys.dont_write_bytecode = True          # never write cache files into the plugin or user folders
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from progress import Progress, read as read_status, describe as describe_status


def voice(st):
    if st.voice_engine == "edge":
        return voice_edge(st)
    import tts
    pg = Progress(st.build, "voice", {"download voice model": .5 if not _model_ready(tts) else .001, "narration": 1})
    tts.ensure_model(lambda d, t: pg.update("download voice model", d, t, "%d of %d MB" % (d // 1_000_000, t // 1_000_000)))
    os.makedirs(st.build, exist_ok=True)
    out = []
    for i, s in enumerate(st.shots):
        pg.update("narration", i, len(st.shots), "shot %d of %d" % (i + 1, len(st.shots)))
        p = os.path.join(st.build, "voice-%02d.mp3" % (i + 1))
        words = tts.synth(s.line, p, voice=st.voice)
        out.append(dict(text=s.line, words=words, file=p))
        print("shot", i + 1, "%.1fs" % (words[-1]["t"] + words[-1]["d"]))
    json.dump(out, open(os.path.join(st.build, "timing.json"), "w"), indent=1)
    pg.done(note="%d shots" % len(st.shots))


def _history(st, job, elapsed, video_len=None):
    """remember how long jobs took (the dashboard uses it to estimate render time)"""
    p = os.path.join(st.build, "history.json")
    try:
        h = json.load(open(p, encoding="utf-8"))
    except Exception:
        h = []
    h.append(dict(t=int(time.time()), job=job, elapsed=round(elapsed, 1), video_len=round(video_len, 1) if video_len else None))
    json.dump(h[-30:], open(p, "w", encoding="utf-8"))


def write_report(st):
    """build/report.json: result of the last check (problems, warnings, shot list). Read by the dashboard."""
    os.makedirs(st.build, exist_ok=True)
    d = dict(time=time.time(), ok=bool(st.ready and not st.errors), errors=list(st.errors), warnings=list(st.warnings), total=None)
    if st.ready:
        d["total"] = round(st.TOTAL, 2)
        d["shots"] = [dict(line=s.line, start=round(a, 2), len=round(l, 2)) for s, a, l in zip(st.shots, st.STARTS, st.LEN)]
    else:
        d["shots"] = [dict(line=s.line) for s in st.shots]
    json.dump(d, open(os.path.join(st.build, "report.json"), "w", encoding="utf-8"))


def _model_ready(tts):
    return all(os.path.exists(os.path.join(tts.MODEL_DIR, n)) for n in tts.FILES)


def voice_edge(st):
    """Edge TTS: free online voice for testing only (not for commercial use)"""
    import edge_tts
    os.makedirs(st.build, exist_ok=True)

    async def one(text):
        comm = edge_tts.Communicate(text, st.voice or "en-US-GuyNeural", rate="-2%", boundary="WordBoundary")
        audio, words = bytearray(), []
        async for ch in comm.stream():
            if ch["type"] == "audio":
                audio += ch["data"]
            elif ch["type"] == "WordBoundary":
                words.append(dict(t=ch["offset"] / 1e7, d=ch["duration"] / 1e7, w=ch["text"]))
        return bytes(audio), words
    out = []
    for i, s in enumerate(st.shots):
        for a in range(6):
            try:
                audio, words = asyncio.run(asyncio.wait_for(one(s.line), 60))
                if audio and words:
                    break
            except Exception as e:
                print("retry", i + 1, e)
                time.sleep(1.5 * (a + 1))
        p = os.path.join(st.build, "voice-%02d.mp3" % (i + 1))
        open(p, "wb").write(audio)
        out.append(dict(text=s.line, words=words, file=p))
        print("shot", i + 1, "%.1fs" % (words[-1]["t"] + words[-1]["d"]))
    json.dump(out, open(os.path.join(st.build, "timing.json"), "w"), indent=1)


def check(st, record=False):
    if not st.ready and not st.errors:
        st.errors.append("no narration timing yet: run 'voice' first")
    write_report(st)
    if st.errors:
        print("PROBLEMS (fix these, then run check again):")
        for e in st.errors:
            print("  -", e)
        if record:
            Progress(st.build, "check", {"check": 1}).failed("%d problem(s): " % len(st.errors) + " | ".join(st.errors))
        return False
    if record:
        Progress(st.build, "check", {"check": 1}).done(note="OK, %.1f s, %d warning(s)" % (st.TOTAL, len(st.warnings)))
    for w in st.warnings:
        print("  warning:", w)
    print("OK  %d shots, %.1f s" % (len(st.shots), st.TOTAL), " ".join("%.1f" % L for L in st.LEN))
    return True


def stills(st, args):
    from PIL import Image
    from lib import W, H
    out = os.path.join(st.dir, "out")
    os.makedirs(out, exist_ok=True)
    if args:
        n = int(args[0]) - 1
        times = [st.STARTS[n] + float(a) for a in args[1:]]
    else:
        times = [st.STARTS[i] + st.LEN[i] * k for i in range(len(st.shots)) for k in (.2, .5, .85)]
    pg = Progress(st.build, "stills", {"drawing frames": 1})
    ims = []
    for k, tg in enumerate(times):
        pg.update("drawing frames", k, len(times), "frame %d of %d" % (k + 1, len(times)))
        ims.append(Image.frombytes("RGB", (W, H), st.frame(tg)))
    cols = 3 if not args else min(len(ims), 4)
    tw, th = W // 3, H // 3
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), (20, 20, 20))
    for k, im in enumerate(ims):
        sheet.paste(im.resize((tw, th)), ((k % cols) * tw, (k // cols) * th))
    p = os.path.join(out, "sheet.png")
    sheet.save(p)
    if not args:                                   # sharp per-frame images for the dashboard storyboard
        for f in os.listdir(out):
            if f.startswith("f-") and f.endswith(".jpg"):
                os.remove(os.path.join(out, f))
        for k, im in enumerate(ims):
            im.save(os.path.join(out, "f-%02d-%d.jpg" % (k // 3, k % 3)), quality=88)
    pg.done(p)


def video(st, outp):
    import studio
    FF = studio.SX.FF
    from lib import W, H
    os.environ["STUDIO_STORY"] = st.path
    t_start = time.time()
    pg = Progress(st.build, "video", {"sound mix": .06, "rendering frames": .94})
    pg.update("sound mix", 0, 1, "music + sound effects + voice")
    audio = st.mix()
    n = int(st.TOTAL * 30)
    part = os.path.splitext(outp)[0] + ".part.mp4"          # write here; replace the real file only when finished
    if os.path.exists(part):
        os.remove(part)
    cmd = [FF, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", "30", "-i", "-", "-i", audio,
           "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", part]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with mp.Pool(max(1, mp.cpu_count() - 1)) as pool:
        for i, b in enumerate(pool.imap(studio.worker_frame, range(n), chunksize=4)):
            p.stdin.write(b)
            pg.update("rendering frames", i + 1, n, "frame %d of %d" % (i + 1, n))
    p.stdin.close()
    if p.wait() != 0:
        if os.path.exists(part):
            os.remove(part)
        raise RuntimeError("ffmpeg failed to write the video")
    os.replace(part, outp)
    pg.done(os.path.abspath(outp))
    _history(st, "video", time.time() - t_start, st.TOTAL)


TEMPLATE = '''from studio import *
MUSIC = "pentatonic"
# BACKGROUNDS = {"my_place": dict(sky="day", ground="grass", far="hills", items=[("tree", 80)])}   # painted automatically

SHOTS = [
    shot("First narration line. Hook the viewer in two seconds.", "demo_meadow", tail=1.0,
         cast=[guy("tika", 170, [(0, "happy"), ("seconds", "shock")]),
               guy("bro", 550, "smug", flip=-1)],
         events=[text("hook", "HOOK!", 360, 300, 80)]),
]
'''


def doctor():
    ok = True
    for mod in ("PIL", "numpy", "edge_tts", "imageio_ffmpeg"):
        try:
            __import__(mod)
            print("ok  ", mod)
        except Exception as e:
            ok = False
            print("MISSING", mod, "-> pip install -r requirements.txt")
    sys.path.insert(0, os.path.join(HERE, "..", "engine"))
    import lib
    for f in (lib.FONT_B, lib.FONT_I):
        print("ok  " if os.path.exists(f) else "MISSING", "font", f)
        ok &= os.path.exists(f)
    import sfx
    try:
        subprocess.run([sfx.FF, "-version"], capture_output=True, check=True)
        print("ok   ffmpeg", sfx.FF)
    except Exception:
        ok = False
        print("MISSING ffmpeg (pip install imageio-ffmpeg)")
    try:
        import tts
        print("ok   voice engine:", tts.describe() if hasattr(tts, "describe") else "tts.py present")
    except Exception as e:
        print("note: offline voice not ready (%s); Edge voice will be used" % e)
    print("ALL GOOD" if ok else "FIX THE MISSING ITEMS ABOVE")


def ensure_env(cmd):
    """Run inside the ReelMaker environment. Called with a Python that lacks the packages (e.g. the system Python)?
    Re-run this same command with the environment's Python that studio/setup.py created. Not set up yet -> say how."""
    if cmd in ("status", "new") or os.environ.get("REELMAKER_REEXEC"):
        return
    import importlib.util
    if importlib.util.find_spec("PIL") and importlib.util.find_spec("numpy"):
        return
    import setup as S
    ok, msg, py = S.check()
    if not py:
        sys.exit("ReelMaker is not set up on this computer yet (%s).\n"
                 "Run this once (about 5-10 minutes):\n    \"%s\" \"%s\"\n"
                 "It needs Python 3.10 or newer. If 'python' is not found, try python3 (Mac/Linux) or 'py -3' (Windows)." % (
                     msg, sys.executable or "python", os.path.join(HERE, "setup.py")))
    sys.exit(subprocess.call([py] + sys.argv, env=dict(os.environ, REELMAKER_REEXEC="1")))


def open_dashboard(path):
    """when a long job starts from the terminal/Claude: make sure the dashboard is running and open it on this video"""
    if os.environ.get("REELMAKER_FROM_UI") or os.environ.get("REELMAKER_NO_BROWSER"):
        return
    try:
        import urllib.request, webbrowser, urllib.parse
        story = os.path.abspath(path)
        root = os.path.dirname(os.path.dirname(story))
        port = None
        for p in range(8765, 8785):
            try:
                d = json.load(urllib.request.urlopen("http://127.0.0.1:%d/api/projects" % p, timeout=1))
                if os.path.normcase(d.get("root", "")) == os.path.normcase(root):
                    port = p
                    break
            except Exception:
                continue
        if port is None:
            kw = dict(creationflags=0x00000008 | 0x00000200) if os.name == "nt" else dict(start_new_session=True)
            env = dict(os.environ, REELMAKER_NO_BROWSER="1", REELMAKER_REEXEC="1")
            subprocess.Popen([sys.executable, os.path.abspath(__file__), root, "ui"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL, env=env, **kw)
            t_end = time.time() + 8
            while time.time() < t_end and not port:
                time.sleep(.3)
                for p in range(8765, 8785):
                    try:
                        d = json.load(urllib.request.urlopen("http://127.0.0.1:%d/api/projects" % p, timeout=1))
                        if os.path.normcase(d.get("root", "")) == os.path.normcase(root):
                            port = p
                    except Exception:
                        pass
                    if port:
                        break
                if port:
                    break
        if port:
            pid = os.path.relpath(story, root).replace(os.sep, "/")
            url = "http://127.0.0.1:%d/#p=%s" % (port, urllib.parse.quote(pid))
            print("Dashboard (live progress):", url, flush=True)
            webbrowser.open(url)
    except Exception:
        pass


def main():
    path, cmd, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    ensure_env(cmd)
    if cmd == "doctor":
        return doctor()
    if cmd == "backgrounds":
        d = os.path.join(HERE, "..", "assets", "backgrounds")
        print(" ".join(sorted(f[:-4] for f in os.listdir(d) if f.endswith(".png") and not f.endswith("_fg.png"))))
        return
    if cmd == "status":
        print(describe_status(read_status(os.path.join(os.path.dirname(os.path.abspath(path)), "build"))))
        return
    if cmd == "ui":
        import ui
        return ui.serve(path if path != "-" else os.getcwd(), *(int(a) for a in args[:1]))
    if cmd == "new":
        if os.path.exists(path):
            sys.exit("already exists: " + path)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        open(path, "w", encoding="utf-8").write(TEMPLATE)
        print("wrote", path)
        return
    if cmd in ("voice", "video", "all"):
        open_dashboard(path)
    import studio
    try:
        st = studio.Story(path)
    except BaseException as e:                     # story.py itself is broken (syntax error, bad import...)
        import traceback
        traceback.print_exc()
        build = os.path.join(os.path.dirname(os.path.abspath(path)), "build")
        os.makedirs(build, exist_ok=True)
        msg = "story.py could not be loaded: %s: %s" % (type(e).__name__, e)
        json.dump(dict(time=time.time(), ok=False, errors=[msg], warnings=[], total=None, shots=[]),
                  open(os.path.join(build, "report.json"), "w", encoding="utf-8"))
        Progress(build, cmd, {"x": 1}).failed(msg)
        sys.exit(1)
    try:
        run(studio, st, path, cmd, args)
    except SystemExit:
        raise
    except BaseException as e:
        import traceback
        traceback.print_exc()
        d = read_status(st.build)
        job = d["job"] if d and d.get("state") == "running" else cmd
        p = Progress(st.build, job, {"x": 1})
        p.failed("%s: %s" % (type(e).__name__, e))
        sys.exit(1)


def run_all(studio, path):
    """voice (only if needed) -> preview -> video, one after the other; stops at the first failure"""
    st = studio.Story(path)
    plan = (["voice"] if not st.ready else []) + ["stills", "video"]
    names = {"voice": "Voice", "stills": "Preview", "video": "Video"}
    for i, cmd in enumerate(plan):
        os.environ["REELMAKER_STEP"] = "%d/%d:%s" % (i + 1, len(plan), names[cmd])
        run(studio, studio.Story(path), path, cmd, [])


def run(studio, st, path, cmd, args):
    if cmd == "voice":
        voice(st)
        st = studio.Story(path)
        check(st, record=True)
    elif cmd == "all":
        run_all(studio, path)
    elif cmd == "check":
        check(st, record=True)
    elif not check(st, record=True):
        sys.exit(1)
    elif cmd == "stills":
        stills(st, args)
    elif cmd == "audio":
        print("wrote", st.mix())
    elif cmd == "video":
        video(st, args[0] if args else os.path.join(st.dir, os.path.basename(st.dir) + ".mp4"))


if __name__ == "__main__":
    mp.freeze_support()
    main()
