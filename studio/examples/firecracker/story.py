from studio import *
TITLE = "How firecrackers were invented (studio test: shots 1, 3, 7)"
MUSIC = "pentatonic"


def bamboo(cv, t, at):          # Tika's bamboo: in hand -> arc into the fire -> gone at the bang
    tt, tb = at("threw"), at("bang")
    if t < tt:
        hx, hy = 230, GY - 230 + 8 * math.sin(t * 3)
        FX.tube(cv, hx - 40, hy + 30, hx + 50, hy - 40, 18)
    elif t < tb:
        k = clamp((t - tt) / .55)
        bx, by = lerp(270, 360, k), lerp(GY - 270, 974, k) - math.sin(math.pi * k) * 90
        dx, dy = math.cos(math.radians(lerp(-40, 8, k))) * 55, math.sin(math.radians(lerp(-40, 8, k))) * 55
        FX.tube(cv, bx - dx, by - dy, bx + dx, by + dy, 18)


def ladle(cv, t, at):
    if t < at("opposite+0.1"):
        b = clamp(t / at("opposite+0.1"))
        hx, hy = 370 + math.cos(t * (3 + 6 * b)) * 40, 845 + math.sin(t * 3) * 12
        cv.line([(hx, hy), (320, 905)], 7, (120, 80, 50), wob=0)


stir = lambda t: (370 + math.cos(t * 4) * 40, 845 + math.sin(t * 3) * 12)

SHOTS = [
    shot("Two thousand years ago in China, people threw bamboo into a fire. It exploded with a bang, and everyone agreed. Perfect. This will scare away monsters.",
         "fc_bamboo_night", night=True, amb=.58, tail=.6, camx=365, zoom=[(0, 1.26), (5.6, 1.16), (8.2, 1.2), (13, 1.28)],
         cast=[guy("tika", 170, [(0, "think"), (.45, "shock"), (1.2, "smug"), ("bang", "scream"), ("bang+0.9", "shock"),
                                 ("agreed-0.2", "happy"), ("perfect", "proud"), ("scare", "smug"), ("monsters", "joy")],
                   poses=[(0, "hold", (230, GY - 230)), ("threw+0.6", "idle"), ("perfect", "cheer"), ("scare", "idle")],
                   jumps=[(.45, 40), ("bang", 110), ("perfect", 30)]),
               guy("bro", 560, [(0, "deadpan"), (.45, "shock"), (1.4, "unimpressed"), ("bang", "scream"), ("bang+0.9", "shock"),
                                ("agreed-0.1", "excited"), ("perfect", "joy"), ("monsters", "proud")],
                   flip=-1, poses=[("agreed-0.1", "point_up")], jumps=[(.45, 25), ("bang", 90), ("perfect+0.1", 25)])],
         events=[campfire(360, 1000, flare="bang"),
                 boom(.45, 360, 960, R=50, big=False),
                 custom(bamboo, sounds=[("threw", "whoosh", .6, {"d": .45, "f": 1600})]),
                 sound("threw+0.55", "hiss", .8, d=1.2),
                 boom("bang", 360, 950, text="BANG!", text_xy=(380, 420)),
                 monsters("this-0.3", "monsters+0.1"),
                 text("perfect", "PERFECT.", 360, 360, 84, until="this-0.1", col=(255, 255, 255), ding=True)]),

    shot("It did not help them live forever. It did the opposite. They had just invented gunpowder.",
         "fc_alchemy_lab", amb=.85, tail=1.2, zoom=[(0, 1.2), ("opposite", 1.36), ("opposite+0.1", 1.18), (8.9, 1.28)],
         cast=[guy("alchemist", 480, [(0, "happy"), (1.0, "nervous"), ("it#1-0.2", "panic"), ("opposite+0.1", "ko"),
                                      ("opposite+1.7", "dizzy"), ("invented", "proud")],
                   flip=-1, poses=[(0, "hold", stir), ("opposite+0.1", "idle"), ("invented", "thumbsup")],
                   jumps=[("opposite+0.1", 120)], soot="opposite+0.1")],
         events=[cauldron(300, 975, liquid=(160, 150, 110), boil="opposite+0.1", empty="opposite+0.1"),
                 custom(ladle),
                 boom("opposite+0.1", 300, 855, R=190, text="BOOM!", text_xy=(360, 360), smoke_col=(150, 146, 146)),
                 smoke("opposite+0.4", 300, 915),
                 sound("opposite+0.2", "gong", .5, f=73, d=3.0),
                 text("gunpowder", "GUNPOWDER", 360, 250, 90, rot=-3, col=(255, 214, 64), ding=True)]),

    shot("Today, China makes most of the world's fireworks. And every year, someone still holds one a little too long.",
         "fc_backyard_night", night=True, amb=.66, tail=2.6,
         zoom=[(0, 1.16), ("every-0.1", 1.24), ("long+0.45", 1.42), ("long+0.5", 1.26), (10.3, 1.32)],
         camx=[(0, 360), ("every-0.1", 390), ("long+0.5", 420), (10, 400)],
         cast=[guy("bro", 545, [(0, "smug"), ("fireworks", "proud"), ("every-0.1", "sly"), ("holds", "smug"), ("long+0.5", "ko"),
                                ("long+1.9", "deadpan")],
                   flip=-1, poses=[(0, "hold", (635, GY - 270)), ("long+0.5", "idle")], jumps=[("long+0.5", 60)],
                   soot="long+0.5", hat_off="long+0.5"),
               guy("tika", 200, [(0, "happy"), ("every-0.1", "nervous"), ("still", "worried"), ("little", "panic"),
                                 ("long+0.5", "shock"), ("long+1.7", "unimpressed")],
                   poses=[("still", "panic"), ("long+0.5", "idle"), ("long+1.7", "facepalm")])],
         events=[crate(320),
                 cracker(635, GY - 270, light="every-0.1", boom="long+0.5", text="BOOM", text_xy=(450, 330)),
                 flying_cap("long+0.5", 545, GY - 420),
                 text("china", "#1 MAKER: CHINA", 360, 300, 60, until="every-0.2", rot=-3, col=(255, 214, 64), ding=True),
                 text("little", "THROW IT!", 220, 360, 60, until="long+0.5", rot=6, col=(255, 255, 255)),
                 sound("little", "slide", .3, f0=500, f1=1400, d=.8),
                 sound("long+1.6", "trombone", .7)]),
]
