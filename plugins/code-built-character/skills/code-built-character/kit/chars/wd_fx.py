"""The Witch Doctor's own effects: ground sigil, orbiting wisps, rising healing motes, a spirit-skull
projectile, the thrown potion bottle and the healing ward. Same rules as lib/fx.py: meshes on their own
bones, animated inside every take, no particle systems and no shader animation.
"""
import math

import numpy as np

import fx as F
from core import (Part, TAU, blob, ellipsoid, euler, frame_of, lathe, mix, noise, rock, rx, ry, rz, sd_ellipsoid,
                  sd_sphere, smin, smoothstep, solid, superbox, tube)

import wd_model as M

P = M.P


# ================================================================ pictures
def tex_orb(col, core, n=64):
    u, v = F._grid(n)
    r = np.hypot(u * 2 - 1, v * 2 - 1)
    a = np.clip(smoothstep(1.0, 0.18, r) * 0.75 + smoothstep(0.42, 0.10, r), 0, 1)
    k = smoothstep(0.42, 0.06, r)[..., None]
    return F._rgba(np.asarray(col)[None, None] * (1 - k) + np.asarray(core)[None, None] * k, a)


def tex_plus(col, core, n=64):
    u, v = F._grid(n)
    x, y = u * 2 - 1, v * 2 - 1
    d = np.minimum(np.maximum(np.abs(x) - 0.17, np.abs(y) - 0.60), np.maximum(np.abs(x) - 0.60, np.abs(y) - 0.17))
    a = np.clip(smoothstep(0.05, -0.05, d) + 0.45 * smoothstep(0.55, 0.0, d) * smoothstep(1.0, 0.45, np.hypot(x, y)), 0, 1)
    k = smoothstep(0.0, -0.12, d)[..., None]
    return F._rgba(np.asarray(col)[None, None] * (1 - k) + np.asarray(core)[None, None] * k, a)


def tex_ghost(col, core, n=64):
    """u < 0.5 is the spirit body (dim, brighter towards the top, v); u > 0.5 burns: eyes, nose and mouth."""
    u, v = F._grid(n)
    eyes = smoothstep(0.46, 0.58, u)
    a = (0.24 + 0.38 * smoothstep(0.1, 0.95, v)) * (1 - eyes) + eyes
    k = smoothstep(0.52, 0.95, v)[..., None]
    streak = (0.86 + 0.14 * F._vnoise(u * 3, v * 2, 7, 17))[..., None]
    body = (np.asarray(col)[None, None] * (1 - k) + np.asarray(core)[None, None] * k) * streak
    hot = np.asarray(core)[None, None] * 0.45 + 0.55
    return F._rgba(body * (1 - eyes[..., None]) + hot * eyes[..., None], a)


def tex_sigil(col, core, n=512):
    """A ritual circle of our own: two rings, nine inward fangs, three angular arms turning round an eye."""
    u, v = F._grid(n)
    x, y = u * 2 - 1, v * 2 - 1
    r = np.hypot(x, y)
    ang = np.arctan2(y, x)
    d = np.abs(r - 0.915) - 0.021
    d = np.minimum(d, np.abs(r - 0.815) - 0.008)
    d = np.minimum(d, np.abs(r - 0.535) - 0.012)
    k = 9
    local = ((ang / TAU * k) % 1.0 - 0.5) * TAU / k * np.maximum(r, 0.2)
    fang = np.maximum(np.abs(local) - (r - 0.615) * 0.36, np.maximum(0.615 - r, r - 0.800))
    d = np.minimum(d, fang)
    tick = (((ang / TAU * k) % 1.0) * 5.0) % 1.0
    runes = np.maximum(np.abs(tick - 0.5) / 5 * TAU / k * r - 0.007 - 0.006 * (np.sin(np.floor((ang / TAU * k) * 5) * 7.3) > 0),
                       np.maximum(0.838 - r, r - 0.882 - 0.012 * np.sin(np.floor((ang / TAU * k) * 5) * 3.1)))
    d = np.minimum(d, runes)
    for i in range(3):
        a0 = TAU * i / 3 + 0.35
        pts = [(0.22, a0), (0.40, a0), (0.40, a0 + 0.95), (0.29, a0 + 0.95), (0.29, a0 + 0.42)]
        pts = [np.array((rr * math.cos(t), rr * math.sin(t))) for rr, t in pts]
        for p0, p1 in zip(pts[:-1], pts[1:]):
            d = np.minimum(d, F._seg(x, y, p0, p1, 0.019))
        tip = np.array((0.50 * math.cos(a0 + 1.55), 0.50 * math.sin(a0 + 1.55)))
        d = np.minimum(d, np.hypot(x - tip[0], y - tip[1]) - 0.030)
    lens = np.maximum(np.hypot(x, y - 0.115) - 0.175, np.hypot(x, y + 0.115) - 0.175)
    d = np.minimum(d, np.abs(lens) - 0.012)
    d = np.minimum(d, np.maximum(np.abs(x) * 2.4 + np.abs(y) * 1.25 - 0.115, -1.0) * 0.5)
    line = smoothstep(0.012, -0.004, d)
    glow = smoothstep(0.075, 0.0, d) * 0.42
    fill = smoothstep(0.93, 0.50, r) * smoothstep(0.05, 0.55, r) * 0.10
    a = np.clip(line * 0.95 + glow + fill, 0, 1) * smoothstep(1.0, 0.96, r)
    kk = smoothstep(0.004, -0.010, d)[..., None]
    return F._rgba(np.asarray(col)[None, None] * (1 - kk) + np.asarray(core)[None, None] * kk, a)


