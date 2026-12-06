"""Geometry and math for code-built characters: signed distance fields, meshing, rotations, parts, checks.

Character space (Blender): +X = the character's left, -Y = front, +Z = up, metres, root on the ground.
"""
import math

import numpy as np

TAU = 2 * math.pi


# ---------------------------------------------------------------- colour
def srgb(h):
    h = h.lstrip("#")
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def palette(**kw):
    return {k: srgb(v) for k, v in kw.items()}


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = np.asarray(t, float)[..., None]
    return a * (1 - t) + b * t


def solid(n, c):
    return np.tile(np.asarray(c, float), (n, 1))


# ---------------------------------------------------------------- value noise (painterly variation)
def _hash(ix, iy, iz, seed):
    h = (ix * 374761393 + iy * 668265263 + iz * 1274126177 + seed * 1442695041) & 0x7FFFFFFF
    h = ((h ^ (h >> 13)) * 1103515245) & 0x7FFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def noise(p, scale, seed=0):
    """Smooth value noise in [0, 1] at points p (n, 3)."""
    q = np.asarray(p, float) * scale
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * _hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return out


# ---------------------------------------------------------------- rotations (degrees, character axes)
def rx(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)


def ry(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)


def rz(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)


def euler(p=0.0, r=0.0, w=0.0):
    """pitch (+ = front dips), roll (+ = top leans to the character's left), yaw (+ = turns to its left)."""
    return rz(w) @ rx(p) @ ry(r)


def axis_angle(axis, ang):
    """Rotation of `ang` radians about `axis`."""
    a = np.asarray(axis, float)
    n = np.linalg.norm(a)
    if n < 1e-12 or abs(ang) < 1e-12:
        return np.eye(3)
    x, y, z = a / n
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * (K @ K)


def swing(a, b, limit=None):
    """Shortest rotation taking direction a to direction b (optionally capped, degrees)."""
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    c = np.cross(a, b)
    s = np.linalg.norm(c)
    ang = math.atan2(s, float(a @ b))
    if s < 1e-9:
        if a @ b > 0:
            return np.eye(3)
        c = np.cross(a, (1, 0, 0) if abs(a[0]) < 0.9 else (0, 1, 0))
    if limit is not None:
        lim = math.radians(limit)
        ang = lim * math.tanh(ang / lim)
    return axis_angle(c, ang)


def frame_of(d, up):
    """Orthonormal frame (columns) with first axis d and second as close to `up` as possible."""
    d = d / np.linalg.norm(d)
    u = up - d * (up @ d)
    n = np.linalg.norm(u)
    if n < 1e-9:
        u = np.cross(d, (1, 0, 0))
        n = np.linalg.norm(u)
    u = u / n
    return np.stack([d, u, np.cross(d, u)], 1)


def T(v):
    m = np.eye(4)
    m[:3, 3] = v
    return m


def M3(R):
    m = np.eye(4)
    m[:3, :3] = R
    return m


def apply(M, p):
    return np.asarray(p, float) @ M[:3, :3].T + M[:3, 3]


# ---------------------------------------------------------------- signed distance fields
def sd_sphere(p, c, r):
    return np.linalg.norm(p - np.asarray(c, float), axis=-1) - r


def sd_ellipsoid(p, c, r, R=None):
    q = p - np.asarray(c, float)
    if R is not None:
        q = q @ R                       # world -> local
    r = np.asarray(r, float)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def sd_capsule(p, a, b, ra, rb):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - t[..., None] * ab, axis=-1) - (ra + (rb - ra) * t)


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def sd_union(p, items, k):
    d = None
    for it in items:
        v = it(p)
        d = v if d is None else smin(d, v, k)
    return d


def sd_grad(f, p, e=1e-4):
    g = np.stack([f(p + np.array(o) * e) - f(p - np.array(o) * e)
                  for o in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], -1)
    return g / (2 * e)


