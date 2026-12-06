"""Skeleton description, pose math, IK and springs (pure numpy; the Blender side is in build.py).

A pose is a rest -> pose transform D (4x4, character space) per bone:

    D = D_parent @ T(head) @ T(move) @ rot @ T(-head) @ (rest @ scale @ rest^-1)

`move` and `rot` are written in character axes of the parent's rest frame; `scale` is in the bone's own
axes and only leaf bones may use it (so a pose never shears and survives FBX / glTF unchanged).
"""
import math

import numpy as np

from core import T, M3, apply, axis_angle, euler, frame_of, swing


class Bone:
    def __init__(self, name, head, tail, parent, kind="single", fx=False):
        self.name = name
        self.head = np.array(head, float)
        self.tail = np.array(tail, float)
        self.parent = parent            # name or None (None = under the identity root)
        self.kind = kind                # "single" | "chain" (first of a chain) | "link" (continues a chain)
        self.fx = fx
        assert np.linalg.norm(self.tail - self.head) > 1e-4, name


def chain(names, pts, parent):
    """A connected bone chain through pts."""
    out = []
    for i, n in enumerate(names):
        out.append(Bone(n, pts[i], pts[i + 1], parent if i == 0 else names[i - 1], "chain" if i == 0 else "link"))
    return out


def one(name, head, parent, tail=None, up=0.1):
    """A single control bone; points straight up unless a tail is given."""
    tail = tail if tail is not None else (head[0], head[1], head[2] + up)
    return Bone(name, head, tail, parent)


def mirrored(p):
    return (-p[0], p[1], p[2])


class Skeleton:
    def __init__(self, bones):
        self.bones = {}
        for b in bones:
            assert b.name not in self.bones, b.name
            assert b.parent is None or b.parent in self.bones, "%s: parent %s must come first" % (b.name, b.parent)
            self.bones[b.name] = b
        self.order = list(self.bones)
        self.children = {n: [] for n in self.order}
        for n, b in self.bones.items():
            if b.parent:
                self.children[b.parent].append(n)
        self.rest = {}                  # name -> 4x4 rest matrix (filled from Blender)

    def length(self, n):
        b = self.bones[n]
        return float(np.linalg.norm(b.tail - b.head))

    def head(self, n):
        return self.bones[n].head

    def tail(self, n):
        return self.bones[n].tail


