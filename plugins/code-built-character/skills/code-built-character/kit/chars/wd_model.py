"""Witch Doctor fan study: joints, bones and every solid piece, built in code.

A hand-made interpretation of Blizzard's Witch Doctor (Warcraft Rumble), made as a fan study. The proportions, paint,
carvings and shapes are written by hand in code; no image was traced, projected or extracted. The design belongs to
Blizzard: see CREDITS.md.

Character space: +X = the character's left, -Y = front, +Z = up, metres. Every non-effect Part carries a
material region and a painted tone (base, shadow and lit colour); the texture paint lives in lib/build.py.

Look: a chunky collectible figurine. Few, big, rounded shapes with soft bevels; flat colour blocks.
"""
import math

import numpy as np

import core
from core import (Part, TAU, arclens, axis_angle, blob, catmull, chain_weights, ellipsoid, frame_of, lathe, mix,
                  orient_outward, palette, rx, ry, rz, sd_capsule, sd_ellipsoid, sd_sphere, smin, smoothstep, solid,
                  srgb, superbox, tube)
from face import cap, eye_bones, eye_parts
from rig import Bone, chain, one

# ================================================================ proportions (H = soles to tip of the hair tuft)
H = 1.265
HAIR_H = 0.23 * H                 # gold ring to flame tip
HAIR_W = 0.21 * H
RING_R = 0.045                    # gold hair ring: 0.085 posed H wide over its bands
SKULL_HALF = 0.075 * H            # skull width 0.15 H
EAR_HALF = 0.150 * H              # ear tip to ear tip 0.32 H
BEARD_LEN = 0.268 * H             # ends about the belt
BEARD_K = BEARD_LEN / (0.285 * H)  # the beard is drawn 0.285 H long and scaled to BEARD_LEN
PONCHO_HALF = 0.232 * H           # 0.46 H at the shoulders
ORB_R = 0.0715 * H                # staff orb: 0.165 posed H
BLADE_LEN, BLADE_W = 0.3675 * H, 0.1190 * H          # round 4: projected box 0.41 H tall by 0.13 H wide in the 'ref' camera

# ================================================================ colour (by eye, sRGB): base, shadow, lit
core.TONES.update({
    "skin": ("#3d7cc0", "#274f86", "#63a6e0"),
    "skin_brow": ("#336aab", "#213e70", "#5590d0"),
    "nail": ("#28487a", "#172c52", "#4a72a8"),
    "hair": ("#e0432f", "#9c2a24", "#f77a45"),
    "beard": ("#cc4430", "#8a2b24", "#e8694a"),
    "poncho": ("#a94a47", "#6e2e33", "#c9706a"),
    "poncho_pale": ("#bb685d", "#7d413f", "#d9917f"),
    "cloth_back": ("#97403f", "#5f2830", "#b8615c"),
    "leather": ("#b8492f", "#7a2c20", "#df7050"),
    "belt": ("#6c4232", "#42251b", "#92604b"),
    "bone": ("#dcc48c", "#9c8458", "#f3e3b4"),
    "socket": ("#4a3526", "#2a1c13", "#6e5239"),
    "rope": ("#b08a4c", "#71552c", "#d4b274"),
    "wood": ("#6b5233", "#3f2d1b", "#957548"),
    "wood_end": ("#8a6c43", "#523d1f", "#b08f5e"),
    "wood_head": ("#5a432a", "#332314", "#846640"),
    "cork": ("#a87c4c", "#6b4a2b", "#cda06a"),
    "gold": ("#b88a22", "#6e4e10", "#e9c65a"),
    "blade": ("#77747e", "#48464f", "#bdbac2"),
    "trousers": ("#877868", "#53473f", "#a99a85"),
    "wrap": ("#8c6f59", "#564134", "#b0937c"),
    "eye": ("#ece2ae", "#a89a66", "#fff6d2"),
    "mouth": ("#451a30", "#250c19", "#683049"),
})
TONES = core.TONES
# the deepest crease of each material: cool and a little violet, and its own (skin goes to indigo, hair to wine, bone
# to a warm brown-violet, rope and leather each to their own dark)
core.CREASE.update({
    "skin": "#264c84", "skin_brow": "#203f74", "nail": "#101d42", "hair": "#7a1830", "beard": "#7a2130",
    "poncho": "#612a38", "poncho_pale": "#642f3f", "cloth_back": "#491e30", "leather": "#5c1a28", "belt": "#2f1d20",
    "bone": "#86695f", "socket": "#1a110c", "rope": "#573c2c", "wood": "#2b1c17", "wood_end": "#3c2a1d",
    "wood_head": "#291913", "cork": "#563629", "gold": "#5a3410", "blade": "#33323f", "trousers": "#392f3e",
    "wrap": "#47373e", "eye": "#6a5a3a", "mouth": "#1a0714",
})

# colours the effects borrow (linear)
P = palette(skin="#3d7cc0", bone="#dcc48c", bone_dk="#9c8458", wood="#6f5433", wood_dk="#43301d", leather="#b8492f",
            leather_dk="#7a2c20", rope="#b08a4c", rope_dk="#71552c", cork="#a87c4c", gold="#c4962a",
            slate="#8b8993", slate_dk="#56545f", potion="#F2463C", glass="#B8242F", neck="#E9E0CC",
            glyph="#B77CFF", gem="#6E33C4")


def col(tone):
    return srgb(TONES[tone][0])


def v3(*a):
    return np.array(a, float)


def mirror(p, s):
    """s = +1 keeps the left-side point, -1 mirrors it to the right."""
    return v3(s * p[0], p[1], p[2])


def unit(a):
    a = np.asarray(a, float)
    return a / np.linalg.norm(a)


SIDES = ((1, ".L"), (-1, ".R"))

# ================================================================ joints
HIPS, SPINE, CHEST = v3(0, 0.065, 0.455), v3(0, 0.062, 0.505), v3(0, 0.040, 0.600)
TORSO = v3(0, 0.030, 0.640)
NECK, HEAD, SKULL = v3(0, -0.015, 0.715), v3(0, -0.075, 0.765), v3(0, -0.125, 0.850)
JAW, JAW_TIP = v3(0, -0.105, 0.778), v3(0, -0.232, 0.724)
EYE, EYE_R = v3(0.0385, -0.2030, 0.8565), 0.0205
BROW = v3(0.044, -0.222, 0.884)
EAR = [v3(0.072, -0.108, 0.860), v3(0.138, -0.090, 0.884), v3(EAR_HALF + 0.012, -0.058, 0.936)]
RING_C = v3(0, -0.112, 0.953)                       # bottom of the gold ring on the crown
CREST = [v3(0, -0.113, 0.988), v3(0, -0.112, 1.070), v3(0, -0.086, 1.150), v3(0, 0.020, RING_C[2] + HAIR_H + 0.018)]
BEARD = [v3(0, -0.230, 0.765), v3(0, -0.252, 0.668), v3(0, -0.238, 0.575), v3(0, -0.246, 0.476)]
SH, EL, WR, TIP = v3(0.158, 0.022, 0.690), v3(0.312, 0.064, 0.506), v3(0.390, -0.106, 0.388), v3(0.414, -0.196, 0.328)
HIP, KNEE, ANK = v3(0.100, 0.064, 0.430), v3(0.196, -0.074, 0.262), v3(0.164, 0.056, 0.090)
BALL, TOE = v3(0.186, -0.058, 0.036), v3(0.208, -0.172, 0.030)
LOINF = [v3(0, -0.076, 0.446), v3(0, -0.112, 0.330), v3(0, -0.128, 0.208)]
LOINB = [v3(0, 0.162, 0.446), v3(0, 0.196, 0.330), v3(0, 0.210, 0.208)]
PACK = v3(0, 0.140, 0.665)

# the V of giant bones: top knob centre and lower end, character's left side (mirrored for the right)
BONE_TOP, BONE_LOW = v3(0.352, 0.262, 1.048), v3(0.102, 0.280, 0.566)
BONE_U = unit(BONE_TOP - BONE_LOW)                  # lower end -> knob
BONE_R, KNOB_R, KNOB_OFF = 0.056, 0.069, 0.058
# the two lobes of each knob: (side: +1 outer, lift along the bone, half size (across, deep, along), lean apart, roll)
LOBES = ((1, 0.040, (0.064, 0.056, 0.068), 0.34, 0.10), (-1, 0.008, (0.055, 0.050, 0.057), -0.30, -0.16))
FANG = [BONE_LOW - BONE_U * 0.030, v3(0.092, 0.268, 0.385)]

STAFF = v3(-0.720, -0.120, 0.620)                   # where the staff is modelled: its grip point, upright
STAFF_LOW = 0.655                                   # grip -> foot of the staff
POLE_R = 0.0444
HEAD_D = unit((-0.48, 0.05, 0.875))                 # the stump flares up and out: its carved mouth looks at the sky
HEAD_HALF = 0.094                                   # half the length of the head block along HEAD_D
HEAD_C = v3(-0.050, -0.040, 0.818)                  # centre of the head block, relative to the grip
HEAD_E = HEAD_C + HEAD_D * HEAD_HALF                # centre of its carved mouth
PEG = v3(-0.190, -0.060, 0.762)                     # where the orb's cord hangs, relative to the grip
ORB_DROP = 0.076 + ORB_R                            # peg -> centre of the orb
CHARM = [STAFF + PEG, STAFF + PEG - (0, 0, 0.076), STAFF + PEG - (0, 0, 0.076 + 2 * ORB_R + 0.012),
         STAFF + PEG - (0, 0, 0.076 + 2 * ORB_R + 0.012 + BLADE_LEN)]


class Hand:
    """Frame of one hand at rest: h points down the hand, s to the thumb side, n out of the back."""

    def __init__(self, side):
        self.s_ = 1 if side == ".L" else -1
        self.wr, self.tip = mirror(WR, self.s_), mirror(TIP, self.s_)
        self.h = unit(self.tip - self.wr)
        lat = unit(np.cross(self.h, (0, 0, 1)))
        self.s = lat * self.s_                     # toward the body's middle on both hands
        self.n = unit(np.cross(self.s, self.h) * self.s_)
        self.palm = self.wr + self.h * 0.064


HAND_L, HAND_R = Hand(".L"), Hand(".R")
GRIP = HAND_R.wr + HAND_R.h * 0.096                # centre of the right fist: the staff passes through it
GRIP_AXIS = unit(np.array((0.0, 0.0, 1.0)) - HAND_R.h * HAND_R.h[2])


def finger_joints():
    """Rest joints of the free (left) hand: three fat fingers and a thumb, two segments each."""
    H_ = HAND_L
    out = {}
    for name, off in (("f1", 0.043), ("f2", 0.001), ("f3", -0.041)):
        d = unit(H_.h + H_.s * off * 3.4)
        base = H_.palm + H_.h * 0.036 + H_.s * off
        mid = base + d * 0.073 + H_.n * 0.004                    # round 5: longer fingers (finger length over width >= 2.3)
        end = mid + d * 0.058 - H_.n * 0.030
        out[name] = (base, mid, end, off)
    base = H_.palm + H_.s * 0.052 - H_.n * 0.008 - H_.h * 0.014
    d1 = unit(H_.h * 0.50 + H_.s * 0.86 - H_.n * 0.15)
    d2 = unit(H_.h * 0.92 + H_.s * 0.18 - H_.n * 0.34)
    mid = base + d1 * 0.056
    out["th"] = (base, mid, mid + d2 * 0.048, 0.07)
    return out


FINGERS = finger_joints()


# ================================================================ bones
def bones():
    b = [one("Hips", HIPS, None, up=0.05),
         Bone("Spine", SPINE, CHEST, "Hips"),
         Bone("Chest", CHEST, NECK, "Spine"),
         one("Torso", TORSO, "Chest", up=0.09),
         Bone("Neck", NECK, HEAD, "Chest"),
         one("Head", HEAD, "Neck", up=0.13),
         one("Skull", SKULL, "Head", up=0.10),
         Bone("Jaw", JAW, JAW_TIP, "Head")]
    for s, side in SIDES:
        c = mirror(BROW, s)
        b.append(one("brow" + side, c, "Head", up=0.04))
        b += chain(["ear.01" + side, "ear.02" + side], [mirror(p, s) for p in EAR], "Head")
        b += eye_bones(side, tuple(mirror(EYE, s)), "Head")
    b += chain(["crest.01", "crest.02", "crest.03"], CREST, "Head")
    b += chain(["beard.01", "beard.02", "beard.03"], BEARD, "Jaw")
    for s, side in SIDES:
        b += chain(["arm.01" + side, "arm.02" + side, "hand" + side],
                   [mirror(SH, s), mirror(EL, s), mirror(WR, s), mirror(TIP, s)], "Chest")
    for name, (base, mid, end, off) in FINGERS.items():
        b += chain([name + ".01.L", name + ".02.L"], [base, mid, end], "hand.L")
    b.append(one("staff", STAFF, "hand.R", up=0.20))
    b += chain(["charm.01", "charm.02", "charm.03"], CHARM, "staff")
    b.append(one("pack", PACK, "Chest", up=0.12))
    for s, side in SIDES:
        b.append(Bone("fang" + side, mirror(FANG[0], s), mirror(FANG[1], s), "pack"))
    b += chain(["loinF.01", "loinF.02"], LOINF, "Hips")
    b += chain(["loinB.01", "loinB.02"], LOINB, "Hips")
    for s, side in SIDES:
        b += chain(["thigh" + side, "shin" + side], [mirror(HIP, s), mirror(KNEE, s), mirror(ANK, s)], "Hips")
        b.append(Bone("foot" + side, mirror(ANK, s), mirror(BALL, s), "shin" + side))
        b.append(Bone("toes" + side, mirror(BALL, s), mirror(TOE, s), "foot" + side))
    return b


# ================================================================ signed distance helpers
def sd_poly(x, y, pts):
    """Signed distance to a closed 2-D polygon (negative inside)."""
    pts = np.asarray(pts, float)
    d = np.full(x.shape, np.inf)
    s = np.ones(x.shape)
    for i in range(len(pts)):
        a, b = pts[i], pts[i - 1]
        ex, ey = b - a
        wx, wy = x - a[0], y - a[1]
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
        c1, c2, c3 = y >= a[1], y < b[1], ex * wy > ey * wx
        s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d)


def seg_dist(x, y, pts):
    """Distance to an open 2-D polyline."""
    d = np.full(np.shape(x), np.inf)
    for a, b in zip(pts[:-1], pts[1:]):
        ex, ey = b[0] - a[0], b[1] - a[1]
        wx, wy = x - a[0], y - a[1]
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, np.hypot(wx - ex * t, wy - ey * t))
    return d


def round_and(a, b, r):
    """Intersection of two fields with the edge rounded to radius r (a soft bevel)."""
    qa, qb = a + r, b + r
    return np.minimum(np.maximum(qa, qb), 0) + np.hypot(np.maximum(qa, 0), np.maximum(qb, 0)) - r


