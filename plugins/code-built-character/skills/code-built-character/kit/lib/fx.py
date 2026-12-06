"""Effects carried by the characters: meshes on their own root bones, animated inside every take.

No particle systems or shader animation (neither survives an FBX into the game). Opacity cannot be
animated through bones, so everything dies by GEOMETRY: puffs and sparks shrink away, rings have an
inner and an outer bone and thin out to nothing as the inner edge catches the outer one.

An effect only shows where a clip cues it:  clip.cue("Dust", t, at=..., ...)
"""
import math

import numpy as np

from core import (Part, TAU, axis_angle, disc, euler, frame_of, noise, rock, rz, smoothstep, srgb, to_srgb)
from rig import Bone

HIDDEN = 1e-4


# ================================================================ textures (sRGB, straight alpha)
def _grid(n):
    y, x = np.mgrid[0:n, 0:n]
    return (x + 0.5) / n, (y + 0.5) / n


def _rgba(col, a):
    out = np.zeros(a.shape + (4,))
    out[..., :3] = col
    out[..., 3] = np.clip(a, 0, 1)
    return out


def _vnoise(u, v, scale, seed):
    p = np.stack([u.ravel(), v.ravel(), np.zeros(u.size)], 1)
    return noise(p, scale, seed).reshape(u.shape)


def tex_puff(col, shade, n=128, seed=3):
    u, v = _grid(n)
    x, y = u * 2 - 1, v * 2 - 1
    wob = (_vnoise(u, v, 5, seed) - 0.5) * 0.35 + (_vnoise(u, v, 11, seed + 1) - 0.5) * 0.16
    r = np.hypot(x, y) + wob
    a = smoothstep(0.94, 0.40, r) * 0.86
    lit = smoothstep(-0.5, 0.6, y + wob)                     # v grows upward: lit from above
    c = np.asarray(shade)[None, None] * (1 - lit[..., None]) + np.asarray(col)[None, None] * lit[..., None]
    return _rgba(c, a)


def tex_ring(col, core, n=64):
    """u = around, v = from the inner edge to the outer edge."""
    u, v = _grid(n)
    streak = 0.72 + 0.28 * _vnoise(u * 6, v, 4, 11)
    a = smoothstep(0.0, 0.55, v) * smoothstep(1.0, 0.82, v) * streak
    k = smoothstep(0.55, 0.85, v)[..., None]
    c = np.asarray(col)[None, None] * (1 - k) + np.asarray(core)[None, None] * k
    return _rgba(c, a)


def tex_star(col, core, n=128):
    u, v = _grid(n)
    x, y = u * 2 - 1, v * 2 - 1
    r = np.hypot(x, y)
    ang = np.arctan2(y, x)
    rays = np.maximum(np.abs(np.cos(2 * ang)) ** 24, 0.55 * np.abs(np.cos(2 * (ang - math.pi / 4))) ** 40)
    a = np.clip(smoothstep(0.34, 0.02, r) + rays * smoothstep(1.0, 0.05, r), 0, 1)
    k = smoothstep(0.35, 0.0, r)[..., None]
    c = np.asarray(col)[None, None] * (1 - k) + np.asarray(core)[None, None] * k
    return _rgba(c, a)


def tex_streak(col, core, n=64):
    u, v = _grid(n)
    x, y = u * 2 - 1, v * 2 - 1
    a = smoothstep(1.0, 0.15, np.hypot(x, y * 1.0))
    k = smoothstep(0.55, 0.0, np.abs(x))[..., None]
    c = np.asarray(col)[None, None] * (1 - k) + np.asarray(core)[None, None] * k
    return _rgba(c, a)


def tex_bolt(col, core, n=64):
    """u = across the ribbon."""
    u, v = _grid(n)
    d = np.abs(u * 2 - 1)
    a = np.clip(smoothstep(1.0, 0.1, d) * 0.85 + smoothstep(0.42, 0.2, d), 0, 1)
    k = smoothstep(0.40, 0.18, d)[..., None]
    c = np.asarray(col)[None, None] * (1 - k) + np.asarray(core)[None, None] * k
    return _rgba(c, a)


def _seg(x, y, a, b, w):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
    return np.hypot(x - ax - t * dx, y - ay - t * dy) - w