def surface_nets(f, lo, hi, h):
    """Iso-surface of an SDF as quads (naive surface nets)."""
    ax = [np.arange(lo[i], hi[i] + h, h) for i in range(3)]
    grid = np.stack(np.meshgrid(*ax, indexing="ij"), -1)
    D = f(grid.reshape(-1, 3)).reshape(grid.shape[:3])
    n = np.array(D.shape)
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    sl = lambda o: D[o[0]:n[0] - 1 + o[0], o[1]:n[1] - 1 + o[1], o[2]:n[2] - 1 + o[2]]
    inside = sum((sl(o) < 0).astype(np.int8) for o in corners)
    active = (inside > 0) & (inside < 8)
    acc = np.zeros(tuple(n - 1) + (3,))
    cnt = np.zeros(tuple(n - 1))
    for a in corners:
        for axis in range(3):
            if a[axis]:
                continue
            b = tuple(a[i] + (1 if i == axis else 0) for i in range(3))
            Da, Db = sl(a), sl(b)
            cross = (Da < 0) != (Db < 0)
            t = np.where(cross, Da / np.where(cross, Da - Db, 1), 0)
            pos = np.broadcast_to(np.array(a, float), cross.shape + (3,)).copy()
            pos[..., axis] += t
            acc[cross] += pos[cross]
            cnt[cross] += 1
    vid = -np.ones(active.shape, int)
    vid[active] = np.arange(active.sum())
    cells = np.argwhere(active)
    verts = np.array(lo) + (cells + acc[active] / cnt[active][:, None]) * h
    quads = []
    rings = {0: [(0, -1, -1), (0, 0, -1), (0, 0, 0), (0, -1, 0)],
             1: [(-1, 0, -1), (-1, 0, 0), (0, 0, 0), (0, 0, -1)],
             2: [(-1, -1, 0), (0, -1, 0), (0, 0, 0), (-1, 0, 0)]}
    for axis, ring in rings.items():
        s0 = [slice(None)] * 3
        s1 = [slice(None)] * 3
        s0[axis] = slice(0, -1)
        s1[axis] = slice(1, None)
        cross = (D[tuple(s0)] < 0) != (D[tuple(s1)] < 0)
        idx = np.argwhere(cross)
        for u in range(3):
            if u != axis:
                idx = idx[(idx[:, u] >= 1) & (idx[:, u] <= n[u] - 2)]
        q = np.stack([vid[tuple((idx + np.array(o)).T)] for o in ring], 1)
        flip = D[tuple(idx.T)] >= 0
        q[flip] = q[flip][:, ::-1]
        quads.append(q)
    return verts, np.concatenate(quads)


