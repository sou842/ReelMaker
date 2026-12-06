# -*- coding: utf-8 -*-
"""One command for a whole video:
  python studio/make.py STORY.py voice            narration mp3s + word timings (Edge TTS)
  python studio/make.py STORY.py check            validate the story (cue words, moods, poses, backgrounds...)
  python studio/make.py STORY.py stills [N t ..]  contact sheet: 3 stills per shot (or shot N at times t..) -> out/sheet.png
  python studio/make.py STORY.py audio            music + sfx + voice -> build/mix.wav
  python studio/make.py STORY.py video [OUT.mp4]  check + audio + full render (~1 min per 8 s of video)
  python studio/make.py STORY.py new              start a new story file from the template
  python studio/make.py - backgrounds             list built-in backgrounds
  python studio/make.py - doctor                  check the install (packages, fonts, ffmpeg, voice model)"""
import os, sys, json, time, asyncio, subprocess, multiprocessing as mp
sys.dont_write_bytecode = True          # never write cache files into the plugin or user folders
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def voice(st):
    if st.voice_engine == "edge":
        return voice_edge(st)
    import tts
    tts.ensure_model()
    os.makedirs(st.build, exist_ok=True)
    out = []
    for i, s in enumerate(st.shots):
        p = os.path.join(st.build, "voice-%02d.mp3" % (i + 1))
        words = tts.synth(s.line, p, voice=st.voice)
        out.append(dict(text=s.line, words=words, file=p))
        print("shot", i + 1, "%.1fs" % (words[-1]["t"] + words[-1]["d"]))
    json.dump(out, open(os.path.join(st.build, "timing.json"), "w"), indent=1)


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


def check(st):
    if not st.ready and not st.errors:
        st.errors.append("no narration timing yet: run 'voice' first")
    if st.errors:
        print("PROBLEMS (fix these, then run check again):")
        for e in st.errors:
            print("  -", e)
        return False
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
    ims = [Image.frombytes("RGB", (W, H), st.frame(tg)) for tg in times]
    cols = 3 if not args else min(len(ims), 4)
    tw, th = W // 3, H // 3
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), (20, 20, 20))
    for k, im in enumerate(ims):
        sheet.paste(im.resize((tw, th)), ((k % cols) * tw, (k // cols) * th))
    p = os.path.join(out, "sheet.png")
    sheet.save(p)
    print("wrote", p)


def video(st, outp):
    import studio
    FF = studio.SX.FF
    from lib import W, H
    os.environ["STUDIO_STORY"] = st.path
    audio = st.mix()
    n = int(st.TOTAL * 30)
    cmd = [FF, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", "30", "-i", "-", "-i", audio,
           "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", outp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with mp.Pool(max(1, mp.cpu_count() - 1)) as pool:
        for i, b in enumerate(pool.imap(studio.worker_frame, range(n), chunksize=4)):
            p.stdin.write(b)
            if i % 150 == 0:
                print("frame", i, "/", n, flush=True)
    p.stdin.close()
    p.wait()
    print("done", outp)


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


def main():
    path, cmd, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    if cmd == "doctor":
        return doctor()
    if cmd == "backgrounds":
        d = os.path.join(HERE, "..", "assets", "backgrounds")
        print(" ".join(sorted(f[:-4] for f in os.listdir(d) if f.endswith(".png") and not f.endswith("_fg.png"))))
        return
    if cmd == "new":
        if os.path.exists(path):
            sys.exit("already exists: " + path)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        open(path, "w", encoding="utf-8").write(TEMPLATE)
        print("wrote", path)
        return
    import studio
    st = studio.Story(path)
    if cmd == "voice":
        voice(st)
        st = studio.Story(path)
        check(st)
    elif cmd == "check":
        check(st)
    elif not check(st):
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