# ================================================================ pictures that move
class Sigil(F.Effect):
    """The ground circle: stamps down with an overshoot, turns slowly, breathes, folds away."""
    blend = "additive"

    def __init__(self, name, count, col, core, size=0.5, strength=1.25):
        super().__init__(name, count)
        self.col, self.core, self.size, self.strength = col, core, size, strength

    def texture(self):
        return tex_sigil(self.col, self.core)

    def parts(self):
        out = []
        for i, b in enumerate(self.bones):
            v, f, uv = F.card((0, 0, 0.0085 + 0.0009 * i), (self.size, 0, 0), (0, self.size, 0))
            out.append(self.part(b, v, f, uv))
        return out

    def spawn(self, clip, poses, fps, t0, kw, index):
        at = self.anchor(poses, fps, t0, kw["at"]).copy()
        at[2] = 0.0
        life, size = kw.get("life", 1.4), kw.get("size", 1.0)
        spin, turn = kw.get("spin", 40.0), kw.get("turn", index * 71.0)

        def fn(age):
            u = age / life
            born = min(age / 0.16, 1.0)
            k = size * (1.16 * (1 - (1 - born) ** 3) - 0.16 * F.smoothstep(0.55, 1.0, born))
            k *= 1.0 + 0.035 * math.sin(TAU * 2.4 * age) * born
            k *= 1.0 - float(smoothstep(0.76, 1.0, u))
            return at, (max(k, F.HIDDEN), max(k, F.HIDDEN), 1.0), rz(turn + spin * age)
        return [(life, 0.0, fn)]


class _Cards(F.Effect):
    """Crossed little cards carrying one soft picture."""
    blend = "additive"

    def __init__(self, name, count, texture_fn, size=0.05, strength=2.0, flat=True):
        super().__init__(name, count)
        self.texture_fn, self.size, self.strength, self.flat = texture_fn, size, strength, flat

    def texture(self):
        return self.texture_fn()

    def parts(self):
        out = []
        axes = [((1, 0, 0), (0, 0, 1)), ((0, 1, 0), (0, 0, 1))] + ([((1, 0, 0), (0, 1, 0))] if self.flat else [])
        for b in self.bones:
            for u, v in axes:
                vv, f, uv = F.card((0, 0, 0), np.array(u) * self.size, np.array(v) * self.size)
                out.append(self.part(b, vv, f, uv))
        return out


