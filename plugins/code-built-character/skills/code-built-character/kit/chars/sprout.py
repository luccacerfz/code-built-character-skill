"""Sprout: a small, original example character for the kit.

A turnip with a leaf crown, big eyes, a satchel and boots. It is deliberately simple, and it exercises every stage
of the pipeline: SDF bodies meshed by surface nets and by dual contouring, tubes for leaves and limbs, skin weights
by chain, eyes with a pupil and a hinged lid, two-bone IK legs that stay planted, spring chains for the leaves, a
dust effect, three clips (idle loop, hop, hit) and the probes that gate them.

Read this file as the template for a new character: the build only needs the names declared below.

    ID, TITLE, TAGLINE, HEIGHT, LOD_RATIO, VIEW, TEX, CREDITS    labels and sizes
    BONES, parts(), EFFECTS, SPRINGS                               what the character is made of
    clips(), animate(sk, clip)                                     what it does
    PROBES, CLOSED_MESHES                                          what the gates measure
"""
import math

import numpy as np

import core
import fx as F
from anim import Clip, FPS, jelly
from core import Part, TAU, blob, chain_weights, sd_capsule, sd_ellipsoid, smin, srgb, tube
from face import eye_bones, eye_parts, pose_eye
from rig import Bone, Pose, Spring, chain, one

ID = "SPROUT"
TITLE = "Sprout"
TAGLINE = "An original example character, built entirely in code"
HEIGHT = 0.52
LOD_RATIO = 0.40
VIEW = dict(dist=1.9, target=0.26, pedestal=0.5, shake=0.8)
TEX = {"Body": 1024, "Eyes": 128}
CREDITS = [
    ("Character", "Sprout, an original example drawn for this kit"),
    ("Method", "signed distance fields, dual contouring, Rigify, a numpy texture bake"),
]
CLOSED_MESHES = ["Body"]            # verify.mjs: these meshes must have no open edge at all

SIDES = ((1, ".L"), (-1, ".R"))      # +X is the character's left


def mirror(p, s):
    return (s * p[0], p[1], p[2])


# ================================================================ colour: base, shadow, lit (sRGB hex)
core.TONES.update({
    "turnip": ("#d79ec3", "#9a5d93", "#f4cfe3"),
    "leaf": ("#5ea35a", "#2e6a47", "#9bd47c"),
    "satchel": ("#b0763c", "#6e4322", "#dba365"),
    "boot": ("#6e4d3c", "#3e271e", "#9a7460"),
    "eye": ("#fff7e8", "#cdbfae", "#ffffff"),
})
core.CREASE.update({"turnip": "#5a2f6e", "leaf": "#1c3f3a", "satchel": "#3d2216", "boot": "#241410", "eye": "#8a7a6a"})

# ================================================================ skeleton (metres, character space)
HIPS = (0.0, 0.0, 0.17)
BODY0, BODY1 = (0.0, 0.0, 0.08), (0.0, 0.0, 0.34)     # the body bone starts at the bottom: a squash keeps the sole down
FACE = (0.0, -0.11, 0.27)
EYE = (0.058, -0.112, 0.285)
EYE_R = 0.034
LEAF = [(0.03, 0.0, 0.335), (0.10, 0.0, 0.395), (0.19, 0.0, 0.425)]
SPROUT = [(0.0, 0.01, 0.34), (0.0, 0.02, 0.43), (0.0, 0.05, 0.52)]
ARM = [(0.13, -0.01, 0.245), (0.195, -0.045, 0.175), (0.215, -0.06, 0.135)]
HIP, KNEE, ANKLE, TOE = (0.062, 0.0, 0.115), (0.062, -0.02, 0.068), (0.062, 0.0, 0.028), (0.062, -0.07, 0.014)

HAND_C = (0.213, -0.058, 0.142)                          # the centre of the hand ball

FOLLOW = ["Face", "sprout.01", "leaf.01.L", "leaf.01.R", "arm.L", "arm.R"]    # sit on the body: they ride its squash