def tex_notes(col, edge, n=128):
    """Two music notes side by side: u < 0.5 a single quaver, u >= 0.5 a beamed pair."""
    u, v = _grid(n)

    def shape(x, y, double):
        d = np.full(x.shape, 9.0)
        heads = ((-0.38, -0.50), (0.38, -0.36)) if double else ((-0.12, -0.45),)
        for hx, hy in heads:
            c, s = math.cos(0.45), math.sin(0.45)
            qx, qy = (x - hx) * c + (y - hy) * s, -(x - hx) * s + (y - hy) * c
            d = np.minimum(d, (np.hypot(qx / 0.27, qy / 0.19) - 1) * 0.19)
            d = np.minimum(d, _seg(x, y, (hx + 0.23, hy + 0.05), (hx + 0.23, hy + 1.02), 0.055))
        if double:
            d = np.minimum(d, _seg(x, y, (-0.15, 0.57), (0.61, 0.71), 0.10))
        else:
            d = np.minimum(d, _seg(x, y, (0.11, 0.57), (0.46, 0.30), 0.085))
            d = np.minimum(d, _seg(x, y, (0.46, 0.30), (0.42, 0.05), 0.050))
        return d

    left = u < 0.5
    x = np.where(left, u * 4 - 1, u * 4 - 3)
    y = v * 2 - 1
    d = np.where(left, shape(x, y, False), shape(x, y, True))
    a = smoothstep(0.11, 0.07, d)
    k = smoothstep(-0.005, 0.03, d)[..., None]
    c = np.asarray(col)[None, None] * (1 - k) + np.asarray(edge)[None, None] * k
    return _rgba(c, a)


def tex_crack(dark, glow, n=256, seed=5):
    u, v = _grid(n)
    x, y = u * 2 - 1, v * 2 - 1
    rng = np.random.default_rng(seed)
    d = np.full(x.shape, 9.0)
    for k in range(7):
        ang = TAU * k / 7 + rng.uniform(-0.25, 0.25)
        p = np.zeros(2)
        for s in range(4):
            a2 = ang + rng.uniform(-0.55, 0.55)
            q = p + np.array((math.cos(a2), math.sin(a2))) * rng.uniform(0.17, 0.27)
            d = np.minimum(d, _seg(x, y, p, q, 0.034 * (1 - s / 4.6)))
            if s in (1, 2):
                a3 = a2 + rng.choice((-1, 1)) * rng.uniform(0.6, 1.1)
                q2 = q + np.array((math.cos(a3), math.sin(a3))) * 0.15
                d = np.minimum(d, _seg(x, y, q, q2, 0.012))
            p = q
    d = np.minimum(d, np.hypot(x, y) - 0.085)
    a = smoothstep(0.045, 0.0, d)
    k = smoothstep(-0.012, 0.012, d)[..., None]
    c = np.asarray(glow)[None, None] * (1 - k) + np.asarray(dark)[None, None] * k
    return _rgba(c, a)


def tex_drop(col, core, n=64):
    u, v = _grid(n)
    x, y = u * 2 - 1, v * 2 - 1
    w = np.clip(0.50 * (1 - (y + 0.45) / 1.35), 0.02, 0.62)
    body = np.where(y < -0.45, np.hypot(x, y + 0.45) - 0.50, np.abs(x) - w)
    a = smoothstep(0.06, -0.04, body) * smoothstep(0.98, 0.7, y)
    k = smoothstep(0.35, 0.0, np.hypot(x + 0.15, y + 0.55))[..., None]
    c = np.asarray(col)[None, None] * (1 - k) + np.asarray(core)[None, None] * k
    return _rgba(c, a)


def tex_blob(col, rim, n=128, seed=9):
    u, v = _grid(n)
    x, y = u * 2 - 1, v * 2 - 1
    r = np.hypot(x, y) + (_vnoise(u, v, 4, seed) - 0.5) * 0.3
    a = smoothstep(0.86, 0.78, r) * 0.82
    k = smoothstep(0.55, 0.78, r)[..., None]
    c = np.asarray(col)[None, None] * (1 - k) + np.asarray(rim)[None, None] * k
    hi = smoothstep(0.2, 0.12, np.hypot(x + 0.3, y - 0.3))[..., None]
    c = c * (1 - hi) + hi
    return _rgba(c, a)


# ================================================================ geometry
def card(center, u, v, uv=(0, 0, 1, 1)):
    c, u, v = (np.asarray(a, float) for a in (center, u, v))
    verts = np.array([c - u - v, c + u - v, c + u + v, c - u + v])
    u0, v0, u1, v1 = uv
    return verts, [[0, 1, 2, 3]], np.array([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], float)