class Orbit(_Cards):
    """Wisps circling a moving point. In a loop, cue the whole clip: whole turns close the seam."""

    def spawn(self, clip, poses, fps, t0, kw, index):
        at = kw["at"]
        life, n = kw.get("life", clip.dur), kw.get("n", 3)
        radius, rise = kw.get("radius", 0.16), kw.get("rise", 0.07)
        turns, size = kw.get("turns", 2), kw.get("size", 1.0)
        out = []
        for i in range(n):
            def fn(age, i=i):
                t = t0 + age
                if clip.loop:
                    t %= clip.dur
                c = self.anchor(poses, fps, t, at)
                u = age / life
                ph = TAU * (i / n + turns * u)
                r = radius * (1.0 + 0.22 * math.sin(TAU * (2 * u + i / n)))
                p = c + np.array((r * math.cos(ph), r * math.sin(ph), rise * math.sin(TAU * (3 * u + i / n))))
                k = size * (0.80 + 0.20 * math.sin(TAU * (5 * u + i * 0.37)))
                if not clip.loop:
                    k *= min(age / 0.14, 1.0) * min(max(life - age, 0.0) / 0.14, 1.0)
                return p, max(k, F.HIDDEN), rz(math.degrees(ph))
            out.append((life, 0.0, fn))
        return out


class Helix(_Cards):
    """Healing motes: born around a spot, spiral upwards, shrink away."""

    def spawn(self, clip, poses, fps, t0, kw, index):
        at = self.anchor(poses, fps, t0, kw["at"])
        n, radius = kw.get("n", 8), kw.get("radius", 0.3)
        life, rise = kw.get("life", 1.2), kw.get("rise", 0.7)
        turns, size = kw.get("turns", 0.8), kw.get("size", 1.0)
        rng = np.random.default_rng(300 + index * 19)
        out = []
        for i in range(n):
            lf = life * rng.uniform(0.45, 0.62)
            delay = (i / max(n - 1, 1)) * (life - lf)
            ph = TAU * (i * 0.618034 % 1.0)
            rr = radius * rng.uniform(0.40, 1.0)
            h = rise * rng.uniform(0.65, 1.15)
            sz = size * rng.uniform(0.7, 1.25)

            def fn(age, lf=lf, ph=ph, rr=rr, h=h, sz=sz):
                u = age / lf
                a = ph + TAU * turns * u
                r = rr * (1.0 - 0.38 * u)
                p = at + np.array((r * math.cos(a), r * math.sin(a), 0.035 + h * (0.55 * u + 0.45 * u * u)))
                return p, max(sz * F.pop(age, lf, 0.22, 0.55), F.HIDDEN), euler(0, 14 * math.sin(a * 2), 0)
            out.append((lf, delay, fn))
        return out


def _look(d):
    """Rotation that turns a model facing -Y to face along d, keeping it upright."""
    d = d / max(np.linalg.norm(d), 1e-9)
    up = np.array((0.0, 0.0, 1.0)) if abs(d[2]) < 0.93 else np.array((0.0, 1.0, 0.0))
    up = up - d * (up @ d)
    up /= np.linalg.norm(up)
    return np.stack([np.cross(-d, up), -d, up], 1)


