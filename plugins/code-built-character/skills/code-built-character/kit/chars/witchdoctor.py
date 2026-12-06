"""Witch Doctor, a fan study: Blizzard's Warcraft Rumble character, re-interpreted by hand in code (model, rig,
animation, effects). It is the worked example of this kit's method, built on the same lib as the original example,
Sprout. The design belongs to Blizzard; see CREDITS.md. Not for sale and not for use in a game."""
import math

import numpy as np

import fx as F
from anim import Clip, FPS, ease, hermite, jelly
from core import M3, TAU, apply, axis_angle, euler, frame_of, rx, ry, rz, smoothstep
from face import pose_eye
from rig import Pose, Spring, blend_rot

import wd_fx as X
import wd_model as M

ID = "WITCHDOCTOR"
TITLE = "Witch Doctor"
TAGLINE = "A fan study: a hand-made interpretation, built in code"
HEIGHT = 1.50
LOD_RATIO = 0.36
VIEW = dict(dist=4.5, target=0.76, pedestal=1.35, shake=0.8)
TEX = {"Body": 2048, "Gear": 2048, "Hair": 2048, "Staff": 2048, "Eyes": 256, "Ward": 512}
CREDITS = [
    ("Character", "Witch Doctor © Blizzard Entertainment (Warcraft Rumble)"),
    ("Reference artwork", "Angelo Buenaseda, on ArtStation (the page carries a NoAI tag)"),
    ("Concept (credited on the page)", "David Sladek"),
    ("Animation and poses (credited on the page)", "Mustazar Essa"),
    ("This study", "an interpretation modelled, rigged and animated in code; no image was downloaded, traced or projected"),
    ("Use", "a fan study that shows the method; not affiliated with Blizzard, not for sale, not for use in a game"),
]
SOCKETS = (("socket_staff", "staff"), ("socket_hand_l", "hand.L"))

# What the kit's build and the verifier read from the character module (the study kept these in its own copy of the lib).
RIG_BONES = dict(hips="Hips", head="Head")
CLOSED_MESHES = ["Body"]
OPEN_EDGE_BUDGET = {
    "Body": {"open": 0, "nonManifold": 36},
    "Eyes": {"open": 88, "nonManifold": 0},
    "Gear": {"open": 1300, "nonManifold": 18},
    "Hair": {"open": 90, "nonManifold": 26},
    "Staff": {"open": 1700, "nonManifold": 10},
}
PAINT = dict(
    pivot_tone=dict(poncho=-0.3, poncho_pale=-0.3, cloth_back=-0.3, wood=-0.5, hair=-0.8, beard=-0.8),
    fit_exclude=dict(wood=("staffhead",)),
    up_part=dict(staffhead=0.88),
    depth_part=dict(shawl=1.45),
    rim_part=dict(nose=0.35, staffhead=0.5),
    groups=dict(hands=("handL", "handR"), face=("head", "nose", "brows"), beard=("beard",), head_of_staff=("staffhead",),
                poncho=("shawl",)),
)
BONES = M.bones()


def parts():
    return M.parts()


# ================================================================ effects
EFFECTS = [
    F.Puffs("Dust", 36, (0.78, 0.74, 0.60), (0.40, 0.37, 0.31), size=0.115),
    F.Puffs("Spirit", 26, (0.84, 0.66, 1.0), (0.34, 0.14, 0.62), size=0.105, seed=8),
    F.Puffs("Hex", 20, (0.86, 0.66, 1.0), (0.34, 0.17, 0.62), size=0.10, seed=13),
    F.Puffs("Splash", 12, (1.0, 0.52, 0.38), (0.62, 0.07, 0.12), size=0.105, seed=19),
    F.Rings("HealRing", 3, (0.56, 0.22, 0.96), (0.96, 0.85, 1.0), sides=96, strength=1.45, jag=0.010),
    F.Rings("HexRing", 2, (0.52, 0.26, 1.0), (0.95, 0.86, 1.0), sides=96, strength=1.5, jag=0.014),
    X.Sigil("Sigil", 1, (0.50, 0.16, 0.90), (0.94, 0.82, 1.0), size=0.5),
    F.Flashes("Glint", 6, (0.74, 0.42, 1.0), (0.97, 0.92, 1.0), size=0.15),
    F.Flashes("HexGlint", 4, (0.66, 0.40, 1.0), (1.0, 0.92, 1.0), size=0.15),
    F.Flashes("Pop", 3, (1.0, 0.34, 0.20), (1.0, 0.90, 0.70), size=0.17),
    F.Sparks("Spark", 26, (0.72, 0.44, 1.0), (0.96, 0.89, 1.0), length=0.08, width=0.014),
    F.Sparks("RedSpark", 16, (1.0, 0.32, 0.18), (1.0, 0.86, 0.60), length=0.075, width=0.014),
    X.Helix("Motes", 40, lambda: X.tex_plus((0.62, 0.24, 0.96), (0.96, 0.87, 1.0)), size=0.034, strength=1.8, flat=False),
    X.Orbit("Wisp", 8, lambda: X.tex_orb((0.70, 0.36, 1.0), (0.96, 0.90, 1.0)), size=0.036, strength=1.9),
    X.Ghost("Ghost", 1, (0.40, 0.18, 0.92), (0.95, 0.76, 1.0), tail=6),
    X.Bottle("Bottle", 1),
    F.Chunks("Shards", 10, [M.P["potion"], M.P["glass"], M.P["neck"]], size=0.024, seed=71),
    X.Ward("Ward", 1),
    F.Trail("StaffTrail", (0.52, 0.18, 0.92), (0.96, 0.84, 1.0), segments=12, strength=1.55),
    F.Trail("HandTrail", (0.52, 0.24, 1.0), (0.96, 0.86, 1.0), segments=10, strength=1.6),
]

SPRINGS = [
    Spring(["ear.01.L", "ear.02.L"], [5.0, 4.2], 0.30, limit=12),
    Spring(["ear.01.R", "ear.02.R"], [4.8, 4.0], 0.30, limit=12),
    Spring(["crest.01", "crest.02", "crest.03"], [6.6, 5.8, 5.0], 0.36, limit=8),
    Spring(["beard.01", "beard.02", "beard.03"], [4.6, 3.8, 3.3], 0.46, limit=11, floor=0.0, radius=0.035),
    Spring(["charm.01", "charm.02", "charm.03"], [2.5, 3.0, 3.5], 0.20, limit=20, gravity=1.0, floor=0.0, radius=0.03),
    Spring(["fang.L"], 2.7, 0.19, limit=24, floor=0.0, radius=0.02),
    Spring(["fang.R"], 2.5, 0.19, limit=24, floor=0.0, radius=0.02),
    Spring(["loinF.01", "loinF.02"], [3.8, 3.2], 0.45, limit=14, floor=0.0, radius=0.015),
    Spring(["loinB.01", "loinB.02"], [3.6, 3.0], 0.45, limit=14, floor=0.0, radius=0.015),
    Spring(["pack"], 5.4, 0.34, limit=4.5),
]

# ================================================================ channels
BASE = dict(bx=0.004, by=0, bz=-0.040, bp=5, br=0, bw=0, air=0, spin=0, sq=0, hsq=0,
            sp=1, sr=0, sw=0, cp=2, cr=0, cw=0, np=0, hp=-6, hr=0, hw=0,
            jaw=0.06, brow=0.34, browT=0, earU=0, earB=0, earL=0, earR=0, crp=0, bdp=0,
            lkw=0, lkp=0, lidL=0.20, lidR=0.20, lidT=13, wide=0,
            lx=0.062, ly=-0.060, lz=0.004, lp=-2, lr=0, lw=22, curl=0.16, spread=0.95, thumb=0.05,
            lwm=0, lwx=0.40, lwy=-0.2, lwz=0.4,
            qx=0, qy=0, qz=0, qp=7, qr=-10, qw=-10, carry=0, plant=1, palm=0,
            rwm=0, rwx=-0.40, rwy=-0.2, rwz=0.4,
            fLx=0, fLy=0, fLz=0, fLp=0, fLw=9, toeL=0,
            fRx=0, fRy=0, fRz=0, fRp=0, fRw=-9, toeR=0,
            tuck=0, kp=0, kr=0, chs=0)

DELAY = dict(np=0.015, hp=0.035, hr=0.035, hw=0.03, earU=0.065, earB=0.065, earL=0.0, crp=0.07, lx=0.022, ly=0.022,
             lz=0.028, lp=0.065, lr=0.065, lw=0.065, curl=0.075, spread=0.07, kp=0.07, kr=0.07, lkw=-0.05, lkp=-0.05,
             jaw=0.03, cp=0.015, cr=0.015)

HOLD0 = np.array((-0.552, -0.184, 0.640))          # home place of the staff grip
# where the soles stand at home (x, y, yaw), added under every clip: foot channels stay offsets from this wide stance
STANCE = dict(L=(0.046, -0.032, 9.0), R=(-0.022, 0.030, -5.0))
I3 = np.eye(3)
HEAD_KIDS = ["Jaw", "brow.L", "brow.R", "ear.01.L", "ear.01.R", "pupil.L", "lid.L", "pupil.R", "lid.R", "crest.01"]

RUN_T, RUN_SPEED = 0.7, 1.05
GAIT = dict(duty=0.50, lift=0.125, off=dict(L=0.0, R=0.5), centre=0.018)


def clamp01(x):
    return min(max(x, 0.0), 1.0)