class Effect:
    """A pool of identical little meshes, each on its own bone."""
    blend = "additive"
    strength = 1.0

    def __init__(self, name, count):
        self.name, self.count = name, count
        self.bones = ["Fx%s%d" % (name, i + 1) for i in range(count)]

    def make_bones(self):
        return [Bone(b, (0, 0, 0), (0, 0, 0.1), None, fx=True) for b in self.bones]

    def part(self, bone, verts, faces, uv, color=(1, 1, 1)):
        return Part(verts, faces, np.asarray(color, float), bone, mesh=self.name, group="fx", uv=uv)

    # placement helpers -------------------------------------------------
    def hide(self, pose, b):
        pose.t[b] = np.zeros(3)
        pose.R[b] = np.eye(3)
        pose.s.pop(b, None)
        pose.scale_world(b, HIDDEN, HIDDEN, HIDDEN)

    def place(self, pose, b, pos, scale, R=None):
        pose.t[b] = np.asarray(pos, float)
        pose.R[b] = np.eye(3) if R is None else R
        pose.s.pop(b, None)
        s = np.maximum(np.broadcast_to(np.asarray(scale, float), (3,)), HIDDEN)
        pose.scale_world(b, *s)

    # keying --------------------------------------------------------------
    def key(self, clip, poses, fps):
        """Hide everything, then play every cue; cues of a loop wrap around its end."""
        for p in poses:
            for b in self.bones:
                self.hide(p, b)
        cues = [(t, kw) for n, t, kw in clip.fx if n == self.name]
        if not cues:
            return
        N = len(poses)
        used = [[] for _ in range(self.count)]       # busy spans per slot
        for index, (t0, kw) in enumerate(sorted(cues, key=lambda c: c[0])):
            items = self.spawn(clip, poses, fps, t0, dict(kw), index)
            for life, delay, fn in items:
                start = t0 + delay
                slot = None
                for s in range(self.count):
                    if all(not _overlap((start, start + life), span, clip) for span in used[s]):
                        slot = s
                        break
                assert slot is not None, "%s/%s: no free %s bone at %.2f s" % (clip.name, self.name, self.name, start)
                used[slot].append((start, start + life))
                for f in range(N):
                    t = f / fps
                    age = t - start
                    if clip.loop:
                        age %= clip.dur
                    if -1e-6 <= age <= life:
                        got = fn(max(age, 0.0))
                        if got is not None:
                            self.place(poses[f], self.bones[slot], *got)
                if not clip.loop:
                    assert start + life <= clip.dur + 1e-6, "%s/%s: effect outlives the clip" % (clip.name, self.name)

    def spawn(self, clip, poses, fps, t0, kw, index):
        raise NotImplementedError

    @staticmethod
    def anchor(poses, fps, t0, at):
        """`at` is a world point, (bone, rest point) sampled at time t0, or ("ground", bone, point, z)."""
        if isinstance(at, tuple) and at[0] == "ground":
            f = min(int(round(t0 * fps)), len(poses) - 1)
            p = poses[f].point(at[1], at[2])
            p[2] = at[3]
            return p
        if isinstance(at, tuple) and isinstance(at[0], str):
            f = min(int(round(t0 * fps)), len(poses) - 1)
            return poses[f].point(at[0], at[1])
        return np.asarray(at, float)


def _overlap(a, b, clip):
    shifts = (-clip.dur, 0.0, clip.dur) if clip.loop else (0.0,)
    return any(a[0] < b[1] + s - 1e-6 and b[0] + s < a[1] - 1e-6 for s in shifts)


def pop(age, life, grow=0.25, hold=0.35):
    """0 -> 1.15 -> 1 -> 0: born fast with overshoot, dies by shrinking."""
    u = age / life
    if u < grow:
        k = u / grow
        return 1.15 * (1 - (1 - k) ** 3)
    if u < hold:
        k = (u - grow) / max(hold - grow, 1e-6)
        return 1.15 - 0.15 * k
    k = (u - hold) / (1 - hold)
    return max(1 - k * k * (3 - 2 * k), 0.0)


class Puffs(Effect):
    """Soft clouds (dust, mist) thrown out in a ring, rising and shrinking away."""
    blend = "alpha"

    def __init__(self, name, count, col, shade, size=0.16, seed=3):
        super().__init__(name, count)
        self.col, self.shade, self.size, self.seed = col, shade, size, seed

    def texture(self):
        return tex_puff(self.col, self.shade, seed=self.seed)

    def parts(self):
        out = []
        for b in self.bones:
            for u, v in (((1, 0, 0), (0, 0, 1)), ((0, 1, 0), (0, 0, 1)), ((1, 0, 0), (0, 1, 0))):
                vv, f, uv = card((0, 0, 0), np.array(u) * self.size, np.array(v) * self.size)
                out.append(self.part(b, vv, f, uv))
        return out

    def spawn(self, clip, poses, fps, t0, kw, index):
        at = self.anchor(poses, fps, t0, kw["at"])
        n, radius, spread = kw.get("n", 6), kw.get("radius", 0.25), kw.get("spread", 0.5)
        life, up, size = kw.get("life", 0.7), kw.get("up", 0.18), kw.get("size", 1.0)
        drift = np.asarray(kw.get("drift", (0, 0, 0)), float)
        arc = kw.get("arc", (0.0, TAU))
        rng = np.random.default_rng(1000 + index * 17 + self.seed)
        out = []
        for i in range(n):
            a = arc[0] + (arc[1] - arc[0]) * (i + rng.uniform(0.15, 0.85)) / n
            d = np.array((math.cos(a), math.sin(a), 0.0))
            sz = size * rng.uniform(0.75, 1.25)
            lf = life * rng.uniform(0.82, 1.0)
            spin = rng.uniform(-1.2, 1.2)
            ph = rng.uniform(0, TAU)
            sp = spread * rng.uniform(0.8, 1.2)

            def fn(age, d=d, sz=sz, lf=lf, spin=spin, ph=ph, sp=sp):
                u = age / lf
                go = 1 - (1 - u) ** 3
                p = at + d * (radius + sp * go) + np.array((0, 0, up * go)) + drift * age
                k = pop(age, lf) * sz * (0.8 + 0.4 * go)
                p[2] = max(p[2], self.size * k * 0.62)
                return p, k, rz(math.degrees(ph + spin * age))
            out.append((lf, kw.get("delay", 0.0), fn))
        return out


