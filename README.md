# ReelMaker

Make short vertical (9:16) animated stickman story videos from one small text file.
You write (or ask Claude to write) a **story file**: the narration, who is on screen, what happens. ReelMaker does the rest: offline voice, characters, effects, sound effects, music, lighting, captions and the final MP4 (720x1280, 30 fps, ready for Reels, Shorts and TikTok).

It is built so an AI assistant like Claude Code can make a complete video with very little work: a story file is a few dozen lines instead of hundreds of lines of drawing and audio code.

- Everything runs on your computer. No account, no API key, no cloud service.
- Offline narration (Kokoro voice), word-timed captions, 10 ready characters, 30+ sound effects, music, painted backgrounds.
- A browser dashboard shows live progress, problems and the finished video.

## Quick start (recommended): let Claude set it up
1. Install [Claude Code](https://claude.com/claude-code) and clone this repo: `git clone https://github.com/sou842/ReelMaker.git`
2. Open the folder in Claude Code and say **"set it up"** (or "understand this project").
3. Claude reads `.claude/CLAUDE.md`, finds Python 3.10+ (and asks before installing it if it is missing), and runs the one-time setup: about 5-10 minutes and ~500 MB (Python packages + the offline voice). You do not type any command.
4. Then ask: **"Make a ReelMaker video about how coffee was discovered."**

Claude writes the story, checks it, makes a preview, renders the video and opens the dashboard so you can watch progress. A 60-second video takes about 8 minutes to render.

## Install as a Claude Code plugin (use it in any folder)
```
/plugin marketplace add sou842/ReelMaker
/plugin install reelmaker@reelmaker
```
Restart Claude Code, then ask for a video as above. The first run does the same one-time setup.

## Use without Claude
Needs Python 3.10 or newer (`python3` on Mac/Linux, `py -3` on Windows if `python` is not found).
```
python studio/setup.py                                   # once: private environment + packages + voice (checks only: add --check)
python studio/make.py videos/coffee/story.py new         # write a starter story
python studio/make.py videos/coffee/story.py voice       # record narration + word timings, then check the story
python studio/make.py videos/coffee/story.py stills      # preview picture sheet -> videos/coffee/out/sheet.png
python studio/make.py videos/coffee/story.py video       # render the mp4
python studio/make.py videos/coffee/story.py all         # voice + preview + video in one go
python studio/make.py videos ui                          # open the dashboard
```
`make.py` finds the ReelMaker environment by itself, so you never activate anything. `python studio/make.py - doctor` checks the install.

## What a story looks like
```python
from studio import *
MUSIC = "pentatonic"
SHOTS = [
  shot("Today, Bro holds a firecracker a little too long.", "demo_meadow", tail=2.0,
       zoom=[(0, 1.16), ("long", 1.35)],
       cast=[guy("bro", 545, [(0, "smug"), ("long+0.5", "ko")], flip=-1,
                 poses=[(0, "hold", (635, 720)), ("long+0.5", "idle")], soot="long+0.5")],
       events=[cracker(635, 720, light="holds", boom="long+0.5", text="BOOM")]),
]
```
Events are tied to words in the narration (`"long+0.5"` = half a second after the word "long"). One event brings its own picture, light, shake and sound. The full reference is [studio/GUIDE.md](studio/GUIDE.md); a complete example is [studio/examples/firecracker/story.py](studio/examples/firecracker/story.py).

## The dashboard
Opens by itself when a video starts (set `REELMAKER_NO_BROWSER=1` to stop that), or run `python studio/make.py videos ui`. One simple page per video:
- a progress bar with time left and a Stop button while it works,
- a plain list of problems with **Copy for Claude** when something is wrong,
- the finished video with Download and Show in folder,
- every shot with its narration.

It only listens on your own computer (127.0.0.1).

## Requirements
- Windows, macOS or Linux, about 2 GB free disk space, internet for the one-time setup only.
- Python 3.10+ (packages are installed into a private environment in `~/.reelmaker`; nothing touches your system Python).
- Tested on Windows so far; Mac and Linux are expected to work and are being tested.

## Folders
- `studio/`: story runtime, effects, sounds, music, offline voice, background painter, `make.py`, setup, dashboard, guide, example, fonts.
- `engine/`: canvas and camera, stickman characters, scene kit, background helpers.
- `skills/reelmaker/` + `.claude-plugin/`: the Claude Code plugin. `.claude/CLAUDE.md`: instructions Claude follows in this repo.
- `assets/backgrounds/`: background images. Your own videos go in their own folder (for example `videos/NAME/`), never inside `studio/`.

## Testing a new install
Follow [TESTING.md](TESTING.md) (30-45 minutes, includes questions to send back).

## Troubleshooting
- **"python not found"**: try `python3` or `py -3`, or install Python 3.10+ from python.org.
- **Setup failed**: read the last lines it printed. Usually the internet; on Debian/Ubuntu run `sudo apt install python3-venv python3-pip`. Then run setup again.
- **Check everything**: `python studio/setup.py --check` and `python studio/make.py - doctor`.
- **A step looks stuck**: `python studio/make.py videos/NAME/story.py status`, or open the dashboard.
- **Problems in a story**: `voice` or `check` lists each one in plain words; fix them and run again.

## Known limits
- Characters face the front only (no side view yet).
- Narration is the offline Kokoro-82M voice (Apache-2.0). `VOICE_ENGINE = "edge"` uses Microsoft Edge TTS online, for testing only, not for commercial use.
- Fonts: Comic Neue and Anton (SIL Open Font License, in `studio/fonts`).
- Audio quality and motion are checked by measurements and still pictures; listen to and watch the result before you publish.