def lerp(a, b, k):
    return a + (b - a) * k


def gait_foot(t, key):
    """(y offset, lift, heel pitch) of one foot on the treadmill."""
    T, v, duty = RUN_T, RUN_SPEED, GAIT["duty"]
    u = (t / T + GAIT["off"][key]) % 1.0
    half = v * T * duty / 2
    if u < duty:
        s = u / duty
        return -half + v * T * u + GAIT["centre"], 0.0, 34.0 * float(smoothstep(0.55, 1.0, s))
    s = (u - duty) / (1 - duty)
    m = v * T * (1 - duty)
    pitch = 34 + 28 * ease(s / 0.3) if s < 0.3 else 62 * (1 - ease((s - 0.3) / 0.7))
    return hermite(half, -half, m, m, s) + GAIT["centre"], GAIT["lift"] * math.sin(math.pi * s) ** 2, pitch


def stance(key):
    return lambda c, t: (t / c.dur + GAIT["off"][key]) % 1.0 < GAIT["duty"] - 1e-6


# ================================================================ rest points used for contact
_CACHE = {}


def points(tag, groups, step=2):
    """bone -> rest vertices of some collision groups (the strongest bone of each vertex), for floor contact."""
    if tag not in _CACHE:
        got = {}
        for part in M.parts():
            if part.group not in groups:
                continue
            names = list(part.w)
            W = np.stack([part.w[n] for n in names], 1)
            top = W.argmax(1)
            for i, n in enumerate(names):
                sel = part.v[top == i][::step]
                if len(sel):
                    got.setdefault(n, []).append(sel)
        _CACHE[tag] = {b: np.concatenate(v) for b, v in got.items()}
    return _CACHE[tag]


def lowest(p, pts):
    low = 9.0
    for bone, v in pts.items():
        Mx = p.D(bone)
        low = min(low, float((v @ Mx[2, :3] + Mx[2, 3]).min()))
    return low


HAND_L = ("handL",)
HAND_R = ("handR",)
BODY = ("torso", "head", "nose", "jaw", "tusks", "band", "shawl", "pack", "legL", "legR", "pantL", "pantR", "pelvis",
        "armL", "armR", "belt", "mouth", "brows")
ALL_BUT_STAFF = BODY + ("ears", "crest", "beard", "fangs", "loin", "handL", "handR", "footL", "footR", "shinL", "shinR",
                        "wrapL", "wrapR", "eyes", "lids")
STAFF_GROUPS = ("staff", "staffhead", "peg")


def staff_low(R):
    """Height of the lowest staff vertex relative to the grip, for a world rotation R."""
    v = points("staffpts", STAFF_GROUPS, 1)["staff"] - M.STAFF
    return float((v @ R[2]).min())


# ================================================================ secondary placement: beard and cloth
BEARD_BONES = ("beard.01", "beard.02", "beard.03")
BEARD_LIMIT = (-0.246, -0.236, -0.240)


def keep_out_beard(p):
    """The beard hangs in front of the chest, whatever the chest and jaw are doing."""
    for b, lim in zip(BEARD_BONES, BEARD_LIMIT):
        C = p.D("Chest")
        q = apply(np.linalg.inv(C), p.tip(b))
        if q[1] > lim:
            q[1] = lim
            p.aim_at(b, apply(C, q))


def aim_beard(sk, p, extra):
    Rc, Rh = p.D("Chest")[:3, :3], p.D("Head")[:3, :3]
    for i, b in enumerate(BEARD_BONES):
        d0 = sk.tail(b) - sk.head(b)
        d0 = d0 / np.linalg.norm(d0)
        k = 0.62 - 0.20 * i
        d = Rh @ d0 * k + Rc @ d0 * (1 - k) + np.array((0, 0, -0.30 * i))
        d = rx(-extra * (0.5 + 0.5 * i)) @ (d / np.linalg.norm(d))
        p.aim(b, d)
    keep_out_beard(p)


def keep_out_flaps(sk, p):
    """Loincloth flaps give way to the thighs instead of cutting through them."""
    H = p.D("Hips")
    Hi = np.linalg.inv(H)
    thigh = []
    for s, side in M.SIDES:
        a, b = M.mirror(M.HIP, s), M.mirror(M.KNEE, s)
        for t, r in ((0.15, 0.092), (0.4, 0.090), (0.65, 0.084), (0.85, 0.078), (1.0, 0.056)):
            q = apply(Hi, p.point("thigh" + side, a + (b - a) * t))
            if abs(q[0]) - r < 0.080:
                thigh.append((q, r))
        k = M.mirror(M.KNEE, s)
        e = M.mirror(M.ANK, s)
        for t, r in ((0.3, 0.055), (0.6, 0.050)):
            q = apply(Hi, p.point("shin" + side, k + (e - k) * t))
            if abs(q[0]) - r < 0.080:
                thigh.append((q, r))
    for names, front in ((("loinF.01", "loinF.02"), True), (("loinB.01", "loinB.02"), False)):
        for b in names:
            q = apply(Hi, p.tip(b))
            h = apply(Hi, p.point(b))
            want = q[1]
            for c, r in thigh:
                if min(h[2], q[2]) - r - 0.02 < c[2] < max(h[2], q[2]) + r:
                    edge = c[1] - r - 0.020 if front else c[1] + r + 0.020
                    want = min(want, edge) if front else max(want, edge)
            if abs(want - q[1]) > 1e-5:
                L = float(np.linalg.norm(sk.tail(b) - sk.head(b)))
                dy = min(max(want - h[1], -0.97 * L), 0.97 * L)
                dx = q[0] - h[0]
                dz = -math.sqrt(max(L * L - dy * dy - dx * dx, 1e-6))
                p.aim_at(b, apply(H, h + np.array((dx, dy, dz))))


def aim_flaps(sk, p):
    Rh = p.D("Hips")[:3, :3]
    for names in (("loinF.01", "loinF.02"), ("loinB.01", "loinB.02")):
        for i, b in enumerate(names):
            d0 = sk.tail(b) - sk.head(b)
            d0 = d0 / np.linalg.norm(d0)
            k = 0.60 - 0.22 * i
            p.aim(b, Rh @ d0 * k + (d0 * 0.55 + np.array((0, 0, -0.45))) * (1 - k))
    keep_out_flaps(sk, p)