def dual_contour(f, lo, hi, h, bias=0.10, slack=0.08):
    """Surface nets with each vertex put where the tangent planes at its edge crossings meet, so a crease or a
    bevel edge stays a line instead of being rounded by about a cell. Same grid, same triangle count. Returns
    triangles, each quad split along the diagonal that stays closer to the surface (so creases do not zigzag)."""
    ax = [np.arange(lo[i], hi[i] + h, h) for i in range(3)]
    grid = np.stack(np.meshgrid(*ax, indexing="ij"), -1)
    D = f(grid.reshape(-1, 3)).reshape(grid.shape[:3])
    n = np.array(D.shape)
    inside = sum((D[i:n[0] - 1 + i, j:n[1] - 1 + j, k:n[2] - 1 + k] < 0).astype(np.int8)
                 for i in (0, 1) for j in (0, 1) for k in (0, 1))
    active = (inside > 0) & (inside < 8)
    vid = -np.ones(active.shape, int)
    vid[active] = np.arange(active.sum())
    cells = np.argwhere(active)
    N = len(cells)
    ata, atb, mass, cnt = np.zeros((N, 3, 3)), np.zeros((N, 3)), np.zeros((N, 3)), np.zeros(N)
    quads = []
    rings = {0: [(0, -1, -1), (0, 0, -1), (0, 0, 0), (0, -1, 0)],
             1: [(-1, 0, -1), (-1, 0, 0), (0, 0, 0), (0, 0, -1)],
             2: [(-1, -1, 0), (0, -1, 0), (0, 0, 0), (-1, 0, 0)]}
    for axis, ring in rings.items():
        s0, s1 = [slice(None)] * 3, [slice(None)] * 3
        s0[axis], s1[axis] = slice(0, -1), slice(1, None)
        idx = np.argwhere((D[tuple(s0)] < 0) != (D[tuple(s1)] < 0))
        step = np.eye(3, dtype=int)[axis]
        da, db = D[tuple(idx.T)], D[tuple((idx + step).T)]
        base = np.array(lo) + idx * h
        pts = base.copy()
        # bracketed refinement (regula falsi, Illinois): carved profiles are far from linear along an edge, and a
        # crossing point off the surface makes the solved vertex jitter into ragged "stitched" edges
        ta, tb, fa, fb = np.zeros(len(idx)), np.ones(len(idx)), da.copy(), db.copy()
        for _ in range(5):
            t = ta + (tb - ta) * fa / np.where(fa == fb, 1.0, fa - fb)
            t = np.clip(t, ta, tb)
            pts[:, axis] = base[:, axis] + t * h
            ft = f(pts)
            same = (ft < 0) == (fa < 0)
            ta, tb = np.where(same, t, ta), np.where(same, tb, t)
            fa, fb = np.where(same, ft, fa * 0.5), np.where(same, fb * 0.5, ft)
        t = ta + (tb - ta) * fa / np.where(fa == fb, 1.0, fa - fb)
        pts[:, axis] = base[:, axis] + np.clip(t, 0, 1) * h
        g = sd_grad(f, pts, h * 0.08)
        g /= np.maximum(np.linalg.norm(g, axis=1), 1e-12)[:, None]
        for o in ring:
            c = idx + np.array(o)
            ok = np.all((c >= 0) & (c <= n - 2), axis=1)
            v = vid[tuple(c[ok].T)]
            np.add.at(ata, v, g[ok][:, :, None] * g[ok][:, None, :])
            np.add.at(atb, v, g[ok] * (g[ok] * pts[ok]).sum(1)[:, None])
            np.add.at(mass, v, pts[ok])
            np.add.at(cnt, v, 1.0)
        for u in range(3):
            if u != axis:
                idx = idx[(idx[:, u] >= 1) & (idx[:, u] <= n[u] - 2)]
        q = np.stack([vid[tuple((idx + np.array(o)).T)] for o in ring], 1)
        flip = D[tuple(idx.T)] >= 0
        q[flip] = q[flip][:, ::-1]
        quads.append(q)
    m = mass / cnt[:, None]
    rhs = atb - np.einsum("nij,nj->ni", ata, m)
    verts = m + np.linalg.solve(ata + bias * np.eye(3)[None], rhs[..., None])[..., 0]
    low = np.array(lo) + cells * h
    verts = np.clip(verts, low - slack * h, low + (1 + slack) * h)
    q = np.concatenate(quads)
    a, b, c, d = (q[:, i] for i in range(4))
    ac = np.abs(f((verts[a] + verts[c]) / 2)) <= np.abs(f((verts[b] + verts[d]) / 2))
    tris = np.concatenate([np.stack([a, b, c], 1)[ac], np.stack([a, c, d], 1)[ac],
                           np.stack([a, b, d], 1)[~ac], np.stack([b, c, d], 1)[~ac]])
    # a solved vertex can overshoot and fold a triangle back (a dark speck once painted): ease those towards the
    # middle of their crossings until no face points against the surface
    for _ in range(4):
        p0, p1, p2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
        fn = np.cross(p1 - p0, p2 - p0)
        area = np.linalg.norm(fn, axis=1)
        g = sd_grad(f, (p0 + p1 + p2) / 3, h * 0.08)
        bad = ((fn * g).sum(1) < 0.20 * area * np.linalg.norm(g, axis=1)) & (area > 1e-9)
        if not bad.any():
            break
        k = np.unique(tris[bad])
        verts[k] += (m[k] - verts[k]) * 0.6
    return verts, tris