class Rings(Effect):
    """Expanding ring (shock wave, sonic pulse): inner and outer edges on their own bones."""

    def __init__(self, name, count, col, core, sides=28, blend="additive", strength=1.5, jag=0.0):
        super().__init__(name, count)
        self.col, self.core, self.sides, self.jag = col, core, sides, jag
        self.blend, self.strength = blend, strength
        self.bones = []
        for i in range(count):
            self.bones += ["Fx%s%dIn" % (name, i + 1), "Fx%s%dOut" % (name, i + 1)]

    def texture(self):
        return tex_ring(self.col, self.core)

    def parts(self):
        """A unit ring in the ground plane (radius 1), split between the two bones."""
        out = []
        n = self.sides
        rng = np.random.default_rng(7)
        for i in range(self.count):
            bi, bo = self.bones[2 * i], self.bones[2 * i + 1]
            verts, uv = [], []
            for edge, v in ((0, 0.0), (1, 1.0)):
                for k in range(n + 1):
                    a = TAU * k / n
                    r = 1.0 + (self.jag * rng.uniform(-1, 1) if edge else 0.0) * (0 < k < n)
                    verts.append((r * math.cos(a), r * math.sin(a), 0.0))
                    uv.append((k / n, v))
            faces = [[k, n + 1 + k, n + 2 + k, k + 1] for k in range(n)]
            w = np.zeros(len(verts))
            w[:n + 1] = 1.0
            out.append(Part(verts, faces, np.ones(3), {bi: w, bo: 1.0 - w}, mesh=self.name, group="fx", uv=np.array(uv)))
        return out

    def spawn(self, clip, poses, fps, t0, kw, index):
        raise AssertionError("rings are keyed in pairs")

    def key(self, clip, poses, fps):
        for p in poses:
            for b in self.bones:
                self.hide(p, b)
        cues = sorted([(t, kw) for n, t, kw in clip.fx if n == self.name], key=lambda c: c[0])
        used = [[] for _ in range(self.count)]
        for t0, kw in cues:
            life = kw.get("life", 0.5)
            slot = next((s for s in range(self.count)
                         if all(not _overlap((t0, t0 + life), span, clip) for span in used[s])), None)
            assert slot is not None, "%s/%s: no free ring at %.2f" % (clip.name, self.name, t0)
            used[slot].append((t0, t0 + life))
            at = self.anchor(poses, fps, t0, kw["at"])
            r0, r1 = kw.get("r0", 0.1), kw.get("r1", 1.0)
            width = kw.get("width", 0.55)
            normal = np.asarray(kw.get("normal", (0, 0, 1)), float)
            F = frame_of(normal, np.array((1.0, 0.0, 0.0)))
            R = np.stack([F[:, 1], F[:, 2], F[:, 0]], 1)           # ring plane (x, y) -> normal as z
            travel = np.asarray(kw.get("travel", (0, 0, 0)), float)
            squash = kw.get("squash", 1.0)
            if not clip.loop:
                assert t0 + life <= clip.dur + 1e-6, "%s/%s: ring outlives the clip" % (clip.name, self.name)
            for f in range(len(poses)):
                age = f / fps - t0
                if clip.loop:
                    age %= clip.dur
                if not -1e-6 <= age <= life:
                    continue
                u = min(max(age / life, 0.0), 1.0)
                out = r0 + (r1 - r0) * (1 - (1 - u) ** 3)
                born = min(age / 0.05, 1.0)
                thin = width * (1 - u) ** 1.4 * born
                inner = out * (1 - thin)
                pos = at + travel * (1 - (1 - u) ** 2)
                if f / fps - t0 < -1e-6 and not clip.loop:
                    continue
                if u >= 0.999 or born <= 0:
                    continue
                for b, r in ((self.bones[2 * slot], inner), (self.bones[2 * slot + 1], out)):
                    pose = poses[f]
                    pose.t[b] = pos
                    pose.R[b] = R
                    pose.s.pop(b, None)
                    Rr = pose.sk.rest[b][:3, :3]
                    S = Rr.T @ np.diag((max(r, HIDDEN), max(r * squash, HIDDEN), 1.0)) @ Rr
                    pose.scale(b, *np.diag(S))