# ================================================================ pose
def pose_frame(sk, c, t, sq, hsq, lift=0.0):
    v = lambda ch: c.value(ch, t)
    p = Pose(sk)
    p.move("Hips", v("bx"), v("by"), v("bz") + v("air") + lift)
    p.rot("Hips", p=v("bp"), r=v("br"), w=v("bw") + v("spin"))
    p.rot("Spine", p=v("sp"), r=v("sr"), w=v("sw"))
    p.rot("Chest", p=v("cp"), r=v("cr"), w=v("cw"))
    tsc = np.array((1 + 0.12 * sq, 1 + 0.13 * sq, 1 - 0.16 * sq))
    p.scale_world("Torso", *tsc)

    def ft(q):
        return (np.asarray(q) - sk.head("Torso")) * (tsc - 1)

    p.move("Neck", *ft(sk.head("Neck")))
    p.rot("Neck", p=v("np"), r=0.35 * v("hr"), w=0.35 * v("hw"))
    p.rot("Head", p=v("hp"), r=0.65 * v("hr"), w=0.65 * v("hw"))
    hsc = np.array((1 + 0.10 * hsq, 1 + 0.08 * hsq, 1 - 0.13 * hsq))
    p.scale_world("Skull", *hsc)

    def fh(q):
        return (np.asarray(q) - sk.head("Skull")) * (hsc - 1)

    for n in HEAD_KIDS:
        p.move(n, *fh(sk.head(n)))
    p.rot("Jaw", p=29 * max(v("jaw"), 0.0))
    for s, side in M.SIDES:
        S = side[1]
        p.move("brow" + side, 0, -0.003 * v("brow"), -0.013 * v("brow"))
        p.rot("brow" + side, r=-s * (10 * v("brow") + 7 * v("browT")))
        up = v("earU") + v("ear" + S)
        p.rot("ear.01" + side, r=-s * 0.65 * up, w=s * 0.65 * v("earB"))
        p.rot("ear.02" + side, r=-s * 0.35 * up, w=s * 0.35 * v("earB"))
        pose_eye(p, side, v("lid" + S) + 0.10, look_w=v("lkw"), look_p=v("lkp"), tilt=-s * v("lidT"), wide=v("wide"))
    p.rot("crest.01", p=v("crp"))
    aim_beard(sk, p, v("bdp"))

    # the bundle on his back
    p.move("pack", *ft(sk.head("pack")))
    p.rot("pack", p=v("kp"), r=v("kr"))
    flat = clamp01((v("bp") - 24.0) / 36.0)      # the fangs hang; as he pitches onto his face they lie along the bundle
    packR = p.D("pack")[:3, :3]
    for s, side in M.SIDES:
        rest = M.mirror(M.unit(M.FANG[1] - M.FANG[0]), s)
        p.aim("fang" + side, lerp(rest + np.array((0.0, 0.03, -0.12)), packR @ rest, flat))

    chest = p.D("Chest")
    Rc = chest[:3, :3]
    for s, side in M.SIDES:
        p.move("arm.01" + side, *ft(sk.head("arm.01" + side)))

    # ---- free left hand: fingers first, then the arm reaches for it (and never goes through the floor)
    H = M.HAND_L
    for k, name in enumerate(("f1", "f2", "f3")):
        curl = c.value("curl", t - 0.045 * k)
        off = M.FINGERS[name][3]
        spread = v("spread") * (0.0 if abs(off) < 0.01 else -math.copysign(1.0, off))
        p.mat(name + ".01.L", axis_angle(H.n, math.radians(17) * spread) @ axis_angle(H.s, -math.radians(52) * curl))
        p.mat(name + ".02.L", axis_angle(H.s, -math.radians(62) * curl))
    base, mid = M.FINGERS["th"][0], M.FINGERS["th"][1]
    axis = np.cross(mid - base, -H.n - 0.9 * H.s)
    axis /= np.linalg.norm(axis)
    for n in ("th.01.L", "th.02.L"):
        p.mat(n, axis_angle(axis, math.radians(32) * v("thumb")))
    root = ft(sk.head("arm.01.L"))
    target = apply(chest, M.WR + root + np.array((v("lx"), v("ly"), v("lz"))))
    local = euler(v("lp"), v("lr"), v("lw"))
    Rh = Rc @ local
    m = clamp01(v("lwm"))
    if m > 0:
        target = lerp(target, np.array((v("lwx"), v("lwy"), v("lwz"))), m)
        Rh = blend_rot(Rh, local, m)
    pole = apply(chest, M.EL + np.array((0.42, 0.20, 0.02)))
    pole = lerp(pole, np.array((0.95, 0.02, 0.55)), m)                 # lying down: elbows out and up
    for _ in range(4):
        p.ik("arm.01.L", "arm.02.L", target, pole)
        p.set_world_rot("hand.L", Rh)
        short = 0.006 - lowest(p, points("handL", HAND_L))
        if short < 1e-4:
            break
        target = target + np.array((0, 0, short))

    # ---- the staff leads the right arm
    off = np.array((v("qx"), v("qy"), v("qz")))
    k = clamp01(v("carry"))
    G = lerp(HOLD0 + off, apply(chest, HOLD0 + off), k)
    Rk = blend_rot(I3, Rc, k) if k > 0 else I3
    Rs = Rk @ euler(v("qp"), v("qr"), v("qw"))
    pl = clamp01(v("plant"))
    low = staff_low(Rs)
    if pl > 0:
        G = G - np.array((0, 0, pl * (G[2] + low - 0.003)))
    if G[2] + low < 0.003:
        G = G + np.array((0, 0, 0.003 - G[2] - low))
    d = Rs @ np.array((0.0, 0.0, 1.0))
    e = Rk @ rz(v("palm")) @ np.array((0.30, -1.0, 0.0))
    Rhr = frame_of(d, e) @ frame_of(M.GRIP_AXIS, M.HAND_R.h).T
    wrist = G - Rhr @ (M.GRIP - M.HAND_R.wr)
    m = clamp01(v("rwm"))
    if m > 0:
        wrist = lerp(wrist, np.array((v("rwx"), v("rwy"), v("rwz"))), m)
        Rhr = blend_rot(Rhr, I3, m)
    pole = apply(chest, M.mirror(M.EL, -1) + np.array((-0.42, 0.22, -0.02)))
    pole = lerp(pole, np.array((-0.95, 0.02, 0.55)), m)
    for _ in range(4):
        p.ik("arm.01.R", "arm.02.R", wrist, pole)
        p.set_world_rot("hand.R", Rhr)
        short = 0.006 - lowest(p, points("handR", HAND_R))
        if short < 1e-4 or m <= 0:
            break
        wrist = wrist + np.array((0, 0, short))
    p.set_world_rot("staff", Rs)
    p.set_world_head("staff", p.point("hand.R", M.GRIP))
    for i, n in enumerate(("charm.01", "charm.02", "charm.03")):
        p.aim(n, (0, 0, -1))
        p.rot(n, r=v("chs") * (0.5 + 0.3 * i), p=v("chs") * 0.35)

    # ---- legs: the ball of the foot is where it is asked to be; ankle and knee follow
    for s, side in M.SIDES:
        S = side[1]
        ball0, ank0 = M.mirror(M.BALL, s), M.mirror(M.ANK, s)
        off = np.array((v("f%sx" % S), v("f%sy" % S), v("f%sz" % S)))
        pitch, toe, yaw = v("f%sp" % S), v("toe" + S), v("f%sw" % S)
        sx, sy, sw = STANCE[S]
        if c.name == "run":                                                        # the trot narrows the stance
            y, z, pitch = gait_foot(t, S)
            off = off + np.array((-s * 0.030, y, z))
            yaw += 0.4 * sw
            toe = min(0.45 * pitch, 0.72 * math.degrees(math.atan2(z, 0.13)))      # the toe tips clear the ground
        else:
            off = off + np.array((sx, sy, 0.0))
            yaw += sw
        B = ball0 + off
        B[2] = max(B[2], ball0[2])
        Rf = rz(yaw) @ rx(pitch)
        Rt = rz(yaw) @ rx(toe)
        ankle = B - Rf @ (ball0 - ank0)
        hips = p.D("Hips")
        tuck = clamp01(v("tuck"))
        if tuck > 0:
            held = apply(hips, ank0 + np.array((-s * 0.020, -0.010, 0.105)))
            ankle = lerp(ankle, held, tuck)
            Rf = blend_rot(Rf, hips[:3, :3] @ rz(yaw) @ rx(30), tuck)
            Rt = blend_rot(Rt, hips[:3, :3] @ rz(yaw) @ rx(46), tuck)
        pole = apply(hips, M.mirror(M.KNEE, s) + np.array((s * 0.26, -0.55, 0.08)))
        p.ik("thigh" + side, "shin" + side, ankle, pole, soft=0.02)
        p.set_world_rot("foot" + side, Rf)
        p.set_world_rot("toes" + side, Rt)
    aim_flaps(sk, p)
    return p


def animate(sk, c):
    N = c.frames
    height = [c.value("bz", f / FPS) + c.value("air", f / FPS) for f in range(N)]
    wob = jelly(height, 3.4, 0.24, 4.2, c.loop)
    if not c.loop:
        wob[0] = 0
    head_wob = jelly(height, 4.2, 0.22, 2.6, c.loop)
    if not c.loop:
        head_wob[0] = 0
    poses = []
    for f in range(N):
        t = (f % (N - 1)) / FPS if c.loop else f / FPS
        sq = math.tanh((c.value("sq", t) + float(wob[f])) / 0.95) * 0.95
        hsq = math.tanh((c.value("hsq", t) + float(head_wob[f])) / 0.95) * 0.95
        p = pose_frame(sk, c, t, sq, hsq)
        if c.name == "death":
            lift = 0.0
            for _ in range(3):
                short = 0.006 - lowest(p, points("body", BODY, 3))
                if short <= 5e-4:
                    break
                lift += short
                p = pose_frame(sk, c, t, sq, hsq, lift)
        poses.append(p)
    return poses


# ---------------------------------------------------------------- after the springs
DROP_T, DOWN_T = 0.34, 0.86
STAFF_REST = np.array((-0.665, -0.080, 0.074))
STAFF_DIR = np.array((0.10, -0.995, 0.0))


def _fall(t, t0, t1, bounce=0.06):
    if t <= t0:
        return 0.0
    if t < t1:
        return ((t - t0) / (t1 - t0)) ** 1.8
    u = (t - t1) / 0.24
    return 1.0 - bounce * math.sin(math.pi * u) if u < 1 else 1.0


def lay(p, bone, flat_dir, floor, k):
    """Swing a hanging piece so it rests on the ground instead of passing through it."""
    sk = p.sk
    head, tip = p.point(bone), p.tip(bone)
    L = float(np.linalg.norm(sk.tail(bone) - sk.head(bone)))
    drop = head[2] - floor
    cur = (tip - head) / L
    if drop >= L:
        return
    lean = math.acos(max(drop / L, -1.0))
    h = np.array((flat_dir[0], flat_dir[1], 0.0))
    h /= np.linalg.norm(h)
    want = h * math.sin(lean) + np.array((0, 0, -math.cos(lean)))
    if tip[2] < floor:
        k = 1.0
    if k <= 0:
        return
    d = cur * (1 - k) + want * k
    p.aim(bone, d / np.linalg.norm(d))


def post(sk, c, poses):
    for p in poses:
        keep_out_beard(p)
        keep_out_flaps(sk, p)
    if c.name != "death":
        return
    fd = int(round(DROP_T * FPS))
    base = poses[fd]
    G0, R0 = base.point("staff"), base.D("staff")[:3, :3].copy()
    R1 = frame_of(STAFF_DIR, np.array((0.0, 0.0, 1.0))) @ frame_of(np.array((0.0, 0, 1.0)), np.array((0.0, -1.0, 0))).T
    for f, p in enumerate(poses):
        t = f / FPS
        short = 0.004 - lowest(p, points("all", ALL_BUT_STAFF, 2))
        if short > 0:
            p.move("Hips", 0, 0, short)
        if f <= fd:
            continue
        u = _fall(t, DROP_T, DOWN_T)
        R = blend_rot(R0, R1, u)
        arc = 4 * u * (1 - u) if u < 1 else 0.0
        G = G0 + (STAFF_REST - G0) * u + np.array((-0.34 * arc, -0.03 * arc, 0.13 * arc))
        p.set_world_rot("staff", R)
        p.set_world_head("staff", G)
        low = lowest(p, points("staffpts", STAFF_GROUPS, 2))
        if low < 0.002:
            p.set_world_head("staff", G + np.array((0, 0, 0.002 - low)))
        k = float(smoothstep(0.45, 0.9, u))
        flat = R @ np.array((-1.0, 0.0, -0.25))
        lay(p, "charm.01", flat, 0.094, k)
        lay(p, "charm.02", flat, 0.094, k)
        lay(p, "charm.03", flat, 0.042, k)