def edges_of(faces):
    e = []
    for f in faces:
        for i in range(len(f)):
            e.append((f[i], f[(i + 1) % len(f)]))
    e = np.array(e)
    return np.concatenate([e, e[:, ::-1]])


def relax(f, verts, faces, iters=5, lam=0.55):
    """Laplacian smoothing that keeps vertices on the surface."""
    e = edges_of(faces)
    deg = np.bincount(e[:, 0], minlength=len(verts))[:, None]
    for _ in range(iters):
        avg = np.zeros_like(verts)
        np.add.at(avg, e[:, 0], verts[e[:, 1]])
        verts = verts + lam * (avg / np.maximum(deg, 1) - verts)
        for _ in range(2):
            g = sd_grad(f, verts)
            verts = verts - (f(verts) / np.maximum((g * g).sum(-1), 1e-9))[:, None] * g
    return verts


# ---------------------------------------------------------------- splines and parameters
def catmull(pts, n):
    P = np.asarray(pts, float)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    segs = len(P) - 3
    out = []
    for t in np.linspace(0, segs, n):
        i = min(int(t), segs - 1)
        f = t - i
        p0, p1, p2, p3 = P[i:i + 4]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * f ** 3))
    return np.array(out)


def arclens(pts):
    pts = np.asarray(pts, float)
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])


def polyline_param(p, pts):
    """Arc length of the closest point on a polyline."""
    pts = np.asarray(pts, float)
    best = np.full(len(p), 1e9)
    u = np.zeros(len(p))
    s = 0.0
    for i, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
        ab = b - a
        L = np.linalg.norm(ab)
        raw = ((p - a) @ ab) / (L * L)
        t = np.clip(raw, 0 if i else -9, 1 if i < len(pts) - 2 else 9)
        d = np.linalg.norm(p - a - np.clip(raw, 0, 1)[:, None] * ab, axis=1)
        take = d < best
        best[take] = d[take]
        u[take] = s + t[take] * L
        s += L
    return u


def chain_weights(u, joints, bones, blends):
    """Weights along a 1-D parameter. bones[i] spans joints[i-1]..joints[i]."""
    n = len(u)
    step = [smoothstep(j - b, j + b, u) for j, b in zip(joints, blends)]
    out = {}
    for i, name in enumerate(bones):
        lo = step[i - 1] if i > 0 else np.ones(n)
        hi = step[i] if i < len(joints) else np.zeros(n)
        out[name] = np.clip(lo - hi, 0, 1)
    return out


# ---------------------------------------------------------------- parts
# Material families, kept as data (per vertex and per texel) so a later shading pass can treat each one
# differently. The numbers are starting hints for that pass: roughness, metalness, subsurface weight.
REGIONS = {
    "skin": (0.55, 0.0, 0.55), "nail": (0.38, 0.0, 0.20), "hair": (0.48, 0.0, 0.15), "bone": (0.52, 0.0, 0.18),
    "wood": (0.74, 0.0, 0.0), "leather": (0.60, 0.0, 0.0), "cloth": (0.88, 0.0, 0.08), "rope": (0.86, 0.0, 0.0),
    "feather": (0.58, 0.0, 0.25), "metal": (0.30, 1.0, 0.0), "glass": (0.06, 0.0, 0.0), "liquid": (0.12, 0.0, 0.35),
    "eyes": (0.05, 0.0, 0.10), "mouth": (0.35, 0.0, 0.40), "stone": (0.70, 0.0, 0.0), "fx": (1.0, 0.0, 0.0),
}
REGION_NAMES = list(REGIONS)


# Painted surfaces: name -> (base, shadow, lit) as sRGB hex. The character fills this; the texture paint uses the
# shadow colour for occlusion, cavities and the underside, and the lit colour for edges and upper faces.
TONES = {}
REGION_TONE = {"wood": "wood", "bone": "bone", "leather": "leather"}    # parts with no tone of their own