class Chunks(Effect):
    """Solid debris: ballistic arcs, a bounce, spin, then they sink and shrink."""
    blend = "solid"

    def __init__(self, name, count, colors, size=0.06, seed=21):
        super().__init__(name, count)
        self.colors, self.size, self.seed = colors, size, seed

    def parts(self):
        out = []
        for i, b in enumerate(self.bones):
            r = self.size * (0.75 + 0.5 * ((i * 7) % 5) / 4)
            v, f = rock((0, 0, 0), (r, r * 0.85, r * 0.72), self.seed + i)
            c = np.asarray(self.colors[i % len(self.colors)], float)
            shade = 0.82 + 0.36 * noise(v, 22, i)
            out.append(Part(v, f, c[None] * shade[:, None], b, mesh=self.name, group="fx", flat=True))
        return out

    def spawn(self, clip, poses, fps, t0, kw, index):
        at = self.anchor(poses, fps, t0, kw["at"])
        n, speed, up = kw.get("n", 5), kw.get("speed", 1.0), kw.get("up", 1.8)
        life, size = kw.get("life", 0.9), kw.get("size", 1.0)
        arc = kw.get("arc", (0.0, TAU))
        radius = kw.get("radius", 0.1)
        rng = np.random.default_rng(500 + index * 31 + self.seed)
        out = []
        for i in range(n):
            a = arc[0] + (arc[1] - arc[0]) * (i + rng.uniform(0.2, 0.8)) / n
            d = np.array((math.cos(a), math.sin(a), 0.0))
            v0 = d * speed * rng.uniform(0.65, 1.3) + np.array((0, 0, up * rng.uniform(0.65, 1.2)))
            axis = rng.normal(size=3)
            spin = rng.uniform(5, 13)
            sz = size * rng.uniform(0.75, 1.2)
            floor = self.size * sz * 0.55
            p0 = at + d * radius
            p0[2] = max(p0[2], floor)
            # integrate once: gravity, one damped bounce, then slide to rest
            track = []
            p, v, dt, ang = p0.copy(), v0.copy(), 1.0 / 240, 0.0
            for s in range(int(life * 240) + 2):
                track.append((p.copy(), ang))
                v[2] -= 9.0 * dt
                p = p + v * dt
                ang += spin * dt
                if p[2] < floor:
                    p[2] = floor
                    v = np.array((v[0] * 0.55, v[1] * 0.55, -v[2] * 0.30 if v[2] < -0.5 else 0.0))
                    spin *= 0.5

            def fn(age, track=track, axis=axis, sz=sz):
                p, ang = track[min(int(age * 240), len(track) - 1)]
                u = age / life
                k = sz * min(age / 0.06 + 0.4, 1.0) * (1 - smoothstep(0.68, 1.0, u))
                p = p.copy()
                p[2] = max(p[2] * (1 - 0.5 * smoothstep(0.75, 1.0, u)), self.size * k * 0.45)
                return p, float(k), axis_angle(axis, ang)
            out.append((life, kw.get("delay", 0.0), fn))
        return out


class Flashes(Effect):
    """A star of light: pops in one frame, spins a little and is gone."""

    def __init__(self, name, count, col, core, size=0.2, strength=2.0):
        super().__init__(name, count)
        self.col, self.core, self.size, self.strength = col, core, size, strength

    def texture(self):
        return tex_star(self.col, self.core)

    def parts(self):
        out = []
        for b in self.bones:
            for u, v in (((1, 0, 0), (0, 0, 1)), ((0, 1, 0), (0, 0, 1)), ((1, 0, 0), (0, 1, 0))):
                vv, f, uv = card((0, 0, 0), np.array(u) * self.size, np.array(v) * self.size)
                out.append(self.part(b, vv, f, uv))
        return out

    def spawn(self, clip, poses, fps, t0, kw, index):
        life, size = kw.get("life", 0.22), kw.get("size", 1.0)
        at = kw["at"]
        follow = kw.get("follow", False)

        def fn(age):
            p = self.anchor(poses, fps, (t0 + age) if follow else t0, at)
            k = size * pop(age, life, 0.2, 0.3)
            return p, k, euler(0, age * 260, age * 180)
        return [(life, 0.0, fn)]