# ================================================================ clips
def new(name, title, dur, **kw):
    return Clip(name, title, dur, BASE, DELAY, **kw)


def home(c, t, *skip):
    """Key every channel this clip touched back to its resting value at time t."""
    for ch in list(c.keys):
        if ch not in skip:
            c.k(t, "ease", **{ch: BASE[ch]})


def begin(c, channels):
    for ch in channels.split():
        c.k(0.0, "ease", **{ch: BASE[ch]})


STAFF_TOP = ("staff", tuple(M.STAFF + M.HEAD_E + M.HEAD_D * 0.02))            # the carved face of the staff head
STAFF_ORB = ("staff", tuple(M.STAFF + M.PEG - (0.0, 0.0, M.ORB_DROP)))         # the hanging gold orb
STAFF_ARC = dict(a=("staff", tuple(M.STAFF + (0.0, 0.0, 0.52))), b=STAFF_TOP)  # the part of the staff that leaves a trail
PALM = ("hand.L", tuple(M.HAND_L.palm - M.HAND_L.n * 0.045 + M.HAND_L.h * 0.012))


def idle():
    c = new("idle", "Idle", 3.2, loop=True)
    c.wave("sq", 0.095, 2)
    c.wave("hsq", 0.035, 2, 0.9)
    c.wave("bz", -0.010, 2)
    c.wave("bx", 0.014, 1)
    c.wave("br", 2.2, 1)
    c.wave("bw", 3.2, 1, 0.9)
    c.wave("cp", 2.8, 2, 0.5)
    c.wave("cw", -2.5, 1, 1.7)
    c.wave("hp", 2.8, 2, 1.5)
    c.wave("hr", 3.5, 1, 0.8)
    c.wave("lz", 0.018, 2, -0.4)
    c.wave("ly", 0.016, 1, 0.5)
    c.wave("lr", 7.0, 1, 1.2)
    c.wave("curl", 0.24, 3)
    c.wave("spread", 0.28, 2, 0.8)
    c.wave("qr", 0.9, 1, 0.4)
    c.wave("qw", 3.5, 1, 2.0)
    c.wave("chs", 6.0, 2, 0.3)
    c.wave("jaw", 0.05, 2, 0.4)
    for t, w, q, h in ((0.0, 0, 0, 0), (0.42, 0, 0, 0), (0.64, 21, 4, 15), (1.32, 21, 4, 16), (1.60, -19, -5, -15),
                       (2.34, -19, -5, -16), (2.68, 0, 0, 0)):
        c.k(t, "ease", lkw=w, lkp=q, hw=h)
    c.pulse("lidL", 0.50, 0.76, 0.06, 0.03, 0.11)
    c.pulse("lidR", 0.51, 0.76, 0.06, 0.03, 0.11)
    c.pulse("lidL", 2.98, 0.76, 0.06, 0.05, 0.13)
    c.pulse("lidR", 2.99, 0.76, 0.06, 0.05, 0.13)
    c.pulse("earL", 0.95, 17, 0.05, 0.02, 0.14)
    c.pulse("earR", 2.52, 15, 0.05, 0.02, 0.14)
    for t, a in ((1.86, 0.34), (2.04, 0.20), (2.20, 0.30)):
        c.pulse("jaw", t, a, 0.07, 0.02, 0.09)
    c.pulse("brow", 1.95, -0.65, 0.12, 0.30, 0.18)
    for t in (2.55, 2.78):
        c.pulse("fLp", t, 15, 0.09, 0.0, 0.07)
    c.cue("Wisp", 0.0, at=STAFF_ORB, life=3.2, n=3, radius=0.175, rise=0.085, turns=2, size=0.78)
    c.cue("Glint", 1.05, at=STAFF_TOP, follow=True, life=0.42, size=0.55)
    c.note(0.0, 3.2, 1, "breathing inflates the torso and settles the head")
    c.note(0.4, 2.7, 6, "the eyes and the head ease out and ease in slowly")
    c.note(0.0, 3.2, 8, "fingers ripple and spirits orbit the staff")
    c.note(0.9, 1.3, 9, "a quick ear twitch against the slow breath")
    c.note(1.8, 2.35, 12, "mutters a chant, raising an eyebrow")
    c.note(0.0, 3.2, 11, "weight on one leg, torso twisted, nothing symmetrical")
    return c


def run():
    c = new("run", "Swamp trot", RUN_T, loop=True, speed=RUN_SPEED)
    T = RUN_T
    w1 = lambda t, ph=0.0: math.sin(TAU * t / T + ph)
    w2 = lambda t, ph=0.0: math.sin(TAU * 2 * t / T + ph)
    fn = c.funcs
    fn["bz"] = lambda t: -0.044 + 0.027 * w2(t, 0.65)
    fn["sq"] = lambda t: 0.19 * w2(t, -2.6)
    fn["hsq"] = lambda t: 0.08 * w2(t, -3.2)
    fn["bp"] = lambda t: 12.0 + 2.6 * w2(t)
    fn["br"] = lambda t: 5.5 * w1(t, 0.3)
    fn["bw"] = lambda t: 10.0 * w1(t, 1.75)
    fn["cw"] = lambda t: -14.0 * w1(t, 1.75)
    fn["cp"] = lambda t: 6.0 + 2.4 * w2(t, -0.8)
    fn["hp"] = lambda t: -14.0 - 3.2 * w2(t, -1.3)
    fn["hw"] = lambda t: 5.0 * w1(t, 1.75)
    fn["hr"] = lambda t: -4.0 * w1(t)
    fn["jaw"] = lambda t: 0.26 + 0.10 * w2(t, -2.0)
    fn["brow"] = lambda t: 0.62
    fn["lidL"] = fn["lidR"] = lambda t: 0.16
    fn["lidT"] = lambda t: 11.0
    fn["earB"] = lambda t: 19.0 + 9.0 * w2(t, -2.2)
    fn["earU"] = lambda t: 9.0 * w2(t, -2.6)
    fn["crp"] = lambda t: -6.0 + 5.0 * w2(t, -1.7)
    fn["bdp"] = lambda t: 5.0 + 4.0 * w2(t, -2.4)
    fn["lx"] = lambda t: 0.035 + 0.02 * w1(t, 0.4)
    fn["ly"] = lambda t: -0.03 + 0.135 * w1(t, 0.15)
    fn["lz"] = lambda t: 0.085 + 0.055 * w1(t, 0.15) ** 2 - 0.02 * w1(t, 0.15)
    fn["lp"] = lambda t: -18.0 - 24.0 * w1(t, 0.15)
    fn["curl"] = lambda t: 0.55 + 0.18 * w1(t, -0.8)
    fn["spread"] = lambda t: 0.5
    fn["carry"] = lambda t: 0.55
    fn["plant"] = lambda t: 0.0
    fn["qx"] = lambda t: -0.030
    fn["qy"] = lambda t: -0.020 - 0.050 * w1(t, 0.15)
    fn["qz"] = lambda t: 0.140 + 0.024 * w2(t, -1.5)
    fn["qp"] = lambda t: 20.0 + 9.0 * w1(t, 1.7)
    fn["qr"] = lambda t: -15.0 - 3.0 * w1(t)
    fn["kp"] = lambda t: 3.0 * w2(t, -2.4)
    fn["kr"] = lambda t: 2.6 * w1(t, -1.0)
    fn["chs"] = lambda t: 9.0 * w1(t, -0.6)
    c.cue("Dust", 0.0, at=(0.20, -0.17, 0.03), n=3, radius=0.03, spread=0.12, life=0.32, up=0.09, size=0.55, drift=(0, 0.75, 0.05))
    c.cue("Dust", 0.35, at=(-0.20, -0.17, 0.03), n=3, radius=0.03, spread=0.12, life=0.32, up=0.09, size=0.55, drift=(0, 0.75, 0.05))
    c.cue("Wisp", 0.0, at=STAFF_ORB, life=0.7, n=2, radius=0.15, rise=0.06, turns=1, size=0.65)
    c.note(0.0, 0.7, 7, "feet, free hand and staff swing in opposing arcs")
    c.note(0.0, 0.7, 5, "the bone bundle, ears, beard and charms arrive late")
    c.note(0.0, 0.7, 1, "squashes on every footfall and stretches in the stride")
    c.note(0.0, 0.7, 9, "short quick steps: small legs, big hurry")
    c.note(0.0, 0.7, 3, "leaning forward, eyes fixed on the path")
    return c


