# Studio guide: making a video from a story file

Read only this file. Do not read the engine code unless a story needs a new effect.

## Steps (run from the YT folder; python = tools/venv/Scripts/python.exe)
1. Make `projects/NAME/story.py` (copy `studio/examples/firecracker/story.py`).
2. `python studio/make.py projects/NAME/story.py voice`: makes the narration and word timings, then runs check.
3. `... check`: lists every problem (missing cue word, unknown mood/pose/bg/character, text under captions, cue after shot end). Fix until OK.
4. `... stills` -> `projects/NAME/out/sheet.png` (3 frames per shot). Look at it. `... stills 2 1.5 3.0` = shot 2 at 1.5 s and 3 s.
5. `... video` builds audio + video -> `projects/NAME/NAME.mp4` (run in background, ~1 min per 8 s).

## Story file
```python
from studio import *
MUSIC = "pentatonic"          # music preset in studio/music.py ("none" = silence)
SHOTS = [
  shot("Narration line for this shot.", "fc_backyard_night", night=True, amb=.66, tail=1.5,
       zoom=[(0, 1.16), ("long", 1.4)], camx=360,
       cast=[guy("bro", 545, [(0, "smug"), ("long+0.5", "ko")], flip=-1,
                 poses=[(0, "hold", (635, 720)), ("long+0.5", "idle")], jumps=["long+0.5"], soot="long+0.5")],
       events=[cracker(635, 720, light="every", boom="long+0.5", text="BOOM"),
               text("china", "#1 MAKER", 360, 300, 60, until="every", ding=True)]),
]
```
**Times**: `2.5` seconds, `"bang"` = when that narration word starts, `"the#1"` = 2nd "the", `"bang+0.5"`, `"end-1"`. A wrong word is reported by check.

**Screen**: 720 wide. Ground (feet) y = 990 (`GY`). Characters are 440 tall (head top ~ y 550). Keep text and action above y 1040 (captions below). Left/right characters: x ~170 and ~550.

## shot(line, bg, cast=[], events=[], ...)
- `bg`: file name in assets/backgrounds without .png. A matching `NAME_fg.png` is drawn on top automatically.
- `zoom` 1.15-1.35 (number or [(time, zoom)]), `camx` (number or [(time, x)]).
- `amb` < 1 darkens the scene (lights from events still glow). `night=True` adds blue night tint.
- `tail`: extra seconds after the last word (room for a gag).

## guy(who, x, moods, ...)
- who: tika (hero), bro (red tee, cap), elder, monk, alchemist, emperor, soldier, astronaut, raider, pharaoh.
- moods: `"happy"` or `[(time, mood), ...]`. Moods: calm smug happy joy proud deadpan unimpressed think sly suspicious excited embarrassed nervous chaos shock scream panic pain angry furious dizzy ko tired defeated sad cry worried dots.
- `poses=[(time, name[, arg])]`: idle cheer point_up point thumbsup ears (hands on ears) brace (ears + shaking) panic shrug wave think facepalm hold (arg = (x, y) hand point, or a function t -> (x, y)).
- `jumps=[time, (time, height)]`, `walk=[(time, x0), (time, x1)]` (+ `run=True`), `flip=-1` faces left, `soot=time` burnt face, `hat_off=time`, `look=(dx, dy)` gaze.

## Events (each one brings its own picture, light, shake and sound)
| event | what it does |
|---|---|
| `boom(t, x, y, R=120, big=True, text="BOOM!", text_xy=(x,y))` | explosion + flash + shake + bang sound + music dip |
| `cracker(x, y, light, boom, angle=-30, upright=False, text=)` | firecracker; fuse burns from `light` (hiss) and explodes at `boom` |
| `campfire(x, y, size=92, flare=time)` | fire all shot, warm light, crackle sound |
| `firework(t, x, y, col=(r,g,b))` | rocket rises, bursts at t, whistle + bang |
| `cauldron(x, y, liquid=, boil=time, empty=time)` | bubbling pot, boils harder until `boil`, blown empty at `empty` |
| `smoke(t, x, y, R=150)` | smoke cloud + hiss |
| `monsters(t, flee)` | glowing eyes in the dark, flee at `flee` |
| `crate(x, label=)` | box of fireworks |
| `flying_cap(t, x, y)` | cap flies off |
| `text(t, "WORDS", x, y, size, until=, rot=, col=, ding=True)` | pop-in text |
| `sound(t, "name", gain, **args)` | any sound: bonk thud boing whoosh slide ding horn chop snap gong trombone cheer hiss rumble splash_sfx engine wind jet pop_ shimmer pour match_strike |
| `custom(fn, layer="front", sounds=[(t, "name", gain, {args})])` | escape hatch: `fn(cv, t, at)` draws anything; `at("word")` gives a time |

Drawing tools inside `custom`: `cv.line(pts, w, col)`, `cv.poly(pts, fill=, outline=INK, w=)`, `cv.ellipse(x, y, rx, ry, fill=, outline=INK)`, `cv.dot`, `cv.glow`, `FX.tube(cv, x0, y0, x1, y1, w, col)`, helpers `clamp lerp ease math`. Every drawing must depend only on t (no random, no state).

## Rules of thumb
- Hook in the first 2 s. Calm narrator + chaos on screen = the comedy.
- One clear gag per shot; give it `tail` time. End on a punchline (trombone, facepalm, deadpan).
- If a new effect is needed twice, add it to `studio/studio.py` as an event class instead of copying custom code.