def bones():
    b = [one("Hips", HIPS, None, up=0.04),
         Bone("Body", BODY0, BODY1, "Hips"),                   # a leaf bone: only leaf bones are scaled
         one("Face", FACE, "Hips", up=0.04)]
    for s, side in SIDES:
        b += eye_bones(side, mirror(EYE, s), "Face")
        b += chain(["leaf.01" + side, "leaf.02" + side], [mirror(p, s) for p in LEAF], "Hips")
        b += chain(["arm" + side, "hand" + side], [mirror(p, s) for p in ARM], "Hips")
        b += chain(["thigh" + side, "shin" + side], [mirror(p, s) for p in (HIP, KNEE, ANKLE)], "Hips")
        b.append(Bone("foot" + side, mirror(ANKLE, s), mirror(TOE, s), "shin" + side))
    b += chain(["sprout.01", "sprout.02"], SPROUT, "Hips")
    return b


BONES = bones()


# ================================================================ geometry
def sd_rbox(p, c, half, r):
    """Box of outer half-size `half` with edges rounded by r."""
    q = np.abs(p - np.asarray(c, float)) - np.asarray(half, float) + r
    return np.linalg.norm(np.maximum(q, 0.0), axis=-1) + np.minimum(q.max(-1), 0.0) - r


def body_part():
    def sdf(p):
        d = sd_ellipsoid(p, (0, 0, 0.215), (0.150, 0.140, 0.140))
        d = smin(d, sd_ellipsoid(p, (0, 0.0, 0.115), (0.090, 0.090, 0.060)), 0.05)       # the turnip's belly
        return smin(d, sd_capsule(p, (0, 0.005, 0.33), (0, 0.01, 0.365), 0.032, 0.026), 0.03)   # the crown the leaves grow from

    v, f = blob(sdf, (-0.21, -0.19, 0.04), (0.21, 0.19, 0.40), 0.0055)
    return Part(v, f, None, "Body", mesh="Body", group="body", region="skin", tone="turnip")


def satchel_part():
    def sdf(p):                                                   # two rounded boxes, joined with a hard union: a real crease
        return np.minimum(sd_rbox(p, (0, 0.128, 0.200), (0.060, 0.030, 0.050), 0.010),
                          sd_rbox(p, (0, 0.134, 0.236), (0.064, 0.032, 0.020), 0.008))

    v, f = blob(sdf, (-0.09, 0.08, 0.14), (0.09, 0.18, 0.28), 0.0035, sharp=True)
    return Part(v, f, None, "Body", mesh="Body", group="satchel", region="leather", tone="satchel")


def leaf_part(path, bone1, bone2, group):
    v, f, arc = tube(path, [0.016, 0.040, 0.010], sides=10, n=24, up=(0, 0, 1), flatten=0.30)
    w = chain_weights(arc / arc[-1], [0.5], [bone1, bone2], [0.10])
    return Part(v, f, None, w, mesh="Body", group=group, region="cloth", tone="leaf")


def limb_part(path, radii, joints, names, group, region="skin", tone="turnip"):
    v, f, arc = tube(path, radii, sides=10, n=18)
    w = chain_weights(arc / arc[-1], joints, names, [0.10] * len(joints))
    return Part(v, f, None, w, mesh="Body", group=group, region=region, tone=tone)


def boot_part(side, s):
    def sdf(p):
        return sd_rbox(p, mirror((0.062, -0.025, 0.022), s), (0.038, 0.058, 0.022), 0.014)

    c = mirror((0.062, -0.025, 0.022), s)
    v, f = blob(sdf, (c[0] - 0.06, -0.10, -0.02), (c[0] + 0.06, 0.05, 0.07), 0.0035, sharp=True)
    return Part(v, f, None, "foot" + side, mesh="Body", group="foot" + side[1], region="leather", tone="boot")


def hand_part(side, s):
    c = np.array(mirror(HAND_C, s))
    v, f = core.ellipsoid(c, (0.030, 0.030, 0.033), 18, 12)
    return Part(v, f, None, "hand" + side, mesh="Body", group="hand" + side[1], region="skin", tone="turnip")