def attack():
    c = new("attack", "Spirit skull", 1.6)
    begin(c, "bz sq hsq bw br bp by cw cp hw hp qx qy qz qp qr qw plant lx ly lz lp curl spread thumb jaw brow lidL lidR "
             "lidT wide earB crp fLy fLz fRy fRw")
    c.k(0.28, bz=-0.082, sq=0.46, bw=-27, br=-6, bp=-3, by=0.050, cw=-13, cp=-5, hw=20, hp=6, qx=-0.092, qy=0.200,
        qz=0.255, qp=-40, qr=-22, qw=-24, lx=-0.040, ly=-0.150, lz=0.175, lp=-34, curl=0.04, spread=1.0, thumb=0.0,
        jaw=0.04, brow=1.0, lidL=0.40, lidR=0.40, lidT=21, earB=10, crp=-5, fRy=0.055, fRw=-26, wide=0.0)
    c.k(0.39, "ease", bz=-0.090, sq=0.50, bw=-30, qy=0.215, qp=-45, qz=0.265, ly=-0.160, hw=14)
    c.k(0.54, bz=-0.030, sq=-0.40, bw=19, br=6, bp=10, by=-0.105, cw=13, cp=4, hw=-3, hp=-16, qx=-0.075, qy=-0.100,
        qz=0.215, qp=58, qr=-17, qw=4, lx=0.125, ly=0.115, lz=0.045, lp=22, curl=0.65, spread=0.35, jaw=0.78, brow=0.9,
        lidL=0.10, lidR=0.10, wide=0.45, earB=34, crp=-13, fRw=-12)
    c.k(0.63, "ease", qp=69, qy=-0.125, qz=0.160, bp=15, bz=-0.074, cp=11, hp=-9, ly=0.140)
    c.k(0.62, sq=0.34, hsq=0.40)
    c.k(0.80, sq=-0.10, hsq=-0.14, qp=60, qz=0.170, bz=-0.052, jaw=0.62, earB=-6, crp=9)
    c.k(1.00, "ease", sq=0.06, hsq=0.03, qp=54, qz=0.160, qy=-0.100, bw=14, bp=13, by=-0.092, jaw=0.40, brow=0.7, lidL=0.30,
        lidR=0.30, earB=4, crp=0, lz=0.075)
    c.k(1.30, bw=-4, bp=-3, by=0.012, qp=12, qz=0.075, qy=0.005, qx=-0.020, sq=-0.09, hsq=0.0, cp=-2, cw=-2, hp=2, hw=3)
    for ch in ("bz", "sq", "hsq", "bw", "br", "bp", "by", "cw", "cp", "hw", "hp", "qx", "qy", "qz", "qp", "qr", "qw", "lx",
               "ly", "lz", "lp", "curl", "spread", "thumb", "jaw", "brow", "lidL", "lidR", "lidT", "wide", "earB", "crp",
               "fRy", "fRw"):
        c.k(1.50, "ease", **{ch: BASE[ch]})
    c.k(0.14, "ease", plant=0)
    c.k(1.26, "ease", plant=0)
    c.k(1.48, "ease", plant=1)
    # the left foot steps into the throw and comes back
    c.k(0.34, "ease", fLy=0, fLz=0)
    c.k(0.44, fLy=-0.075, fLz=0.105)
    c.k(0.54, "ease", fLy=-0.135, fLz=0.0)
    c.k(1.12, "ease", fLy=-0.135, fLz=0.0)
    c.k(1.27, fLy=-0.060, fLz=0.075)
    c.k(1.40, "ease", fLy=0.0, fLz=0.0)
    c.event("impact", 0.555)
    c.cue("Wisp", 0.10, at=STAFF_TOP, life=0.44, n=4, radius=0.135, rise=0.07, turns=2, size=1.15)
    c.cue("HexGlint", 0.30, at=STAFF_TOP, follow=True, life=0.25, size=1.1)
    c.cue("StaffTrail", 0.435, t1=0.66, lag=0.012, **STAFF_ARC)
    c.cue("HexGlint", 0.555, at=STAFF_TOP, life=0.18, size=2.0)
    c.cue("Spark", 0.555, at=STAFF_TOP, n=9, speed=1.3, life=0.30, bias=(0, -1.0, 0.2))
    aim = (-0.10, -1.95, 0.46)
    c.cue("Ghost", 0.555, a=STAFF_TOP, b=aim, life=0.46, size=1.55, arc=0.10, wobble=0.085, lag=0.031)
    c.cue("Dust", 0.55, at=(0.19, -0.23, 0.04), n=5, radius=0.07, spread=0.20, life=0.45, size=0.75)
    c.cue("HexGlint", 1.015, at=aim, life=0.22, size=2.6)
    c.cue("HexRing", 1.015, at=aim, normal=(0.0, -1.0, 0.25), r0=0.07, r1=0.52, life=0.40, width=0.55)
    c.cue("Hex", 1.015, at=aim, n=9, radius=0.04, spread=0.30, life=0.46, up=0.14, size=1.05)
    c.cue("Spark", 1.02, at=aim, n=14, speed=1.7, life=0.36)
    c.cue("HexRing", 1.03, at=(aim[0], aim[1], 0.015), r0=0.10, r1=0.60, life=0.45, width=0.35)
    c.lock(0.38, 0.82)
    c.note(0.04, 0.34, 2, "twists the whole body back and gathers the spirits in the staff")
    c.note(0.28, 0.42, 3, "the free hand points at the target before the strike")
    c.note(0.40, 0.66, 7, "the staff head draws a full arc")
    c.note(0.46, 0.62, 1, "stretches on the throw and squashes on the stop")
    c.note(0.55, 1.02, 9, "the skull flies in under half a second")
    c.note(0.62, 1.05, 5, "beard, ears, crest and charms overshoot")
    c.note(1.05, 1.52, 6, "recovers slowly, with a step back")
    return c


def hit():
    c = new("hit", "Hit", 0.6)
    begin(c, "by bz bp sq hsq cp cr hp hr np jaw lidL lidR lidT brow earB earU crp lx ly lz curl spread qr qp qy qz kp fLy fLz")
    c.k(0.075, by=0.095, bz=-0.036, bp=-12, sq=0.52, hsq=0.46, cp=-10, cr=6, hp=-19, hr=11, np=-8, jaw=0.82, lidL=1.0,
        lidR=1.0, brow=-0.55, earB=30, earU=-9, crp=11, lx=-0.125, ly=-0.095, lz=0.215, curl=0.02, spread=1.0, qr=-17,
        qp=-9, qy=0.055, qz=0.035, kp=-3.5)
    c.k(0.17, "ease", by=0.105, bp=-10, lidL=1.0, lidR=1.0, lz=0.200, hp=-17)
    c.k(0.31, by=-0.020, bz=0.016, bp=5, sq=-0.26, hsq=-0.20, cp=4, cr=-3, hp=10, hr=-5, np=3, jaw=0.14, lidL=0.18, lidR=0.52,
        lidT=22, brow=0.95, earB=-9, earU=7, crp=-7, lx=0.015, ly=-0.045, lz=0.060, curl=0.85, spread=0.2, qr=-5, qp=9,
        qy=-0.012, kp=2.4)
    c.k(0.45, by=0.006, bz=-0.012, bp=-1.5, sq=0.08, hsq=0.07, hp=-2, brow=0.6, crp=-2, earB=3, kp=-0.8)
    for ch in list(c.keys):
        c.k(0.58, "ease", **{ch: BASE[ch]})
    c.k(0.09, fLy=0.045, fLz=0.060)
    c.k(0.19, "ease", fLy=0.090, fLz=0.0)
    c.k(0.38, "ease", fLy=0.090, fLz=0.0)
    c.k(0.47, fLy=0.040, fLz=0.050)
    c.k(0.56, "ease", fLy=0.0, fLz=0.0)
    c.event("impact", 0.067)
    c.cue("HexGlint", 0.033, at=(0.05, -0.44, 0.79), life=0.19, size=1.7)
    c.cue("Spark", 0.067, at=(0.05, -0.40, 0.78), n=8, speed=1.3, life=0.30)
    c.cue("Dust", 0.067, at=("pack", (0.0, 0.31, 0.86)), n=4, radius=0.08, spread=0.20, life=0.42, size=0.55, arc=(0.3, 2.8))
    c.note(0.0, 0.09, 9, "an almost instant reaction")
    c.note(0.05, 0.20, 1, "head and torso squash against the blow")
    c.note(0.07, 0.24, 3, "the open hand rises to shield the face")
    c.note(0.2, 0.55, 5, "bones, ears and beard keep shaking")
    c.note(0.28, 0.55, 12, "comes back scowling")
    return c


