"""Offline, commercially-safe text-to-speech with word timings.

Engine: Kokoro-82M (Apache-2.0 weights) via the `kokoro-onnx` package (MIT),
CPU only. Model files live in $REELMAKER_DATA/models (default ~/.reelmaker/models) and are fetched by ensure_model().

    from tts import synth
    words = synth("Hello there.", "build/voice-01.wav")   # writes a WAV
    # -> [{"w": "Hello", "t": 0.0, "d": 0.31}, {"w": "there.", ...}]

Word timings come from the model's own per-phoneme duration output
(native timestamps, not estimated), grouped back into the words of
text.split().
"""
import os
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_DEV = os.path.join(HERE, "..", "tools", "models")      # dev checkout keeps its models here
MODEL_DIR = os.path.join(os.environ.get("REELMAKER_DATA") or os.path.join(os.path.expanduser("~"), ".reelmaker"), "models")
if not os.environ.get("REELMAKER_DATA") and os.path.exists(os.path.join(_DEV, "voices-v1.0.bin")):
    MODEL_DIR = _DEV
BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
FILES = {  # name -> approx size in bytes
    "kokoro-v1.0.onnx": 325505369,   # fp32; exports a duration output. (int8 is ~10x slower on CPU)
    "voices-v1.0.bin": 28214398,
}

DEFAULT_VOICE = "am_puck"     # energetic US male
VOICES = {
    "am_puck": "US male, lively / energetic (default)",
    "am_michael": "US male, warm, steady narrator",
    "am_fenrir": "US male, deeper, punchy",
    "am_adam": "US male, plain",
    "am_eric": "US male",
    "bm_george": "British male, documentary feel",
    "bm_fable": "British male, storyteller",
    "af_heart": "US female, best-rated Kokoro voice",
    "af_bella": "US female, expressive",
}
SPEED = 1.08   # slightly brisk, explainer pace

_tts = None


def ensure_model(report=None):
    """Download the model + voices into MODEL_DIR if missing (prints progress; report(done_bytes, total_bytes) optional). Returns paths."""
    os.makedirs(MODEL_DIR, exist_ok=True)
    paths = []
    for name, size in FILES.items():
        p = os.path.join(MODEL_DIR, name)
        if not os.path.exists(p) or os.path.getsize(p) < size * 0.9:
            print(f"downloading voice file {name} (~{size // 1_000_000} MB, one time only) ...", flush=True)
            tmp = p + ".part"
            last = [-1]

            def hook(blocks, bs, total, _name=name):
                total = total if total > 0 else FILES[_name]
                done = min(total, blocks * bs)
                pc = int(100 * done / total)
                if pc // 5 != last[0]:
                    last[0] = pc // 5
                    print(f"  {_name}: {pc}% ({done // 1_000_000} of {total // 1_000_000} MB)", flush=True)
                if report:
                    report(done, total)
            urllib.request.urlretrieve(BASE + name, tmp, hook)
            os.replace(tmp, p)
        paths.append(p)
    return paths


def _engine():
    global _tts
    if _tts is None:
        from kokoro_onnx import Kokoro
        model, voices = ensure_model()
        _tts = Kokoro(model, voices)
        if not _tts.has_timings:
            raise RuntimeError("model has no duration output; word timings impossible")
    return _tts


def _groups(timings):
    """Split phoneme timings into word groups at spaces. -> [(start, end, nchars)]"""
    out, cur = [], []
    for tm in timings:
        if tm.phoneme == " ":
            if cur:
                out.append(cur)
            cur = []
        else:
            cur.append(tm)
    if cur:
        out.append(cur)
    res = []
    for g in out:
        voiced = [x for x in g if x.phoneme.isalpha() or x.phoneme not in ".,!?;:—…\"'()-"]
        g2 = voiced or g
        res.append((g2[0].start, g2[-1].end, len(g2)))
    return res


def _count(tts, word, lang):
    ph = tts.tokenizer.phonemize(word, lang)
    return len([p for p in ph.split() if any(c.isalnum() for c in p)]) or (1 if ph.strip() else 0)