def sd_rbox(p, c, half, r, R=None):
    q = p - np.asarray(c, float)
    if R is not None:
        q = q @ R
    q = np.abs(q) - (np.asarray(half, float) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r


def sd_path(p, pts, radii, k=0.0):
    """Tapering capsules along a polyline."""
    d = None
    for i in range(len(pts) - 1):
        e = sd_capsule(p, pts[i], pts[i + 1], radii[i], radii[i + 1])
        d = e if d is None else (smin(d, e, k) if k else np.minimum(d, e))
    return d


def smax(a, b, k):
    return -smin(-a, -b, k)


def blob_in(sdf, origin, R, lo, hi, h, sharp=True):
    """Crisp mesh of an SDF on a grid aligned with the piece (frame R, bounds in that frame): edges that run along
    the piece then run along the grid, where dual contouring keeps them clean."""
    v, f = blob(lambda q: sdf(origin + q @ R.T), tuple(lo), tuple(hi), h, sharp=sharp)
    if np.linalg.det(R) < 0.0:
        # A left-handed frame (face_frame flips right/up for the staff head) mirrors the mesh, which turns every
        # triangle inside out: a renderer with backface culling then shows the far wall's inside, "see-through
        # plastic" (round 3 follow-up). Reverse the winding so the shell faces outward again.
        f = [list(r)[::-1] for r in f]
    return origin + v @ R.T, f


def carve(v, f, lo, hi, h, iters=4):
    return blob(f, tuple(lo), tuple(hi), h, iters=iters)


# ================================================================ geometry helpers
def close_ring(v, sides, n):
    """Weld the two end rings of a tube swept round a closed loop: tube() leaves them as separate rings a couple of
    millimetres apart (a hairline gap all the way round). Both go to their midpoint, so the ring is watertight once
    the vertices are welded. A ring that came back twisted by whole steps is left alone: a seam beats a twist."""
    v = np.array(v, float)
    a, b = v[:sides].copy(), v[(n - 1) * sides:n * sides].copy()
    twist = min(range(sides), key=lambda k: np.linalg.norm(a - np.roll(b, -k, axis=0), axis=1).sum())
    if twist == 0:
        mid = (a + b) / 2
        v[:sides] = mid
        v[(n - 1) * sides:n * sides] = mid
    return v


def tpart(path, radii, w, region, tone, sides=12, n=None, up=(0, 0, 1), flatten=1.0, cap=True, **kw):
    v, f, arc = tube(path, radii, sides=sides, n=n, up=up, flatten=flatten, cap=cap)
    return Part(v, f, None, w(v, arc) if callable(w) else w, region=region, tone=tone, **kw)


def ball(c, r, w, region, tone, nu=16, nv=12, R=None, **kw):
    v, f = ellipsoid(c, r if np.ndim(r) else (r, r, r), nu, nv, R=R)
    return Part(v, f, None, w, region=region, tone=tone, **kw)


def loop_pts(c, rxy, axis=(0, 0, 1), up=(1, 0, 0), n=28, wob=0.0, phase=0.0):
    """Closed ellipse of radii rxy in the plane perpendicular to `axis`."""
    F = frame_of(np.asarray(axis, float), np.asarray(up, float))
    a, u, w = F[:, 0], F[:, 1], F[:, 2]
    return [np.asarray(c) + u * rxy[0] * math.cos(t) + w * rxy[1] * math.sin(t) + a * wob * math.sin(2 * t + phase)
            for t in np.linspace(0, TAU, n)]


def loop(c, rxy, r, w, region, tone, axis=(0, 0, 1), up=(1, 0, 0), sides=10, flatten=1.0, **kw):
    pts = loop_pts(c, rxy, axis, up)
    n = max(40, len(pts) * 3)
    v, f, arc = tube(pts, [r] * len(pts), sides=sides, n=n, cap=False, up=tuple(axis), flatten=flatten)
    v = close_ring(v, sides, n)
    return Part(v, f, None, w, region=region, tone=tone, **kw)


def braid(path, r, w, closed=False, turns=15.0, sides=9, step=0.0064, taper=None, region="rope", tone="rope",
          strands=3, gap=0.56, **kw):
    """A fat twisted rope along a path. The strands barely overlap, so the valleys between them stay deep; their
    outer radius is (gap + 1.10 - gap) r whatever `gap` is."""
    path = np.asarray(path, float)
    coarse = arclens(catmull(path, 200))[-1]
    n = max(16, int(coarse / step))
    Q = catmull(path, n)
    al = arclens(Q)
    L = al[-1]
    om = turns * TAU
    if closed:                                            # the strands must meet themselves
        om = max(1, round(om * L / (TAU / strands))) * (TAU / strands) / L
    tang = np.gradient(Q, axis=0)
    if closed:
        tang[0] = tang[-1] = (Q[1] - Q[-2])
    tang /= np.linalg.norm(tang, axis=1)[:, None]
    nrm = np.cross(tang[0], (0.31, 0.52, 0.80))
    N = np.zeros_like(Q)
    for i in range(n):
        nrm = nrm - tang[i] * (nrm @ tang[i])
        nrm /= np.linalg.norm(nrm)
        N[i] = nrm
    B = np.cross(tang, N)
    if closed:                                            # spread the parallel-transport twist over the loop
        end = unit(N[-1] - tang[0] * (N[-1] @ tang[0]))
        miss = math.atan2(float(np.cross(end, N[0]) @ tang[0]), float(end @ N[0]))
        a = miss * al / L
        N, B = N * np.cos(a)[:, None] + B * np.sin(a)[:, None], B * np.cos(a)[:, None] - N * np.sin(a)[:, None]
    scale = np.ones(n) if taper is None else np.interp(al / L, np.linspace(0, 1, len(taper)), taper)
    out = []
    for k in range(strands):
        ph = TAU * k / strands + om * al
        pts = Q + (np.cos(ph)[:, None] * N + np.sin(ph)[:, None] * B) * (r * gap * scale)[:, None]
        v, f, arc = tube(pts, list(r * (1.10 - gap) * scale), sides=sides, n=n, cap=not closed)
        out.append(Part(v, f, None, w, region=region, tone=tone, **kw))
    return out


def lathe_along(a, d, profile, sides=26, up=(0, 1, 0)):
    """Surface of revolution about the direction d from point a. profile = [(t along d, radius), ...]."""
    d = unit(d)
    F = frame_of(d, np.asarray(up, float))
    R = np.stack([F[:, 1], F[:, 2], d], 1)
    v, f, k = lathe([(r, t) for t, r in profile], sides)
    return v @ R.T + np.asarray(a, float), f


def band_profile(t0, t1, r_in, r, edge=0.010):
    """A thick strap with rounded edges, from t0 to t1."""
    return [(t0 + edge * 0.3, r_in), (t0, r - edge * 0.75), (t0 + edge * 0.25, r - edge * 0.22), (t0 + edge, r),
            ((t0 + t1) / 2, r + 0.0015), (t1 - edge, r), (t1 - edge * 0.25, r - edge * 0.22), (t1, r - edge * 0.75),
            (t1 - edge * 0.3, r_in)]


def band(a, d, t0, t1, r_in, r, w, region="leather", tone="leather", sides=30, edge=0.010, up=(0, 1, 0), **kw):
    v, f = lathe_along(a, d, band_profile(t0, t1, r_in, r, edge), sides, up)
    return Part(v, f, None, w, region=region, tone=tone, **kw)


def sleeve(a, b, t0, t1, r0, r1, sides=22, rows=8, tear=None, bulge=0.0, thick=0.007, up=(0, 0, 1), relief=None,
           hem=None, ripple=1.0):
    """Open cuff around the segment a->b from t0 to t1. `tear` offsets the lower edge per side, relief(s, angle,
    metres along) pushes the cloth out or in, hem(s) thickens the outer face only. Returns (v, f, s, angle)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    F = frame_of(d, np.asarray(up, float))
    u, w = F[:, 1], F[:, 2]
    tear = np.zeros(sides) if tear is None else np.asarray(tear, float)
    verts, ss, angs = [], [], []
    for shell in (0.0, thick):
        for j in range(rows):
            s = j / (rows - 1)
            for i in range(sides):
                th = TAU * i / sides
                low = min(max((s - 0.45) / 0.55, 0.0), 1.0)             # the tear shears only the lower rows
                t = t0 + s * (t1 - t0) + tear[i] * low ** 1.4
                fold = 1 + ripple * (0.050 * math.sin(th * 5 + 1.7) * s + 0.030 * math.sin(th * 3 + 7 * s))
                r = (r0 + (r1 - r0) * s + bulge * math.sin(math.pi * min(s * 1.12, 1.0))) * (fold if bulge else 1) - shell
                if relief:
                    r += relief(s, th, (t - t0) * np.linalg.norm(d))
                if hem and not shell:
                    r += hem(s)
                verts.append(a + d * t + (u * math.cos(th) + w * math.sin(th)) * r)
                ss.append(s)
                angs.append(th)
    faces = []
    base = rows * sides
    for j in range(rows - 1):
        for i in range(sides):
            p, q = j * sides + i, j * sides + (i + 1) % sides
            faces.append([p, q, q + sides, p + sides])
            faces.append([base + p, base + p + sides, base + q + sides, base + q])
    for i in range(sides):
        p, q = i, (i + 1) % sides
        faces.append([p, base + p, base + q, q])
        l = (rows - 1) * sides
        faces.append([l + p, l + q, base + l + q, base + l + p])
    return np.array(verts), faces, np.array(ss), np.array(angs)


def sheet(fn, nu, nv, thick, outward, closed=False):
    """A closed cloth slab from fn(u, v) (u across 0..1, v down 0..1). `outward` is a hint direction fn(point)."""
    P0 = np.array([[fn(i / nu, j / nv) for i in range(nu + 1)] for j in range(nv + 1)])
    du = np.gradient(P0, axis=1)
    if closed:
        du[:, 0] = du[:, -1] = P0[:, 1] - P0[:, -2]
    dv = np.gradient(P0, axis=0)
    nrm = np.cross(du, dv)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-9)
    hint = np.array([[outward(P0[j, i]) for i in range(nu + 1)] for j in range(nv + 1)])
    nrm *= np.sign((nrm * hint).sum(2).sum()) or 1.0
    cols = nu if closed else nu + 1                             # a closed sheet is welded: no seam in the shading
    P0, nrm = P0[:, :cols], nrm[:, :cols]
    outer = (P0 + nrm * thick / 2).reshape(-1, 3)
    inner = (P0 - nrm * thick / 2).reshape(-1, 3)
    verts = np.concatenate([outer, inner])
    base = len(outer)
    idx = lambda j, i: j * cols + (i % cols)
    faces = []
    for j in range(nv):
        for i in range(nu):
            q = [idx(j, i), idx(j, i + 1), idx(j + 1, i + 1), idx(j + 1, i)]
            faces.append(q)
            faces.append([base + k for k in q[::-1]])
    if closed:
        rims = [[idx(0, i) for i in range(nu + 1)], [idx(nv, i) for i in range(nu, -1, -1)]]
        for rim in rims:
            for p, q in zip(rim[:-1], rim[1:]):
                faces.append([q, p, p + base, q + base])
    else:
        rim = [idx(0, i) for i in range(nu + 1)] + [idx(j, nu) for j in range(1, nv + 1)] + \
              [idx(nv, i) for i in range(nu - 1, -1, -1)] + [idx(j, 0) for j in range(nv - 1, 0, -1)]
        for k in range(len(rim)):
            p, q = rim[k], rim[(k + 1) % len(rim)]
            faces.append([q, p, p + base, q + base])
    faces = orient_outward(verts - verts.mean(0), faces)
    uu = np.tile(np.linspace(0, 1, nu + 1)[:cols], nv + 1)
    vv = np.repeat(np.linspace(0, 1, nv + 1), cols)
    return verts, faces, np.tile(uu, 2), np.tile(vv, 2)


def nail(c, d, n, size, w, group, skin_at, mesh="Body"):
    """A blunt nail, a raised plate lying along d and facing n, inside a rim of skin round its sides and root.
    skin_at(x, y) = height of the digit's surface in the nail's own frame. Returns [plate, rim]."""
    d = unit(d)
    n = unit(n - d * (np.asarray(n) @ d))
    R = np.stack([d, np.cross(n, d), n], 1)
    taper = lambda x: 1.0 - 0.28 * np.clip(x / size[0], 0, 1) ** 2
    v, f = superbox((0, 0, 0), size, e=0.52, nu=20, nv=12)
    v[:, 1] *= taper(v[:, 0])
    v[:, 2] += 0.0018
    plate = Part(v @ R.T + c, f, None, w, mesh=mesh, group=group, region="nail", tone="nail")
    path = []
    for th in np.radians(np.linspace(46, 314, 15)):
        x, y = (np.sign(k) * abs(k) ** 0.55 for k in (math.cos(th), math.sin(th)))
        x, y = x * (size[0] + 0.0016), y * (size[1] + 0.0016)
        y *= taper(x)
        path.append(c + R @ v3(x, y, skin_at(x, y) + 0.0006))
    v, f, arc = tube(path, [0.0026] + [0.0046] * 13 + [0.0026], sides=8, n=34, up=n)
    return [plate, Part(v, f, None, w, mesh=mesh, group=group, region="skin", tone="skin")]


def on_digit(offset, r):
    """Surface of a finger of radius r whose axis runs `offset` under the nail."""
    return lambda x, y: math.sqrt(max(r * r - y * y, 2.5e-5)) - offset


# ---------------------------------------------------------------- plain surfaces the effects reuse
def wood_paint(v, seed=7, along=2):
    return solid(len(v), P["wood"])


def bone_paint(v, seed=4, stain=0.0):
    return solid(len(v), P["bone"])


def leather_paint(v, seed=11):
    return solid(len(v), P["leather"])


# ---------------------------------------------------------------- painted accents (texel level)
def strokes(axis_fn, count, width, dark=0.55, light=0.0, seed=1, wob=0.35):
    """Broad brush strokes running along a surface. axis_fn(p) -> (across coordinate in turns, along metres)."""
    rng = np.random.default_rng(seed)
    at = (np.arange(count) + rng.uniform(0.15, 0.85, count)) / count
    ph = rng.uniform(0, TAU, count)
    ln = rng.uniform(5.0, 11.0, count)

    def f(p):
        a, z = axis_fn(p)
        d_, l_ = np.zeros(len(p)), np.zeros(len(p))
        for i in range(count):
            off = ((a - at[i] - wob / count * np.sin(z * ln[i] * 2.1 + ph[i]) + 0.5) % 1.0) - 0.5
            run = smoothstep(-0.15, 0.55, np.sin(z * ln[i] + ph[i] * 3))
            d_ = np.maximum(d_, smoothstep(width, width * 0.25, np.abs(off)) * run * dark)
            l_ = np.maximum(l_, smoothstep(width * 0.8, width * 0.2, np.abs(off - width * 1.5)) * run * light)
        return d_, l_
    return f


def around_axis(c, d):
    """(angle in turns, distance along d) about the axis through c along d."""
    d = unit(d)
    F = frame_of(d, np.array((0.0, 1.0, 0.0)) if abs(d[1]) < 0.9 else np.array((1.0, 0.0, 0.0)))
    u, w = F[:, 1], F[:, 2]
    c = np.asarray(c, float)

    def f(p):
        q = p - c
        return np.arctan2(q @ w, q @ u) / TAU, q @ d
    return f


# ================================================================ torso, neck
def torso_parts():
    def sdf(p):
        d = sd_ellipsoid(p, (0, 0.026, 0.650), (0.140, 0.112, 0.100))
        d = smin(d, sd_ellipsoid(p, (0, 0.072, 0.686), (0.120, 0.090, 0.084)), 0.06)
        d = smin(d, sd_ellipsoid(p, (0, 0.014, 0.548), (0.100, 0.088, 0.086)), 0.06)
        d = smin(d, sd_ellipsoid(p, (0, 0.058, 0.468), (0.106, 0.088, 0.064)), 0.05)
        d = smin(d, sd_capsule(p, (0, 0.006, 0.700), (0, -0.070, 0.808), 0.056, 0.046), 0.04)
        d = smin(d, sd_capsule(p, (-0.136, 0.024, 0.688), (0.136, 0.024, 0.688), 0.044, 0.044), 0.05)
        for s in (1, -1):
            d = smin(d, sd_ellipsoid(p, (s * 0.058, -0.052, 0.660), (0.054, 0.032, 0.038)), 0.03)
        return d

    v, f = blob(sdf, (-0.21, -0.13, 0.38), (0.21, 0.19, 0.87), 0.0095)
    w = chain_weights(v[:, 2], [0.488, 0.575, 0.752], ["Hips", "Spine", "Torso", "Neck"], [0.030, 0.035, 0.025])
    return [Part(v, f, None, w, mesh="Body", group="torso", region="skin", tone="skin")]


# ================================================================ head
EYE_CREASE = ((0.016, 0.8335), (0.030, 0.8272), (0.046, 0.8274), (0.059, 0.8328))         # (|x|, z)


def head_parts():
    out = []

    def sdf(p):
        d = sd_ellipsoid(p, (0, -0.106, 0.895), (SKULL_HALF, 0.096, 0.072))
        d = smin(d, sd_ellipsoid(p, (0, -0.145, 0.848), (0.081, 0.073, 0.062)), 0.035)
        d = smin(d, sd_ellipsoid(p, (0, -0.176, 0.798), (0.062, 0.050, 0.030)), 0.024)
        d = smin(d, sd_ellipsoid(p, (0, -0.130, 0.806), (0.073, 0.064, 0.036)), 0.026)               # the angle of the jaw
        d = smin(d, sd_ellipsoid(p, (0, -0.160, 0.890), (0.064, 0.044, 0.018)), 0.018)               # brow bone
        for s in (1, -1):
            c = v3(s * 0.058, -0.176, 0.828)                                  # cheekbones, each with a flat plane
            n = unit((s * 0.55, -0.80, -0.22))
            cheek = smax(sd_ellipsoid(p, c, (0.033, 0.034, 0.023)), (p - c) @ n - 0.0255, 0.0040)
            d = smin(d, cheek, 0.0120)
            d = smax(d, -sd_ellipsoid(p, (s * 0.040, -0.238, 0.857), (0.029, 0.028, 0.021)), 0.0045)     # sockets
        # a crease under each eye
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        crease = slot(np.abs(x), z, EYE_CREASE, 0.0062, 0.0080, soft=0.0026, fade=0.5)   # dies out before the temple
        d = d + crease * smoothstep(-0.158, -0.176, y)
        return smax(d, -sd_ellipsoid(p, (0, -0.215, 0.762), (0.050, 0.034, 0.013)), 0.004)              # mouth

    v, f = blob(sdf, (-0.12, -0.25, 0.74), (0.12, 0.02, 0.99), 0.0050, sharp=True)
    c = solid(len(v), col("skin"))
    for s in (1, -1):
        d = np.linalg.norm((v - v3(s * 0.040, -0.215, 0.857)) * (1.0, 0.6, 1.25), axis=1)
        c = mix(c, col("skin_brow"), smoothstep(0.036, 0.025, d))
    c = mix(c, col("mouth"), smoothstep(0.004, -0.003, sd_ellipsoid(v, (0, -0.215, 0.762), (0.053, 0.037, 0.016))))

    def under_eye(p):
        d = seg_dist(np.abs(p[:, 0]), p[:, 2], EYE_CREASE) + 1.0 * (p[:, 1] > -0.165)
        return smoothstep(0.0060, 0.0018, d) * 0.46, smoothstep(0.0125, 0.0085, d) * smoothstep(0.0058, 0.0085, d) * 0.30

    out.append(Part(v, f, c, "Skull", mesh="Body", group="head", region="skin", tone="skin", accent=under_eye))

    # the long wedge of a nose: two flat flanks meeting in a ridge, running down to a point
    def nose(p):
        a, b = v3(0.0, -0.212, 0.882), v3(0.0, -0.298, 0.772)
        axis = unit(b - a)
        L = float(np.linalg.norm(b - a))
        fwd = unit(np.cross(axis, (1.0, 0.0, 0.0)))
        if fwd[1] > 0:
            fwd = -fwd
        q = p - a
        t = np.clip((q @ axis) / L, -0.05, 1.0)
        bow = 0.0060 * np.sin(np.pi * np.clip(t, 0, 1)) + 0.0040 * smoothstep(0.55, 0.85, t)
        h = (q @ fwd) - bow                                         # in front of the line from root to tip
        x = np.abs(p[..., 0])
        wide = np.interp(t, (0.0, 0.30, 0.62, 0.82, 0.93, 1.0), (0.0115, 0.0125, 0.0195, 0.0215, 0.0140, 0.0016))
        deep = np.interp(t, (0.0, 0.30, 0.62, 0.82, 0.93, 1.0), (0.0097, 0.0122, 0.0167, 0.0177, 0.0117, 0.0016))
        slope = np.hypot(deep, wide)
        flank = (x * deep + (h - deep) * wide) / slope              # the two faces of the wedge
        d = np.maximum(np.maximum(flank, x - wide * 0.92), -h - 0.016)
        d = np.maximum(d, np.abs(q @ axis - L / 2) - L / 2)
        d = d - 0.0030                                              # soft bevel on the ridge and the point
        for s in (1, -1):
            d = smin(d, sd_ellipsoid(p, (s * 0.0165, -0.266, 0.800), (0.0135, 0.0150, 0.0105)), 0.0040)   # wings
        return d

    v, f = blob(nose, (-0.046, -0.33, 0.745), (0.046, -0.185, 0.905), 0.0034, iters=6)       # round 5: no dual contouring (it zigzagged the ridge)
    out.append(Part(v, f, None, "Skull", mesh="Body", group="nose", region="skin", tone="skin"))

    # lower jaw
    def jaw(p):
        d = sd_ellipsoid(p, (0, -0.160, 0.742), (0.066, 0.062, 0.025))
        d = smin(d, sd_ellipsoid(p, (0, -0.198, 0.735), (0.038, 0.030, 0.020)), 0.018)
        for s in (1, -1):
            d = smin(d, sd_sphere(p, (s * 0.048, -0.200, 0.750), 0.022), 0.016)
            d = smin(d, sd_capsule(p, (s * 0.062, -0.160, 0.750), (s * 0.068, -0.108, 0.800), 0.020, 0.018), 0.016)
        return smin(d, sd_capsule(p, (-0.036, -0.215, 0.753), (0.036, -0.215, 0.753), 0.0085, 0.0085), 0.010)

    v, f = blob(jaw, (-0.10, -0.25, 0.70), (0.10, -0.07, 0.83), 0.0060)
    c = solid(len(v), col("skin"))
    c = mix(c, col("skin_brow"), smoothstep(0.748, 0.762, v[:, 2]) * smoothstep(-0.19, -0.215, v[:, 1]))
    out.append(Part(v, f, c, "Jaw", mesh="Body", group="jaw", region="skin", tone="skin"))
    out.append(ball((0, -0.178, 0.766), (0.052, 0.040, 0.012), "Skull", "mouth", "mouth", mesh="Body", group="mouth"))
    out.append(ball((0, -0.192, 0.764), (0.022, 0.024, 0.0065), "Jaw", "mouth", "poncho_pale", mesh="Body", group="mouth"))
    for xx in (-0.030, 0.030):
        out.append(tpart([(xx, -0.214, 0.757), (xx * 1.04, -0.219, 0.766), (xx * 1.06, -0.220, 0.775)],
                         [0.0075, 0.0058, 0.0012], "Jaw", "bone", "bone", sides=8, n=8, mesh="Body", group="mouth"))
    return out


def brow_parts():
    """One heavy ridge across both eyes, dipping to the nose: skin, its ends carried by the brow bones."""
    pts = [(-0.092, -0.160, 0.912), (-0.062, -0.204, 0.8955), (-0.030, -0.224, 0.8815), (0.0, -0.224, 0.8755),
           (0.030, -0.224, 0.8815), (0.062, -0.204, 0.8955), (0.092, -0.160, 0.912)]
    radii = [0.0110, 0.0200, 0.0225, 0.0215, 0.0225, 0.0200, 0.0110]

    def sdf(p):
        d = sd_path(p, pts, radii, k=0.007)
        x = np.abs(p[..., 0])
        under = np.interp(x, (0.0, 0.012, 0.030, 0.058, 0.092), (0.8610, 0.8662, 0.8690, 0.8845, 0.9085))
        return smax(d, under - p[..., 2], 0.0030)                        # a hard lower edge over the eyes

    v, f = blob(sdf, (-0.125, -0.262, 0.842), (0.125, -0.140, 0.940), 0.0043, sharp=True)
    k = smoothstep(0.006, 0.046, np.abs(v[:, 0]))
    w = {"Skull": 1 - k, "brow.L": k * (v[:, 0] > 0), "brow.R": k * (v[:, 0] <= 0)}
    return [Part(v, f, None, w, mesh="Body", group="brows", region="skin", tone="skin_brow")]


def tusk_parts():
    """Short fat blunt cones from the corners of the mouth, out and up to about the height of the eyes."""
    out = []
    for s, side in SIDES:
        path = [mirror(p, s) for p in ((0.040, -0.214, 0.764), (0.072, -0.258, 0.749), (0.108, -0.280, 0.757),
                                       (0.132, -0.277, 0.791), (0.140, -0.265, 0.829), (0.137, -0.255, 0.861))]
        v, f, arc = tube(path, [0.0300, 0.0360, 0.0340, 0.0275, 0.0188, 0.0090], sides=22, n=40)
        out.append(Part(v, f, None, "Jaw", mesh="Body", group="tusks", region="bone", tone="bone"))
        out.append(ball(path[-1] - unit(path[-1] - path[-2]) * 0.0008, 0.0090, "Jaw", "bone", "bone", nu=16, nv=10,
                        mesh="Body", group="tusks"))
    return out


def ear_parts():
    """Long leaf blades, thick at the root, with a simple hollow."""
    out = []
    for s, side in SIDES:
        path = [mirror(p, s) for p in ((0.068, -0.104, 0.856), (0.100, -0.100, 0.866), (0.134, -0.090, 0.882),
                                       (0.172, -0.076, 0.906), (EAR_HALF + 0.016, -0.055, 0.942))]
        v, f, arc = tube(path, [0.030, 0.043, 0.037, 0.022, 0.0022], sides=48, n=52, up=(0, -1, 0), flatten=0.40)
        rings = np.round(arc, 5)
        axis_pt = np.empty_like(v)
        for a in np.unique(rings):
            axis_pt[rings == a] = v[rings == a].mean(0)
        half = np.interp(arc / arc.max(), (0, 0.22, 0.45, 0.72, 1.0), (0.030, 0.043, 0.037, 0.022, 0.002))
        dz = np.abs(v[:, 2] - axis_pt[:, 2]) / np.maximum(half, 1e-4)
        off = v[:, 1] - axis_pt[:, 1]
        front = smoothstep(0.0004, -0.0050, off)                 # round 5: a soft front (a hard cut left a straight strip with stair-step borders)
        along = smoothstep(0.020, 0.040, arc) * smoothstep(0.150, 0.120, arc)
        # a thick rim standing proud round a clear hollow: inside it the front face drops to a floor near the middle
        inner = front * smoothstep(0.655, 0.560, dz) * along
        rim = front * smoothstep(0.600, 0.680, dz) * smoothstep(0.990, 0.880, dz) * along
        floor = 0.0020 + 0.0045 * np.clip(dz / 0.60, 0, 1) ** 2
        v[:, 1] += inner * (axis_pt[:, 1] + floor - v[:, 1]) - rim * 0.0042
        c = mix(solid(len(v), col("skin")), col("skin_brow"), inner)
        u = np.clip(arc / arc.max(), 0, 1)
        w = chain_weights(u, [0.14, 0.56], ["Head", "ear.01" + side, "ear.02" + side], [0.09, 0.11])
        out.append(Part(v, f, c, w, mesh="Body", group="ears", region="skin", tone="skin"))
    return out


def eye_set():
    out = []
    for s, side in SIDES:
        parts = eye_parts(side, tuple(mirror(EYE, s)), EYE_R, "Skull", "#E8C34E", "#9A6A1E", "#336aab", "#274f86",
                          look=(s * 0.10, -1.0, -0.06), sclera="#d9cf9e", iris_angle=27.0, pupil_angle=12.5,
                          glint=(0.20, 0.10, 0.085))
        for k, p in enumerate(parts):
            p.mesh = "Eyes"
            p.region = "skin" if p.group == "lids" else "eyes"
            p.tone = "skin_brow" if p.group == "lids" else "eye"
            if k == 1:
                p.glow = np.full(len(p.v), 0.22)
        out += parts
        # the fixed lower lid: with the hanging upper one it leaves a narrow slit
        v, f, t = cap(tuple(mirror(EYE, s)), EYE_R * 1.15, unit((s * -0.10, -0.26, -0.96)), 50.0, rings=7, seg=28,
                      inner=EYE_R * 1.04)
        c = np.where((t > 0.934)[:, None], srgb("#274f86"), srgb("#3a72b4"))             # round 4: skin-dark band at 40 % of the old one
        out.append(Part(v, f, c, "Skull", mesh="Eyes", group="lids", region="skin", tone="skin_brow"))
    return out


# ================================================================ the gold ring and the broad fan of flame
# lobes: (points, radii, flat axis (towards the front), flattening, cross-section exponent)
FLAME = [
    # the core: swells wide above the ring, draws up and back into a pointed tip (round 4: no hook, at most about 25
    # degrees of bend in the last stretch, tip radius 0.0065 = 0.0054 H)
    (((0.000, -0.110, 0.990), (0.000, -0.114, 1.036), (0.000, -0.106, 1.086), (0.008, -0.083, 1.140),
      (0.028, -0.053, 1.190), (0.056, -0.024, 1.240), (0.088, -0.004, 1.262)),
     (0.034, 0.080, 0.100, 0.083, 0.057, 0.028, 0.0065), (0.10, -1.0, -0.20), 0.60, 1.66),
    # the big tongue on his right, sweeping out and up to a sharp point
    (((-0.024, -0.104, 1.006), (-0.093, -0.100, 1.040), (-0.139, -0.086, 1.086), (-0.158, -0.074, 1.140),
      (-0.166, -0.066, 1.196)),
     (0.028, 0.056, 0.048, 0.030, 0.0065), (-0.25, -1.0, 0.0), 0.62, 1.70),
    # a shorter fat blade low on his left
    (((0.026, -0.106, 1.004), (0.092, -0.104, 1.026), (0.140, -0.092, 1.062), (0.158, -0.078, 1.103),
      (0.160, -0.070, 1.156)),
     (0.028, 0.052, 0.043, 0.026, 0.0065), (0.25, -1.0, 0.0), 0.62, 1.70),
    # the mass behind, sweeping back and up
    (((0.000, -0.086, 1.000), (-0.006, -0.040, 1.050), (-0.022, 0.020, 1.092), (-0.043, 0.064, 1.128),
      (-0.054, 0.086, 1.172), (-0.050, 0.088, 1.212)),
     (0.036, 0.070, 0.060, 0.042, 0.022, 0.0065), (1.0, 0.0, 0.0), 0.80, 1.76),
]
RING_AXIS = unit((0.0, 0.10, 1.0))
RING_TOP = 0.050                                          # height of the ring along its axis
# one clean crease down each lobe: drawn in (x, z) on the front of the three front lobes, (y, z) on the flanks of the
# mass behind
CREASES = (((0.012, 1.028), (0.024, 1.074), (0.020, 1.122), (0.030, 1.166), (0.062, 1.214)),
           ((-0.062, 1.030), (-0.098, 1.050), (-0.132, 1.090), (-0.150, 1.150)),
           ((0.064, 1.022), (0.098, 1.036), (0.132, 1.064), (0.150, 1.114)),
           ((-0.056, 1.036), (-0.010, 1.070), (0.028, 1.104), (0.056, 1.140)))
CREASE_DEEP, CREASE_HALF = 0.0135, 0.0098


def flat_capsule(p, a, b, ra, rb, n, f, e=1.62):
    """Capsule squeezed along n by f. The cross-section exponent e sets its faces: 2 round, 1 two flat planes with a
    ridge between them."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    q = p - a - t[..., None] * ab
    n = unit(np.asarray(n, float) - ab * (np.asarray(n, float) @ ab) / (ab @ ab))
    along = q @ n
    rest = np.linalg.norm(q - along[..., None] * n, axis=-1)
    return (np.abs(along / f) ** e + rest ** e) ** (1 / e) - (ra + (rb - ra) * t)


def smooth_path(pts, radii, steps=5):
    """A Catmull-Rom through the points and their radii, so a swept chain of capsules has no joints to read."""
    q = np.concatenate([np.asarray(pts, float), np.asarray(radii, float)[:, None]], 1)
    q = np.concatenate([2 * q[:1] - q[1:2], q, 2 * q[-1:] - q[-2:-1]])
    out = []
    for i in range(1, len(q) - 2):
        p0, p1, p2, p3 = q[i - 1:i + 3]
        for t in np.arange(steps) / steps:
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t * t * t))
    out.append(q[-2])
    out = np.array(out)
    return out[:, :3], np.maximum(out[:, 3], 0.003)


