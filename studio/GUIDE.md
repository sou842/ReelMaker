# ReelMaker guide: a full video from one story file

Read only this file. Do not read the engine code unless a story truly needs a new kind of effect.

## Steps (`python` = the Python that has requirements.txt installed; MK = `python <ReelMaker>/studio/make.py`)
1. `MK projects/NAME/story.py new` writes a starter story. Edit it (format below).
2. `MK projects/NAME/story.py voice` records the narration + word timings, then runs check.
3. `MK ... check` lists every problem (bad cue word, unknown mood/pose/prop/animal/sound/background, wrong sound args, text under the captions, cue after the shot ends) plus warnings (character pushed off screen). Fix until OK.
4. `MK ... stills` -> `projects/NAME/out/sheet.png` (3 frames per shot). LOOK at it and fix what reads badly. `MK ... stills 2 1.5 3.0` = shot 2 at 1.5 s and 3.0 s.
5. `MK ... video` -> `projects/NAME/NAME.mp4` (run in background; ~1 min per 8 s of video).
Progress: every long step prints `[video]  42%  rendering frames ... ~3 min left` lines and writes `build/status.json`; `MK ... status` prints it.
Shortcut: `MK ... all` runs voice (only if needed), preview and video in one go and stops at the first failure.
Dashboard: opens by itself in the browser when voice/video/all starts (REELMAKER_NO_BROWSER=1 stops that); `MK projects ui` opens it by hand. One simple page per video: a progress bar with time left and Stop while working, a plain list of problems with Copy for Claude when something is wrong, the finished video with Download, and every shot with its narration.
Other: `MK - backgrounds` lists built-in backgrounds, `MK - doctor` checks the install.

## Length and pacing
- Narration speed is about 2.8 words per second. 45-60 s video = 120-170 words in total, 5-7 shots of 18-28 words.
- Shot length = its narration + `tail` (extra seconds for a gag after the last word, usually 0.6-2.5).
- Hook in the first 2 s. Calm narrator + chaos on screen = the comedy. One clear gag per shot. End on a punchline (trombone, facepalm, deadpan).

## Story file
```python
from studio import *
MUSIC = "pentatonic"                 # or "none"
BACKGROUNDS = {"et_hills": dict(sky="day", ground="grass", far="hills", fg="grass", items=[("tree", 70), ("hut", 640, .8)])}
SHOTS = [
  shot("Today, Bro holds a firecracker a little too long.", "et_hills", tail=2.0,
       zoom=[(0, 1.16), ("long", 1.35)],
       cast=[guy("bro", 545, [(0, "smug"), ("long+0.5", "ko")], flip=-1,
                 poses=[(0, "hold", (635, 720)), ("long+0.5", "idle")], jumps=["long+0.5"], soot="long+0.5")],
       events=[cracker(635, 720, light="holds", boom="long+0.5", text="BOOM"),
               text("today", "TODAY", 360, 300, 70, until="holds", ding=True)]),
]
```

**Times** (anywhere a time is asked): `2.5` = seconds into the shot. `"bang"` = when the word "bang" starts. Matching ignores case and punctuation.
`"the#0"` is the 1st "the", `"the#1"` the 2nd, `"the#2"` the 3rd (counting starts at 0). `"bang+0.5"`, `"bang-0.2"` shift it. `"end"`, `"end-1"` = end of the shot.

**Screen**: 720 wide x 1280 tall. Ground (feet) y = 990 = `GY`. Characters are 440 tall (head top ~ y 550). Typical x: left 170, right 550, centre 360.
Keep all text and action above y 1040 (captions are below). Camera: `zoom` 1.15-1.35 keeps two characters at x 170/550 on screen; with zoom 1.4 keep them within x 220-500. `camx` moves the view centre; check warns if someone is cut off.

## shot(line, bg, cast=[], events=[], ...)
- `bg`: a background name (built-in, or one from BACKGROUNDS). Its `NAME_fg.png` layer is drawn in front automatically.
- `zoom` (number or [(time, zoom)]), `camx` (number or [(time, x)]), `amb` < 1 darkens (event lights still glow), `night=True` blue tint, `tail`.
- `cam=[(time, zoom, x, y[, how]), ...]` camera CUTS and close-ups inside one shot (overrides zoom/camx). `y` = world y shown at the screen centre (`None` = keep the ground where it is); `how` = `"cut"` (default, jumps) or seconds (eases there). Example: wide `(0, 1.8, 360, 690)`, then a phone close-up `(1.7, 3.4, 235, 775)`, then back to wide. Objects are vector, so they stay sharp at zoom 3. Check does not warn about cut-off people while the camera is a deliberate close-up.

