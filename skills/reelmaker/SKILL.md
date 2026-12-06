---
name: reelmaker
description: Make a short vertical (9:16) animated stickman story video with narration, characters, effects, sound effects, music and captions, from one small story file. Use when the user asks to make, script, preview or render a short video, reel, or explainer with ReelMaker.
---

# ReelMaker

ReelMaker turns one small Python story file into a finished MP4 (720x1280, 30 fps). Characters, effects, sounds, music, lighting and captions all come from the library, so you only write the story.

## First, make sure ReelMaker is set up (do it yourself, do not ask the user to run commands)
1. Find Python 3.10+: try `python --version`, `python3 --version`, `py -3 --version` (on Windows plain `python` may be a Store shortcut; then use `py -3`). Call the working one PYTHON.
2. `PYTHON "${CLAUDE_PLUGIN_ROOT}/studio/setup.py" --check`
   - `READY`: continue.
   - `NOT READY`: tell the user in one sentence ("Setting up ReelMaker once, about 5-10 minutes, ~500 MB"), then run `PYTHON "${CLAUDE_PLUGIN_ROOT}/studio/setup.py"` in the background and report the `[1/4]..[4/4]` steps every minute. Wait for `SETUP DONE`. On `SETUP FAILED`, fix the cause (internet; Debian/Ubuntu: `sudo apt install python3-venv python3-pip`) and rerun.
3. No Python 3.10+ at all: ask the user for a yes, then install: Windows `winget install -e --id Python.Python.3.12`, macOS `brew install python@3.12`, Debian/Ubuntu `sudo apt install python3 python3-venv python3-pip`. Then open a new terminal and repeat from step 1.
4. After setup, run every command with any Python 3.10+ as `PYTHON "${CLAUDE_PLUGIN_ROOT}/studio/make.py" ...`: make.py finds the ReelMaker environment itself.

## Make a video
1. Read `${CLAUDE_PLUGIN_ROOT}/studio/GUIDE.md` (the full story-file reference). Do not read the engine code.
2. Work in the user's project folder, e.g. `videos/NAME/story.py`. Never write files inside `${CLAUDE_PLUGIN_ROOT}`.
3. `PYTHON "${CLAUDE_PLUGIN_ROOT}/studio/make.py" videos/NAME/story.py new`, then write the story.
4. `... voice`, then fix everything `check` reports.
5. `... stills`, then look at `videos/NAME/out/sheet.png` and fix what reads badly (1-2 rounds).
6. `... video` (run it in the background) -> `videos/NAME/NAME.mp4`.
   Shortcut once the story is written: `... all` runs voice (if needed), preview and video in one go.

## Keep the user informed (long steps: first setup, voice, video)
- Before a long step, say what it is and roughly how long it takes (video: ~1 min per 8 s of video; first voice run also downloads ~340 MB once).
- Run long steps in the background. While they run, check `PYTHON ".../make.py" videos/NAME/story.py status` and tell the user the percent and time left in one short line. When it finishes, say so right away with the file path.
- Offer the dashboard once per session: `PYTHON "${CLAUDE_PLUGIN_ROOT}/studio/make.py" videos ui` (run in the background). It opens a page in the browser with every video, live progress bars, the preview sheet, a video player and buttons for each step, so the user can follow along and re-run steps without chat.
- If status says FAILED or "stopped responding", read the end of the output, fix the cause and run the step again.

Tell the user what you verified (check passed, stills looked right) and what you did not (you cannot hear the audio or watch the motion).