class Sparks(Effect):
    """Hot streaks thrown ballistically, stretched along their velocity."""

    def __init__(self, name, count, col, core, length=0.09, width=0.016, strength=2.5, gravity=6.0):
        super().__init__(name, count)
        self.col, self.core, self.length, self.width = col, core, length, width
        self.strength, self.gravity = strength, gravity

    def texture(self):
        return tex_streak(self.col, self.core)

    def parts(self):
        out = []
        for b in self.bones:
            for u in ((1, 0, 0), (0, 1, 0)):
                vv, f, uv = card((0, 0, 0), np.array(u) * self.width, (0, 0, self.length / 2))
                out.append(self.part(b, vv, f, uv))
        return out

    def spawn(self, clip, poses, fps, t0, kw, index):
        at = self.anchor(poses, fps, t0, kw["at"])
        n, speed, life = kw.get("n", 8), kw.get("speed", 1.6), kw.get("life", 0.35)
        bias = np.asarray(kw.get("bias", (0, 0, 0.6)), float)
        rng = np.random.default_rng(900 + index * 13)
        out = []
        for i in range(n):
            d = rng.normal(size=3)
            d /= np.linalg.norm(d)
            v0 = (d + bias) * speed * rng.uniform(0.6, 1.2)
            lf = life * rng.uniform(0.65, 1.0)

            def fn(age, v0=v0, lf=lf):
                p = at + v0 * age - np.array((0, 0, 0.5 * self.gravity * age * age))
                v = v0 - np.array((0, 0, self.gravity * age))
                if p[2] < 0.03:
                    p[2] = 0.03
                    v[2] = abs(v[2]) * 0.3
                k = 1 - smoothstep(0.55, 1.0, age / lf)
                stretch = 0.5 + 0.35 * min(np.linalg.norm(v), 3.0)
                F = frame_of(v, np.array((1.0, 0.0, 0.0)))
                R = np.stack([F[:, 1], F[:, 2], F[:, 0]], 1)
                return p, (k, k, k * stretch), R
            out.append((lf, 0.0, fn))
        return out


class Decals(Effect):
    """Flat picture on the ground (crack, slime, puddle)."""
    blend = "alpha"

    def __init__(self, name, count, texture_fn, size=0.5, z=0.006):
        super().__init__(name, count)
        self.texture_fn, self.size, self.z = texture_fn, size, z

    def texture(self):
        return self.texture_fn()

    def parts(self):
        out = []
        for i, b in enumerate(self.bones):
            vv, f, uv = card((0, 0, self.z + 0.0007 * i), (self.size, 0, 0), (0, self.size, 0))
            out.append(self.part(b, vv, f, uv))
        return out

    def spawn(self, clip, poses, fps, t0, kw, index):
        at = self.anchor(poses, fps, t0, kw["at"]).copy()
        at[2] = 0.0
        life, size = kw.get("life", 1.2), kw.get("size", 1.0)
        travel = np.asarray(kw.get("velocity", (0, 0, 0)), float)
        grow, fade = kw.get("grow", 0.08), kw.get("fade", 0.4)
        turn = kw.get("turn", index * 97.0)

        def fn(age):
            u = age / life
            k = size * min(age / grow, 1.0) * (1 - smoothstep(1 - fade, 1.0, u))
            return at + travel * age, (k, k, 1.0 if k > HIDDEN else HIDDEN), rz(turn)
        return [(life, 0.0, fn)]


class Floaters(Effect):
    """Little pictures that drift, sway and shrink away (music notes, bubbles)."""
    blend = "alpha"

    def __init__(self, name, count, texture_fn, size=0.09, halves=False):
        super().__init__(name, count)
        self.texture_fn, self.size, self.halves = texture_fn, size, halves

    def texture(self):
        return self.texture_fn()

    def parts(self):
        out = []
        for i, b in enumerate(self.bones):
            uvr = (0, 0, 1, 1) if not self.halves else ((0, 0, 0.5, 1) if i % 2 == 0 else (0.5, 0, 1, 1))
            for u in ((1, 0, 0), (0, 1, 0)):
                vv, f, uv = card((0, 0, 0), np.array(u) * self.size, (0, 0, self.size), uvr)
                out.append(self.part(b, vv, f, uv))
        return out

    def spawn(self, clip, poses, fps, t0, kw, index):
        at = self.anchor(poses, fps, t0, kw["at"])
        v = np.asarray(kw.get("velocity", (0, -0.4, 0.5)), float)
        life, size = kw.get("life", 0.9), kw.get("size", 1.0)
        sway, ph = kw.get("sway", 0.09), kw.get("phase", index * 2.1)

        def fn(age):
            u = age / life
            side = np.array((sway * math.sin(7 * age + ph), 0, 0))
            p = at + v * age * (1 - 0.35 * u) + side - np.array((sway * math.sin(ph), 0, 0))
            k = size * pop(age, life, 0.2, 0.55)
            return p, k, euler(0, 18 * math.sin(6 * age + ph), 45)
        return [(life, 0.0, fn)]


