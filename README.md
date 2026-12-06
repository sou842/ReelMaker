# ReelMaker

Short vertical (720x1280, 30 fps) stickman story videos from one small story file: narration, characters, effects, sound effects, music and captions.
Built so an AI assistant (Claude) can make a full video by writing a short story file instead of hundreds of lines of drawing and audio code.

## Fastest way: let Claude set it up
Clone this repo, open the folder in Claude Code and say **"set it up"** (or just "understand this project").
Claude reads `.claude/CLAUDE.md`, checks for Python 3.10+ (and offers to install it if missing), runs `studio/setup.py` once (about 5-10 minutes, ~500 MB: packages + offline voice) and tells you when it is ready. You do not run any command yourself.

## Install as a Claude Code plugin
```
/plugin marketplace add sou842/ReelMaker
/plugin install reelmaker@reelmaker
```
Then ask Claude: "make a ReelMaker video about how coffee was discovered". The first run sets up Python packages and the offline voice.

## Use without Claude
```
python studio/setup.py ~/.reelmaker                      # once (use python3 on Mac/Linux; needs Python 3.10+): venv + packages + voice model (prints the python to use)
python studio/make.py videos/coffee/story.py new         # starter story
python studio/make.py videos/coffee/story.py voice       # narration + word timings + check
python studio/make.py videos/coffee/story.py stills      # preview sheet -> out/sheet.png
python studio/make.py videos/coffee/story.py video       # full mp4
python studio/make.py videos ui                          # dashboard in the browser (see below)
python studio/make.py videos/coffee/story.py all         # voice + preview + video in one go
```
How to write a story: [studio/GUIDE.md](studio/GUIDE.md). Example: [studio/examples/firecracker/story.py](studio/examples/firecracker/story.py).

**Dashboard:** every video with its pipeline (Voice, Check, Preview, Video; steps marked outdated after you edit the story), live progress with time left and a Stop button, a Problems tab, a storyboard with frames and narration per shot, video player and download, story file, log, a New video button and a system check. Light and dark themes.

Testing a new install? Follow [TESTING.md](TESTING.md).

## Layout
- `studio/`: story runtime (`studio.py`), effects (`fx.py`), sound synths (`sfx.py`), music (`music.py`), voice (`tts.py`), background painter (`paint.py`), command (`make.py`), setup, guide, examples, fonts.
- `skills/reelmaker/` + `.claude-plugin/`: the Claude Code plugin.
- `engine/`: canvas + camera (`lib.py`), stickguy characters (`stickguy.py`), scene kit (`cast.py`), background painting helpers (`scenery.py`).
- `assets/backgrounds/`: background images (`NAME.png`, optional `NAME_fg.png` foreground layer).

## Known limits
- Voice: Kokoro-82M (Apache-2.0) offline by default. `VOICE_ENGINE = "edge"` uses Microsoft Edge TTS, for testing only (not for commercial use).
- Fonts: Comic Neue and Anton (SIL Open Font License, in studio/fonts).
- Characters face the front only; tested on Windows so far.