class Pose:
    """Pose of one frame. Set local values, then read world transforms; setting a bone invalidates its subtree."""

    def __init__(self, sk):
        self.sk = sk
        self.R = {}          # local rotation, character axes
        self.t = {}          # local translation, character axes
        self.s = {}          # local scale, bone axes (leaf bones only)
        self._D = {}

    def copy(self):
        p = Pose(self.sk)
        p.R = {k: v.copy() for k, v in self.R.items()}
        p.t = {k: v.copy() for k, v in self.t.items()}
        p.s = {k: v.copy() for k, v in self.s.items()}
        return p

    # ------------------------------------------------------------ setters
    def _dirty(self, n):
        if self._D.pop(n, None) is not None:
            for c in self.sk.children[n]:
                self._dirty(c)

    def rot(self, n, p=0.0, r=0.0, w=0.0):
        self.mat(n, euler(p, r, w) @ self.R.get(n, np.eye(3)))

    def mat(self, n, R):
        self.R[n] = np.asarray(R, float)
        self._dirty(n)

    def move(self, n, x=0.0, y=0.0, z=0.0):
        self.t[n] = self.t.get(n, np.zeros(3)) + np.array((x, y, z), float)
        self._dirty(n)

    def scale(self, n, x=1.0, y=1.0, z=1.0):
        assert not self.sk.children[n], "only leaf bones may be scaled: " + n
        self.s[n] = self.s.get(n, np.ones(3)) * np.array((x, y, z), float)
        self._dirty(n)

    def scale_world(self, n, x=1.0, y=1.0, z=1.0):
        """Scale a leaf bone along character axes (the bone must be axis aligned at rest)."""
        Rr = self.sk.rest[n][:3, :3]
        S = Rr.T @ np.diag((x, y, z)) @ Rr
        assert np.abs(S - np.diag(np.diag(S))).max() < 1e-5, "%s is not axis aligned" % n
        self.scale(n, *np.diag(S))

    # ------------------------------------------------------------ world
    def D(self, n):
        if n is None:
            return np.eye(4)
        got = self._D.get(n)
        if got is not None:
            return got
        b = self.sk.bones[n]
        M = self.D(b.parent) @ T(b.head + self.t.get(n, 0.0)) @ M3(self.R.get(n, np.eye(3))) @ T(-b.head)
        if n in self.s:
            rest = self.sk.rest[n]
            M = M @ rest @ np.diag((*self.s[n], 1.0)) @ np.linalg.inv(rest)
        self._D[n] = M
        return M

    def point(self, n, p=None):
        """World position of a rest-space point rigidly attached to bone n (default: its head)."""
        return apply(self.D(n), self.sk.head(n) if p is None else p)

    def tip(self, n):
        return apply(self.D(n), self.sk.tail(n))

    def basis(self, n):
        """Blender / glTF local matrix of the bone (matrix_basis)."""
        rest = self.sk.rest[n]
        b = self.sk.bones[n]
        L = T(b.head + self.t.get(n, 0.0)) @ M3(self.R.get(n, np.eye(3))) @ T(-b.head)
        B = np.linalg.inv(rest) @ L @ rest
        if n in self.s:
            B = B @ np.diag((*self.s[n], 1.0))
        return B

    # ------------------------------------------------------------ aiming and IK
    def set_world_rot(self, n, Rw):
        """Make bone n's world rotation (rest -> pose) equal to Rw."""
        parent = self.sk.bones[n].parent
        Rp = self.D(parent)[:3, :3]
        self.mat(n, Rp.T @ Rw)

    def set_world_head(self, n, p):
        """Translate bone n so that its head lands on the world point p."""
        b = self.sk.bones[n]
        local = apply(np.linalg.inv(self.D(b.parent)), p)
        self.t[n] = local - b.head
        self._dirty(n)

    def aim(self, n, direction, up=None, rest_up=None):
        """Point the bone's rest direction along `direction` (world)."""
        b = self.sk.bones[n]
        d0 = b.tail - b.head
        Rp = self.D(b.parent)[:3, :3]
        if up is None:
            cur = Rp @ self.R.get(n, np.eye(3))
            self.set_world_rot(n, swing(cur @ d0, np.asarray(direction, float)) @ cur)
        else:
            F0 = frame_of(d0, np.asarray(rest_up, float))
            F1 = frame_of(np.asarray(direction, float), np.asarray(up, float))
            self.set_world_rot(n, F1 @ F0.T)

    def aim_at(self, n, target, **kw):
        self.aim(n, np.asarray(target, float) - self.point(n), **kw)

    def ik(self, upper, lower, target, pole, soft=0.04):
        """Two-bone IK: head(upper) -> elbow -> tail(lower) reaches `target`, the elbow bending toward
        `pole` (world point). Reach is eased near full extension so the joint never snaps straight."""
        sk = self.sk
        L1, L2 = sk.length(upper), sk.length(lower)
        S = self.point(upper)
        v = np.asarray(target, float) - S
        d = np.linalg.norm(v)
        reach = L1 + L2
        lim = reach * (1 - soft)
        if d > lim:                      # soft IK: approach full reach asymptotically
            extra = reach - lim
            d2 = lim + extra * (1 - math.exp(-(d - lim) / max(extra, 1e-6)))
        else:
            d2 = max(d, abs(L1 - L2) + 1e-3)
        u = v / max(d, 1e-9)
        side = np.asarray(pole, float) - S
        side = side - u * (side @ u)
        side /= max(np.linalg.norm(side), 1e-9)
        a = (L1 * L1 - L2 * L2 + d2 * d2) / (2 * d2)
        h = math.sqrt(max(L1 * L1 - a * a, 0.0))
        E = S + u * a + side * h
        W = S + u * d2
        # rest bend frame, so the twist follows the elbow plane
        r0 = sk.head(upper)
        r1 = sk.head(lower)
        r2 = sk.tail(lower)
        u0 = (r2 - r0) / np.linalg.norm(r2 - r0)
        s0 = (r1 - r0) - u0 * ((r1 - r0) @ u0)
        assert np.linalg.norm(s0) > 1e-3, "rest chain %s/%s is straight: no bend plane" % (upper, lower)
        for bone, h0, t0, h1, t1 in ((upper, r0, r1, S, E), (lower, r1, r2, E, W)):
            F0 = frame_of(t0 - h0, np.cross(u0, s0))
            F1 = frame_of(t1 - h1, np.cross(u, side))
            self.set_world_rot(bone, F1 @ F0.T)
        return E, W