_LOBES = [smooth_path(l[0], l[1]) for l in FLAME]


def flame_lobe(p, i):
    n, f, e = FLAME[i][2:]
    pts, radii = _LOBES[i]
    lobe = None
    for k in range(len(pts) - 1):
        d = flat_capsule(p, pts[k], pts[k + 1], radii[k], radii[k + 1], n, f, e)
        lobe = d if lobe is None else smin(lobe, d, 0.0025)
    return lobe


def flame_crease(p, i):
    """How far the surface of lobe i is set back at p."""
    pts = np.array(FLAME[i][0])
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    if i < 3:
        mid = np.interp(z, pts[:4, 2], pts[:4, 1])
        side = smoothstep(mid - 0.004, mid - 0.026, y)
        return slot(x, z, CREASES[i], CREASE_DEEP, CREASE_HALF, soft=0.0032, fade=0.75) * side
    mid = np.interp(y, pts[:4, 1], pts[:4, 0])
    side = smoothstep(0.014, 0.034, np.abs(x - mid))
    return slot(y, z, CREASES[i], CREASE_DEEP * 0.9, CREASE_HALF, soft=0.0032, fade=0.70) * side


def flame_sdf(p):
    d = None
    for i in range(len(FLAME)):
        lobe = flame_lobe(p, i) + flame_crease(p, i)
        d = lobe if d is None else smin(d, lobe, 0.0085)
    # the hair is bound: it leaves from inside the ring and swells upward, so no lobe bursts through the gold
    q = p - RING_C
    h = q @ RING_AXIS
    radial = np.linalg.norm(q - h[..., None] * RING_AXIS, axis=-1)
    allowed = RING_R - 0.011 + 2.4 * np.maximum(h - RING_TOP + 0.004, 0.0)
    return smax(d, (radial - allowed) / 2.0, 0.014)


def hair_parts():
    out = []
    # short thick gold ring on the crown: two stacked bevelled bands with a channel between them. The close pairs of
    # rows at every bevel keep the flats flat under smooth shading
    tilt = RING_AXIS
    r = RING_R
    prof = [(0.000, r - 0.013), (-0.002, r - 0.002), (-0.0008, r + 0.0004), (0.0036, r + 0.0049), (0.0050, r + 0.0056),
            (0.0063, r + 0.0057), (0.0157, r + 0.0057), (0.0171, r + 0.0056), (0.0184, r + 0.0046),
            (0.0220, r - 0.0042), (0.0233, r - 0.0050), (0.0265, r - 0.0050), (0.0278, r - 0.0040),
            (0.0312, r + 0.0035), (0.0325, r + 0.0045), (0.0338, r + 0.0047), (0.0438, r + 0.0047),
            (0.0450, r + 0.0045), (0.0463, r + 0.0036), (0.0500, r - 0.0006), (0.0506, r - 0.0030),
            (0.0485, r - 0.015)]
    v, f = lathe_along(RING_C, tilt, prof, sides=44)
    out.append(Part(v, f, None, "Skull", mesh="Hair", group="band", region="metal", tone="gold"))

    v, f = blob(flame_sdf, (-0.235, -0.230, 0.945), (0.235, 0.130, 1.300), 0.0053, sharp=True)
    w = chain_weights(v[:, 2], [1.036, 1.100, 1.176], ["Skull", "crest.01", "crest.02", "crest.03"], [0.024, 0.036, 0.040])

    def carved(p):                                             # the paint sits in the creases, nowhere else
        c = np.zeros(len(p))
        for i in range(len(FLAME)):
            lobe = flame_lobe(p, i)
            c = np.maximum(c, flame_crease(p, i) * (lobe < 0.006))
        return smoothstep(0.0040, 0.0100, c) * 0.55, smoothstep(0.0004, 0.0028, c) * smoothstep(0.0058, 0.0032, c) * 0.30

    out.append(Part(v, f, None, w, mesh="Hair", group="crest", region="hair", tone="hair", accent=carved))
    return out


# ================================================================ the beard: one solid wedge
def beard_z(z):
    """The wedge is drawn 0.285 H long below z 0.794; this pulls its heights to BEARD_LEN."""
    return 0.794 - (0.794 - z) * BEARD_K if z < 0.794 else z


# round 5: the hem is seven tapered tips of unequal length (drawing heights 0.4335 to 0.585: 0.15 m of spread, 0.12 H),
# each a narrow V between two notches, the longest one a little right of the middle
BEARD_LINE = [(x, beard_z(z)) for x, z in (
    (0.000, 0.794), (0.044, 0.800), (0.090, 0.778), (0.116, 0.736), (0.121, 0.690), (0.118, 0.640),
    (0.114, 0.585),                                                                  # tip 1 (the right outer one)
    (0.098, 0.644), (0.082, 0.540),                                                  # notch, tip 2
    (0.064, 0.596), (0.048, 0.488),                                                  # notch, tip 3
    (0.031, 0.552), (0.016, 0.4335),                                                 # notch, tip 4 (the longest)
    (-0.004, 0.514), (-0.024, 0.472),                                                # notch, tip 5
    (-0.043, 0.548), (-0.064, 0.506),                                                # notch, tip 6
    (-0.084, 0.604), (-0.103, 0.558),                                                # notch, tip 7 (the left outer one)
    (-0.116, 0.640), (-0.121, 0.702), (-0.113, 0.746), (-0.088, 0.781),
    (-0.044, 0.800))]
_BZ = tuple(beard_z(z) for z in (0.42, 0.45, 0.50, 0.56, 0.64, 0.71, 0.76, 0.81))
_BY = (-0.262, -0.252, -0.236, -0.236, -0.246, -0.252, -0.250, -0.230)       # centre depth: a slight S
_BT = (0.015, 0.021, 0.033, 0.042, 0.049, 0.050, 0.041, 0.029)               # half thickness
_BW = (0.022, 0.033, 0.060, 0.074, 0.098, 0.118, 0.098, 0.062)               # half width, for the front ridge
_BX = (0.060, 0.043, 0.012, -0.014, -0.011, 0.004, 0.0, 0.0)                 # sideways S: out one way, tip the other


# secondary forms, in drawing coordinates (x, z): one long crease down the middle and one on each side, each
# ending in a notch of the outline, plus a short cut above each outer notch and the seat under the moustache
BEARD_CREASES = (((-0.014, 0.752), (-0.006, 0.700), (0.006, 0.630), (0.004, 0.565), (-0.004, 0.516)),      # the long central one
                 ((0.050, 0.750), (0.062, 0.704), (0.064, 0.650), (0.064, 0.600)),                           # one tight crease each side
                 ((-0.056, 0.744), (-0.064, 0.696), (-0.058, 0.624), (-0.043, 0.552)))