def death():
    c = new("death", "Spirit set free", 2.4, hold=True)
    begin(c, "bz by bp br bw sq hsq sp cp np hp hr hw jaw lidL lidR lidT wide brow earB earU crp lkw lkp lx ly lz lp curl "
             "spread qz qr qp plant rwm rwx rwy rwz lwm lwx lwy lwz fLx fLy fLz fLp fLw fRx fRy fRz fRp fRw bdp kp earL qx")
    c.k(0.12, bz=0.045, by=0.065, bp=-13, sq=-0.48, hsq=-0.35, cp=-12, np=-6, hp=-21, hr=9, jaw=1.0, lidL=0.0, lidR=0.0,
        wide=1.0, brow=-1.0, earB=-12, earU=19, crp=11, lx=0.035, ly=-0.030, lz=0.235, lp=-45, curl=0.0, spread=1.0,
        qz=0.150, qr=-14, qp=-6, plant=0.12, lkp=-14)
    c.k(0.30, "ease", bz=0.052, hp=-19, qr=-17, qz=0.225, qx=-0.020)
    c.k(0.12, qx=-0.020, fRx=0.030)
    c.k(0.30, fRx=0.030)
    c.k(0.55, "ease", qx=0.0, fRx=0.0)
    c.k(0.50, by=0.135, bz=-0.030, bp=-9, br=11, bw=23, sq=0.06, hsq=0.05, cp=-5, hp=5, hr=-19, np=0, jaw=0.48, lidL=0.30,
        lidR=0.66, wide=0.3, brow=-0.5, lkw=25, lkp=-11, lx=0.080, ly=0.045, lz=0.045, lp=0, curl=0.45, rwm=1.0, rwx=-0.455,
        rwy=0.095, rwz=0.700, earB=10, earU=2)
    c.k(0.76, by=0.055, bz=-0.076, bp=4, br=-9, bw=-11, sq=0.22, hr=17, hp=3, lkw=-23, lkp=11, lidL=0.62, lidR=0.34, jaw=0.36,
        rwx=-0.36, rwy=-0.10, rwz=0.45, lx=0.0, lz=0.0, ly=-0.05, earU=9)
    c.k(1.00, "ease", by=0.010, bz=-0.188, bp=8, br=2, bw=-4, sq=0.46, hsq=0.30, hp=17, hr=5, lkw=0, lkp=14, lidL=0.66,
        lidR=0.66, jaw=0.28, wide=0.0, earU=-9, rwx=-0.40, rwy=-0.16, rwz=0.30, lwm=0.0, lwx=0.36, lwy=-0.24, lwz=0.28)
    c.k(1.20, by=0.0, bz=-0.200, bp=17, sq=0.06, hsq=0.0, hp=2, jaw=0.35, lwm=0.5)
    c.k(1.44, bz=-0.250, bp=63, by=-0.080, sp=7, cp=9, np=-8, hp=-20, sq=-0.22, hsq=-0.15, jaw=0.75, lwm=1.0, rwm=1.0,
        lwx=0.485, lwy=-0.425, lwz=0.060, rwx=-0.455, rwy=-0.425, rwz=0.060, lidL=0.85, lidR=0.85, earU=14, br=0, bw=0)
    c.k(1.55, "ease", bz=-0.305, bp=75, sp=9, cp=12, hp=-17, hr=25, br=5, sq=0.62, hsq=0.58, jaw=0.45, lidL=1.0, lidR=1.0,
        curl=0.15, crp=2)
    c.k(1.68, bz=-0.280, bp=70, sq=0.10, hsq=0.06, earU=-3, earB=18, crp=16)
    c.k(1.83, "ease", bz=-0.302, bp=75, sq=0.38, hsq=0.30, earU=-9, earB=30, crp=22, hr=24, jaw=0.52, brow=-0.35, lidT=-10)
    c.k(1.00, "ease", kp=0, earL=0)
    c.k(1.44, earL=30)
    c.k(1.80, "ease", earL=34)
    c.k(2.35, "ease", earL=34)
    c.k(1.46, kp=-17)
    c.k(1.58, kp=-12)
    c.k(1.80, "ease", kp=-18)
    c.k(2.35, "ease", kp=-17)
    c.k(2.35, "ease", bz=-0.298, bp=74, sq=0.30, hsq=0.24, earU=-10, earB=30, jaw=0.58, curl=0.55)
    c.pulse("curl", 2.06, -0.45, 0.06, 0.02, 0.10)
    c.pulse("jaw", 2.17, -0.28, 0.08, 0.02, 0.09)
    # feet: a step back, then the knees fold and the soles turn up behind him
    c.k(0.28, "ease", fRy=0.0, fRz=0.0)
    c.k(0.38, fRy=0.070, fRz=0.085)
    c.k(0.49, "ease", fRy=0.140, fRz=0.0)
    c.k(0.66, "ease", fLy=0.0, fLz=0.0)
    c.k(0.77, fLy=0.075, fLz=0.060)
    c.k(0.90, "ease", fLy=0.130, fLz=0.0, fLp=0.0, fRy=0.150, fRp=0.0)
    c.k(1.10, "ease", fLy=0.215, fRy=0.235, fLp=62, fRp=62, fLx=0.030, fRx=-0.030, fLw=16, fRw=-16)
    c.k(1.50, "ease", fLy=0.350, fRy=0.365, fLp=72, fRp=72, fLx=0.070, fRx=-0.070)
    c.k(0.34, "ease", plant=0.3)
    c.event("collapse", 1.53)
    c.cue("HexGlint", 0.067, at=(0.03, -0.36, 0.78), life=0.22, size=2.2)
    c.cue("Spark", 0.10, at=(0.03, -0.34, 0.76), n=10, speed=1.5, life=0.36)
    c.cue("Dust", 0.86, at=(-0.62, -0.55, 0.05), n=6, radius=0.16, spread=0.20, life=0.5, size=0.7)
    c.cue("Dust", 1.07, at=(0.0, -0.02, 0.05), n=7, radius=0.24, spread=0.22, life=0.55, size=0.75)
    c.cue("Dust", 1.53, at=(0.0, -0.34, 0.06), n=14, radius=0.34, spread=0.46, life=0.80, up=0.18, size=1.15)
    c.cue("HexRing", 1.53, at=(0.0, -0.26, 0.015), r0=0.28, r1=1.10, life=0.55, width=0.35)
    c.cue("Spirit", 1.58, at=(0.0, -0.22, 0.35), n=9, radius=0.10, spread=0.26, life=0.68, up=0.45, size=0.9)
    c.cue("Ghost", 1.58, a=("pack", (0.0, 0.25, 0.84)), b=(0.06, -0.10, 1.52), life=0.62, size=1.75, arc=0.0, wobble=0.19, lag=0.031,
          face=(0.30, -1.0, 0.12))
    c.cue("Motes", 1.55, at=(0.0, -0.18, 0.05), n=12, radius=0.38, rise=0.75, life=0.84, turns=0.7, size=0.8)
    c.lock(0.0, 2.4)
    c.note(0.0, 0.14, 2, "the body jumps up before collapsing")
    c.note(0.34, 0.9, 7, "the staff escapes and falls in an arc")
    c.note(0.45, 1.0, 9, "a slow stagger, eyes rolling")
    c.note(1.0, 1.55, 6, "the knees give way and the fall accelerates")
    c.note(1.48, 1.75, 1, "splats face-first on the ground")
    c.note(1.55, 2.2, 5, "the bone bundle, crest and ears settle last")
    c.note(1.58, 2.35, 8, "a spirit escapes and rises")
    c.note(2.0, 2.25, 12, "one last twitch of the fingers")
    return c


