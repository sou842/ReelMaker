# ReelMaker: instructions for Claude

This repo makes short vertical (9:16) animated stickman story videos from one small story file (narration voice, characters, effects, sound, music, captions). The user may be non-technical: use simple English, do the work yourself, and say plainly what you did and what you could not check (you cannot hear audio or watch motion).

## FIRST, in every new session in this folder: make sure ReelMaker is set up
Do this before anything else, even if the user only asked you to "understand the project". Do not wait to be asked, and do not just tell the user to run commands: run them yourself.

1. **Find a Python 3.10+.** Try `python --version`, then `python3 --version`, then `py -3 --version`.
   On Windows, plain `python` may be a Microsoft Store shortcut that prints nothing or opens the Store: if so use `py -3` or the real path (for example `C:\Users\<name>\AppData\Local\Programs\Python\Python312\python.exe`). Call the one that works `PYTHON`.
2. **Check:** `PYTHON studio/setup.py --check`
   - It prints `READY: ...`: tell the user "ReelMaker is set up" and continue with whatever they asked.
   - It prints `NOT READY: ...`: say in one plain sentence what is happening ("Setting up ReelMaker once: installing packages and an offline voice, about 5-10 minutes, ~500 MB"), then run `PYTHON studio/setup.py`. It needs no permission: it only writes to `~/.reelmaker`. Run it in the background and tell the user how it is going every minute or so (the script prints `[1/4] ... [4/4]` steps). When it prints `SETUP DONE`, say so.
   - If it prints `SETUP FAILED`, read the message, fix the cause (usually internet, or on Debian/Ubuntu `sudo apt install python3-venv python3-pip`) and run it again.
3. **No Python 3.10+ at all?** Tell the user and ask for a yes before installing it:
   Windows `winget install -e --id Python.Python.3.12` · macOS `brew install python@3.12` (or the installer from python.org) · Debian/Ubuntu `sudo apt install python3 python3-venv python3-pip`.
   After installing, open a new terminal (so the new Python is found) and continue at step 1.
4. After setup, run every command with any Python 3.10+: `PYTHON studio/make.py ...`. `make.py` finds the ReelMaker environment by itself, so you never need to activate anything or remember which Python has the packages.

## Making a video
- Read `studio/GUIDE.md` (the whole story-file reference). Do not read the engine code unless a story truly needs a new effect.
- Put each video in its own folder, for example `videos/NAME/story.py`. Start it with `PYTHON studio/make.py videos/NAME/story.py new`.
- Steps: `voice` (records narration, then checks) -> fix every problem it lists -> `stills` (look at `out/sheet.png`, fix what reads badly) -> `video`. Or `all` runs voice (if needed), preview and video in one go.
- `video` takes about 1 minute per 8 seconds of video: run it in the background and report progress with `PYTHON studio/make.py videos/NAME/story.py status` (percent and time left) every minute or so. Tell the user right away when it finishes and where the file is.
- The dashboard opens by itself in the browser when `voice`, `video` or `all` starts (tell the user it is there). To open it manually: `PYTHON studio/make.py videos ui`. It is a page with all videos, live progress, a Stop button, the storyboard, problems and a video player.
- Report honestly: say what you verified (check passed, stills looked right) and what you did not (audio, motion).

## Rules
- Never run `git push` (or force-push) unless the user explicitly asks for it in that moment. Never run `git commit` either unless the user asks: leave changes uncommitted and say what changed.
- Do not write generated files into `studio/`, `engine/` or `assets/`; put videos in the user's own folder.
- Do not use any online service that needs a key or sends the user's text elsewhere; everything here runs locally (the Edge voice option is online and for testing only).