class Bolts(Effect):
    """Lightning: several pre-drawn jagged ribbons running down -Z over a unit length. A cue flickers
    through them between two points."""

    def __init__(self, name, count, col, core, width=0.05, strength=3.0, seed=4, jag=0.13):
        super().__init__(name, count)
        self.col, self.core, self.width, self.strength = col, core, width, strength
        self.seed, self.jag = seed, jag

    def texture(self):
        return tex_bolt(self.col, self.core)

    def parts(self):
        out = []
        for i, b in enumerate(self.bones):
            rng = np.random.default_rng(self.seed + i)
            n = 9
            pts = np.zeros((n, 3))
            pts[:, 2] = -np.linspace(0, 1, n)
            pts[1:-1, :2] = rng.uniform(-self.jag, self.jag, (n - 2, 2))
            paths = [(pts, 1.0)]
            k = int(rng.integers(3, 6))
            fork = np.array([pts[k], pts[k] + (0.13 * rng.choice((-1, 1)), 0.05, -0.12),
                             pts[k] + (0.20 * rng.choice((-1, 1)), -0.04, -0.27)])
            paths.append((fork, 0.55))
            for path, wk in paths:
                for axis in (np.array((1.0, 0, 0)), np.array((0, 1.0, 0))):
                    verts, uv = [], []
                    m = len(path)
                    for j, p in enumerate(path):
                        w = self.width * wk * (1 - 0.65 * (j / (m - 1)) ** 3) * (0.4 if j == 0 else 1.0)
                        verts += [p - axis * w, p + axis * w]
                        uv += [(0, j / (m - 1)), (1, j / (m - 1))]
                    faces = [[2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2] for j in range(m - 1)]
                    out.append(self.part(b, np.array(verts), faces, np.array(uv)))
        return out

    def spawn(self, clip, poses, fps, t0, kw, index):
        raise AssertionError("bolts flicker, keyed directly")

    def key(self, clip, poses, fps):
        """cue(t, a=..., b=..., life, thickness, lanes): `lanes` ribbons are visible at once, a new
        drawing every frame."""
        for p in poses:
            for b in self.bones:
                self.hide(p, b)
        cues = sorted([(t, kw) for n, t, kw in clip.fx if n == self.name], key=lambda c: c[0])
        busy = [set() for _ in poses]
        for ci, (t0, kw) in enumerate(cues):
            life, lanes = kw.get("life", 0.2), kw.get("lanes", 1)
            thick = kw.get("thickness", 1.0)
            for f in range(len(poses)):
                age = f / fps - t0
                if clip.loop:
                    age %= clip.dur
                if not -1e-6 <= age < life - 1e-6:
                    continue
                u = age / life
                A = self.anchor(poses, fps, f / fps, kw["a"])
                B = self.anchor(poses, fps, f / fps, kw["b"])
                d = B - A
                L = float(np.linalg.norm(d))
                F = frame_of(d, np.array((1.0, 0.0, 0.0)))
                R = np.stack([F[:, 1], np.cross(-F[:, 0], F[:, 1]), -F[:, 0]], 1)   # local -z along d
                for lane in range(lanes):
                    free = [i for i in range(self.count) if i not in busy[f]]
                    assert free, "%s/%s: no free bolt on frame %d" % (clip.name, self.name, f)
                    pick = free[(f * 7 + lane * 3 + ci) % len(free)]
                    busy[f].add(pick)
                    k = thick * (1 - smoothstep(0.55, 1.0, u))
                    spin = rz(((f * 67 + lane * 131) % 360))
                    pose = poses[f]
                    b = self.bones[pick]
                    pose.t[b] = A
                    pose.R[b] = R @ spin
                    pose.s.pop(b, None)
                    pose.scale_world(b, max(k, HIDDEN), max(k, HIDDEN), max(L, HIDDEN))


