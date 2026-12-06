# ReelMaker

Short vertical (720x1280, 30 fps) stickman story videos from one small story file: narration, characters, effects, sound effects, music and captions.
Built so an AI assistant (Claude) can make a full video by writing a short story file instead of hundreds of lines of drawing and audio code.

## Quick start
```
pip install -r requirements.txt
python studio/make.py studio/examples/firecracker/story.py voice    # narration + word timings
python studio/make.py studio/examples/firecracker/story.py stills   # preview sheet -> out/sheet.png
python studio/make.py studio/examples/firecracker/story.py video    # full mp4
```
How to write a story: [studio/GUIDE.md](studio/GUIDE.md).

## Layout
- `studio/`: story runtime (`studio.py`), effects (`fx.py`), sound synths (`sfx.py`), music presets (`music.py`), command (`make.py`), guide, examples.
- `engine/`: canvas + camera (`lib.py`), stickguy characters (`stickguy.py`), scene kit (`cast.py`), background painting helpers (`scenery.py`).
- `assets/backgrounds/`: background images (`NAME.png`, optional `NAME_fg.png` foreground layer).

## Known limits
- Windows paths for fonts (Comic Sans Bold, Impact) and ffmpeg (expects `tools/venv/.../imageio_ffmpeg` binary) are hard-coded for now.
- Edge TTS is for testing; a commercially licensed voice is needed before selling.
