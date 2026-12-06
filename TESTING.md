# Testing ReelMaker: a guide for testers

Thank you for helping. This takes about 30-45 minutes, most of it waiting.
You will install ReelMaker, make one short video, and send back a few notes. Nothing here changes your other files.

## Before you start
- A computer with Windows, Mac or Linux and about **2 GB free disk space**.
- **Python 3.10 or newer.** Check in a terminal: `python --version` (on Mac/Linux try `python3 --version`).
  No Python, or older than 3.10? Install it from https://www.python.org/downloads/ first.
- **Claude Code** installed and signed in (for Test A).
- A notepad to write down times and anything odd.

## Test A: as a Claude Code plugin (the main test)
1. Make a new empty folder, for example `reel-test`, and open Claude Code in it.
2. Type these two lines (one at a time):
   ```
   /plugin marketplace add sou842/ReelMaker
   /plugin install reelmaker@reelmaker
   ```
3. Close Claude Code and open it again in the same folder.
4. Type: **Make a ReelMaker video about how tea was discovered.**
5. Let Claude work. The first time it sets things up and downloads a voice (~500 MB in total), which can take 5-15 minutes.
   Then it writes the story, checks it, makes a preview and renders the video.
6. When Claude mentions the **dashboard**, say yes. A page opens in your browser with a progress bar and a video player.
7. Watch the finished video (it is saved as `videos/<name>/<name>.mp4` in your folder).

## Test B: without Claude (only if you have 10 extra minutes)
In a terminal (use `python3` instead of `python` on Mac/Linux if needed):
```
git clone https://github.com/sou842/ReelMaker.git
cd ReelMaker
python studio/setup.py
```
It ends with a line `PYTHON: <path>`. Use that path instead of `python` below:
```
<PYTHON> studio/make.py videos/test/story.py new
<PYTHON> studio/make.py videos/test/story.py voice
<PYTHON> studio/make.py videos ui
```
The last command opens the dashboard. Click **Make the video** and watch the progress bar.

## Please write down and send back
| Question | Your answer |
|---|---|
| Computer + system (e.g. "MacBook M2, macOS 15", "Windows 11 laptop") | |
| Did the two install lines work? (copy any red/error text) | |
| Did Claude start making the video by itself, or did you have to type `/reelmaker:reelmaker`? | |
| How long did the first-time setup take? | |
| How long from your request to the finished video? | |
| Did you always know what was happening, or were there long silent waits? Where? | |
| Did the dashboard open and show progress? | |
| The video: does the voice sound OK? Do the bangs/sounds match the words? Anything that looks broken? | |
| Anything confusing, slow or annoying? | |

## If something goes wrong
- **"python not found"**: use `python3`, or install Python 3.10+.
- **Check the install**: `<PYTHON> studio/make.py - doctor` (Test B) or ask Claude "run the ReelMaker doctor". It lists anything missing.
- **It seems stuck**: ask Claude "what is the ReelMaker status?" or open the dashboard. A step that stopped will say so.
- Copy the whole error message (not a summary) and a screenshot if you can. That is the most useful thing you can send.