def parts():
    out = [body_part(), satchel_part()]
    for s, side in SIDES:
        out.append(leaf_part([mirror(p, s) for p in LEAF], "leaf.01" + side, "leaf.02" + side, "leaf" + side[1]))
        # the arm tube runs on into the middle of the hand ball, so the wrist is one continuous surface
        out.append(limb_part([mirror(p, s) for p in (ARM[0], ARM[1], HAND_C)], [0.026, 0.021, 0.020], [0.72],
                             ["arm" + side, "hand" + side], "arm" + side[1]))
        out.append(hand_part(side, s))
        out.append(limb_part([mirror(p, s) for p in (HIP, KNEE, ANKLE)], [0.022, 0.020, 0.019], [0.547],
                             ["thigh" + side, "shin" + side], "leg" + side[1], region="leather", tone="boot"))
        out.append(boot_part(side, s))
    v, f, arc = tube(SPROUT, [0.020, 0.030, 0.008], sides=10, n=20, up=(0, 1, 0), flatten=0.30)
    out.append(Part(v, f, None, chain_weights(arc / arc[-1], [0.5], ["sprout.01", "sprout.02"], [0.10]),
                    mesh="Body", group="sprout", region="cloth", tone="leaf"))
    for s, side in SIDES:                                          # eyes live in their own mesh: a small texture, a small unwrap
        for p in eye_parts(side, mirror(EYE, s), EYE_R, "Face", "#3a2a78", "#1c1342", "#c98db0", "#8e5384"):
            p.mesh, p.region = "Eyes", "eyes"
            out.append(p)
    return out


# ================================================================ effects and springs
EFFECTS = [F.Puffs("Dust", 16, (0.86, 0.80, 0.66), (0.50, 0.44, 0.34), size=0.08, seed=5)]

SPRINGS = [
    Spring(["leaf.01.L", "leaf.02.L"], [4.6, 3.8], 0.32, limit=16),
    Spring(["leaf.01.R", "leaf.02.R"], [4.4, 3.7], 0.32, limit=16),
    Spring(["sprout.01", "sprout.02"], [5.0, 4.2], 0.30, limit=14),
]

# ================================================================ channels: the animator's vocabulary
# Every clip keys these named numbers; pose_frame() turns them into bone motion. Home values are the idle rest.
BASE = dict(by=0.0, bz=0.0, air=0.0, bp=0.0, br=0.0, bw=0.0, sq=0.0, leaf=0.0, sway=0.0, arm=0.0, splay=0.0,
            lid=0.06, lkw=0.0, lkp=0.0, tuck=0.0, toe=0.0)
# overlapping action: parts that trail the body start a little later
DELAY = dict(leaf=0.04, sway=0.02, arm=0.03, splay=0.03, lkw=0.02, lkp=0.02, tuck=0.02)


def pose_frame(sk, c, t, sq):
    v = lambda ch: c.value(ch, t)
    p = Pose(sk)
    p.move("Hips", 0.0, v("by"), v("bz") + v("air"))
    p.rot("Hips", p=v("bp"), r=v("br"), w=v("bw"))
    tsc = np.array((1 + 0.12 * sq, 1 + 0.12 * sq, 1 - 0.20 * sq))          # a squash keeps the volume
    p.scale_world("Body", *tsc)
    for n in FOLLOW:                                                       # whatever sits on the body rides its squash
        p.move(n, *((sk.head(n) - sk.head("Body")) * (tsc - 1)))
    for s, side in SIDES:
        p.rot("arm" + side, p=-0.5 * v("arm"), r=-s * (v("splay") + 0.5 * v("arm")))
        p.rot("leaf.01" + side, r=-s * (v("leaf") + 0.5 * v("sway")), p=0.6 * v("sway"))
        p.rot("leaf.02" + side, r=-s * 0.7 * v("leaf"))
        pose_eye(p, side, v("lid"), look_w=v("lkw"), look_p=v("lkp"))
    p.rot("sprout.01", p=0.5 * v("sway") + 0.4 * v("bp"))
    # legs: two-bone IK to the rest ankle, so a crouch folds the knees instead of sinking the boots; in the air the
    # leg runs out of reach and the foot leaves the ground by itself, `tuck` lifts it further
    for s, side in SIDES:
        up, lo = "thigh" + side, "shin" + side
        target = sk.tail(lo) + np.array((0.0, 0.0, v("tuck")))
        p.ik(up, lo, target, p.point(up) + np.array((0.0, -0.4, 0.0)))
        p.set_world_rot("foot" + side, core.euler(p=v("toe")))
    return p


def animate(sk, c):
    N = c.frames
    height = [c.value("bz", f / FPS) + c.value("air", f / FPS) for f in range(N)]
    wob = jelly(height, 3.0, 0.25, 3.5, c.loop)                            # the jelly wobble after a landing
    if not c.loop:
        wob[0] = 0
    poses = []
    for f in range(N):
        t = (f % (N - 1)) / FPS if c.loop else f / FPS
        sq = math.tanh((c.value("sq", t) + float(wob[f])) / 0.95) * 0.95
        poses.append(pose_frame(sk, c, t, sq))
    return poses