class Spring:
    """A loose chain: each bone's tip is a damped particle pulled toward where the authored pose
    would put it, so it lags, overshoots and settles (follow-through and overlapping action)."""

    def __init__(self, bones, freq, zeta, limit=45.0, gravity=0.0, wind=(0, 0, 0), floor=None, radius=0.0,
                 stiff=1.0):
        self.bones = list(bones)
        n = len(self.bones)
        self.freq = [freq] * n if np.ndim(freq) == 0 else list(freq)
        self.zeta = zeta
        self.limit, self.gravity = limit, gravity
        self.wind = np.array(wind, float)
        self.floor, self.radius = floor, radius
        self.stiff = stiff


def simulate(sk, spring, poses, fps, loop, preroll=75):
    """Run one spring chain over the frames of a clip and write the swings into the poses (in place)."""
    N = len(poses)
    n = N - 1 if loop else N
    seq = list(range(n)) * 9 if loop else [0] * preroll + list(range(N))
    base = [{b: p.R.get(b, np.eye(3)).copy() for b in spring.bones} for p in poses]
    tip_state, vel, prev_goal = {}, {}, {}
    result = [dict() for _ in range(N)]
    dt = 1.0 / fps
    SUB = 6
    for k, f in enumerate(seq):
        pose = poses[f]
        t = k * dt
        for b in spring.bones:
            pose.mat(b, base[f][b])
        for i, b in enumerate(spring.bones):
            head = pose.point(b)
            goal = pose.tip(b)
            L = np.linalg.norm(goal - head)
            if b not in tip_state:
                tip_state[b], vel[b], prev_goal[b] = goal.copy(), np.zeros(3), (head.copy(), goal.copy())
            p, v = tip_state[b], vel[b]
            h0, g0 = prev_goal[b]
            w = 2 * math.pi * spring.freq[i]
            for s in range(SUB):
                a = (s + 1) / SUB
                h = h0 + (head - h0) * a
                g = g0 + (goal - g0) * a
                gv = (goal - g0) / dt
                acc = (g - p) * (w * w) - (v - gv) * (2 * spring.zeta * w)
                acc = acc + np.array((0, 0, -spring.gravity)) + spring.wind * (1 + 0.3 * math.sin(7.3 * t + i))
                v = v + acc * (dt / SUB)
                p = p + v * (dt / SUB)
                d = p - h
                d = d / max(np.linalg.norm(d), 1e-9)
                p = h + d * L
                if spring.floor is not None and p[2] < spring.floor + spring.radius:
                    p = np.array((p[0], p[1], spring.floor + spring.radius))
                    d = p - h
                    d = d / max(np.linalg.norm(d), 1e-9)
                    p = h + d * L
                    v = v * np.array((0.7, 0.7, 0.0))
                v = v - d * ((v - gv) @ d)
            tip_state[b], vel[b], prev_goal[b] = p, v, (head, goal)
            Sw = swing(goal - head, p - head, limit=spring.limit)
            cur = pose.D(b)[:3, :3]
            pose.set_world_rot(b, Sw @ cur)
            result[f][b] = pose.R[b].copy()
    for f in range(n):
        for b in spring.bones:
            poses[f].mat(b, result[f][b])
    if loop:
        for b in spring.bones:
            poses[n].mat(b, result[0][b])


def blend_rot(A, B, k):
    """Rotation a fraction k of the way from A to B."""
    D = B @ A.T
    c = max(-1.0, min(1.0, (np.trace(D) - 1) / 2))
    ang = math.acos(c)
    if ang < 1e-7:
        return B if k >= 0.5 else A
    axis = np.array((D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]))
    return axis_angle(axis, ang * k) @ A


def settle_ends(sk, springs, poses, home, fps, head_s=0.2, tail_s=0.45):
    """One-shots begin and end exactly on the home pose of the idle loop, spring state included."""
    N = len(poses)
    for f in range(N):
        k = 1.0
        if f / fps < head_s:
            k = min(k, (f / fps) / head_s)
        if (N - 1 - f) / fps < tail_s:
            k = min(k, ((N - 1 - f) / fps) / tail_s)
        if k >= 1.0:
            continue
        k = k * k * (3 - 2 * k)
        for sp in springs:
            for b in sp.bones:
                A = home.R.get(b, np.eye(3))
                B = poses[f].R.get(b, np.eye(3))
                poses[f].mat(b, blend_rot(A, B, k))