def deploy():
    c = new("deploy", "Arrival: from the other side", 2.0)
    c.free_start = True
    LAND = 0.42
    c.funcs["air"] = lambda t: 1.35 * (1 - (t / LAND) ** 2) if t < LAND else 0.0
    begin(c, "bz sq hsq bp cp np hp hw cr jaw lidL lidR wide brow earU earB crp lkw lkp lx ly lz lp curl spread thumb qz qp qr "
             "carry plant kp tuck earR qx")
    c.k(0.27, qx=-0.085, qy=-0.060)                            # the staff stays out of the tucked feet on the way down
    c.k(0.0, "ease", qy=BASE["qy"])
    c.k(0.52, "ease", qy=BASE["qy"])
    c.k(0.30, "ease", earR=0)
    c.k(0.47, earR=22, qx=-0.055)
    c.k(0.62, earR=4)
    c.k(0.90, "ease", earR=0, qx=0.0)
    c.k(0.0, "ease", sq=-0.40, hsq=-0.22, bp=-7, hp=-8, jaw=0.95, lidL=0.0, lidR=0.0, wide=0.85, brow=-0.8, earU=27, earB=-9,
        crp=9, lx=0.075, ly=-0.020, lz=0.255, lp=-42, curl=0.0, spread=1.0, thumb=0.0, qz=0.175, qp=-12, qr=-8, carry=1.0,
        plant=0.0, kp=5, tuck=1.0)
    c.k(0.30, "ease", sq=-0.50, tuck=0.85, bp=4)
    c.k(0.41, "ease", tuck=0.0, qz=0.14)
    c.k(0.47, sq=0.86, hsq=0.72, bz=-0.145, bp=12, cp=9, hp=8, jaw=0.06, lidL=0.92, lidR=0.92, wide=0.0, brow=0.9, earU=-23,
        earB=8, crp=-12, lx=0.055, ly=-0.090, lz=-0.050, lp=14, curl=0.2, qz=0.0, qp=7, qr=-11, carry=0.0, plant=1.0, kp=-4)
    c.k(0.61, sq=-0.32, hsq=-0.26, bz=0.020, bp=-4, cp=-3, hp=-6, earU=17, crp=10, lidL=0.35, lidR=0.35, kp=3.5, lz=0.10)
    c.k(0.75, sq=0.16, hsq=0.10, bz=-0.062, bp=3, earU=-4, crp=-3, kp=-1)
    c.k(0.90, "ease", sq=-0.03, hsq=0.0, bz=-0.020, bp=0, cp=0, hw=27, lkw=24, lidL=0.08, lidR=0.08, hp=0, brow=-0.2, earU=8,
        lx=0.0, ly=-0.035, lz=0.075, lp=-12, curl=0.45, spread=0.3, thumb=0.3, kp=0, crp=0, earB=0, jaw=0.15)
    c.k(1.00, "ease", hw=27, lkw=24)
    c.k(1.14, "ease", hw=-24, lkw=-23, lidL=0.10, lidR=0.42, brow=0.7)
    c.k(1.28, crp=15, hw=0, lkw=0, hp=-23, np=-6, cp=-9, jaw=0.35, lidL=0.62, lidR=0.62, brow=-0.4, lx=-0.015, ly=-0.115, lz=0.215,
        lp=-52, curl=0.08, spread=1.0, thumb=0.0, qz=0.215, qp=-5, qr=-15, plant=0.0, earU=13, bz=0.012, sq=-0.16)
    c.k(1.68, "ease", crp=14, hp=-21, np=-5, cp=-8, jaw=0.30, lidL=0.66, lidR=0.66, lz=0.235, qz=0.225, plant=0.0, bz=0.008)
    for t in (1.34, 1.49, 1.64):
        c.pulse("jaw", t, 0.68, 0.055, 0.015, 0.070)
        c.pulse("sq", t + 0.015, 0.40, 0.055, 0.0, 0.075)
        c.pulse("cr", t, 5.0 if t != 1.49 else -5.0, 0.07, 0.0, 0.08)
        c.pulse("earU", t + 0.02, -13, 0.06, 0.0, 0.08)
    for ch in list(c.keys):
        c.k(1.94, "ease", **{ch: BASE[ch]})
    c.event("land", LAND)
    sky = (0.0, 0.0, 1.62)
    c.cue("HexRing", 0.0, at=sky, r0=0.16, r1=0.72, life=0.46, width=0.45)
    c.cue("Hex", 0.0, at=sky, n=10, radius=0.22, spread=0.28, life=0.42, up=0.08, size=1.0)
    c.cue("HexGlint", 0.0, at=sky, life=0.24, size=3.2)
    c.cue("StaffTrail", 0.03, t1=0.43, lag=0.012, width=0.8, **STAFF_ARC)
    ground = (0.0, -0.03, 0.012)
    c.cue("Sigil", LAND, at=ground, life=1.45, size=1.62, spin=46)
    c.cue("HealRing", LAND, at=ground, r0=0.30, r1=1.30, life=0.52, width=0.48)
    c.cue("Dust", LAND, at=(0.0, -0.03, 0.05), n=14, radius=0.40, spread=0.46, life=0.78, up=0.18, size=1.15)
    c.cue("Spirit", LAND + 0.02, at=(0.0, -0.03, 0.10), n=12, radius=0.26, spread=0.34, life=0.82, up=0.52, size=1.0)
    c.cue("Spark", LAND, at=(0.0, -0.28, 0.08), n=12, speed=1.5, life=0.38)
    c.cue("Motes", 0.55, at=(0.0, -0.03, 0.0), n=18, radius=0.56, rise=0.95, life=1.35, turns=0.8)
    c.cue("Glint", 1.30, at=STAFF_TOP, follow=True, life=0.24, size=1.6)
    c.cue("Wisp", 1.20, at=STAFF_ORB, life=0.76, n=4, radius=0.17, rise=0.09, turns=2, size=0.95)
    c.lock(0.0, 0.75)
    c.note(0.0, 0.42, 9, "falls accelerating, curled up, eyes wide")
    c.note(0.36, 0.66, 1, "the landing is his hardest squash")
    c.note(0.46, 0.85, 5, "bundle, ears, crest and beard finish falling")
    c.note(0.88, 1.18, 6, "looks one way, then the other")
    c.note(1.12, 1.30, 2, "fills his chest before the laugh")
    c.note(1.30, 1.76, 12, "a shoulder laugh: three barks")
    c.note(0.42, 1.9, 8, "the circle and the sparks rise around him")
    return c


def ability():
    c = new("ability", "Potion and healing totem", 3.4)
    begin(c, "bz sq hsq bw br bp cw cp cr sp hp hr hw lkw lkp lidL lidR lidT wide jaw brow earB earU crp lx ly lz lp lr curl "
             "spread thumb qx qz qp qr qy plant fLp fRp fRy fRz bdp earR")
    c.k(0.27, "ease", earR=9, qx=-0.030)
    c.k(0.55, earR=0, qx=0.0)
    c.k(1.62, "ease", bdp=0)
    c.k(1.73, bdp=13)
    c.k(1.96, "ease", bdp=0)
    # reach for a flask
    c.k(0.28, bz=-0.042, sp=4, cr=-7, hp=7, hr=-10, hw=20, lkw=18, lkp=19, lx=-0.098, ly=-0.056, lz=0.104, lp=10, curl=1.0,
        thumb=1.0, spread=0.0, brow=0.2, bw=6)
    # wind the throw up low and behind
    c.k(0.52, bdp=15, bz=-0.066, sq=0.34, bw=23, cw=14, hw=-25, hr=0, hp=-10, lkw=-4, lkp=-9, brow=0.95, lidT=18, lx=0.050, ly=0.165,
        lz=0.025, lp=34, cp=5, cr=0, sp=2, earB=20, crp=-7, curl=1.0)
    c.k(0.58, "ease", bdp=15, bz=-0.071, bw=25, ly=0.180)
    # whip it up
    c.k(0.73, bz=0.042, sq=-0.44, hsq=-0.25, bw=-13, cw=-11, hw=8, hp=-32, cp=-11, sp=-3, jaw=0.68, wide=0.5, lidL=0.04,
        lidR=0.04, lidT=0, lx=0.030, ly=-0.150, lz=0.385, lp=-68, curl=0.0, spread=1.0, thumb=0.0, fLp=24, fRp=24, earB=30,
        crp=11, bdp=0, lkw=0, lkp=-19, brow=-0.3)
    c.k(0.88, "ease", lz=0.425, ly=-0.170, bz=0.055, sq=-0.20, hp=-27, fLp=20, fRp=20)
    # watch it fly
    c.k(1.08, bz=-0.030, sq=0.12, hsq=0.05, hp=-13, lkp=-8, fLp=0, fRp=0, lx=0.045, ly=-0.175, lz=0.165, lp=-18, curl=0.2,
        bw=-4, cw=-3, jaw=0.35, qz=0.160, qp=-9, qr=-14, plant=0.0, earB=6, crp=3, wide=0.2)
    c.k(1.30, "ease", hp=9, lkp=12, bz=-0.045, qz=0.250, qp=-15, qr=-18, brow=0.6, lidL=0.30, lidR=0.30)
    # raise the staff high
    c.k(1.50, qx=-0.030, bz=0.048, sq=-0.38, hsq=-0.22, bp=-11, cp=-11, hp=-14, hw=0, bw=8, cw=4, jaw=0.45, wide=0.6, brow=-0.2,
        lidL=0.05, lidR=0.05, qz=0.445, qp=-20, qr=-22, qy=0.035, lx=0.070, ly=-0.045, lz=0.300, lp=-55, curl=0.0, spread=1.0,
        fRz=0.105, fRy=0.02, earU=14, lkp=-6)
    c.k(1.58, "ease", qz=0.460, bz=0.056, bp=-12)
    # slam
    c.k(1.70, "ease", qx=0.0, bz=-0.120, bp=12, cp=8, hp=-8, bw=-5, cw=-2, jaw=1.0, brow=1.0, lidT=20, wide=0.0, lidL=0.16, lidR=0.16,
        qz=0.0, qp=14, qr=-9, qy=-0.040, plant=1.0, lx=0.075, ly=-0.185, lz=-0.015, lp=28, curl=0.0, spread=1.0, thumb=0.0,
        fRz=0.0, fRy=-0.045, earU=-16, earB=14, crp=-11)
    c.k(1.66, sq=-0.28)
    c.k(1.76, sq=0.54, hsq=0.38)
    c.k(1.88, sq=-0.20, hsq=-0.14, bz=-0.055, qp=10, earU=10, crp=9)
    # ritual sway: the free hand draws circles over the ward
    for t, lx, ly, lz, bw, br, hr, sq in ((2.05, 0.050, -0.165, 0.250, 12, 6, -11, 0.18),
                                          (2.27, 0.140, -0.040, 0.340, 0, 0, 0, -0.14),
                                          (2.49, 0.030, 0.010, 0.290, -13, -7, 13, 0.18),
                                          (2.71, -0.075, -0.115, 0.215, 0, 0, 0, -0.12),
                                          (2.93, 0.060, -0.170, 0.280, 9, 5, -9, 0.14)):
        c.k(t, lx=lx, ly=ly, lz=lz, bw=bw, br=br, hr=hr, sq=sq, lp=-30 - 30 * (lz - 0.25) * 4, curl=0.1, cw=-bw * 0.4,
            bz=-0.045 - 0.028 * (sq > 0), earU=-7 if sq > 0 else 9, wide=0.65, lidL=0.07, lidR=0.07, brow=-0.15, hp=-6,
            cp=2, bp=3, qp=8, hsq=sq * 0.4, jaw=0.35, lidT=3, earB=0, crp=0)
    for t in (2.07, 2.29, 2.51, 2.73, 2.93):
        c.pulse("jaw", t, 0.55, 0.07, 0.02, 0.09)
    for ch in list(c.keys):
        c.k(3.28, "ease", **{ch: BASE[ch]})
    c.k(2.98, "ease", fRy=-0.045, fRz=0.0)
    c.k(3.10, fRy=-0.022, fRz=0.060)
    c.k(3.22, "ease", fRy=0.0, fRz=0.0)
    c.event("impact", 1.70)
    drop = (0.125, -0.830, 0.050)
    spot = (0.125, -0.830, 0.012)
    c.cue("Bottle", 0.30, hold=PALM, release=0.72, end=1.33, target=drop, apex=0.80, spin=2.0)
    c.cue("HandTrail", 0.575, t1=0.83, a=("hand.L", tuple(M.HAND_L.palm)), b=("hand.L", tuple(M.FINGERS["f2"][2])), lag=0.013)
    c.cue("HexGlint", 0.30, at=PALM, follow=True, life=0.2, size=0.8)
    c.cue("Pop", 1.33, at=drop, life=0.24, size=2.4)
    c.cue("RedSpark", 1.33, at=drop, n=16, speed=1.5, life=0.40, bias=(0, 0, 0.9))
    c.cue("Splash", 1.33, at=drop, n=11, radius=0.04, spread=0.32, life=0.52, up=0.24, size=1.05)
    c.cue("Shards", 1.335, at=drop, n=10, speed=0.85, up=1.5, life=0.85, size=1.0, radius=0.04)
    c.cue("StaffTrail", 1.55, t1=1.74, lag=0.010, **STAFF_ARC)
    foot = ("ground", "staff", tuple(M.STAFF - (0.0, 0.0, M.STAFF_LOW - 0.02)), 0.02)
    c.cue("Dust", 1.70, at=foot, n=6, radius=0.08, spread=0.22, life=0.45, size=0.75)
    c.cue("HealRing", 1.70, at=foot, r0=0.06, r1=0.55, life=0.38, width=0.5)
    c.cue("Sigil", 1.69, at=spot, life=1.62, size=1.42, spin=-54)
    c.cue("Ward", 1.69, at=spot, life=1.66, size=1.0)
    c.cue("HealRing", 1.74, at=spot, r0=0.14, r1=1.42, life=0.64, width=0.52)
    c.cue("HealRing", 2.30, at=spot, r0=0.14, r1=1.10, life=0.56, width=0.40)
    c.cue("HealRing", 2.82, at=spot, r0=0.14, r1=0.92, life=0.50, width=0.34)
    c.cue("Spirit", 1.70, at=(spot[0], spot[1], 0.08), n=12, radius=0.10, spread=0.34, life=0.75, up=0.42, size=1.0)
    c.cue("Spark", 1.70, at=(spot[0], spot[1], 0.12), n=14, speed=1.7, life=0.40, bias=(0, 0, 1.0))
    c.cue("Motes", 1.74, at=spot, n=22, radius=0.52, rise=1.0, life=1.50, turns=0.8)
    c.cue("Motes", 2.02, at=(0.0, -0.03, 0.0), n=14, radius=0.40, rise=0.95, life=1.22, turns=0.9, size=0.85)
    c.cue("Wisp", 1.88, at=(spot[0], spot[1], 0.50), life=1.28, n=4, radius=0.215, rise=0.075, turns=2, size=1.0)
    c.cue("Wisp", 1.92, at=STAFF_ORB, life=1.30, n=3, radius=0.17, rise=0.08, turns=2, size=0.8)
    c.cue("Glint", 1.70, at=(spot[0], spot[1], 0.55), life=0.24, size=1.9)
    c.cue("Glint", 2.30, at=(spot[0], spot[1] - 0.02, 0.52), life=0.24, size=1.8)
    c.cue("Glint", 2.82, at=(spot[0], spot[1] - 0.02, 0.52), life=0.24, size=1.6)
    c.lock(0.46, 2.02)
    c.note(0.04, 0.30, 3, "looks at the flask before grabbing it")
    c.note(0.34, 0.60, 2, "takes the arm down and back")
    c.note(0.60, 0.90, 7, "arm and potion draw arcs")
    c.note(0.90, 1.32, 12, "follows the flight with the whole head")
    c.note(1.32, 1.60, 2, "raises the staff high, on one foot")
    c.note(1.62, 1.90, 1, "stretches and squashes on the staff strike")
    c.note(1.70, 3.2, 8, "totem, circle, rings and healing sparks")
    c.note(2.02, 3.0, 4, "ritual dance composed pose to pose")
    c.note(1.88, 3.3, 5, "beard, bones and charms keep swinging")
    return c