class Ghost(F.Effect):
    """A little spirit skull that flies from a to b, stretching with its speed and dragging a tail."""
    blend = "additive"

    def __init__(self, name, count, col, core, tail=6, strength=1.9):
        self.name, self.count, self.tail = name, count, tail
        self.col, self.core, self.strength = col, core, strength
        self.bones = []
        for g in range(count):
            self.bones += ["Fx%s%dH" % (name, g + 1)] + ["Fx%s%dT%d" % (name, g + 1, j + 1) for j in range(tail)]

    def texture(self):
        return tex_ghost(self.col, self.core)

    def parts(self):
        def sdf(p):
            d = sd_ellipsoid(p, (0, 0.004, 0.016), (0.058, 0.064, 0.052))
            d = smin(d, sd_ellipsoid(p, (0, -0.020, -0.036), (0.034, 0.034, 0.022)), 0.022)
            d = smin(d, sd_ellipsoid(p, (0, 0.062, 0.020), (0.026, 0.055, 0.024)), 0.030)
            for s in (1, -1):
                d = np.maximum(d, -sd_sphere(p, (s * 0.024, -0.062, 0.012), 0.021))
            return np.maximum(d, -sd_sphere(p, (0, -0.066, -0.016), 0.0085))

        v, f = blob(sdf, (-0.075, -0.085, -0.075), (0.075, 0.135, 0.085), 0.0075, iters=3)
        hole = np.zeros(len(v), bool)
        for s in (1, -1):
            hole |= np.linalg.norm(v - np.array((s * 0.024, -0.050, 0.012)), axis=1) < 0.021
        hole |= np.linalg.norm(v - np.array((0, -0.060, -0.016)), axis=1) < 0.0095
        hole |= (np.abs(v[:, 2] + 0.030) < 0.0045) & (v[:, 1] < -0.030)
        height = np.clip((v[:, 2] + 0.07) / 0.14, 0.03, 0.97)
        uv = np.stack([np.where(hole, 0.82, 0.22), height], 1)
        out = []
        for g in range(self.count):
            bones = self.bones[g * (self.tail + 1):(g + 1) * (self.tail + 1)]
            out.append(Part(v, f, np.ones(3), bones[0], mesh=self.name, group="fx", uv=uv))
            for j, b in enumerate(bones[1:]):
                vv, ff = ellipsoid((0, 0, 0), (0.036, 0.050, 0.036), 10, 8)
                tuv = np.stack([np.full(len(vv), 0.22), np.clip(0.35 + vv[:, 2] * 6 - j * 0.03, 0.03, 0.97)], 1)
                out.append(Part(vv, ff, np.ones(3), b, mesh=self.name, group="fx", uv=tuv))
        return out

    def key(self, clip, poses, fps):
        """cue(t, a=anchor, b=point, life, size, arc, wobble, lag, face=fixed direction the skull looks)"""
        for p in poses:
            for b in self.bones:
                self.hide(p, b)
        cues = sorted([(t, kw) for n, t, kw in clip.fx if n == self.name], key=lambda c: c[0])
        used = [[] for _ in range(self.count)]
        for t0, kw in cues:
            life, lag = kw.get("life", 0.5), kw.get("lag", 0.035)
            span = life + lag * self.tail
            slot = next((s for s in range(self.count)
                         if all(not F._overlap((t0, t0 + span), u, clip) for u in used[s])), None)
            assert slot is not None, "%s/%s: no free ghost at %.2f" % (clip.name, self.name, t0)
            used[slot].append((t0, t0 + span))
            assert clip.loop or t0 + span <= clip.dur + 1e-6, "%s/%s: ghost outlives the clip" % (clip.name, self.name)
            A = self.anchor(poses, fps, t0, kw["a"])
            B = np.asarray(kw["b"], float)
            arc, wob, size = kw.get("arc", 0.0), kw.get("wobble", 0.05), kw.get("size", 1.0)
            fwd = (B - A) / max(np.linalg.norm(B - A), 1e-9)
            side = np.cross(fwd, (0, 0, 1) if abs(fwd[2]) < 0.9 else (1, 0, 0))
            side /= np.linalg.norm(side)
            lift = np.cross(side, fwd)

            def path(u):
                u = min(max(u, 0.0), 1.0)
                s = u ** 1.12
                p = A + (B - A) * s + np.array((0, 0, arc * 4 * u * (1 - u)))
                env = math.sin(math.pi * u)
                return p + side * wob * env * math.sin(TAU * 1.6 * u) + lift * wob * 0.5 * env * math.sin(TAU * 2.3 * u + 1.0)

            bones = self.bones[slot * (self.tail + 1):(slot + 1) * (self.tail + 1)]
            for f, pose in enumerate(poses):
                age = f / fps - t0
                if clip.loop:
                    age %= clip.dur
                if not -1e-6 <= age <= span:
                    continue
                age = max(age, 0.0)
                if age <= life:
                    u = age / life
                    vel = (path(u + 0.03) - path(u - 0.03)) / (0.06 * life)
                    k = size * min(age / 0.07 + 0.25, 1.0) * (1.0 - float(smoothstep(0.93, 1.0, u)))
                    st = 1.0 + 0.30 * min(np.linalg.norm(vel) / 4.0, 1.0)
                    look = _look(np.asarray(kw["face"], float)) if "face" in kw else _look(vel)
                    self.place(pose, bones[0], path(u), (k / math.sqrt(st), k * st, k / math.sqrt(st)) if "face" not in kw else k,
                               look)
                for j, b in enumerate(bones[1:]):
                    a = age - (j + 1) * lag
                    if a < 0:
                        continue
                    k = size * (1.0 - (j + 1) / (self.tail + 1.4)) * min(a / 0.06, 1.0)
                    k *= 1.0 - float(smoothstep(life, span, age))
                    if k <= 0.01:
                        continue
                    u = min(a / life, 1.0)
                    flick = np.array((math.sin(31 * a + j), 0, math.cos(27 * a + 2 * j))) * 0.012 * j / self.tail
                    vel = path(u + 0.03) - path(u - 0.03)
                    self.place(pose, b, path(u) + flick, (k, k * 1.25, k), _look(vel))