## guy(who, x, moods, ...)
- who: tika (hero, black tee), bro (brother, red tee, cap: the one who suffers), elder, monk, alchemist, emperor, soldier, astronaut, raider, pharaoh.
- moods: `"happy"` or `[(time, mood), ...]`. All moods:
  smug happy joy proud deadpan unimpressed think sly suspicious excited embarrassed nervous shock scream panic pain angry furious dizzy ko tired defeated sad cry worried dots
- `poses=[(time, name[, arg])]`: idle cheer point (forward) point_up thumbsup wave shrug hips think facepalm drink eat offer ears (hands on ears) brace (ears + shaking) panic hold.
  `hold` arg = (x, y) world point for the hand, or a function t -> (x, y). For a held prop, put a `prop` at the same point.
- `jumps=[time or (time, height)]`, `walk=[(time, x0), (time, x1)]` (+ `run=True`; poses apply when not walking), `flip=-1` faces left,
  `sit=40` lowers him behind a desk (legs hidden by the `fg="deskfront"` desk panel). Pose `type` (arg `(x, y)` on the desk): both hands on the desk, fingers jittering.
  MOTION (automatic): poses blend smoothly (arms overshoot a little); jumps crouch, stretch, hang and land with a squash + dust + thud (takeoff is AT the given time); walks speed up and slow down, feet never slide, the body leans into the move.
- `hits=[(time, kind[, {opts}])]`: reactions with real gravity, bounce and slide. kind: `bonk` (head hit: squash, hop back, dizzy stars) | `flatten` (pancake, then pops back) | `knock` (launched, tumbles, bounces, lies; face/arms/shake/thud/impact star are automatic).
  opts: `dir` ("left"/"right", default away from where he faces), `force` (1 = normal, 1.5 = far), `get_up` (time spec to stand up dizzy; without it he stays down). A knock at force 1 travels ~330 px: keep it on screen.
  `vibrate=time` or `(t0, t1)` (shaking all over: too much coffee, fear), `soot=time` (burnt face), `hat_off=time`, `look=(dx, dy)` gaze.

## Events (each brings its own picture + light + shake + sound)
| event | what it does |
|---|---|
| `boom(t, x, y, R=120, big=True, text="BOOM!", text_xy=(x,y))` | explosion, flash, shake, bang, music dip. `text=None` = no word. `big=False` = small pop |
| `cracker(x, y, light, boom, angle=-30, upright=False, text="BOOM")` | firecracker; fuse burns (hiss) from `light`, explodes at `boom` |
| `campfire(x, y, size=92, flare=time)` | fire + warm light + crackle all shot; `flare` = moment the fire jumps up |
| `firework(t, x, y, col=(r,g,b))` | rocket rises 0.7 s, bursts at t |
| `smoke(t, x, y, R=150)` | smoke cloud (R = radius; 80 is small, 150 big) centred at y |
| `cauldron(x, y, liquid=, boil=time, empty=time)` | bubbling pot |
| `monsters(t, flee)` | glowing eyes in the dark; they run at `flee` |
| `animal(kind, x, flip=1, s=1, walk=, dance=time, jump=[times], eyes_at=[(time, "happy"/"shock"/"dizzy")])` | goat dog cat chicken cow horse (side view, on the ground) |
| `prop(kind, x, y, t=appear, until=gone, s=1, fly=[(time, (x, y), arc)], spin=deg/s, n=, label=, layer=, throw=(time, vx, vy), ground=y, bounce=.45)` | cup mug bush basket book phone moneybag coin sign rock box bottle bowl berry bomb lightbulb scroll sword apple letter. (x, y) = bottom centre. `fly` moves it along a path; `throw=(time, vx, vy)` uses gravity (vy<0 = up; (time,0,0) drops it): it bounces, thuds on each landing, and round things (apple coin bomb rock) roll. `ground` = floor y |
| `pile(kind, x, y, n, t, every=.25, cols=3)` | n props appear one by one, stacked (9 cups, gold coins...) |
| `route(t0, t1, [(x, y, "Name"), ...], title=, until=)` | travel map panel; dashed line grows through the stops (screen coords) |
| `crate(x, label=)`, `flying_cap(t, x, y)` | fireworks box; a cap flying off |
| `text(t, "WORDS", x, y, size=70, until=, rot=, col=, ding=True)` | pop-in text |
| `sound(t, name, gain=.6, **args)` | any sound (list below); check reports the right args if wrong |
| `laptop(x, y, s=1, screen="doc"/"mail"/"chat"/"sheet"/"blank" or [(time, name)], typing=(t0, t1), title=, badge="99+", t=, until=)` | laptop, screen faces the audience; typing = key clicks + document fills with text. (x, y) = front-bottom centre on the desk |
| `phone(x, y, s=1, msgs=[(time, "text", "in"/"out")], t=, until=)` | phone standing on the desk with a chat; "in" messages buzz + ping. Text is tiny: use a `cam` close-up |
| `planner(x, y, s=1, tags=[(time, "BLUE", (r,g,b))], title=)` | open day-planner; colour blocks slide into the time rows (paper sound) |
| `timer(x, y, s=1, t0=, t1=, label=)` / `sign_card(x, y, "ASSIGNMENT", "20 MIN", s=1, t=)` | stopwatch with a shrinking red slice (ticks, ding at t1) / folded table sign |
| `desk_lamp(x, y, s=1, on=time, flip=1, flicker=(t0, t1), cone=True, k=.55)` | desk lamp with a warm light cone (click when switched on); flip=-1 points right |
| `floaters(x, y, t0=, until=, kinds=("chat","mail","doc","bell","alert"), n=4, r=190)` | icons popping in and orbiting a head (overload) |
Desk scenes: world desk top is about y 780-841; put props at y ~ 826-834. Wide shot `cam=[(0, 1.8, 360, 690)]`, character `guy("tika", 360, ..., sit=40, poses=[(0, "type", (400, 815))])`.
| `custom(fn, layer="front", sounds=[(t, name, gain, {args})])` | escape hatch: `fn(cv, t, at)` draws anything; `at("word")` gives a time. layer: back (behind people) front bright (after lighting) top (over everything) |