class Rain(Effect):
    """Drops that fall from a region under a bone, forever; the cycle divides the clip so loops close."""
    blend = "alpha"

    def __init__(self, name, count, col, core, size=0.035):
        super().__init__(name, count)
        self.col, self.core, self.size = col, core, size

    def texture(self):
        return tex_drop(self.col, self.core)

    def parts(self):
        out = []
        for b in self.bones:
            for u in ((1, 0, 0), (0, 1, 0)):
                vv, f, uv = card((0, 0, 0), np.array(u) * self.size * 0.62, (0, 0, self.size))
                out.append(self.part(b, vv, f, uv))
        return out

    def spawn(self, clip, poses, fps, t0, kw, index):
        raise AssertionError("rain is keyed directly")

    def key(self, clip, poses, fps):
        """cue(0, at=(bone, point), radius, top, cycle, level=fn(t)->0..1, velocity)"""
        for p in poses:
            for b in self.bones:
                self.hide(p, b)
        for name, t0, kw in clip.fx:
            if name != self.name:
                continue
            cycle = clip.dur / max(1, round(clip.dur / kw.get("cycle", 0.55)))
            level = kw.get("level", lambda t: 1.0)
            radius, floor = kw.get("radius", 0.3), kw.get("floor", 0.03)
            back = np.asarray(kw.get("velocity", (0, 0, 0)), float)
            rng = np.random.default_rng(77)
            for i, b in enumerate(self.bones):
                phase = (i * 0.618034) % 1.0
                a, r = rng.uniform(0, TAU), radius * math.sqrt(rng.uniform(0.12, 1.0))
                for f in range(len(poses)):
                    t = f / fps
                    u = (t / cycle + phase) % 1.0
                    born = t - u * cycle
                    if clip.loop:
                        born %= clip.dur
                    born = min(max(born, 0.0), clip.dur)
                    amount = min(max(level(born), 0.0), 1.5)
                    if amount <= 0.01:
                        continue
                    src = self.anchor(poses, fps, born, kw["at"])
                    top = src + np.array((r * math.cos(a), r * math.sin(a), 0))
                    z = top[2] - (top[2] - floor) * (0.35 * u + 0.65 * u * u)
                    p = np.array((top[0], top[1], z)) + back * u * cycle
                    k = amount * min(u / 0.12, 1.0) * (1 - smoothstep(0.82, 1.0, u))
                    if k <= 0.01:
                        continue
                    self.place(poses[f], b, p, (k, k, k * (0.8 + 0.9 * u)))


class Trail(Effect):
    """A swoosh ribbon behind a moving edge: each cross-section is a bone placed where the edge WAS a
    few milliseconds ago, so it follows any motion exactly and survives the engine export."""

    def __init__(self, name, col, core, segments=11, strength=1.7):
        super().__init__(name, segments)
        self.col, self.core, self.strength = col, core, strength

    def texture(self):
        u, v = _grid(64)
        a = smoothstep(0.0, 0.35, v) * smoothstep(1.0, 0.9, v) * smoothstep(1.0, 0.1, u) ** 0.8
        a = a * (0.8 + 0.2 * _vnoise(u, v * 5, 5, 31))
        k = smoothstep(0.55, 0.9, v)[..., None]
        c = np.asarray(self.col)[None, None] * (1 - k) + np.asarray(self.core)[None, None] * k
        return _rgba(c, a)

    def parts(self):
        n = self.count
        verts, uv = [], []
        weights = {}
        for i, b in enumerate(self.bones):
            for side in (-1.0, 1.0):
                verts.append((side, 0.0, 0.0))
                uv.append((i / (n - 1), (side + 1) / 2))
            w = np.zeros(2 * n)
            w[2 * i:2 * i + 2] = 1.0
            weights[b] = w
        faces = [[2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2] for i in range(n - 1)]
        return [Part(np.array(verts, float), faces, np.ones(3), weights, mesh=self.name, group="fx", uv=np.array(uv))]

    def spawn(self, clip, poses, fps, t0, kw, index):
        raise AssertionError("trails are keyed directly")

    def key(self, clip, poses, fps):
        """cue(t0, t1=..., a=(bone, point), b=(bone, point), lag=0.012, width=1)"""
        for p in poses:
            for b in self.bones:
                self.hide(p, b)
        for name, t0, kw in clip.fx:
            if name != self.name:
                continue
            t1, lag, wid = kw["t1"], kw.get("lag", 0.011), kw.get("width", 1.0)
            edge = {k: np.array([p.point(*kw[k]) for p in poses]) for k in ("a", "b")}

            def at(k, t):
                x = min(max(t * fps, 0.0), len(poses) - 1.0)
                i = min(int(x), len(poses) - 2)
                return edge[k][i] + (edge[k][i + 1] - edge[k][i]) * (x - i)

            tail = lag * (self.count - 1)
            for f, pose in enumerate(poses):
                t = f / fps
                if not t0 < t < t1 + tail:
                    continue
                level = min((t - t0) / 0.05, 1.0) * (1 - smoothstep(t1, t1 + tail, t))
                for i, b in enumerate(self.bones):
                    tau = min(max(t - i * lag, t0), t1)
                    A, B = at("a", tau), at("b", tau)
                    mid, d = (A + B) / 2, (B - A) / 2
                    half = np.linalg.norm(d)
                    F = frame_of(d, np.array((0.0, 0.0, 1.0)))
                    k = level * wid * (1 - 0.85 * i / (self.count - 1))
                    pose.t[b] = mid + d * (1 - min(k, 1.0))
                    pose.R[b] = F
                    pose.s.pop(b, None)
                    pose.scale_world(b, 1.0, 1.0, 1.0)
                    s = pose.sk.rest[b][:3, :3]
                    S = s.T @ np.diag((max(half * k, HIDDEN), 1.0, 1.0)) @ s
                    pose.s[b] = np.diag(S).copy()
                    pose._dirty(b)