# ================================================================ solid things that exist only for a moment
def _solid(v, f, c, name, bone, region, **kw):
    return Part(v, f, c, bone, mesh=name, group="fx", region=region, **kw)


class Bottle(F.Effect):
    """The thrown potion: appears in the hand, follows it, is let go, tumbles in an arc, is gone."""
    blend = "solid"

    def texture(self):
        return None

    def parts(self):
        out = []
        for b in self.bones:
            for p in M.flask((0, 0, 0), 1.15, b):
                p.mesh, p.group = self.name, "fx"
                out.append(p)
        return out

    def key(self, clip, poses, fps):
        """cue(t, hold=(bone, point), release=seconds, end=seconds, target=point, apex, spin)"""
        for p in poses:
            for b in self.bones:
                self.hide(p, b)
        for n, t0, kw in clip.fx:
            if n != self.name:
                continue
            bone, point = kw["hold"]
            rel, end = kw["release"], kw["end"]
            fr = min(int(round(rel * fps)), len(poses) - 1)
            start = poses[fr].point(bone, point)
            R0 = poses[fr].D(bone)[:3, :3].copy()
            target = np.asarray(kw["target"], float)
            apex, spin = kw.get("apex", 0.5), kw.get("spin", 2.0)
            for f, pose in enumerate(poses):
                t = f / fps
                if t0 - 1e-6 <= t < rel - 1e-6:
                    k = min((t - t0) / 0.12 + 0.15, 1.0)
                    self.place(pose, self.bones[0], pose.point(bone, point), k, pose.D(bone)[:3, :3].copy())
                elif rel - 1e-6 <= t < end - 1e-6:
                    u = (t - rel) / (end - rel)
                    p = start + (target - start) * u + np.array((0, 0, apex * 4 * u * (1 - u)))
                    st = 1.0 + 0.14 * abs(1 - 2 * u)
                    self.place(pose, self.bones[0], p, (1 / math.sqrt(st), 1 / math.sqrt(st), st), rx(-spin * 360 * u) @ R0)