def synth(text, out_path, voice=None, speed=SPEED, lang="en-us"):
    """Synthesize `text` to `out_path` (.wav, 24 kHz mono 16-bit; .mp3 if the
    path ends in .mp3 and ffmpeg is found). Returns [{w, t, d}] for each word of
    text.split(), t/d in seconds."""
    import soundfile as sf
    tts = _engine()
    audio, sr, tim = tts.create_timed(text, voice or DEFAULT_VOICE, speed=speed, lang=lang)
    words = text.split()
    groups = _groups(tim)

    # how many phoneme-word groups each text word produces (e.g. "2000" -> 2)
    counts = [_count(tts, w, lang) for w in words]
    spans = []
    if sum(counts) == len(groups):
        i = 0
        for c in counts:
            if c == 0:   # pure punctuation: zero-length at previous end
                e = spans[-1][1] if spans else 0.0
                spans.append((e, e))
            else:
                spans.append((groups[i][0], groups[i + c - 1][1]))
                i += c
    else:
        # fallback: spread phoneme groups proportionally over text characters
        starts = np.array([g[0] for g in groups]); ends = np.array([g[1] for g in groups])
        w8 = np.array([g[2] for g in groups], float); cg = np.concatenate([[0], np.cumsum(w8)]) / w8.sum()
        lw = np.array([max(1, len(w.strip(".,!?;:"))) for w in words], float)
        cw = np.concatenate([[0], np.cumsum(lw)]) / lw.sum()
        for a, b in zip(cw[:-1], cw[1:]):
            i0 = min(int(np.searchsorted(cg, a + 1e-9, "right")) - 1, len(groups) - 1)
            i1 = min(max(int(np.searchsorted(cg, b - 1e-9, "left")) - 1, i0), len(groups) - 1)
            spans.append((float(starts[i0]), float(ends[i1])))

    out = [{"w": w, "t": round(s, 3), "d": round(max(0.0, e - s), 3)}
           for w, (s, e) in zip(words, spans)]

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    if out_path.lower().endswith(".mp3"):
        _write_mp3(audio, sr, out_path)
    else:
        sf.write(out_path, audio, sr, subtype="PCM_16")
    return out


def _write_mp3(audio, sr, out_path):
    import subprocess, tempfile, soundfile as sf
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ff = "ffmpeg"
    tmp = tempfile.mktemp(suffix=".wav")
    sf.write(tmp, audio, sr, subtype="PCM_16")
    # -write_xing 0 / no encoder delay surprises: timings still start at 0 within ~25 ms
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", tmp, "-b:a", "160k", out_path], check=True)
    os.remove(tmp)


if __name__ == "__main__":
    import sys, time, soundfile as sf
    text = " ".join(sys.argv[1:]) or ("Two thousand years ago in China, people threw bamboo "
                                      "into a fire. It exploded with a bang.")
    out = os.path.join(MODEL_DIR, "_tts_test.wav")
    _engine()
    t0 = time.time()
    ws = synth(text, out)
    dt = time.time() - t0
    a, sr = sf.read(out)
    dur = len(a) / sr
    for w in ws:
        print(f"{w['t']:6.2f} {w['t'] + w['d']:6.2f}  {w['w']}")
    mono = all(ws[i]["t"] >= ws[i - 1]["t"] + ws[i - 1]["d"] - 1e-3 for i in range(1, len(ws)))
    end = ws[-1]["t"] + ws[-1]["d"]
    print(f"audio {dur:.2f}s, last word ends {end:.2f}s (gap {dur - end:.3f}s), monotonic={mono}")
    print(f"compute {dt:.2f}s -> {dur / dt:.1f}x realtime")


def describe():
    return "Kokoro offline voice (%s), model %s" % (DEFAULT_VOICE, "ready" if all(os.path.exists(os.path.join(MODEL_DIR, n)) for n in FILES) else "not downloaded yet (setup downloads ~340 MB)")