BEARD_NICKS = ()
BEARD_SEAT = (((0.004, 0.760), (0.046, 0.756), (0.082, 0.729), (0.100, 0.712)),
              ((-0.004, 0.760), (-0.046, 0.756), (-0.082, 0.729), (-0.100, 0.712)))


def slot(x, z, path, depth, half, soft=0.0022, fade=0.0):
    """A V cut along a 2-D path. The bottom is rounded over `soft` (a dead-sharp one stitches on the grid); with
    `fade` the depth dies out towards the end of the path."""
    d = seg_dist(x, z, path)
    d = np.sqrt(d * d + soft * soft) - soft
    t = 1 - d / half
    out = depth * np.clip((t + np.sqrt(t * t + 0.0225)) / 2 - 0.0056, 0, 1)             # the lip is rounded a little too
    if fade:
        a, b = np.asarray(path[0], float), np.asarray(path[-1], float)
        s = np.clip(((x - a[0]) * (b - a)[0] + (z - a[1]) * (b - a)[1]) / ((b - a) @ (b - a)), 0, 1)
        out = out * (1 - fade * s)
    return out


def soft_interp(z, zs, vs, spread=0.016):
    """np.interp with the corners at the knots rounded off, so a sharp mesher does not draw them as creases."""
    return sum(np.interp(z + k * spread, zs, vs) for k in (-1.0, -0.5, 0.0, 0.5, 1.0)) / 5.0


def beard_planes(xs, zs, w):
    """How far the face of the beard is set back: nothing on the crest of each of the four locks, most in the
    creases between them, so the face reads as broad planes."""
    centre, left, right = (np.interp(zs, [q[1] for q in c][::-1], [q[0] for q in c][::-1]) for c in BEARD_CREASES)
    edge = np.maximum(w, 0.030)
    knots = (-np.maximum(edge, -right + 0.012), right, centre, left, np.maximum(edge, left + 0.012))
    sides = (0.45, 1.0, 1.0, 1.0, 0.45)                                   # set-back on each boundary
    apex = (0.50, 0.42, 0.58, 0.50)                                       # where each lock crests
    out = np.zeros_like(xs)
    for i in range(4):
        a, b = knots[i], knots[i + 1]
        u = (xs - a) / np.maximum(b - a, 1e-4)
        here = (u >= 0) & (u < 1) if 0 < i < 3 else ((u < 1) if i == 0 else (u >= 0))
        u = np.clip(u, 0, 1)
        tent = np.where(u < apex[i], sides[i] * (1 - u / apex[i]), sides[i + 1] * (u - apex[i]) / (1 - apex[i]))
        out = np.where(here, tent, out)
    return out