def ward_parts(name, b):
    """The healing ward: a squat carved post on a ring of stones, bone arms, feathers and a green crystal."""
    out = []
    for i in range(6):
        a = TAU * i / 6 + 0.3
        v, f = rock((0.082 * math.cos(a), 0.082 * math.sin(a), 0.022), (0.036, 0.033, 0.027), 400 + i, 9, 7)
        col = mix(np.array((0.19, 0.21, 0.24)), np.array((0.33, 0.35, 0.36)), smoothstep(0.35, 0.7, noise(v, 30, i)))
        out.append(_solid(v, f, col, name, b, "stone"))
    v, f, arc = tube([(0, 0, 0.0), (0.006, 0.002, 0.10), (-0.006, 0, 0.22), (0.002, 0, 0.40)], [0.052, 0.040, 0.043, 0.036],
                     sides=16, n=30)
    out.append(_solid(v, f, M.wood_paint(v, 201), name, b, "wood"))
    v, f = superbox((0, -0.012, 0.250), (0.074, 0.046, 0.088), e=0.30, nu=36, nv=26)
    v[:, 0] *= 1.0 + 0.20 * (v[:, 2] - 0.250) / 0.088
    col = M.wood_paint(v, 203)
    col = mix(col, P["leather"], smoothstep(0.288, 0.296, v[:, 2]) * smoothstep(-0.030, -0.045, v[:, 1]) * 0.9)
    out.append(_solid(v, f, col, name, b, "wood"))
    for s in (1, -1):
        v, f = superbox((s * 0.031, -0.060, 0.270), (0.021, 0.008, 0.011), e=0.4, nu=14, nv=10, R=ry(s * -22))
        out.append(_solid(v, f, P["glyph"], name, b, "stone", glow=1.0))
        v, f, arc = tube([(s * 0.056, -0.050, 0.200), (s * 0.078, -0.072, 0.176), (s * 0.070, -0.070, 0.226)],
                         [0.012, 0.008, 0.001], sides=10, n=12)
        out.append(_solid(v, f, M.bone_paint(v, 205), name, b, "bone"))
    zig = [(-0.040, 0.208), (-0.022, 0.188), (-0.004, 0.208), (0.016, 0.188), (0.040, 0.208)]
    v, f, arc = tube([(x, -0.062, z) for x, z in zig], [0.0068] * 5, sides=8, n=34)
    out.append(_solid(v, f, P["glyph"], name, b, "stone", glow=0.9))
    v, f, arc = tube([(-0.150, 0, 0.352), (-0.05, 0, 0.372), (0.05, 0, 0.372), (0.150, 0, 0.352)],
                     [0.019, 0.015, 0.015, 0.019], sides=12, n=24)
    out.append(_solid(v, f, M.bone_paint(v, 207), name, b, "bone"))
    for s in (1, -1):
        for e in (1, -1):
            v, f = ellipsoid((s * 0.158, 0, 0.350 + e * 0.015), (0.021, 0.021, 0.021), 12, 9)
            out.append(_solid(v, f, M.bone_paint(v, 209), name, b, "bone"))
        top = np.array((s * 0.112, -0.012, 0.348))
        end = top + np.array((s * 0.030, -0.006, -0.145))
        v, f, arc = tube([top, (top + end) / 2 + np.array((s * 0.012, -0.004, 0)), end], [0.005, 0.027, 0.001], sides=12, n=16,
                         up=(0, 1, 0), flatten=0.2)
        col = mix(P["slate"], P["potion"], smoothstep(0.62, 0.74, arc / arc.max()))
        out.append(_solid(v, f, col, name, b, "feather"))
    for z in (0.135, 0.160):
        pts = M.loop_pts((0, 0, z), (0.046, 0.046), n=24)
        v, f, arc = tube(pts, [0.010] * 24, sides=8, n=60, cap=False)
        out.append(_solid(v, f, M.leather_paint(v, 211), name, b, "leather"))
    v, f, k = lathe([(0.001, 0.392), (0.036, 0.416), (0.052, 0.466), (0.030, 0.526), (0.001, 0.578)], 6)
    z = v[:, 2]
    col = mix(P["gem"], P["glyph"], smoothstep(0.42, 0.54, z))
    out.append(_solid(v, f, col, name, b, "glass", glow=0.85, flat=True))
    for s in (1, -1):
        v, f, arc = tube([(s * 0.020, 0, 0.388), (s * 0.062, 0, 0.430), (s * 0.055, 0, 0.492)], [0.012, 0.008, 0.001], sides=9,
                         n=12)
        out.append(_solid(v, f, M.bone_paint(v, 213), name, b, "bone"))
    return out


class Ward(F.Effect):
    """Sprouts out of the ground with a big stretch, jiggles into place, then sinks back."""
    blend = "solid"

    def texture(self):
        return None

    def parts(self):
        out = []
        for b in self.bones:
            out += ward_parts(self.name, b)
        return out

    def spawn(self, clip, poses, fps, t0, kw, index):
        at = self.anchor(poses, fps, t0, kw["at"]).copy()
        at[2] = 0.0
        life, size = kw.get("life", 1.5), kw.get("size", 1.0)

        def fn(age):
            if age < 0.15:
                k = age / 0.15
                tall, wide = 1.34 * (1 - (1 - k) ** 2), 0.45 + 0.40 * k
            else:
                d = age - 0.15
                tall = 1.0 + 0.34 * math.exp(-6.5 * d) * math.cos(21 * d)
                wide = 1.0 / math.sqrt(max(tall, 0.3))
            left = life - age
            if left < 0.30:
                k = max(left, 0.0) / 0.30
                tall *= k * k * (3 - 2 * k) + 0.18 * math.sin(math.pi * (1 - k))
                wide *= 0.25 + 0.75 * k
            sway = 5.0 * math.sin(9.0 * age) * math.exp(-2.2 * age)
            return at, (size * max(wide, F.HIDDEN), size * max(wide, F.HIDDEN), size * max(tall, F.HIDDEN)), euler(0, sway, 18)
        return [(life, 0.0, fn)]
