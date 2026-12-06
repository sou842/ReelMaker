# -*- coding: utf-8 -*-
"""ReelMaker setup. Uses only the Python standard library, so any Python 3.10+ can run it.

  python studio/setup.py --check        say READY / NOT READY (exit code 0 / 1), install nothing
  python studio/setup.py [DATA_DIR]     one-time setup (about 5-10 minutes, ~500 MB): private environment + packages + offline voice
DATA_DIR defaults to $REELMAKER_DATA or ~/.reelmaker. A pointer file ~/.reelmaker/env.json remembers where the environment is, so
`python studio/make.py ...` finds it by itself from any Python 3.10+ afterwards."""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HOME = os.path.join(os.path.expanduser("~"), ".reelmaker")
POINTER = os.path.join(HOME, "env.json")


def py_of(data):
    return os.path.join(data, "venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join(data, "venv", "bin", "python")


def default_data():
    return os.path.abspath(os.environ.get("REELMAKER_DATA") or HOME)


def known_environments(data=None):
    """candidate data dirs, most specific first"""
    out = []
    for d in (data, os.environ.get("REELMAKER_DATA")):
        if d:
            out.append(os.path.abspath(d))
    try:
        with open(POINTER, encoding="utf-8") as f:
            out.append(json.load(f).get("data", ""))
    except Exception:
        pass
    out.append(HOME)
    seen = []
    for d in out:
        if d and d not in seen:
            seen.append(d)
    return seen


def check(data=None):
    """-> (ready, message, python_path). ready = environment + packages exist; the voice model downloads on first use if missing"""
    why = "no ReelMaker environment found"
    for d in known_environments(data):
        py = py_of(d)
        if not os.path.exists(py):
            continue
        r = subprocess.run([py, "-c", "import PIL, numpy, imageio_ffmpeg, kokoro_onnx, soundfile"], capture_output=True, text=True)
        if r.returncode != 0:
            why = "packages are missing in %s" % d
            continue
        env = dict(os.environ, REELMAKER_DATA=d)
        m = subprocess.run([py, "-c", "import sys; sys.path.insert(0, r'%s'); import tts, os; sys.exit(0 if all(os.path.exists(os.path.join(tts.MODEL_DIR, n)) for n in tts.FILES) else 3)" % HERE],
                           capture_output=True, text=True, env=env)
        note = "" if m.returncode == 0 else " (the offline voice (~340 MB) is not downloaded yet: it downloads on first use, or run setup now)"
        return True, "environment in %s%s" % (d, note), py
    return False, why, None


def step(n, total, msg):
    print("\n[%d/%d] %s" % (n, total, msg), flush=True)


def fail(msg):
    print("\nSETUP FAILED: %s" % msg, flush=True)
    sys.exit(1)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--check" in sys.argv:
        ok, msg, py = check(args[0] if args else None)
        print(("READY: " if ok else "NOT READY: ") + msg)
        if ok:
            print("PYTHON:", py)
        sys.exit(0 if ok else 1)

    if sys.version_info < (3, 10):
        fail("this is Python %d.%d; ReelMaker needs 3.10 or newer. Install a newer Python (https://www.python.org/downloads/), then run this again." % sys.version_info[:2])
    data = os.path.abspath(args[0]) if args else default_data()
    os.makedirs(data, exist_ok=True)
    py = py_of(data)

    step(1, 4, "Creating a private Python environment in %s" % data)
    if not os.path.exists(py):
        import venv
        try:
            venv.create(os.path.join(data, "venv"), with_pip=True)
        except Exception as e:
            fail("could not create the environment (%s).\n  Debian/Ubuntu: sudo apt install python3 python3-venv python3-pip   then run setup again." % e)
    if not os.path.exists(py):
        fail("the environment was created but %s is missing. On Debian/Ubuntu run: sudo apt install python3-venv python3-pip" % py)

    step(2, 4, "Installing packages (a few minutes; needs internet)")
    for cmd in ([py, "-m", "pip", "install", "-q", "--upgrade", "pip"], [py, "-m", "pip", "install", "-q", "-r", os.path.join(ROOT, "requirements.txt")]):
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-12:])
            fail("installing packages failed. Check the internet connection and try again.\n%s" % tail)
    print("packages installed", flush=True)

    step(3, 4, "Downloading the offline voice (about 340 MB, one time)")
    env = dict(os.environ, REELMAKER_DATA=data, PYTHONUNBUFFERED="1")
    r = subprocess.run([py, "-c", "import sys; sys.path.insert(0, r'%s'); import tts; tts.ensure_model()" % HERE], env=env)
    if r.returncode != 0:
        print("WARNING: the voice download did not finish. It will be retried automatically the first time a voice is made.", flush=True)

    os.makedirs(HOME, exist_ok=True)
    with open(POINTER, "w", encoding="utf-8") as f:
        json.dump({"data": data, "python": py}, f)

    step(4, 4, "Checking everything")
    subprocess.call([py, os.path.join(HERE, "make.py"), "-", "doctor"], env=env)
    print("\nSETUP DONE. ReelMaker is ready.\nPYTHON: %s\nDATA: %s" % (py, data), flush=True)


if __name__ == "__main__":
    main()