def tint_ratios(tone):
    """(shadow / base, lit / base) of a painted tone, componentwise in sRGB. A plain violet-leaning dusk and warm
    light stand in when there is no tone."""
    if tone not in TONES:
        return np.array((0.64, 0.60, 0.72)), np.array((1.26, 1.23, 1.16))
    base, shadow, lit = (np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) for h in TONES[tone])
    base = np.maximum(base, 8.0)
    return shadow / base, lit / base


# the colour the deepest creases of a tone go to (sRGB hex): cool and a little violet where the shadow tone is only
# darker, one per material so that skin, hair, bone, rope and leather each hold their own dark
CREASE = {}


def crease_ratio(tone):
    """crease colour / base colour of a painted tone, componentwise in sRGB. Without an entry: the shadow tone pushed
    further down and towards violet."""
    if tone in CREASE and tone in TONES:
        base, deep = (np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) for h in (TONES[tone][0], CREASE[tone]))
        return deep / np.maximum(base, 8.0)
    sr, _ = tint_ratios(tone)
    return np.clip(sr ** 1.7 * np.array((1.0, 0.93, 1.10)), 0.05, 1.0)


class Part:
    """A piece of a mesh: geometry, per-vertex colour and skin weights.

    mesh   object it is merged into ("Body", a prop name, or an effect name)
    group  collision group used by the probes
    glow   0..1 per-vertex self light (baked into the emissive map)
    uv     per-vertex uv for effect cards (their textures are authored, not unwrapped)
    region material family, one of REGIONS (required for everything that is not an effect picture)
    tone   name in TONES: shadow and lit tints of this surface (c may be None: the tone's base colour)
    accent fn(points) -> (towards shadow 0..1, towards lit 0..1): broad strokes painted per texel
    ramp   (fn(points) -> 0..1, shadow strength, light strength): ONE ramp over the whole mass this piece belongs to
           (top to bottom of a flame, knob to sleeve of a bone, shoulder to hand of an arm). Without it the piece
           ramps by its own height, which on a small piece reads as flat colour.
    """

    def __init__(self, v, f, c, w, mesh="Body", group="body", glow=0.0, uv=None, flat=False, region=None, tone=None,
                 accent=None):
        self.v = np.asarray(v, float)
        self.f = [[int(i) for i in q] for q in f]
        n = len(self.v)
        c = srgb(TONES[tone][0]) if c is None else np.asarray(c, float)
        self.c = solid(n, c) if c.ndim == 1 else c
        self.tone, self.accent = tone, accent
        self.ramp = None
        self.w = {w: np.ones(n)} if isinstance(w, str) else w
        self.mesh, self.group = mesh, group
        self.glow = np.full(n, float(glow)) if np.ndim(glow) == 0 else np.asarray(glow, float)
        self.uv = None if uv is None else np.asarray(uv, float)
        self.flat = flat
        assert region is None or region in REGIONS, region
        self.region = region
        assert len(self.c) == n and all(len(a) == n for a in self.w.values()), (mesh, group)


def orient_outward(verts, faces):
    """Flip a closed surface if its signed volume is negative."""
    vol = 0.0
    for f in faces:
        for i in range(1, len(f) - 1):
            vol += np.dot(verts[f[0]], np.cross(verts[f[i]], verts[f[i + 1]]))
    return faces if vol > 0 else [list(f)[::-1] for f in faces]


def blob(f, lo, hi, h, iters=5, sharp=False):
    """Mesh an SDF. sharp=True keeps creases and bevel edges crisp (dual contouring, no relaxing)."""
    if sharp:
        v, t = dual_contour(f, lo, hi, h)
        return v, [list(r) for r in t]
    v, q = surface_nets(f, lo, hi, h)
    v = relax(f, v, q, iters=iters)
    return v, [list(r) for r in q]