def victory():
    c = new("victory", "Victory dance", 2.4)
    begin(c, "bz air sq hsq br bw cr hr hw hp jaw brow lidL lidR lidT wide earU crp lx ly lz lp curl spread qz qp qr qw plant "
             "fLz fRz fLp fRp fLy fRy kr qx earR")
    beat = 0.5
    for i in range(4):
        t = 0.14 + i * beat
        s = 1 if i % 2 == 0 else -1
        c.k(t, bz=-0.096, sq=0.46, hsq=0.26, br=2 * s, plant=0.0)
        c.k(t + 0.21, bz=0.048, sq=-0.30, hsq=-0.18, br=10 * s, bw=16 * s, cr=-7 * s, hr=-15 * s, hw=-9 * s, hp=-12,
            jaw=0.98, brow=-0.45, lidL=0.05 if s > 0 else 0.88, lidR=0.88 if s > 0 else 0.05, lidT=4, wide=0.3,
            qx=-0.130 if s > 0 else -0.070, qz=0.390 if s > 0 else 0.170, qp=-10 if s > 0 else 10, qr=-21 if s > 0 else -13, qw=-26 if s > 0 else 6, plant=0.0,
            lx=0.075 if s < 0 else 0.020, ly=-0.040 if s < 0 else -0.120, lz=0.385 if s < 0 else 0.130,
            lp=-68 if s < 0 else -15, curl=0.0 if s < 0 else 0.9, spread=1.0 if s < 0 else 0.1,
            fLz=0.145 if s > 0 else 0.0, fRz=0.0 if s > 0 else 0.145, fLp=28 if s > 0 else 0, fRp=0 if s > 0 else 28,
            fLy=-0.045 if s > 0 else 0.0, fRy=0.0 if s > 0 else -0.045, kr=-4 * s, earU=18, crp=8,
            earR=17 if s > 0 else 2)
        c.k(t + 0.40, "ease", fLz=0.0, fRz=0.0, fLp=0, fRp=0, fLy=0, fRy=0, earU=-10, crp=-8, jaw=0.35)
        c.pulse("air", t + 0.23, 0.075, 0.13, 0.0, 0.13)
        c.cue("Glint", t + 0.22, at=STAFF_TOP, follow=True, life=0.22, size=1.5 if s > 0 else 1.0)
        c.cue("Dust", t + 0.41, at=(0.0, -0.02, 0.04), n=5, radius=0.34, spread=0.22, life=min(0.40, 2.38 - (t + 0.41)), size=0.70)
        c.cue("Spirit", t + 0.20, at=STAFF_ORB, n=3, radius=0.04, spread=0.16, life=0.42, up=0.22, size=0.55)
    c.k(2.12, qx=0.0, earR=0, bz=-0.082, sq=0.34, hsq=0.20, br=0, bw=0, cr=0, hr=0, hw=0)
    for ch in list(c.keys):
        c.k(2.34, "ease", **{ch: BASE[ch]})
    c.k(2.16, "ease", plant=0.35)
    c.cue("Wisp", 0.12, at=STAFF_ORB, life=2.15, n=5, radius=0.19, rise=0.10, turns=4, size=1.0)
    c.cue("Motes", 0.40, at=(0.0, -0.03, 0.0), n=14, radius=0.55, rise=0.90, life=0.95, turns=0.7, size=0.8)
    c.cue("Motes", 1.38, at=(0.0, -0.03, 0.0), n=14, radius=0.55, rise=0.90, life=0.95, turns=0.7, size=0.8)
    c.note(0.0, 2.4, 9, "four beats of half a second")
    c.note(0.12, 2.0, 1, "squashes on every beat, stretches in the little hop")
    c.note(0.12, 2.1, 10, "arms, staff and legs thrown wide")
    c.note(0.12, 2.1, 8, "winks traded, laughter and spirits in a ring")
    c.note(0.2, 2.3, 5, "the bone bundle and the charms arrive late")
    return c


def clips():
    return [idle(), run(), attack(), hit(), death(), deploy(), ability(), victory()]


STICK = STAFF_GROUPS
FACE = ("head", "nose", "jaw", "tusks")
LEG_L = ("legL", "pantL", "shinL", "footL")
LEG_R = ("legR", "pantR", "shinR", "footR")
PROBES = dict(
    cross=[(STICK, FACE + ("brows", "band")), (STICK, ("ears", "crest")), (STICK, "beard"),
           (STICK, ("torso", "shawl", "pack", "fangs")), (STICK, LEG_R + LEG_L),
           ("charm", ("torso", "shawl", "pack") + FACE + ("ears",)), ("charm", LEG_R + ("armR",)),
           ("handL", FACE + ("beard", "crest")), ("handL", ("torso", "shawl", "belt", "pack")), ("handL", STICK),
           (("handL", "wrapL"), LEG_L), ("handR", FACE + ("beard", "ears")), (("armL", "wrapL"), FACE + ("beard", "ears")),
           (("armR", "wrapR"), FACE + ("beard", "ears")), ("ears", ("pack", "shawl")), ("crest", "pack"),
           ("beard", ("torso", "shawl", "belt")), ("tusks", ("torso", "shawl")), ("beard", ("legL", "pantL", "legR", "pantR")),
           (LEG_L, LEG_R), ("loin", ("legL", "pantL", "shinL", "legR", "pantR", "shinR")),
           ("fangs", ("legL", "pantL", "legR", "pantR"))],
    feet=[("toes.L", M.BALL, stance("L")), ("toes.R", M.mirror(M.BALL, -1), stance("R"))],
)