def new(name, title, dur, **kw):
    return Clip(name, title, dur, BASE, DELAY, **kw)


def home(c, t, *skip):
    """Key every channel this clip touched back to its resting value at time t."""
    for ch in list(c.keys):
        if ch not in skip:
            c.k(t, "ease", **{ch: BASE[ch]})


def idle():
    c = new("idle", "Idle", 2.4, loop=True)
    c.wave("sq", 0.10, 1)
    c.wave("bz", -0.004, 1)
    c.wave("leaf", 5.0, 1, 0.6)
    c.wave("sway", 4.0, 2, 0.2)
    c.wave("arm", 3.0, 1, 1.2)
    for t, w, q in ((0.0, 0, 0), (0.5, 0, 0), (0.8, 22, 3), (1.5, 22, 3), (1.8, -16, -2), (2.2, -16, -2)):
        c.k(t, "ease", lkw=w, lkp=q)
    c.pulse("lid", 1.9, 0.94, 0.05, 0.03, 0.09)
    c.note(0.0, 2.4, 1, "breathing squashes and stretches the body, volume kept")
    c.note(0.0, 2.4, 5, "the leaves trail the body by a few frames")
    c.note(0.5, 1.9, 6, "the eyes lead the head: look first, then settle")
    return c


def hop():
    c = new("hop", "Hop", 1.4)
    c.k(0.00, "ease", sq=0.0, bz=0.0, bp=0.0, arm=0.0, leaf=0.0, lid=BASE["lid"])
    c.k(0.30, "ease", sq=0.9, bz=-0.045, bp=9.0, arm=-26.0, leaf=-9.0, lid=0.45, tuck=0.0)              # anticipation
    c.k(0.40, "auto", sq=-0.6, bz=0.0, bp=-4.0, arm=34.0, leaf=12.0, lid=0.0)                           # launch: stretch
    c.k(0.66, "auto", sq=-0.10, bp=2.0, arm=18.0, leaf=8.0, tuck=0.07)                                  # apex
    c.k(0.94, "auto", sq=-0.40, bp=6.0, arm=24.0, leaf=14.0, tuck=0.0)                                  # reaching for the ground
    c.k(1.04, "ease", sq=0.9, bz=-0.04, bp=8.0, arm=-14.0, leaf=-6.0, lid=0.5)                          # landing: squash
    home(c, 1.40)
    c.k(0.34, air=(0.0, [0.0, 1.5]))
    c.k(0.66, air=0.22)
    c.k(0.98, air=(0.0, [-1.5, 0.0]))
    c.event("land", 0.98)
    c.lock(0.30, 1.00)
    c.cue("Dust", 0.34, at=(0.0, 0.0, 0.02), n=4, radius=0.10, spread=0.10, life=0.40, size=0.6)
    c.cue("Dust", 0.98, at=(0.0, 0.0, 0.02), n=6, radius=0.12, spread=0.16, life=0.42, size=0.8)
    c.note(0.0, 0.34, 2, "anticipation: crouch, lean and look before the jump")
    c.note(0.34, 0.98, 1, "stretch in the air, squash on contact")
    c.note(0.98, 1.40, 5, "leaves and body overshoot, then settle")
    return c


def hit():
    c = new("hit", "Flinch", 0.6)
    c.k(0.00, "ease", sq=0.0, bp=0.0, br=0.0, leaf=0.0, lid=BASE["lid"])
    c.k(0.07, "ease", sq=0.8, bp=-12.0, br=9.0, leaf=-10.0, lid=0.85, arm=10.0)
    c.k(0.22, "auto", sq=-0.2, bp=3.0, br=-3.0, leaf=4.0, lid=0.3)
    home(c, 0.60)
    c.event("impact", 0.07)
    c.note(0.0, 0.6, 5, "a quick squash, then everything overshoots and returns")
    return c


def clips():
    return [idle(), hop(), hit()]


# ================================================================ probes: what the build measures and fails on
# Pairs of collision groups (the `group` of each Part). The probe skins both groups every second frame of every clip and
# fails on triangles that cross, ignoring the pairs that already overlap at rest (the joints). An arm root sinks into the
# body by design, so it is not probed against it: probe what must never touch (a hand and the body, one leaf and the
# other, the satchel and the arms, the two boots).
PROBES = dict(
    cross=[("handL", "body"), ("handR", "body"), ("leafL", "leafR"), ("footL", "footR"),
           ("satchel", ("armL", "armR", "handL", "handR"))],
)