def ellipsoid(c, r, nu=20, nv=14, R=None):
    c, r = np.asarray(c, float), np.asarray(r, float)
    verts = [(0, 0, -1)]
    for j in range(1, nv):
        th = math.pi * j / nv - math.pi / 2
        for i in range(nu):
            ph = TAU * i / nu
            verts.append((math.cos(th) * math.cos(ph), math.cos(th) * math.sin(ph), math.sin(th)))
    verts.append((0, 0, 1))
    faces = []
    for i in range(nu):
        faces.append([0, 1 + (i + 1) % nu, 1 + i])
    for j in range(nv - 2):
        for i in range(nu):
            a, b = 1 + j * nu + i, 1 + j * nu + (i + 1) % nu
            faces.append([a, b, b + nu, a + nu])
    top = len(verts) - 1
    base = 1 + (nv - 2) * nu
    for i in range(nu):
        faces.append([base + i, base + (i + 1) % nu, top])
    v = np.array(verts, float) * r
    if R is not None:
        v = v @ R.T
    return v + c, faces


def superbox(c, half, e=0.35, nu=16, nv=10, R=None):
    """Rounded box (superellipsoid)."""
    v, f = ellipsoid((0, 0, 0), (1, 1, 1), nu, nv)
    th = np.arcsin(np.clip(v[:, 2], -1, 1))
    ph = np.arctan2(v[:, 1], v[:, 0])
    sp = lambda x: np.sign(x) * np.abs(x) ** e
    q = np.stack([sp(np.cos(th)) * sp(np.cos(ph)), sp(np.cos(th)) * sp(np.sin(ph)), sp(np.sin(th))], 1)
    q = q * np.asarray(half, float)
    if R is not None:
        q = q @ R.T
    return q + np.asarray(c, float), f


