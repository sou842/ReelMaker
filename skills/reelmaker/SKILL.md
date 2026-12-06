---
name: reelmaker
description: Make a short vertical (9:16) animated stickman story video with narration, characters, effects, sound effects, music and captions, from one small story file. Use when the user asks to make, script, preview or render a short video, reel, or explainer with ReelMaker.
---

# ReelMaker

ReelMaker turns one small Python story file into a finished MP4 (720x1280, 30 fps). Characters, effects, sounds, music, lighting and captions all come from the library, so you only write the story.

## First time on this machine
Run once (takes a few minutes; downloads Python packages and a ~340 MB offline voice model):
```
python "${CLAUDE_PLUGIN_ROOT}/studio/setup.py" "${CLAUDE_PLUGIN_DATA}"
```
On Mac/Linux the command is often `python3`: if `python` is not found, use `python3` (needs Python 3.10 or newer; check with `python3 --version`). Only this first step uses the system Python; after that always use the `PY` it prints.
It prints `PYTHON: <path>`. Use that python for every command below (call it PY). If `PY` already exists at `${CLAUDE_PLUGIN_DATA}/venv/Scripts/python.exe` (Windows) or `${CLAUDE_PLUGIN_DATA}/venv/bin/python`, skip setup.
Set the env var `REELMAKER_DATA="${CLAUDE_PLUGIN_DATA}"` on every command so the voice model is found.

## Make a video
1. Read `${CLAUDE_PLUGIN_ROOT}/studio/GUIDE.md` (the full story-file reference). Do not read the engine code.
2. Work in the user's project folder, e.g. `videos/NAME/story.py`. Never write files inside `${CLAUDE_PLUGIN_ROOT}`.
3. `PY "${CLAUDE_PLUGIN_ROOT}/studio/make.py" videos/NAME/story.py new`, then write the story.
4. `... voice`, then fix everything `check` reports.
5. `... stills`, then look at `videos/NAME/out/sheet.png` and fix what reads badly (1-2 rounds).
6. `... video` (run it in the background) -> `videos/NAME/NAME.mp4`.

Tell the user what you verified (check passed, stills looked right) and what you did not (you cannot hear the audio or watch the motion).
