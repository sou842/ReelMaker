# -*- coding: utf-8 -*-
"""One-time setup: python studio/setup.py DATA_DIR
Creates DATA_DIR/venv with the packages in requirements.txt (ffmpeg comes with imageio-ffmpeg),
downloads the offline voice model if studio/tts.py needs one, and prints the python to use."""
import os, sys, subprocess, venv
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def py_of(d):
    return os.path.join(d, "venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join(d, "venv", "bin", "python")


def main():
    if sys.version_info < (3, 10):
        sys.exit("ReelMaker needs Python 3.10 or newer (this is %d.%d). Install a newer Python, then run setup again." % sys.version_info[:2])
    data = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.expanduser("~"), ".reelmaker"))
    os.makedirs(data, exist_ok=True)
    py = py_of(data)
    if not os.path.exists(py):
        print("creating", os.path.join(data, "venv"))
        venv.create(os.path.join(data, "venv"), with_pip=True)
    subprocess.check_call([py, "-m", "pip", "install", "-q", "--upgrade", "pip"])
    subprocess.check_call([py, "-m", "pip", "install", "-q", "-r", os.path.join(ROOT, "requirements.txt")])
    env = dict(os.environ, REELMAKER_DATA=data)
    subprocess.call([py, "-c", "import sys; sys.path.insert(0, r'%s'); import tts; getattr(tts, 'ensure_model', lambda: None)()" % HERE], env=env)
    subprocess.call([py, os.path.join(HERE, "make.py"), "-", "doctor"], env=env)
    print("\nPYTHON:", py)
    print("DATA:", data)


if __name__ == "__main__":
    main()