def tube(path, radii, sides=10, n=None, cap=True, up=(0, 0, 1), flatten=1.0):
    """Swept circle along a spline. Returns (verts, faces, arc length of every vertex)."""
    pts = np.asarray(path, float)
    n = n or max(8, 6 * (len(pts) - 1))
    P = catmull(pts, n)
    al = arclens(P)
    rr = np.asarray(radii, float)
    pa = arclens(pts)
    pa = pa / pa[-1]
    R = np.interp(al / al[-1], np.linspace(0, 1, len(rr)) if len(rr) != len(pts) else pa, rr)
    tang = np.gradient(P, axis=0)
    tang /= np.linalg.norm(tang, axis=1)[:, None]
    nrm = np.asarray(up, float)
    nrm = nrm - tang[0] * (nrm @ tang[0])
    if np.linalg.norm(nrm) < 1e-3:
        nrm = np.cross(tang[0], (1, 0, 0))
    verts, arc = [], []
    for i in range(n):
        nrm = nrm - tang[i] * (nrm @ tang[i])
        nrm /= np.linalg.norm(nrm)
        bn = np.cross(tang[i], nrm)
        for k in range(sides):
            a = TAU * k / sides
            verts.append(P[i] + R[i] * (math.cos(a) * nrm * flatten + math.sin(a) * bn))
            arc.append(al[i])
    faces = []
    for i in range(n - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            faces.append([a, b, b + sides, a + sides])
    if cap:
        c0, c1 = len(verts), len(verts) + 1
        verts += [P[0] - tang[0] * R[0] * 0.6, P[-1] + tang[-1] * R[-1] * 0.8]
        arc += [0.0, al[-1]]
        for k in range(sides):
            faces.append([c0, (k + 1) % sides, k])
            faces.append([c1, (n - 1) * sides + k, (n - 1) * sides + (k + 1) % sides])
    v = np.array(verts)
    return v, orient_outward(v - v.mean(0), faces) if cap else faces, np.array(arc)


def lathe(profile, sides=24, c=(0, 0, 0), R=None, wobble=None):
    """Surface of revolution about local +Z. profile = [(radius, z), ...] from bottom to top.

    wobble(angle, k) -> radius multiplier (petal ridges, broken edges). Returns (verts, faces, k index).
    """
    verts, ks = [], []
    for k, (r, z) in enumerate(profile):
        for i in range(sides):
            a = TAU * i / sides
            m = 1.0 if wobble is None else wobble(a, k)
            verts.append((r * m * math.cos(a), r * m * math.sin(a), z))
            ks.append(k)
    faces = []
    for k in range(len(profile) - 1):
        for i in range(sides):
            a, b = k * sides + i, k * sides + (i + 1) % sides
            faces.append([a, b, b + sides, a + sides])
    v = np.array(verts, float)
    if R is not None:
        v = v @ R.T
    return v + np.asarray(c, float), faces, np.array(ks)


def disc(c, normal, r0, r1, sides=24, thick=0.0):
    """Flat ring (r0 may be 0), facing `normal`; returns (verts, faces, radius fraction)."""
    F = frame_of(np.asarray(normal, float), np.array((0.0, 0.0, 1.0)))
    n, u, w = F[:, 0], F[:, 1], F[:, 2]
    c = np.asarray(c, float)
    rings = [r0, r1]
    verts, rad = [], []
    for side in ([1] if thick == 0 else [1, -1]):
        for r in rings:
            for i in range(sides):
                a = TAU * i / sides
                verts.append(c + n * side * thick / 2 + r * (math.cos(a) * u + math.sin(a) * w))
                rad.append(0.0 if r == r0 else 1.0)
    faces = []

    def band(a0, b0, flip):
        for i in range(sides):
            q = [a0 + i, b0 + i, b0 + (i + 1) % sides, a0 + (i + 1) % sides]
            faces.append(q[::-1] if flip else q)

    band(0, sides, False)
    if thick:
        band(2 * sides, 3 * sides, True)
        band(sides, 3 * sides, False)
    return np.array(verts), faces, np.array(rad)


def rock(c, r, seed, nu=7, nv=5):
    v, f = ellipsoid((0, 0, 0), (1, 1, 1), nu, nv)
    rng = np.random.default_rng(seed)
    v = v * (1 + rng.uniform(-0.28, 0.22, len(v)))[:, None]
    v = v * np.asarray(r, float)
    return v + np.asarray(c, float), f


def merge(*chunks):
    """Join (verts, faces) chunks."""
    V, F, off = [], [], 0
    for v, f in chunks:
        V.append(v)
        F += [[i + off for i in q] for q in f]
        off += len(v)
    return np.concatenate(V), F


def solid_report(verts, tris, min_tris=200):
    """Watertightness and orientation of a triangle mesh, like tools/solids.mjs does on the shipped GLB: weld at
    0.01 mm, count open edges (used once) and non-manifold edges (used 3+ times), and the signed volume of every welded
    component about its own centroid. Negative volume = the piece is inside out (winding and normals point inward).
    Returns (open, non_manifold, [components with >= min_tris triangles: dict(tris, open, volume)])."""
    v = np.asarray(verts, float)
    t = np.asarray(tris, int)
    _, inv = np.unique(np.round(v * 1e5).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    t = inv[t]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    e.sort(1)
    ue, cnt = np.unique(e, axis=0, return_counts=True)
    parent = np.arange(inv.max() + 1)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in ue:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    root = np.array([find(a) for a in range(len(parent))])
    pos = np.zeros((len(parent), 3))
    pos[inv] = v
    out = []
    for r in np.unique(root[t[:, 0]]):
        sel = root[t[:, 0]] == r
        tt = t[sel]
        c = pos[np.unique(tt)].mean(0)
        a, b, d = pos[tt[:, 0]] - c, pos[tt[:, 1]] - c, pos[tt[:, 2]] - c
        vol = float(np.einsum("ij,ij->i", a, np.cross(b, d)).sum() / 6)
        ob = int(((cnt == 1) & (root[ue[:, 0]] == r)).sum())
        if len(tt) >= min_tris:
            out.append(dict(tris=int(len(tt)), open=ob, volume=vol))
    return int((cnt == 1).sum()), int((cnt > 2).sum()), out