def beard_sdf(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    xs = x - np.interp(z, _BZ, _BX)
    d2 = sd_poly(xs, z, BEARD_LINE)
    yc, t, w = soft_interp(z, _BZ, _BY), soft_interp(z, _BZ, _BT), soft_interp(z, _BZ, _BW)
    across = np.clip(np.abs(xs) / w, 0, 1)
    ridge = 0.017 * (1 - across)
    dome = 0.50 + 0.50 * np.sqrt(np.clip(1 - across ** 2, 0, 1))          # a rounded face, not a flat board
    zs = 0.794 - (0.794 - z) / BEARD_K                                     # back to drawing heights
    deep = np.clip(t / 0.036, 0.50, 1.0) * smoothstep(0.768, 0.718, zs)
    cut = 0.0
    for i, path in enumerate(BEARD_CREASES):
        cut = np.maximum(cut, slot(xs, zs, path, 0.0085, 0.0080) if i == 0 else slot(xs, zs, path, 0.0070, 0.0058))
    for path in BEARD_NICKS:                                              # they die out upwards from the notch
        cut = np.maximum(cut, slot(xs, zs, path, 0.0095, 0.0085, fade=0.92))
    planes = sum(beard_planes(xs + k, zs, w) for k in (-0.0022, 0.0, 0.0022)) / 3.0
    cut = cut * deep + 0.0100 * planes * deep
    for path in BEARD_SEAT:
        cut = np.maximum(cut, slot(xs, zs, path, 0.0115, 0.0100))
    front = yc - t * dome - ridge + cut
    back = yc + t * (0.52 + 0.40 * dome)
    side = np.maximum(front - y, y - back)
    d = np.maximum(np.maximum(d2, side), (d2 + side + 0.011) * 0.7071)     # a thick edge with a hard bevel
    for s in (1, -1):                                          # the two moustache rolls, ridged from nose to cheek
        line = ((s * 0.011, -0.260, 0.787), (s * 0.048, -0.266, 0.783), (s * 0.091, -0.244, 0.743))
        crest = [(a, b - o * 0.785, c + o * 0.620) for (a, b, c), o in zip(line, (0.0124, 0.0172, 0.0086))]
        roll = smin(sd_path(p, line, [0.0128, 0.0188, 0.0060], k=0.006), sd_path(p, crest, [0.0054, 0.0064, 0.0030]), 0.0045)
        d = smin(d, roll, 0.0030)
    return d


def drop_specks(v, f, min_faces=200):
    """Dual contouring leaves a loose shell a few millimetres across (52 faces in the beard, a red dash floating under
    a tip) where the field only just crosses zero. Keeps the connected pieces with at least min_faces faces and
    renumbers the vertices."""
    parent = np.arange(len(v))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for t in f:
        for i in range(len(t)):
            ra, rb = find(t[i]), find(t[(i + 1) % len(t)])
            if ra != rb:
                parent[ra] = rb
    root = np.array([find(t[0]) for t in f])
    ids, counts = np.unique(root, return_counts=True)
    keep = np.isin(root, ids[counts >= min_faces])
    f = [t for t, k in zip(f, keep) if k]
    used = np.unique(np.concatenate([np.asarray(t) for t in f]))
    remap = np.full(len(v), -1)
    remap[used] = np.arange(len(used))
    return v[used], [[int(remap[i]) for i in t] for t in f]


def beard_parts():
    v, f = blob(beard_sdf, (-0.15, -0.34, 0.42), (0.15, -0.16, 0.83), 0.0037, sharp=True)
    v, f = drop_specks(v, f)
    w = chain_weights(-v[:, 2], [-beard_z(0.738), -beard_z(0.646), -beard_z(0.548)],
                      ["Jaw", "beard.01", "beard.02", "beard.03"], [0.025, 0.036, 0.036])

    def furrows(p):                                            # the paint sits in the carved creases, nowhere else
        xs = p[:, 0] - np.interp(p[:, 2], _BZ, _BX)
        zs = 0.794 - (0.794 - p[:, 2]) / BEARD_K
        d = np.full(len(p), np.inf)
        for path in BEARD_CREASES + BEARD_NICKS + BEARD_SEAT:
            d = np.minimum(d, seg_dist(xs, zs, path))
        front = (p[:, 1] < np.interp(p[:, 2], _BZ, _BY)) * smoothstep(0.772, 0.735, zs)
        return smoothstep(0.0072, 0.0022, d) * 0.34 * front, smoothstep(0.0145, 0.0100, d) * smoothstep(0.0072, 0.0100, d) * 0.18 * front

    return [Part(v, f, None, w, mesh="Hair", group="beard", region="hair", tone="beard", accent=furrows)]


# ================================================================ arms and hands
def limb(side, s):
    out = []
    sh, el, wr = mirror(SH, s), mirror(EL, s), mirror(WR, s)
    # a thick arm that breaks at the elbow: close points either side of the joint keep the corner tight
    path = [mirror((0.108, 0.022, 0.694), s), sh, sh + (el - sh) * 0.52 + v3(s * 0.010, 0.006, 0.010), el - (el - sh) * 0.13,
            el, el + (wr - el) * 0.14, el + (wr - el) * 0.55 + v3(s * 0.005, 0.0, 0.010), wr]
    v, f, arc = tube(path, [0.0630, 0.0720, 0.0620, 0.0530, 0.0510, 0.0600, 0.0670, 0.0500], sides=24, n=64)
    a_sh = np.linalg.norm(path[1] - path[0])
    a_el = float(arc[np.argmin(np.linalg.norm(v - el, axis=1))])
    w = chain_weights(arc, [a_sh * 0.9, a_el], ["Torso", "arm.01" + side, "arm.02" + side], [0.030, 0.034])
    out.append(Part(v, f, None, w, mesh="Body", group="arm" + side[1], region="skin", tone="skin",
                    accent=joint_marks(el, unit(unit(wr - el) - unit(el - sh)))))
    v, f = ellipsoid(sh, (0.072, 0.070, 0.072), 22, 16)
    inner = smoothstep(0.03, -0.03, (v[:, 0] - sh[0]) * s)
    out.append(Part(v, f, None, {"Torso": inner * 0.7, "arm.01" + side: 1 - inner * 0.7},
                    mesh="Body", group="arm" + side[1], region="skin", tone="skin"))
    point = unit(unit(el - sh) - unit(wr - el))                      # the outside of the bend
    out.append(ball(el + point * 0.014, (0.046, 0.046, 0.046), "arm.01" + side, "skin", "skin",
                    mesh="Body", group="arm" + side[1]))
    # the thick bracer: one leather cuff, its two bands only a little proud of it, a shallow channel between
    d = wr - el
    L = np.linalg.norm(d)
    u = d / L
    wkw = dict(mesh="Gear", group="wrap" + side[1])
    v, f = lathe_along(el, u, [(0.30 * L, 0.050), (0.30 * L, 0.0740), (0.34 * L, 0.0785), (0.66 * L, 0.0775),
                               (0.98 * L, 0.0765), (1.01 * L, 0.071), (1.005 * L, 0.044)], sides=36)
    out.append(Part(v, f, None, "arm.02" + side, region="leather", tone="leather", **wkw))
    out += leather_bands(el, u, ((0.285 * L, 0.520 * L, 0.0838, 0.068, (0.09 * s, -0.05)),
                                 (0.750 * L, 1.030 * L, 0.0842, 0.062, (-0.05 * s, 0.09))), "arm.02" + side,
                         bevel=0.0066, **wkw)
    return out


def knuckled(v, arc, creases, depth=0.135, half=0.0085):
    """Pinch the rings of a swept finger at `creases` (arc lengths), so the knuckle between them stands out."""
    key = np.round(arc, 6)
    centre = np.empty_like(v)
    for a in np.unique(key):
        centre[key == a] = v[key == a].mean(0)
    pinch = sum(np.clip(1 - np.abs(arc - a) / half, 0, 1) for a in creases)
    return centre + (v - centre) * (1 - depth * pinch)[:, None]


def joint_marks(at, inward, reach=0.046, depth=0.46):
    """Painted fold on the inside of a bend (elbow, knee): the limb is a smooth swept tube, with no crease of its own
    where it flexes, and the paint darkens round the joint point on the side the limb closes towards."""
    inward = unit(inward)

    def f(p):
        d = p - at
        k = smoothstep(reach, reach * 0.30, np.linalg.norm(d, axis=1))
        return np.clip(depth * k * smoothstep(-0.006, 0.030, d @ inward), 0, 1), np.zeros(len(p))
    return f


def finger_marks(mid, d, depth=0.70, tip=0.40, blob=0.62):
    """Painted knuckle and fingertip of a swept finger. The geometry has no crease to catch (a soft tube with a pinch
    either side of the joint), and the reference darkens hard at the knuckles and the tips: a dark blot on the joint,
    a dark groove on each side of it, and the skin going darker towards the nail."""
    d = unit(d)

    def f(p):
        s_ = (p - mid) @ d                                         # along the finger from the joint
        g = np.maximum(smoothstep(0.0058, 0.0010, np.abs(s_ + 0.0125)), smoothstep(0.0058, 0.0010, np.abs(s_ - 0.0125)))
        k = smoothstep(0.036, 0.024, np.linalg.norm(p - mid, axis=1))
        return np.clip(np.maximum(depth * g, blob * k) + tip * smoothstep(0.004, 0.060, s_), 0, 1), np.zeros(len(p))
    return f


def fist_marks(knuckles, tips, depth=0.66, tip=0.44):
    """The same for the fist: a blot on every knuckle (points on the finger axes, with their radii) and on every tip."""
    def f(p):
        k = np.zeros(len(p))
        for c, r in knuckles:
            k = np.maximum(k, smoothstep(r + 0.014, r - 0.002, np.linalg.norm(p - c, axis=1)))
        t = np.zeros(len(p))
        for c, r in tips:
            t = np.maximum(t, smoothstep(r + 0.016, r - 0.002, np.linalg.norm(p - c, axis=1)))
        return np.clip(np.maximum(depth * k, tip * t), 0, 1), np.zeros(len(p))
    return f


def left_hand():
    H_ = HAND_L
    out = []

    def palm(p):
        R = np.stack([H_.h, H_.s, H_.n], 1)
        d = sd_rbox(p, H_.palm - H_.h * 0.004, (0.062, 0.064, 0.036), 0.032, R=R)
        d = smin(d, sd_sphere(p, H_.wr + H_.h * 0.006, 0.047), 0.026)
        for name, (base, mid, end, off) in FINGERS.items():
            d = smin(d, sd_sphere(p, base + H_.n * 0.004, 0.0245), 0.014)
        return d

    lo, hi = H_.palm - 0.115, H_.palm + 0.115
    v, f = blob(palm, tuple(lo), tuple(hi), 0.0066)
    out.append(Part(v, f, None, "hand.L", mesh="Body", group="handL", region="skin", tone="skin"))
    for name, (base, mid, end, off) in FINGERS.items():
        thick = 1.10 if name == "th" else 1.0
        path = [base - (mid - base) * 0.16, base + (mid - base) * 0.5, mid, mid + (end - mid) * 0.55, end]
        radii = [0.0252 * thick, 0.0218 * thick, 0.0258 * thick, 0.0198 * thick, 0.0172 * thick]    # tapering, with one knuckle bump
        v, f, arc = tube(path, radii, sides=18, n=48)
        a_mid = float(arc[np.argmin(np.linalg.norm(v - mid, axis=1))])
        v = knuckled(v, arc, (a_mid - 0.0125, a_mid + 0.0125), depth=0.20, half=0.0095)    # the break at the joint
        w = chain_weights(arc, [0.014, a_mid], ["hand.L", name + ".01.L", name + ".02.L"], [0.009, 0.011])
        out.append(Part(v, f, None, w, mesh="Body", group="handL", region="skin", tone="skin",
                        accent=finger_marks(mid, end - base)))
        d = unit(end - mid)
        out += nail(end - d * 0.004 + unit(H_.n + d * 0.35) * 0.0125, d, H_.n + d * 0.2, (0.0195, 0.0142, 0.0080),
                    name + ".02.L", "handL", on_digit(0.0125, radii[-1] * 1.04))
    return out


def right_hand():
    """The big fist that holds the staff: one mass, three fat fingers curled round the pole and the thumb on top,
    parted by soft grooves and knuckled where they bend."""
    H_ = HAND_R
    a = GRIP_AXIS
    q = unit(np.cross(a, H_.h))
    if q @ H_.s < 0:                                       # q points to the thumb side
        q = -q

    def around(th, u, r):
        return GRIP + a * u + q * math.cos(th) * r - H_.h * math.sin(th) * r      # th 0 = thumb side, +90 = back

    ring = POLE_R + 0.025
    fingers = []
    for u, r0 in ((0.036, 0.0262), (-0.017, 0.0268), (-0.069, 0.0244)):
        ths = np.radians((112, 160, 208, 256, 306))                    # from the back, round the far side, to the front
        fingers.append(([around(t, u - 0.003 * i, ring) for i, t in enumerate(ths)],
                        [r0 * 1.02, r0 * 1.28, r0 * 0.84, r0 * 1.17, r0 * 0.86], a * u))
    ths = np.radians((92, 52, 10, -34, -74))
    thumb = ([around(t, 0.077 + 0.004 * i * (i < 3), ring + 0.002) for i, t in enumerate(ths)],
             [0.0322, 0.0284, 0.0295, 0.0248, 0.0214], a * 0.083)

    def fist(p):
        R = np.stack([H_.h, q, a], 1)
        d = sd_rbox(p, GRIP - H_.h * 0.065, (0.039, 0.060, 0.078), 0.033, R=R)
        d = smin(d, sd_sphere(p, H_.wr + H_.h * 0.004, 0.049), 0.024)
        digits = None
        for path, radii, _ in fingers + [thumb]:
            one_ = sd_path(p, path, radii, k=0.004)
            digits = one_ if digits is None else smin(digits, one_, 0.0035)       # a crisp groove between fingers
        d = smin(d, digits, 0.012)
        hole = np.linalg.norm((p - GRIP) - ((p - GRIP) @ a)[..., None] * a, axis=-1) - (POLE_R - 0.002)
        return smax(d, -hole, 0.004)

    v, f = blob(fist, tuple(GRIP - 0.16), tuple(GRIP + 0.14), 0.0056, sharp=True)
    knuckles = [(path[i], radii[i]) for path, radii, _ in fingers for i in (1, 3)] + [(thumb[0][1], thumb[1][1]), (thumb[0][3], thumb[1][3])]
    tips = [(path[-1], radii[-1]) for path, radii, _ in fingers + [thumb]]
    out = [Part(v, f, None, "hand.R", mesh="Body", group="handR", region="skin", tone="skin", accent=fist_marks(knuckles, tips))]
    for path, radii, base in fingers + [thumb]:
        end, d = path[-1], unit(path[-1] - path[-2])
        up_ = unit(end - GRIP - base) if base is not thumb[2] else a
        out += nail(end - d * 0.006 + up_ * radii[-1] * 0.66, d, up_, (0.0175, 0.0140, 0.0078), "hand.R", "handR",
                    on_digit(radii[-1] * 0.66, radii[-1] * 1.04))
    return out


# ================================================================ legs and feet
FOOT_SCALE = np.array((1.20, 1.20, 1.16))


def leg(side, s):
    out = []
    hip, knee, ank, ball_, toe = (mirror(p, s) for p in (HIP, KNEE, ANK, BALL, TOE))
    path = [mirror((0.086, 0.062, 0.452), s), hip, (hip + knee) / 2 + v3(s * 0.006, -0.002, 0.004), knee,
            (knee + ank) / 2 + v3(s * 0.006, 0.004, 0.0), ank]
    v, f, arc = tube(path, [0.050, 0.058, 0.050, 0.0455, 0.0440, 0.0340], sides=20, n=52)
    a_hip = np.linalg.norm(path[1] - path[0])
    a_knee = float(arc[np.argmin(np.linalg.norm(v - knee, axis=1))])
    w = chain_weights(arc, [a_hip * 1.2, a_knee], ["Hips", "thigh" + side, "shin" + side], [0.024, 0.030])
    out.append(Part(v, f, None, w, mesh="Body", group="leg" + side[1], region="skin", tone="skin",
                    accent=joint_marks(knee, unit(unit(ank - knee) - unit(knee - hip)), 0.040, 0.40)))
    out.append(ball(knee, 0.0425, "thigh" + side, "skin", "skin", mesh="Body", group="leg" + side[1]))
    # baggy trouser leg ending in big ragged triangles: two big folds over each knee, a thick hem
    sides, rows = 56, 26
    i = np.arange(sides)
    teeth = 1 - np.abs(((i / sides * 5 + (0.15 if s > 0 else 0.55)) % 1.0) * 2 - 1)
    teeth = teeth * np.take((0.30, 0.19, 0.27, 0.16, 0.23), (i * 5 // sides) % 5)
    L = np.linalg.norm(knee - hip)

    def folds(t, th):
        """(offset in metres, crease 0..1) at t along the segment (0 hip, 1 knee), angle th round it."""
        off, crease = 0.0, 0.0
        for at_, slant, phase in ((0.36, 0.085, 0.6 if s > 0 else 2.5), (0.62, -0.070, 1.9 if s > 0 else 1.2)):
            d = (t - at_ - slant * math.cos(th - phase)) * L                      # metres below the crease line
            deep = max(0.0, 1 - (math.sqrt(d * d + 0.0030 ** 2) - 0.0030) / 0.0185)
            swell = max(0.0, 1 - abs(d + 0.0215) / 0.0170)
            off += -0.0105 * deep + 0.0060 * swell
            crease = max(crease, deep)
        return off, crease

    def thick_hem(s_):
        return 0.0068 * min(max((s_ - 0.815) / 0.055, 0.0), 1.0) - 0.0030 * min(max((s_ - 0.955) / 0.045, 0.0), 1.0)

    v, f, ss, ang = sleeve(hip, knee, 0.0, 0.80, 0.078, 0.062, sides=sides, rows=rows, tear=teeth, bulge=0.016,
                           thick=0.012, relief=lambda s_, th, m: folds(m / L, th)[0], hem=thick_hem, ripple=0.30)
    wk = smoothstep(0.34, 0.02, ss)
    along = (v - hip) @ unit(knee - hip) / L
    crease = np.array([folds(t, th)[1] for t, th in zip(along, ang)])
    c = mix(solid(len(v), col("trousers")), srgb(TONES["trousers"][1]), 0.55 * smoothstep(0.35, 0.90, crease))
    c = mix(c, srgb(TONES["trousers"][2]), 0.28 * smoothstep(0.84, 0.90, ss))
    out.append(Part(v, f, c, {"Hips": wk * 0.55, "thigh" + side: 1 - wk * 0.55}, mesh="Gear", group="pant" + side[1],
                    region="cloth", tone="trousers"))
    # ankle wrap: a soft cloth cuff with one flat strap
    d = knee - ank
    L = np.linalg.norm(d)
    u = d / L
    wkw = dict(mesh="Gear", group="shin" + side[1])
    v, f = lathe_along(ank, u, [(0.040, 0.030), (0.034, 0.046), (0.044, 0.0545), (0.085, 0.0510), (0.126, 0.0560),
                                (0.140, 0.0490), (0.134, 0.034)], sides=28)
    out.append(Part(v, f, None, "shin" + side, region="cloth", tone="wrap", **wkw))
    out.append(band(ank, u, 0.074, 0.100, 0.042, 0.0580, "shin" + side, region="leather", tone="belt", edge=0.008, **wkw))
    # big foot with two front toes and flat dark nails
    toes = (mirror((0.152, -0.162, 0.036), s), mirror((0.246, -0.140, 0.036), s))

    def foot(p):
        d = sd_sphere(p, ank + v3(0, 0.014, -0.046), 0.044)
        d = smin(d, sd_capsule(p, ank, ball_ + v3(0, 0.004, 0.008), 0.038, 0.042), 0.030)
        d = smin(d, sd_capsule(p, ank + v3(0, 0.01, -0.048), ball_, 0.040, 0.040), 0.030)
        for t in toes:
            d = smin(d, sd_capsule(p, ball_ + (t - ball_) * 0.10, t, 0.0415, 0.0355), 0.008)
        for t in toes:                                                 # the joint of each toe: a crease over the top
            ax = unit((t - ball_) * (1, 1, 0))
            q = p - (ball_ + (t - ball_) * 0.46)
            across = np.linalg.norm(q - (q @ ax)[..., None] * ax, axis=-1)
            near = smoothstep(0.052, 0.040, across) * smoothstep(0.032, 0.048, p[..., 2])
            cut = np.clip(1 - (np.sqrt((q @ ax) ** 2 + 0.0026 ** 2) - 0.0026) / 0.0085, 0, 1)
            d = d + 0.0062 * cut * near
        return smax(d, 0.0015 - p[..., 2], 0.006)                      # flat sole

    first = len(out)
    lo = np.minimum(ank, toes[1]) - 0.1
    hi = np.maximum(ank, toes[1]) + 0.1
    lo[0], hi[0] = min(ank[0], toes[0][0], toes[1][0]) - 0.08, max(ank[0], toes[0][0], toes[1][0]) + 0.08
    lo[2] = -0.012
    v, f = blob(foot, tuple(lo), tuple(hi), 0.0068, sharp=True)
    v[:, 2] = np.maximum(v[:, 2], 0.0015)
    k = smoothstep(ball_[1] + 0.038, ball_[1] + 0.004, v[:, 1])
    top = smoothstep(0.075, 0.105, v[:, 2])
    out.append(Part(v, f, None, {"toes" + side: k, "foot" + side: (1 - k) * (1 - top * 0.5), "shin" + side: (1 - k) * top * 0.5},
                    mesh="Body", group="foot" + side[1], region="skin", tone="skin"))
    for t in toes:
        d_ = unit((t - ball_) * (1, 1, 0))
        c, d, n = t + d_ * 0.016 + v3(0, 0, 0.023), unit(d_ + v3(0, 0, -0.42)), v3(0, 0, 1) + d_ * 0.55
        n = unit(n - d * (n @ d))
        q = np.stack([d, np.cross(n, d), n], 1).T @ (t - c)                      # the toe's end ball, in the nail frame

        def skin_at(x, y, q=q):
            return q[2] + math.sqrt(max(0.0362 ** 2 - (x - q[0]) ** 2 - (y - q[1]) ** 2, 2.5e-5))

        out += nail(c, d, n, (0.0268, 0.0225, 0.0120), "toes" + side, "foot" + side[1], skin_at)
    base = v3(ank[0], ank[1], 0.0)
    for part in out[first:]:                       # drawn at one size, worn a fifth bigger; the sole stays on the ground
        part.v = base + (part.v - base) * FOOT_SCALE
    return out


def pelvis_parts():
    def sdf(p):
        d = sd_ellipsoid(p, (0, 0.054, 0.438), (0.126, 0.104, 0.062))
        for s in (1, -1):
            d = smin(d, sd_capsule(p, mirror((0.062, 0.058, 0.440), s), mirror((0.130, 0.020, 0.378), s), 0.064, 0.062), 0.030)
        return d

    v, f = blob(sdf, (-0.22, -0.08, 0.30), (0.22, 0.18, 0.52), 0.0085)
    x, z = v[:, 0], v[:, 2]
    k = smoothstep(0.445, 0.375, z) * smoothstep(0.035, 0.10, np.abs(x))
    w = {"Hips": 1 - k * 0.8, "thigh.L": k * 0.8 * (x > 0), "thigh.R": k * 0.8 * (x <= 0)}
    return [Part(v, f, None, w, mesh="Gear", group="pelvis", region="cloth", tone="trousers")]


# ================================================================ poncho
# hem height round the body: u = 0 front, 0.25 left, 0.5 back; the low spots are the big points, no two alike
HEM = [(0.000, 0.452), (0.030, 0.566), (0.060, 0.574), (0.100, 0.542), (0.145, 0.478), (0.172, 0.562), (0.215, 0.592),
       (0.255, 0.575), (0.292, 0.494), (0.325, 0.588), (0.355, 0.606), (0.395, 0.500), (0.425, 0.598), (0.455, 0.614),
       (0.500, 0.505), (0.532, 0.600), (0.585, 0.628), (0.640, 0.606), (0.690, 0.562), (0.712, 0.512), (0.745, 0.586),
       (0.790, 0.602), (0.830, 0.572), (0.862, 0.462), (0.895, 0.574), (0.940, 0.592), (0.970, 0.562), (1.000, 0.452)]
# round 4: seven uneven torn points (0.07 to 0.11 m tall, 6 to 8 cm wide), straight cuts between them, no rolled lip


PONCHO_FOLDS = ((0.100, 1.00), (0.188, 0.92), (0.405, 0.80), (0.600, 0.70), (0.806, 0.86), (0.912, 0.96))   # (u, depth)


def poncho_fold(u, w):
    """(radial offset in metres, crease 0..1): a few deep folds, a crease with a heavy swell either side, opening from
    nothing at the collar."""
    t = min(max((w - 0.12) / 0.46, 0.0), 1.0)
    env = t * t * (3 - 2 * t)
    off, crease = 0.0, 0.0
    for uc, k in PONCHO_FOLDS:
        arc = abs((u - uc + 0.5) % 1.0 - 0.5) * TAU * 0.20
        deep = max(0.0, 1 - (math.sqrt(arc * arc + 0.0036 ** 2) - 0.0036) / 0.029)
        swell = max(0.0, 1 - abs(arc - 0.044) / 0.030)
        off += env * k * (-0.0230 * deep + 0.0105 * swell)
        crease = max(crease, env * deep * k)
    return off, crease


def poncho_point(u, w):
    th = TAU * u - math.pi / 2
    c, s = math.cos(th), math.sin(th)
    ax = np.interp(w, (0, 0.34, 0.62, 1.0), (0.082, 0.194, 0.272, PONCHO_HALF + 0.004))
    ay = np.interp(w, (0, 0.34, 0.62, 1.0), (0.080, 0.128, 0.158, 0.176) if s > 0 else (0.084, 0.124, 0.148, 0.156))
    deep = np.interp(w, (0, 0.34, 0.62, 1.0), (0.006, 0.036, 0.034, 0.026))      # extra room behind, over the hunched back
    cy = np.interp(w, (0, 0.34, 0.62, 1.0), (-0.034, -0.012, 0.004, 0.010))
    hz = np.interp(u, [h[0] for h in HEM], [h[1] for h in HEM])
    zm = 0.718
    z = np.interp(w, (0, 0.34, 0.62), (0.776, 0.762, zm)) if w <= 0.62 else zm + (hz - zm) * (w - 0.62) / 0.38
    front, back = max(-s, 0.0) ** 6, max(s, 0.0) ** 6
    low = max(w - 0.62, 0.0) / 0.38
    fold = poncho_fold(u, w)[0]
    y = cy + ay * s + fold * s + deep * max(s, 0.0) - 0.012 * front * low + 0.012 * back * low
    return v3(ax * c * (1 - 0.06 * (front + back) * low) + fold * c, y, z)


def poncho_normal(u, w):
    e = 0.004
    du = poncho_point(u + e, w) - poncho_point(u - e, w)
    dw = poncho_point(u, min(w + e, 1.0)) - poncho_point(u, max(w - e, 0.0))
    n = unit(np.cross(du, dw))
    p = poncho_point(u, w)
    return n if n @ (p - v3(0, 0, p[2] - 0.16)) > 0 else -n


# cross-section of the thick bevelled lip: (outward, down the cloth)
LIP = ((-0.0135, -0.0085), (-0.0135, -0.0068), (-0.0135, 0.0030), (-0.0135, 0.0047), (-0.0087, 0.0095),
       (-0.0068, 0.0102), (0.0068, 0.0102), (0.0087, 0.0095), (0.0135, 0.0047), (0.0135, 0.0030), (0.0135, -0.0068),
       (0.0135, -0.0085), (0.0100, -0.0132), (-0.0100, -0.0132))


def swept(pts, downs, outs, section, closed=True):
    """A section swept along pts; downs and outs give its two axes at every point."""
    n, k = len(pts), len(section)
    v = np.array([p + o * a + d * b for p, d, o in zip(pts, downs, outs) for a, b in section])
    f = []
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        for m in range(k):
            q = (m + 1) % k
            f.append([i * k + m, i * k + q, j * k + q, j * k + m])
    if not closed:
        f += [list(range(k))[::-1], [(n - 1) * k + m for m in range(k)]]
    return v, orient_outward(v - v.mean(0), f)


def hem_lip(path, scale=1.0, closed=True):
    """The bevelled lip along a line of the poncho surface: path = [(u, w), ...]."""
    pts = [poncho_point(u, w) for u, w in path]
    downs, outs = [], []
    n = len(pts)
    for i, (u, w) in enumerate(path):
        tang = pts[(i + 1) % n if closed else min(i + 1, n - 1)] - pts[(i - 1) % n if closed else max(i - 1, 0)]
        tang = unit(tang)
        o = poncho_normal(u, min(w, 0.995))
        o = unit(o - tang * (o @ tang))
        d = np.cross(o, tang)
        if d @ (poncho_point(u, min(w, 0.99)) - poncho_point(u, min(w, 0.99) - 0.03)) < 0:
            d = -d
        downs.append(d)
        outs.append(o)
    return swept(pts, downs, outs, [(a * scale, b * scale) for a, b in LIP], closed)


def poncho_weights(v, lo=0.35):
    x = v[:, 0]
    arm = smoothstep(0.140, 0.285, np.abs(x)) * smoothstep(0.770, 0.675, v[:, 2]) * 0.62
    return {"Torso": 1 - arm, "arm.01.L": arm * (x > 0), "arm.01.R": arm * (x <= 0)}


def poncho_parts():
    out = []
    nu, nv = 192, 22
    v, f, uu, ww = sheet(poncho_point, nu, nv, 0.0240, lambda p: (p - v3(0, 0, p[2] - 0.16)), closed=True)
    c = solid(len(v), col("poncho"))
    c = mix(c, col("poncho_pale"), 0.55 * smoothstep(0.850, 0.875, ww) * smoothstep(0.955, 0.930, ww))
    crease = np.array([poncho_fold(a, b)[1] for a, b in zip(uu, ww)])
    c = mix(c, srgb(TONES["poncho"][1]), 0.50 * smoothstep(0.35, 0.90, crease))
    out.append(Part(v, f, c, poncho_weights(v), mesh="Gear", group="shawl", region="cloth", tone="poncho"))
    # (round 4: no rolled lip along the hem: torn cloth has a raw edge, and a bead cannot follow a sharp point)
    # a second layer over each shoulder: a thick slab with its own points, growing out from under the collar
    for u0, u1, flip in ((0.150, 0.320, False), (0.680, 0.850, True)):
        def low(a):
            a = 1 - a if flip else a
            def sm(x):                                                              # round 4: smooth hump, not a sawtooth
                x = min(max(x, 0.0), 1.0)
                return x * x * (3 - 2 * x)

            return 0.645 + 0.205 * sm(1 - abs(a - 0.52) * 2.3) + 0.080 * sm(1 - abs(a - 0.10) * 6.0)

        def over(a, b):
            pinch = 0.18 * (1 - b) ** 2                                             # narrower where it leaves the neck
            u = u0 + (u1 - u0) * (pinch + a * (1 - 2 * pinch))
            w = 0.040 + (low(a) - 0.040) * b
            rise = min(max((w - 0.08) / 0.26, 0.0), 1.0)
            n = unit(sum(poncho_normal(u + du, w) for du in (-0.024, -0.012, 0.0, 0.012, 0.024)))     # no hem kinks
            return poncho_point(u, w) + n * (0.0010 + 0.0112 * rise * rise * (3 - 2 * rise))

        nu_, nv_, thick = 44, 18, 0.0160
        v, f, aa, bb = sheet(over, nu_, nv_, thick, lambda p: (p - v3(0, 0, p[2] - 0.16)))
        base = len(v) // 2
        edge = (np.minimum(aa[:base], 1 - aa[:base]) < 1e-6) | (bb[:base] > 1 - 1e-6) | (bb[:base] < 1e-6)
        v[:base][edge] += (v[base:][edge] - v[:base][edge]) * 0.32                  # a chamfer round the outer edge
        c = mix(solid(len(v), col("poncho")), col("poncho_pale"), 0.22)
        c = mix(c, col("poncho_pale"), 0.45 * (np.maximum(1 - np.minimum(aa, 1 - aa) * 11, 0) + smoothstep(0.84, 0.95, bb)).clip(0, 1))
        out.append(Part(v, f, c, poncho_weights(v), mesh="Gear", group="shawl", region="cloth", tone="poncho"))
    # rolled collar round the neck
    pts = [v3(0.084 * math.cos(t), -0.030 + 0.084 * math.sin(t), 0.788 + 0.006 * math.sin(2 * t)) for t in
           np.linspace(0, TAU, 33)]
    v, f, arc = tube(pts, [0.0220] * 33, sides=14, n=110, cap=False)
    v = close_ring(v, 14, 110)
    out.append(Part(v, f, None, "Torso", mesh="Gear", group="shawl", region="cloth", tone="poncho"))

    return out


# ================================================================ belt, loincloth
def flap_parts(bones_, joints, halves, tip_drop, tone, front, seed):
    z0, z1 = joints[0][2], joints[2][2] - tip_drop

    def depth(w, u):
        y = np.interp(w, (0, 0.5, 1.0), (joints[0][1], joints[1][1], joints[2][1]))
        return y + (-1 if front else 1) * (0.010 * (1 - (2 * u - 1) ** 2) + 0.003 * math.sin(u * 9) * w)

    def relief(u, w):
        """How far the cloth stands out of the flat flap: a deep V crease down the middle, both side edges folded
        over on to the front as a raised second thickness."""
        env = min(max((w - 0.05) / 0.20, 0.0), 1.0)
        mid = max(0.0, 1 - abs(u - 0.5) / 0.17)
        side_ = min(max((0.215 - min(u, 1 - u)) / 0.040, 0.0), 1.0)
        return env * (-0.0115 * mid + 0.0090 * side_)

    def pt(u, w):
        half = np.interp(w, (0, 0.30, 0.72, 1.0), halves)
        x = (u - 0.5) * 2 * half
        jag = 0.052 * max(0.0, 1 - abs(u - 0.5) * 3.2) + 0.026 * max(0.0, 1 - abs(u - 0.16) * 7) - 0.016
        z = z0 + (z1 - z0) * w - jag * max(w - 0.55, 0) / 0.45
        return v3(x, depth(w, u) + (-1 if front else 1) * relief(u, w), z)

    v, f, uu, ww = sheet(pt, 40, 18, 0.0125, lambda p: v3(0, -1 if front else 1, 0))
    w = chain_weights(ww, [0.13, 0.56], ["Hips", bones_[0], bones_[1]], [0.12, 0.14])
    edge = np.minimum(uu, 1 - uu)
    c = mix(solid(len(v), col(tone)), col("poncho_pale"), 0.55 * smoothstep(0.200, 0.170, edge))
    shade = np.maximum(smoothstep(0.09, 0.0, np.abs(uu - 0.5)), smoothstep(0.200, 0.218, edge) * smoothstep(0.270, 0.230, edge))
    c = mix(c, srgb(TONES["poncho"][1]), 0.50 * shade * smoothstep(0.05, 0.25, ww))
    out = [Part(v, f, c, w, mesh="Gear", group="loin", region="cloth", tone=tone)]
    return out


def belt_parts():
    out = []
    pts = [v3(0.128 * math.cos(t), 0.043 + 0.114 * math.sin(t), 0.452 + 0.006 * math.sin(t)) for t in np.linspace(0, TAU, 37)]
    v, f, arc = tube(pts, [0.0290] * 37, sides=16, n=120, cap=False, up=(0, 0, 1), flatten=1.0)
    ring = np.round(arc, 6)
    centre = np.empty_like(v)
    for a in np.unique(ring):
        centre[ring == a] = v[ring == a].mean(0)
    q = v - centre
    radial = unit_rows(np.stack([centre[:, 0], centre[:, 1] - 0.043, np.zeros(len(v))], 1))
    out_ = (q * radial).sum(1)
    v = v - radial * (out_ * 0.55)[:, None]                          # flattened into a thick strap
    v = close_ring(v, 16, 120)
    out.append(Part(v, f, None, "Hips", mesh="Gear", group="belt", region="leather", tone="belt"))
    # the second layer: a narrower strap riding on the belt, hung a little crooked
    ts = np.linspace(0, TAU, 37)
    ring_ = np.array([(0.128 * math.cos(t), 0.043 + 0.114 * math.sin(t),
                       0.450 + 0.006 * math.sin(t) + 0.0135 * math.cos(t + 0.5)) for t in ts])
    ring_ += unit_rows(ring_ * (1, 1, 0) - (0, 0.043, 0)) * 0.0128
    v, f, arc = tube(list(ring_), [0.0150] * 37, sides=12, n=104, cap=False, up=(0, 0, 1))
    key = np.round(arc, 6)
    centre = np.empty_like(v)
    for a in np.unique(key):
        centre[key == a] = v[key == a].mean(0)
    q = v - centre
    radial = unit_rows(centre * (1, 1, 0) - (0, 0.043, 0))
    v = v - radial * ((q * radial).sum(1) * 0.48)[:, None]
    v = close_ring(v, 12, 104)
    out.append(Part(v, f, None, "Hips", mesh="Gear", group="belt", region="leather", tone="leather"))
    out += small_skull(v3(0.0, -0.104, 0.424), 0.104 * H / 0.060, "Hips", face=(0.0, -1.0, 0.06), group="belt")
    return out


def unit_rows(a):
    return a / np.maximum(np.linalg.norm(a, axis=1)[:, None], 1e-9)


def small_skull(c, s, w, face=(0, -1, 0), mesh="Gear", group="trinket"):
    """A chunky little skull, about 0.06 s tall, cut the same way as the big one."""
    F = frame_of(np.asarray(face, float), np.array((0.0, 0.0, 1.0)))
    a, up = F[:, 0], F[:, 1]
    side = np.cross(up, a)
    R = np.stack([side, -a, up], 1)                   # local x, local -y = face, local z
    c = np.asarray(c, float)
    socket_ = ((0.0040, -0.0010), (0.0095, 0.0075), (0.0235, 0.0110), (0.0235, -0.0035), (0.0160, -0.0085), (0.0060, -0.0060))
    brow_ = ((-0.012, 0.0020), (0.000, 0.0020), (0.008, 0.0070), (0.028, 0.0155), (0.0275, 0.0245), (0.012, 0.0190),
             (0.000, 0.0145), (-0.012, 0.0145))
    nose_ = ((0.0000, -0.0060), (0.0060, -0.0165), (0.0000, -0.0145), (-0.0060, -0.0165))
    cheek_ = ((0.0100, -0.0110), (0.0185, -0.0105), (0.0285, -0.0050), (0.0305, -0.0120), (0.0230, -0.0185), (0.0130, -0.0170))

    def flat(q):
        x, z = q[..., 0], q[..., 2]
        return sd_poly(np.abs(x), z, socket_), sd_poly(np.abs(x), z, brow_), sd_poly(x, z, nose_)

    def sdf(p):
        q = (p - c) @ R / s
        x, y, z = q[..., 0], q[..., 1], q[..., 2]
        socket, brow2, nose = flat(q)
        d = sd_ellipsoid(q, (0, 0.004, 0.007), (0.031, 0.022, 0.024))
        d = smin(d, sd_rbox(q, (0, -0.006, -0.018), (0.019, 0.015, 0.012), 0.0055), 0.0055)
        cheek2 = sd_poly(np.abs(x), z, cheek_)
        reach = np.interp(np.abs(x), (0.010, 0.019, 0.025, 0.031), (-0.0215, -0.0215, -0.0185, -0.0120))
        d = smin(d, round_and(cheek2, np.maximum(reach - y, y - 0.002), 0.0034), 0.0024)
        front = np.interp(np.abs(x), (0.0, 0.012, 0.022, 0.029), (-0.0235, -0.0252, -0.0210, -0.0125))
        d = smin(d, round_and(brow2, np.maximum(front - y, y + 0.006), 0.0030), 0.0022)
        d = np.maximum(d, -np.maximum(np.maximum(socket + (y + 0.022) * 0.22, y + 0.0095), 0.0004 - brow2))
        d = np.maximum(d, -np.maximum(nose + (y + 0.022) * 0.18, y + 0.0120))
        for x0 in (-0.0095, 0.0, 0.0095):
            d = np.maximum(d, -np.maximum(np.maximum(np.abs(x - x0) - 0.0019, y + 0.0120), np.abs(z + 0.028) - 0.0085))
        mouth = np.maximum(np.maximum(np.abs(z + 0.0205) - 0.0017, y + 0.0125), np.abs(x) - 0.017)
        return np.maximum(d, -mouth) * s

    v, f = blob(sdf, tuple(c - 0.046 * s), tuple(c + 0.046 * s), 0.0022 * s, sharp=True)
    q = (v - c) @ R / s
    socket, brow2, nose = flat(q)
    colr = solid(len(v), col("bone"))
    colr = mix(colr, col("socket"), smoothstep(0.0020, -0.0010, socket) * smoothstep(0.0002, 0.0012, brow2) * (q[:, 1] < -0.006) *
               smoothstep(-0.0215, -0.0175, q[:, 1]))
    colr = mix(colr, col("socket"), smoothstep(0.0012, -0.0012, nose) * (q[:, 1] < -0.008) * smoothstep(-0.0225, -0.0190, q[:, 1]))

    def carving(p):
        q = (p - c) @ R / s
        jaw = (q[:, 2] < -0.019) & (q[:, 1] < -0.010) & (np.abs(q[:, 0]) < 0.018)
        gap = np.min(np.stack([np.abs(q[:, 0] - x0) for x0 in (-0.0095, 0.0, 0.0095)], -1), -1)
        dark = np.maximum(smoothstep(0.0030, 0.0014, gap) * jaw * (q[:, 2] < -0.0215),
                          smoothstep(0.0030, 0.0015, np.abs(q[:, 2] + 0.0205)) * jaw)
        return dark * 0.75, smoothstep(0.0022, 0.0006, np.abs(flat(q)[1])) * (q[:, 1] < -0.014) * 0.45

    skull = Part(v, f, colr, w, mesh=mesh, group=group, region="bone", tone="bone", accent=carving)

    def teeth(p):
        q = (p - c) @ R / s
        return (q[:, 2] < -0.016) & (q[:, 1] < -0.006) & (np.abs(q[:, 0]) < 0.024)

    skull.uv_split = teeth
    return [skull]


def flask(c, s, w, lean=0.0):
    """A round potion bottle: red glass belly, pale neck, cork (the thrown potion)."""
    R = ry(lean)
    out = []
    prof = [(0.001, -0.052), (0.024, -0.050), (0.040, -0.034), (0.046, -0.010), (0.041, 0.014), (0.028, 0.030),
            (0.019, 0.040)]
    v, f, k = lathe([(r * s, z * s) for r, z in prof], 26)
    z = v[:, 2] / s
    colr = mix(P["glass"], P["potion"], smoothstep(0.004, -0.030, z))
    out.append(Part(v @ R.T + c, f, colr, w, mesh="Gear", group="flask", region="liquid", glow=0.28 * smoothstep(0.0, -0.03, z)))
    v, f, k = lathe([(0.019 * s, 0.036 * s), (0.0165 * s, 0.054 * s), (0.0165 * s, 0.080 * s), (0.0225 * s, 0.084 * s),
                     (0.0225 * s, 0.094 * s), (0.0150 * s, 0.096 * s)], 20)                    # a tall neck with a lipped rim
    out.append(Part(v @ R.T + c, f, P["neck"], w, mesh="Gear", group="flask", region="glass"))
    v, f, k = lathe([(0.001, 0.090 * s), (0.0150 * s, 0.092 * s), (0.0172 * s, 0.116 * s), (0.001, 0.120 * s)], 16)
    out.append(Part(v @ R.T + c, f, P["cork"], w, mesh="Gear", group="flask", region="wood", tone="cork"))
    return out


# ================================================================ the bundle on his back
SKULL_C = v3(0, 0.322, 0.888)
SKULL_S = (1.16, 1.08, 1.09)                          # the skull's size against the one its shapes are drawn at
ROPE_T = (0.925 - BONE_LOW[2]) / BONE_U[2]             # distance along a bone, lower end -> rope


def big_bone(s):
    a, b = mirror(BONE_LOW, s), mirror(BONE_TOP, s)
    u = unit(b - a)
    side = unit(np.cross((0, 1, 0), u))
    if side[0] * s < 0:
        side = -side                                   # points outward
    back = np.cross(side, u)
    if back[1] < 0:
        back = -back
    L = float(np.linalg.norm(b - a))
    R = np.stack([side, np.cross(u, side), u], 1)

    lobes = []                                         # (centre, frame (side, back, up) of the block, half size)
    for k, lift, half, lean, roll in LOBES:
        c = b + side * k * KNOB_OFF + u * lift
        e_u = unit(u + side * lean)
        e_b = unit(back + side * roll)
        e_b = unit(e_b - e_u * (e_b @ e_u))
        lobes.append((k, c, np.stack([np.cross(e_b, e_u), e_b, e_u], 1), np.array(half)))

    def groove_d(p):
        """Distance to the cut between the two knob lobes, and how deep it goes there (it runs out down the shaft)."""
        q = p - b
        t, w = q @ u, q @ side
        d = np.abs(w - 0.006 * np.clip(-t / 0.10, 0, 1))
        return d, np.interp(t, (-0.150, -0.085, -0.020, 0.060), (0.0, 0.0070, 0.0110, 0.0120))

    def sdf(p):
        d = sd_capsule(p, a, a + (b - a) * 0.5, BONE_R * 0.90, BONE_R * 0.90)
        d = smin(d, sd_capsule(p, a + (b - a) * 0.5, b - u * 0.015, BONE_R * 0.90, BONE_R * 1.24), 0.012)
        # broad flat facets down the shaft: one facing back, one to each side of it
        t = (p - a) @ u
        r = np.interp(t, (0.0, L * 0.5, L), (BONE_R * 0.90, BONE_R * 0.90, BONE_R * 1.24))
        within = smoothstep(0.215, 0.270, t) * smoothstep(L - 0.020, L - 0.075, t)
        for turn in (0.0, 2.05, -2.05):
            n = back * math.cos(turn) + side * math.sin(turn)
            d = smax(d, (p - a) @ n - r + 0.0075 * within - 0.0015 * (1 - within), 0.0022)
        # the double knob: two chunky blocks with soft bevels and a few broad facets, no two faces parallel
        knobs = None
        for k, c, F, half in lobes:
            knob = sd_rbox(p, c, half, 0.035, R=F)
            for n, at_ in (((0.78 * k, 0.0, 0.63), 0.93), ((-0.30 * k, 0.88, 0.37), 0.95), ((0.45 * k, -0.89, -0.05), 0.95)):
                n = unit(F @ np.array(n))
                knob = smax(knob, (p - c) @ n - float(np.abs(F.T @ n) @ half) * at_, 0.0075)
            knob = smin(knob, sd_capsule(p, b - u * 0.034, c - F[:, 2] * half[2] * 0.30, BONE_R * 1.04, half.min() * 0.84), 0.018)
            knobs = knob if knobs is None else smin(knobs, knob, 0.0075)
        d = smin(d, knobs, 0.012)
        w, deep = groove_d(p)
        w = np.sqrt(w * w + 0.0026 ** 2) - 0.0026
        d = d + deep * np.clip(1 - w / 0.0135, 0, 1)
        # the lip of bone where the shaft comes out of the leather
        radial = np.linalg.norm(p - a - t[..., None] * u, axis=-1)
        return smin(d, round_and(np.abs(t - 0.2215) - 0.0105, radial - 0.0630, 0.0085), 0.0035)

    ends = np.array([(p - a) @ R for p in (a, b)])
    v, f = blob_in(sdf, a, R, ends.min(0) - (0.155, 0.100, 0.060), ends.max(0) + (0.155, 0.100, 0.135), 0.0076)

    def paint(p):
        w, deep = groove_d(p)
        g = np.clip(deep / 0.009, 0, 1)
        t = (p - a) @ u
        radial = np.linalg.norm(p - a - t[:, None] * u, axis=1)
        under = smoothstep(0.0085, 0.0030, np.abs(t - 0.2345)) * smoothstep(0.075, 0.062, radial)
        return (np.maximum(smoothstep(0.0100, 0.0025, w) * g * 0.60, under * 0.45),
                smoothstep(0.0200, 0.0145, w) * smoothstep(0.0100, 0.0135, w) * g * 0.35)

    return Part(v, f, None, "pack", mesh="Gear", group="pack", region="bone", tone="bone", accent=paint)


SOCKET = ((0.012, -0.004), (0.030, 0.012), (0.076, 0.023), (0.078, -0.008), (0.058, -0.030), (0.024, -0.025))
CHEEK = ((0.038, -0.036), (0.064, -0.034), (0.096, -0.020), (0.103, -0.040), (0.080, -0.062), (0.048, -0.056))
BROW_V = ((-0.030, -0.006), (0.000, -0.006), (0.020, 0.003), (0.062, 0.018), (0.104, 0.029), (0.101, 0.049),
          (0.062, 0.043), (0.026, 0.031), (0.000, 0.022), (-0.030, 0.022))
NOSE_TRI = ((0.000, -0.027), (0.021, -0.062), (0.000, -0.055), (-0.021, -0.062))
TEETH_X = (-0.034, -0.0115, 0.0115, 0.034)


def pack_skull():
    """The big skull in the middle of the bundle, looking backwards (+y is out of its face): a hard V brow over
    angular sockets, flat cheek planes, a triangular nose and teeth split by grooves."""
    C = SKULL_C
    S = np.array(SKULL_S)

    def parts_2d(q):
        x, z = q[..., 0], q[..., 2]
        return (sd_poly(np.abs(x), z, SOCKET), sd_poly(np.abs(x), z, BROW_V), sd_poly(x, z, NOSE_TRI),
                np.min(np.stack([np.abs(x - t) for t in TEETH_X], -1), -1))

    def sdf(p):
        q = (p - C) / S
        x, y, z = q[..., 0], q[..., 1], q[..., 2]
        ax = np.abs(x)
        socket, brow2, nose2, tooth = parts_2d(q)
        d = sd_ellipsoid(q, (0, -0.020, 0.028), (0.117, 0.068, 0.098))
        d = smin(d, sd_rbox(q, (0, 0.006, -0.042), (0.083, 0.044, 0.052), 0.028), 0.014)
        d = smin(d, sd_rbox(q, (0, 0.006, -0.093), (0.056, 0.036, 0.030), 0.010), 0.008)       # upper jaw
        cheek2 = sd_poly(ax, z, CHEEK)                                       # the flat plane of each cheekbone
        reach = np.interp(ax, (0.040, 0.066, 0.086, 0.105), (0.0555, 0.0560, 0.0460, 0.0260))
        d = smin(d, round_and(cheek2, np.maximum(y - reach, -0.006 - y), 0.0075), 0.0055)
        # the brow: a V-shaped slab standing out over the face, with a hard lower edge
        front = np.interp(ax, (0.0, 0.048, 0.080, 0.106), (0.0620, 0.0690, 0.0560, 0.0290))
        # (edges are rounded over at least a cell and a half: a narrower bevel aliases against the grid)
        slab = round_and(brow2, np.maximum(y - front, 0.006 - y), 0.0065)
        d = smin(d, slab, 0.0050)
        # sunk, with sloped walls: sockets, nose, the grooves between the teeth and the line of the mouth
        d = smax(d, -np.maximum(np.maximum(socket + (0.056 - y) * 0.22, 0.0215 - y), 0.0012 - brow2), 0.0028)
        d = smax(d, -np.maximum(nose2 + (0.052 - y) * 0.20, 0.0220 - y), 0.0022)
        gap = np.maximum(np.maximum(tooth - 0.0040 - (y - 0.0300) * 0.18, 0.0245 - y), np.maximum(z + 0.083, -0.130 - z))
        d = smax(d, -gap, 0.0022)
        mouth = np.maximum(np.maximum(np.abs(z + 0.0815) - 0.0044 - (y - 0.030) * 0.18, 0.0250 - y), ax - 0.056)
        return smax(d, -mouth, 0.0022) * S.min()

    v, f = blob(sdf, tuple(C - S * (0.15, 0.11, 0.15)), tuple(C + S * (0.15, 0.11, 0.15)), 0.0053, sharp=True)
    q = (v - C) / S
    socket, brow2, nose, tooth = parts_2d(q)
    colr = solid(len(v), col("bone"))
    inside = smoothstep(0.0055, -0.0025, socket) * smoothstep(0.0005, 0.0030, brow2) * smoothstep(0.052, 0.040, q[:, 1]) * (q[:, 1] > 0)
    colr = mix(colr, col("socket"), inside)
    colr = mix(colr, col("socket"), smoothstep(0.003, -0.003, nose) * smoothstep(0.052, 0.040, q[:, 1]) * (q[:, 1] > 0.012))

    def carving(p):
        q = (p - C) / S
        socket, brow2, nose, tooth = parts_2d(q)
        jaw = (q[:, 2] < -0.078) & (q[:, 1] > 0.02) & (np.abs(q[:, 0]) < 0.056)
        dark = np.maximum(smoothstep(0.0065, 0.0028, tooth) * jaw * (q[:, 2] < -0.082),
                          smoothstep(0.0070, 0.0035, np.abs(q[:, 2] + 0.0815)) * jaw)
        edge = smoothstep(0.0050, 0.0012, np.abs(brow2)) * (q[:, 1] > 0.030)                    # light on the brow's edge
        return dark * 0.70, edge * 0.45

    skull = Part(v, f, colr, "pack", mesh="Gear", group="pack", region="bone", tone="bone", accent=carving)
    skull.uv_split = lambda p: (((p[:, 2] - C[2]) / S[2] < -0.070) & ((p[:, 1] - C[1]) / S[1] > 0.012) &    # the teeth get
                                (np.abs(p[:, 0] - C[0]) / S[0] < 0.062))                        # their own texture islands
    return [skull]


def rope_knot(c, u, outward, bone, **kw):
    """A fat knot: a ball of three strands (two deep grooves) with one more turn pulled across it."""
    g = unit(u + outward * 0.55)
    q = unit(outward - u * 0.75)

    z_ = unit(np.cross(g, q))
    R = np.stack([g, np.cross(z_, g), z_], 1)

    def sdf(p):
        r = p - c
        d = sd_ellipsoid(r, (0, 0, 0), (0.0385, 0.0375, 0.0375))
        s = r @ g
        groove = np.maximum(0.0075 * np.clip(1 - np.sqrt((s - 0.0125) ** 2 + 0.0016 ** 2) / 0.0070, 0, 1),
                            0.0075 * np.clip(1 - np.sqrt((s + 0.0125) ** 2 + 0.0016 ** 2) / 0.0070, 0, 1))
        d = d + groove
        a = r @ q                                           # the turn across: a torus round the axis q
        ring = np.hypot(np.linalg.norm(r - a[..., None] * q, axis=-1) - 0.0315, a) - 0.0108
        return smin(d, ring, 0.0022)

    v, f = blob_in(sdf, c, R, (-0.052,) * 3, (0.052,) * 3, 0.0040)
    return Part(v, f, None, bone, region="rope", tone="rope", **kw)


# the rope's end comes unlaid into its three strands: (spread across, lift, length)
TASSEL = ((-0.030, 0.006, 0.062), (0.002, -0.007, 0.082), (0.031, 0.005, 0.054))


def tassel(end, d, bone, **kw):
    """The frayed end of a rope: three fat strands falling apart below the binding, each swelling then ending in a
    blunt point."""
    d = unit(d)
    side = unit(np.cross(d, (0, 1, 0)))
    n = np.cross(side, d)
    out = []
    for across, lift, ln in TASSEL:
        path = [end - d * 0.012 + side * across * 0.12, end + d * ln * 0.34 + side * across * 0.62 + n * lift * 0.6,
                end + d * ln * 0.70 + side * across * 0.96 + n * lift, end + d * ln + side * across * 0.98 + n * lift * 0.5]
        v, f, arc = tube(path, [0.0100, 0.0138, 0.0120, 0.0040], sides=12, n=18)
        out.append(Part(v, f, None, bone, region="rope", tone="rope", **kw))
    return out


def pack_parts():
    out = []
    kw = dict(mesh="Gear", group="pack")
    for s, side in SIDES:
        out.append(big_bone(s))
        a, u = mirror(BONE_LOW, s), unit(mirror(BONE_TOP, s) - mirror(BONE_LOW, s))
        # red leather sleeve round the lower end: one continuous cuff, its two bands only a little proud of it
        v, f = lathe_along(a, u, [(-0.042, 0.034), (-0.042, 0.072), (-0.030, 0.0810), (0.080, 0.0885), (0.190, 0.0955),
                                  (0.199, 0.090), (0.193, 0.046)], sides=36)
        out.append(Part(v, f, None, "pack", region="leather", tone="leather", **kw))
        out += leather_bands(a, u, ((-0.038, 0.032, 0.0882, 0.070, (0.08 * s, 0.03)),
                                    (0.128, 0.206, 0.0992, 0.080, (-0.06 * s, -0.04))), "pack", bevel=0.0070, **kw)
        # thick braided rope tied round the bone under the knob
        for off, tilt in ((-0.022, 0.10), (0.026, -0.13)):
            c = a + u * (ROPE_T + off)
            axis = unit(u + v3(0, tilt, 0))
            pts = loop_pts(c, (BONE_R * 1.00 + 0.016,) * 2, axis=axis, up=(0, 1, 0), n=40)
            out += braid(pts, 0.0230, "pack", closed=True, turns=11.0, gap=0.52, **kw)
        # one fat knot: a core with two crossed wraps; from it two flat chunky tassels with a binding and two notches
        c = a + u * ROPE_T
        outward = unit(np.cross((0, 1, 0), u)) * 1.0
        if outward[0] * s < 0:
            outward = -outward
        knot = c + unit(outward * 0.75 + v3(0, 0.66, 0)) * 0.081 + v3(0, 0, -0.004)      # sits on top of the turns
        out.append(rope_knot(knot, u, outward, "pack", **kw))
        for k, (dv, ln) in enumerate(((v3(s * 0.80, 0.22, 0.30), 0.092), (v3(s * 0.55, 0.12, -0.78), 0.108))):
            d = unit(dv)
            mid = knot + d * ln * 0.55 + v3(0, 0.006, -0.008 * k)
            end = knot + d * ln
            out += braid([knot, mid, end], 0.0200, "pack", turns=9.0, taper=(1.0, 0.86), gap=0.52, **kw)
            out.append(loop(end - d * 0.004, (0.0150, 0.0150), 0.0075, "pack", "rope", "rope", axis=d, up=(0, 1, 0),
                            sides=10, **kw))
            out += tassel(end, d, "pack", **kw)
    # the rope running across, behind the skull
    c = BONE_LOW + BONE_U * ROPE_T
    run = [c + v3(0.004, 0.050, 0.004), v3(0.140, 0.300, 0.916), v3(0.060, 0.268, 0.902), v3(0, 0.262, 0.900),
           v3(-0.060, 0.268, 0.902), v3(-0.140, 0.300, 0.916), mirror(c, -1) + v3(-0.004, 0.050, 0.004)]
    out += braid(run, 0.0245, "pack", turns=13.0, gap=0.52, **kw)
    out += pack_skull()
    # stubby cork on top of the skull
    cork = SKULL_C + v3(0, -0.012, 0.112 * SKULL_S[2])
    # the rim stays inside the old stopper's outline (radius <= .044): the hair tuft swings back to it in the deploy
    v, f = lathe_along(cork, unit((0.03, 0.10, 1.0)), [(-0.020, 0.012), (-0.016, 0.0308), (0.004, 0.0312), (0.0335, 0.0320),
                                                       (0.0350, 0.0328), (0.0362, 0.0409), (0.0380, 0.0429),
                                                       (0.0395, 0.0432), (0.0540, 0.0430), (0.0555, 0.0424),
                                                       (0.0575, 0.0402), (0.0590, 0.0340), (0.0605, 0.0325),
                                                       (0.0640, 0.0270), (0.0628, 0.0)], sides=32)
    out.append(Part(v, f, None, "pack", region="wood", tone="cork", **kw))
    for dx, dy in ((-0.012, 0.012), (0.013, 0.001)):
        out.append(ball(cork + v3(dx, dy + 0.006, 0.0640), (0.0068, 0.0068, 0.0030), "pack", "wood", "socket", **kw))

    # red cloth behind it all
    def cloth(u, w):
        half = np.interp(w, (0, 0.18, 0.45, 0.75, 1.0), (0.050, 0.096, 0.126, 0.100, 0.012))
        x = (u - 0.5) * 2 * half
        teeth = 1 - abs(((u * 3) % 1.0) * 2 - 1)
        z = 0.900 - 0.340 * w + 0.030 * abs(2 * u - 1) * w - 0.055 * teeth * max(w - 0.62, 0) / 0.38
        fold = 0.013 * math.sin(u * TAU * 2.5 + 0.6) * (0.3 + w)
        return v3(x, 0.232 + 0.012 * math.sin(math.pi * w) + fold, z)

    v, f, uu, ww = sheet(cloth, 36, 20, 0.0140, lambda p: v3(0, 1, 0))
    out.append(Part(v, f, None, "pack", region="cloth", tone="cloth_back",
                    accent=strokes(lambda p: (p[:, 0] * 3.7 + 0.5, p[:, 2]), 5, 0.018, dark=0.55, light=0.25, seed=71), **kw))
    # big curved cream fangs swinging out of the sleeves
    for s, side in SIDES:
        path = [mirror(p, s) for p in (tuple(FANG[0] + BONE_U * 0.024), (0.070, 0.266, 0.502), (0.060, 0.268, 0.446),
                                       (0.074, 0.270, 0.400), (0.104, 0.272, 0.368))]
        v, f, arc = tube(path, [0.0450, 0.0480, 0.0360, 0.0210, 0.0024], sides=22, n=34)
        out.append(Part(v, f, None, "fang" + side, mesh="Gear", group="fangs", region="bone", tone="bone"))
    return out


# ================================================================ staff
POLE = ((0.012, 0.000, -0.633), (0.024, 0.004, -0.536), (0.006, 0.002, -0.389), (-0.020, 0.000, -0.230),
        (-0.006, 0.000, -0.080), (0.000, 0.000, 0.000), (0.002, 0.000, 0.105), (0.032, 0.004, 0.232),
        (0.050, 0.004, 0.375), (0.036, 0.000, 0.520), (0.009, -0.008, 0.642), (-0.016, -0.024, 0.740))
POLE_RADII = (0.0345, 0.0412, 0.0432, 0.0461, 0.0448, 0.0442, 0.0456, 0.0500, 0.0514, 0.0500, 0.0535, 0.0620)

# the carved square spiral on the end face of the head, in face coordinates (metres)
SPIRAL = [(0.052, -0.030), (0.052, 0.046), (-0.050, 0.046), (-0.050, -0.047), (0.026, -0.047), (0.026, 0.018),
          (-0.022, 0.018), (-0.022, -0.018), (0.000, -0.018)]


def face_frame():
    right = unit(np.cross((0, 0, 1), -HEAD_D))
    if right[0] < 0:
        right = -right
    up = unit(np.cross(HEAD_D, right))
    if up[2] < 0:
        up = -up
    return right, up


HEAD_BLOCK = [(0.082, -0.052), (0.086, 0.040), (0.058, 0.078), (-0.030, 0.086), (-0.078, 0.062), (-0.088, -0.016),
              (-0.060, -0.072), (-0.018, -0.080), (0.000, -0.064), (0.022, -0.080), (0.060, -0.074)]
BAND_N = unit((0.55, 0.12, 0.83))                       # across the diagonal band, in head coordinates
BAND_AT, BAND_HALF = -0.030, 0.021
RIDGE_HALF = 0.0054                                     # half width of the raised square spiral


def staff_head():
    """A knotted stump flaring into a thick rim round a sunk mouth, a square spiral standing in it. The block is
    meshed on a grid along its own axes, so the spiral's walls run along the grid and come out straight."""
    O = STAFF
    C, E = O + HEAD_C, O + HEAD_E
    right, up = face_frame()
    R = np.stack([right, up, HEAD_D], 1)
    half = HEAD_HALF

    def section(q):
        flare = 1.0 + 0.17 * np.clip((q[..., 2] - 0.010) / half, -1, 1)
        return sd_poly(q[..., 0] / flare, q[..., 1] / flare, HEAD_BLOCK)

    def band_weight(q):
        return smoothstep(BAND_HALF + 0.0030, BAND_HALF - 0.0025, np.abs(q @ BAND_N - BAND_AT))

    def chamfered(a, b, k=0.0050):
        return np.maximum(np.maximum(a, b), (a + b + k) * 0.7071)

    def spiral_sd(q):
        """The raised spiral in the mouth's own plane: a chain of straight square bars."""
        x, y = q[..., 0], q[..., 1]
        d = np.full(x.shape, 9.0)
        for (ax_, ay_), (bx_, by_) in zip(SPIRAL[:-1], SPIRAL[1:]):
            dx = np.maximum(np.abs(x - (ax_ + bx_) / 2) - (abs(bx_ - ax_) / 2 + RIDGE_HALF), 0)
            dy = np.maximum(np.abs(y - (ay_ + by_) / 2) - (abs(by_ - ay_) / 2 + RIDGE_HALF), 0)
            inside = np.maximum(np.abs(x - (ax_ + bx_) / 2) - (abs(bx_ - ax_) / 2 + RIDGE_HALF),
                                np.abs(y - (ay_ + by_) / 2) - (abs(by_ - ay_) / 2 + RIDGE_HALF))
            d = np.minimum(d, np.where(inside < 0, inside, np.hypot(dx, dy)))
        return d

    floor_at = half - 0.0150

    def sdf(p):
        q = (p - C) @ R
        c = q[..., 2]
        side = section(q)
        full = round_and(side - 0.003, np.abs(c) - half, 0.012)
        neck = smoothstep(0.0300, 0.0420, c)                                   # the deeper step under the rim
        d = round_and(side + 0.0070 + 0.0040 * neck, np.abs(c) - half, 0.012)
        d = np.minimum(d, chamfered(full, (half - 0.031) - c, 0.0075))                                  # the rim
        slab = np.maximum(np.abs(q @ BAND_N - BAND_AT) - BAND_HALF, c - 0.0300)
        d = np.minimum(d, chamfered(full, slab, 0.0075))                                                # the band
        d = smin(d, sd_capsule(p, O + v3(-0.012, -0.020, 0.708), C - HEAD_D * 0.045, 0.0655, 0.072), 0.014)
        d = smin(d, sd_sphere(p, C + up * 0.074 - HEAD_D * 0.036, 0.040), 0.008)          # knots
        d = smin(d, sd_sphere(p, C - right * 0.066 - HEAD_D * 0.060, 0.030), 0.007)
        d = smin(d, sd_capsule(p, C + right * 0.040 - HEAD_D * 0.030, C + right * 0.104 - HEAD_D * 0.070 + up * 0.012,
                               0.028, 0.016), 0.006)
        # the mouth: sunk inside the rim, sloped walls; the spiral stands up from its floor to just under the lip
        d = smax(d, -np.maximum(side + 0.0215 + (half - c) * 0.30, floor_at - c), 0.0028)
        ridge = np.maximum(spiral_sd(q), np.maximum(c - (half - 0.0050), (floor_at - 0.004) - c))
        return np.minimum(d, ridge)

    # round 5: surface nets, projected back onto the field and relaxed. Dual contouring left a row of stair-step teeth
    # along every diagonal edge of the block (lip, notch, band edge); the field already carries 3 to 12 mm bevels
    v, f = blob_in(sdf, C, R, (-0.140, -0.140, -0.215), (0.140, 0.140, 0.112), 0.0042, sharp=False)
    q = (v - E) @ R
    qc = (v - C) @ R
    side = section(qc)
    mouth = smoothstep(-0.026, -0.016, q[:, 2]) * smoothstep(-0.016, -0.022, side)
    lipface = smoothstep(-0.007, -0.002, q[:, 2]) * smoothstep(-0.023, -0.017, side)
    colr = mix(solid(len(v), col("wood")), col("wood_end"), np.maximum(mouth * smoothstep(-0.0105, -0.0075, q[:, 2]), lipface))

    def carving(p):
        q = (p - E) @ R
        qc = (p - C) @ R
        sunk = smoothstep(-0.0095, -0.0135, q[:, 2]) * smoothstep(-0.030, -0.020, q[:, 2]) * (section(qc) < -0.018)
        # round 5: the dark line along both band edges and the lighter band are gone (blocky patches with straight borders):
        # a smooth value ramp over the block, a crisp break only at the lip, the notch and inside the cup
        return sunk * 0.30, np.zeros(len(p))

    return [Part(v, f, colr, "staff", mesh="Staff", group="staffhead", region="wood", tone="wood", accent=carving)]


def pole_at(z):
    zs = [k[2] for k in POLE]
    return (np.interp(z, zs, [k[0] for k in POLE]), np.interp(z, zs, [k[1] for k in POLE]), z)


def blade_parts():
    """A big curved grey blade-feather hanging under the orb: a sharp ridge with a bevel plane to each edge."""
    c2 = CHARM[2]
    k, kx = BLADE_LEN / 0.380, BLADE_W / 0.1403                # length and breadth are set apart
    def chain(pts, steps=7):
        """Catmull-Rom through the points: the outline's straight facets become one flowing curve."""
        q = np.asarray(pts, float)
        q = np.concatenate([2 * q[:1] - q[1:2], q, 2 * q[-1:] - q[-2:-1]])
        out = []
        for i in range(1, len(q) - 2):
            p0, p1, p2, p3 = q[i - 1:i + 3]
            for t in np.arange(steps) / steps:
                out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                  + (3 * p1 - p0 - 3 * p2 + p3) * t * t * t))
        return out

    # round 4: the left edge is one smooth belly down to the sharp tip; the back edge keeps three shallow notches
    # (rounded at the peaks and the valleys) instead of two sharp zigzag teeth
    left = chain(((-0.014, 0.000), (-0.048, -0.030), (-0.072, -0.100), (-0.070, -0.190), (-0.046, -0.272), (0.000, -0.338),
                  (0.058, -0.380)))
    back = chain(((0.058, -0.380), (0.036, -0.318), (0.024, -0.262), (0.040, -0.232), (0.019, -0.196), (0.046, -0.152),
                  (0.021, -0.116), (0.050, -0.070), (0.038, -0.030), (0.014, 0.000)))
    line = [(x * kx, z * k) for x, z in left + back[:-1]] + [(0.014 * kx, 0.0)]
    spine = [(0.0, -0.004), (-0.012 * kx, -0.110 * k), (-0.016 * kx, -0.210 * k), (0.008 * kx, -0.300 * k),
             (0.052 * kx, -0.372 * k)]

    def bevel(x, z):
        """0 at the edge .. 1 on the ridge, and the distance to the ridge."""
        d2 = sd_poly(x, z, line)
        ds = seg_dist(x, z, spine)
        ds = np.sqrt(ds * ds + 0.0018 ** 2) - 0.0018
        de = np.maximum(-d2, 0.0)
        return d2, de / np.maximum(de + ds, 1e-6), ds

    def sdf(p):
        q = p - c2
        d2, u, ds = bevel(q[..., 0], q[..., 2])
        half = 0.0042 + 0.0145 * u * smoothstep(-0.385 * k, -0.300 * k, q[..., 2]) + 0.0012 * u
        face = np.abs(q[..., 1]) - half
        d = np.maximum(np.maximum(d2, face), (d2 + face + 0.0050) * 0.7071)
        return np.minimum(d, sd_capsule(p, c2 + (0, 0, 0.012), c2 + (-0.004, 0, -0.040), 0.011, 0.009))

    v, f = blob(sdf, tuple(c2 + (-0.11, -0.035, -0.385 * k - 0.03)), tuple(c2 + (0.09, 0.035, 0.03)), 0.0046, sharp=True)

    def paint(p):
        q = p - c2
        d2, u, ds = bevel(q[:, 0], q[:, 2])
        outer = (q[:, 0] < np.interp(q[:, 2] / k, [-0.40, -0.30, -0.20, -0.10, 0.0], [0.05, 0.0, -0.014, -0.012, 0.0]))
        light = np.maximum(smoothstep(-0.0150, -0.0075, d2) * np.where(outer, 1.0, 0.35),
                           smoothstep(0.0058, 0.0018, ds) * 0.28)
        dark = np.where(outer, 0.0, 0.42) * smoothstep(0.004, 0.010, ds)
        return np.clip(dark, 0, 1), light

    out = [Part(v, f, None, "charm.03", mesh="Staff", group="charm", region="feather", tone="blade", accent=paint)]
    # the collar at the root: a flattened ring with bevelled rims
    v, f = lathe_along(c2 + v3(-0.003, 0, -0.044), (0, 0, 1), flat_ring(0.0, 0.030, 0.0300, 0.012), sides=30)
    v[:, 1] = c2[1] + (v[:, 1] - c2[1]) * 0.80
    out.append(Part(v, f, None, "charm.03", mesh="Staff", group="charm", region="leather", tone="leather"))
    return out


def turned_ball(r, half, at_, groove, depth):
    """Lathe profile of a ball (radius r, half height `half`) with a bevelled groove of half width `groove` at
    height at_."""
    def rad(t):
        return r * math.sqrt(max(1.0 - (t / half) ** 2, 0.0))

    def row(t, back=0.0):
        k = max(rad(t) - back, 0.0008)
        return (t, k)

    lo = [row(-half * math.cos(a)) for a in np.linspace(0.0, math.acos(min(max(-(at_ - groove - 0.004) / half, -1), 1)), 13)]
    hi = [row(half * math.cos(a)) for a in np.linspace(math.acos(min(max((at_ + groove + 0.004) / half, -1), 1)), 0.0, 13)]
    mid = [row(at_ - groove - 0.0016, 0.0001), row(at_ - groove, 0.0008), row(at_ - groove * 0.62, depth * 0.82),
           row(at_ - groove * 0.40, depth), row(at_, depth + 0.0003), row(at_ + groove * 0.40, depth),
           row(at_ + groove * 0.62, depth * 0.82), row(at_ + groove, 0.0008), row(at_ + groove + 0.0016, 0.0001)]
    return lo + mid + hi


def leather_bands(a, u, bands, bone, bevel=0.0052, sides=32, **kw):
    """Thick leather straps round the axis u from a: (from, to, radius, inner radius, lean) each."""
    out = []
    for t0, t1, r, r_in, lean in bands:
        mid = a + u * (t0 + t1) / 2
        axis = unit(u + v3(lean[0], lean[1], 0))
        v, f = lathe_along(mid - axis * (t1 - t0) / 2, axis, flat_ring(0.0, t1 - t0, r, r_in, bevel), sides=sides)
        out.append(Part(v, f, None, bone, region="leather", tone="leather", **kw))
    return out


def flat_ring(t0, t1, r, r_in, bevel=0.0036):
    """Lathe profile of a flat band with crisp bevelled rims; the close rows keep its face flat under smooth shading."""
    return [(t0 + 0.0010, r_in), (t0, r - bevel), (t0 + 0.0012, r - 0.0009), (t0 + bevel, r), (t0 + bevel + 0.0015, r),
            ((t0 + t1) / 2, r + 0.0006), (t1 - bevel - 0.0015, r), (t1 - bevel, r), (t1 - 0.0012, r - 0.0009),
            (t1, r - bevel), (t1 - 0.0010, r_in)]


def staff_parts():
    out = []
    O = STAFF
    kw = dict(mesh="Staff", group="staff")

    def at(x, y, z):
        return O + v3(x, y, z)

    zs = [k[2] for k in POLE]

    def grain_arc(p):
        """Distance along the bark to the nearer of two grooves that twist round the pole."""
        h = p[..., 2] - O[2]
        dx = p[..., 0] - O[0] - np.interp(h, zs, [k[0] for k in POLE])
        dy = p[..., 1] - O[1] - np.interp(h, zs, [k[1] for k in POLE])
        angle = np.arctan2(dy, dx)
        r = np.interp(h, zs, POLE_RADII)
        d = np.inf
        for phase, rate in ((-3.45, 2.6), (-1.30, 2.6)):
            turn = np.angle(np.exp(1j * (angle - phase - rate * (h + 0.30))))
            d = np.minimum(d, np.abs(turn) * r)
        return d, h

    def grain(p):
        d, h = grain_arc(p)
        d = np.sqrt(d * d + 0.0018 ** 2) - 0.0018
        return 0.0068 * smoothstep(0.0115, 0.0012, d) * smoothstep(-0.52, -0.47, h) * smoothstep(0.66, 0.60, h)

    def pole(p):
        d = sd_path(p, [at(*k) for k in POLE], POLE_RADII, k=0.012)
        d = smin(d, sd_sphere(p, at(0.052, 0.010, 0.318), 0.030), 0.014)                     # burls
        d = smin(d, sd_sphere(p, at(-0.036, -0.008, -0.235), 0.026), 0.012)
        d = smin(d, sd_sphere(p, at(0.018, 0.018, -0.380), 0.022), 0.010)
        d = d + grain(p)
        return d + 0.0080 * smoothstep(0.022, 0.004, np.abs(p[..., 2] - at(0, 0, -0.535)[2]))   # the waist above the knob

    v, f = blob(pole, tuple(O + (-0.12, -0.11, -0.690)), tuple(O + (0.13, 0.06, 0.76)), 0.0060, sharp=True)
    v[:, 2] = np.maximum(v[:, 2], O[2] - STAFF_LOW)

    def bark(p):
        d, h = grain_arc(p)
        g = smoothstep(-0.52, -0.47, h) * smoothstep(0.66, 0.60, h)
        return smoothstep(0.0080, 0.0026, d) * g * 0.75, smoothstep(0.0165, 0.0112, d) * smoothstep(0.0075, 0.0112, d) * g * 0.35

    out.append(Part(v, f, None, "staff", region="wood", tone="wood", accent=bark, **kw))
    # the knob at the foot: a squat ball with a groove round its middle, turned rather than carved so it stays clean
    v, f = lathe_along(at(0.016, 0.000, -0.6005), (0, 0, 1), turned_ball(0.0462, 0.0535, 0.0, 0.0075, 0.0045), sides=36)
    out.append(Part(v, f, None, "staff", region="wood", tone="wood", **kw))
    out += staff_head()

    # flat red wraps in stacks: each turn overlaps its neighbour, steps in or out and leans its own way
    def wrap(z0, z1, extra, tilt=(0.0, 0.0)):
        a = at(*pole_at(z0))
        d = at(*pole_at(z1)) - a
        L = np.linalg.norm(d)
        r = float(np.interp((z0 + z1) / 2, zs, POLE_RADII))
        v, f = lathe_along(a, unit(d) + v3(tilt[0], tilt[1], 0), flat_ring(0.0, L, r + extra, r - 0.008), sides=30)
        return Part(v, f, None, "staff", region="leather", tone="leather", **kw)

    stacks = (((0.508, 0.538, 0.0150, (0.12, 0.03)), (0.531, 0.560, 0.0105, (-0.04, -0.08)),
               (0.553, 0.584, 0.0175, (0.06, 0.09)), (0.577, 0.606, 0.0130, (-0.11, -0.02)),
               (0.599, 0.630, 0.0190, (-0.02, 0.07))),
              ((0.102, 0.130, 0.0150, (0.09, -0.04)), (0.123, 0.152, 0.0105, (-0.06, 0.08)),
               (0.145, 0.175, 0.0145, (0.02, -0.09)), (0.168, 0.197, 0.0095, (-0.10, 0.02))),
              ((-0.210, -0.181, 0.0100, (0.08, 0.05)), (-0.188, -0.158, 0.0140, (-0.09, -0.03)),
               (-0.165, -0.135, 0.0100, (0.03, 0.09)), (-0.142, -0.108, 0.0145, (-0.07, -0.06))),
              ((-0.448, -0.421, 0.0125, (-0.11, 0.02)), (-0.427, -0.399, 0.0085, (0.05, -0.08)),
               (-0.405, -0.376, 0.0120, (0.08, 0.07)), (-0.383, -0.352, 0.0090, (-0.05, 0.04))))
    for stack in stacks:                       # turns of one strap: a continuous cuff, shallow channels between them
        low, high = stack[0][0] + 0.006, stack[-1][1] - 0.006
        base = max(min(k[2] for k in stack), 0.0100)
        out.append(wrap(low, high, base))
        for z0, z1, extra, tilt in stack:
            out.append(wrap(z0, z1, base + 0.0022 + 0.30 * max(extra - base, 0.0), (tilt[0] * 0.55, tilt[1] * 0.55)))
    # the stub that carries the cord
    peg = at(*PEG)
    out.append(tpart([at(-0.060, -0.040, 0.787), at(-0.128, -0.056, 0.782), peg + v3(-0.012, 0, 0.004)],
                     [0.024, 0.018, 0.012], "staff", "wood", "wood", sides=14, n=16, mesh="Staff", group="peg"))
    c0, c1, c2, c3 = CHARM
    ckw = dict(mesh="Staff", group="charm")
    out += braid([c0 + v3(0, 0, 0.008), (c0 + c1) / 2 + v3(0.003, 0, 0), c1 + v3(0, 0, -0.012)], 0.0118, "charm.01",
                 turns=13.0, sides=10, strands=2, gap=0.52, **ckw)
    out.append(ball(c1 + v3(0, 0, 0.006), (0.0215, 0.0215, 0.0165), "charm.02", "leather", "leather", **ckw))
    orb = c0 - v3(0, 0, ORB_DROP)

    v, f = lathe_along(orb, (0, 0, 1), turned_ball(ORB_R, ORB_R, -0.006, 0.0070, 0.0050), sides=48)

    def gleam(p):
        q = p - orb
        return np.zeros(len(p)), smoothstep(0.044, 0.008, np.linalg.norm(q - v3(-0.030, -0.065, 0.052), axis=1)) * 0.9

    out.append(Part(v, f, None, "charm.02", region="metal", tone="gold", accent=gleam, glow=0.06, **ckw))
    # a collar above and below the orb
    for z0, way, r in ((ORB_R - 0.0105, 1, 0.0365), (ORB_R - 0.0065, -1, 0.0315)):
        v, f = lathe_along(orb + v3(0, 0, way * z0), (0, 0, way), flat_ring(0.0, 0.0175, r, 0.008), sides=30)
        out.append(Part(v, f, None, "charm.02", region="metal", tone="gold", **ckw))
    out.append(ball(c2 + v3(0, 0, 0.004), (0.0170, 0.0170, 0.0150), "charm.03", "leather", "leather", **ckw))
    out += blade_parts()
    return out


_CACHE = []


# ================================================================ colour ramps over whole masses
def mass_ramps(parts_):
    """The painted gradients, one per broad mass instead of one per small piece: a flame goes from a dark red root to
    orange tips, a bone from pale knob to a sleeve-shadowed end, an arm from the shoulder to a cold blue hand, the
    poncho from the neck to a dark hem. Each rule: (group, region) -> (ramp over the points, shadow k, light k)."""
    def span(lo, hi):
        return lambda v: (v[:, 2] - lo) / (hi - lo)

    def along(a, b):
        a, b = np.asarray(a, float), np.asarray(b, float)
        u = (b - a) / np.linalg.norm(b - a)
        return lambda v: ((v - a) @ u) / np.linalg.norm(b - a)

    reach = {}                                       # the z range of every collision group: its parts share one ramp
    for p in parts_:
        lo, hi = reach.get(p.group, (9.0, -9.0))
        reach[p.group] = (min(lo, float(p.v[:, 2].min())), max(hi, float(p.v[:, 2].max())))
    for p in parts_:
        g, r = p.group, p.region
        zlo, zhi = float(p.v[:, 2].min()), float(p.v[:, 2].max())
        glo, ghi = reach[g]
        local = span(glo, ghi)
        rule = None
        if g == "crest" and r == "hair":
            rule = (span(0.985, 1.245), 0.92, 0.85)
        elif g == "beard":
            rule = (lambda v: 1.0 - (v[:, 2] - 0.50) / 0.27, 0.72, 0.50)
        elif g == "pack" and r == "bone" and (zhi - zlo) > 0.40:                  # the two big bones
            s = 1 if p.v[:, 0].mean() > 0 else -1
            rule = (along(mirror(BONE_LOW, s) + BONE_U * 0.05, mirror(BONE_TOP, s) - BONE_U * 0.02), 0.95, 0.70)
        elif g == "fangs":
            rule = (lambda v, a=zlo, b=zhi: 1.0 - (v[:, 2] - a) / (b - a), 0.75, 0.55)
        elif g == "tusks":
            rule = (local, 0.80, 0.55)
        elif g in ("armL", "armR") and r == "skin":
            s = 1 if p.v[:, 0].mean() > 0 else -1
            f = along(mirror(SH, s), mirror(WR, s))
            rule = (lambda v, f=f: 1.0 - np.clip(f(v), 0, 1.0) ** 1.10, 1.0, 0.40)
        elif g in ("handL", "handR") and r == "skin":
            rule = (lambda v, a=glo, b=ghi: 0.26 + 0.24 * (v[:, 2] - a) / (b - a), 1.0, 0.30)     # round 5: lighter planes, so the dark knuckles and tips show
        elif g in ("legL", "legR") and r == "skin":
            s = 1 if p.v[:, 0].mean() > 0 else -1
            f = along(mirror(HIP, s), mirror(ANK, s))
            rule = (lambda v, f=f: 1.0 - np.clip(f(v), 0, 1.0) ** 1.10, 1.0, 0.40)
        elif g in ("footL", "footR") and r == "skin":
            rule = (lambda v, a=glo, b=ghi: 0.00 + 0.18 * (v[:, 2] - a) / (b - a), 1.0, 0.30)
        elif g in ("pantL", "pantR") and r == "cloth":
            rule = (local, 0.75, 0.45)
        elif g == "shawl" and p.tone == "poncho":
            rule = (span(0.45, 0.74), 0.78, 0.50)
        elif g == "staff" and r == "wood" and (zhi - zlo) > 0.80:                 # the long pole: one ramp up the wood
            rule = (lambda v, a=zlo, b=zhi: 0.10 + 0.90 * smoothstep(0.0, 0.72, (v[:, 2] - a) / (b - a))
                    * (1 - 0.78 * smoothstep(0.74, 0.93, (v[:, 2] - a) / (b - a))), 0.95, 0.80)
        elif g == "staffhead":                                                    # the same wood and the same ramp as the shaft: it starts at the value the shaft has where it enters the head (0.30; round 5: the shaft's own ramp now falls to it by z 1.26, where the stump enters the block, instead of ending inside the head at 0.30)
            rule = (lambda v, f=local: 0.30 + 0.32 * np.clip(f(v), 0, 1), 0.95, 0.80)
        if rule:
            p.ramp = rule
    return parts_


def parts():
    if not _CACHE:
        out = torso_parts() + head_parts() + brow_parts() + tusk_parts() + ear_parts()
        for s, side in SIDES:
            out += limb(side, s)
        out += left_hand() + right_hand()
        for s, side in SIDES:
            out += leg(side, s)
        out += eye_set()
        out += hair_parts() + beard_parts()
        out += poncho_parts()
        out += flap_parts(("loinF.01", "loinF.02"), LOINF, (0.066, 0.058, 0.048, 0.016), 0.000, "poncho", True, 91)
        out += flap_parts(("loinB.01", "loinB.02"), LOINB, (0.078, 0.072, 0.060, 0.018), 0.000, "cloth_back", False, 93)
        out += pelvis_parts() + belt_parts() + pack_parts() + staff_parts()
        _CACHE.extend(mass_ramps(out))
    return list(_CACHE)