Sounds: key_click buzz notify click page bang big_boom small_pop thud bonk boing whoosh slide pop_ chop ding snap horn rumble scrape sigh engine sputter wind fall_whistle flap splash_sfx trombone cheer jet chord_hit tick fan waves belt hiss fire_crackle bubbling pour whistle_up sparkle_tail gong shimmer match_strike.
Most need no args. Need `d=` seconds: belt bubbling cheer engine fall_whistle fan fire_crackle flap hiss jet pour rumble scrape sputter waves wind. `slide` needs `f0=`, `f1=` (Hz, e.g. 500 -> 1400 rising). `chord_hit` needs `freqs=[Hz, ...]`.

Drawing inside `custom`: `cv.line(pts, w, col, wob=0)`, `cv.poly(pts, fill=, outline=INK, w=, wob=0)`, `cv.ellipse(x, y, rx, ry, fill=, outline=INK, w=, wob=0)`, `cv.dot(x, y, r, col)`, `cv.glow(x, y, r, col, k)`, `draw_prop(cv, kind, x, y, s)`, `FX.tube(cv, x0, y0, x1, y1, w, col)`; helpers `clamp lerp ease math`. Draw only from t (no random, no saved state).

## Backgrounds
Built-in names: `MK - backgrounds` (demo_meadow demo_desert demo_snow demo_citynight demo_village demo_beach demo_room demo_cafe demo_shop demo_lab demo_temple demo_palace, plus painted ones for China, Egypt, streets...).
New ones: add to `BACKGROUNDS = {name: spec}`; they are painted automatically into `projects/NAME/backgrounds/` (repainted when the spec changes). `{"image": "path/pic.jpg"}` uses your own picture (centre-cropped to 9:16).
```
sky     : day | dusk | sunset | night                    ground : grass | sand | dirt | stone | snow | road | floor_wood
far     : hills | mountains | dunes | sea | forest | city | None
indoor  : None | apartment (kitchen + door + fridge, best looking) | bedroom (NIGHT, desk scene: bed, cork board, moon window) | study (DAYLIGHT, same desk scene, sun slants) | room | cafe | shop | lab | classroom | temple | palace   (replaces sky/far/ground, adds furniture; furniture=False = bare)
items   : [(kind, x[, scale]), ...]  x = 0..720, scale 0.5-1.3; keep x 230-490 empty so characters read
  outdoor: tree pine bush rock palm house hut tent lamp cactus well sign ("fence", x0, x1)
  indoor : window door shelf table desk counter bench plant lamp_floor lamp_hang picture board menu column banner throne arch lantern
  home (detailed): fridge kitchen_run cabinets_up door plant_tall wshelf notes pendant desk_pc sofa rug switch frame_art  (kitchen_run + cabinets_up: same x and scale; scale ~.65)
fg      : none | grass | bushes | rocks | plants | snow | deskfront (desk panel in front of a sitting person; use with bedroom/study)   (front layer over the characters' feet)
look    : painted (default: paint texture, hand-drawn wobble, soft shadows under every object, muted colours) | flat (old clean vector look)
dim     : darkness 0-255 of the night overlay for dark indoor rooms (default 90)
palette : {sky_top, sky_bot, cloud, far, ground_top, ground_bot, wall, wall2, floor} as (r,g,b)   dark=True: night indoors
```

## When something is missing
If a story needs a new effect twice, add an event class to `studio/studio.py` (see `prop` / `animal`) instead of copying custom code.
