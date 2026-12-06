"""Measurements that fail loudly: floor, parts crossing each other, seams between clips, planted feet.

All on the numpy skinning, which build.py has already proven equal to Blender's own evaluation.
"""
import os

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

FPS = 30


class Group:
    """Triangles of one collision group (or several) across the opaque meshes."""

    def __init__(self, meshes, names):
        names = (names,) if isinstance(names, str) else names
        self.items = []
        self.names = []
        for m in meshes:
            sel = np.isin(m.tri_group, names)
            if sel.any():
                used = np.unique(m.tris[sel])
                remap = -np.ones(len(m.v), int)
                remap[used] = np.arange(len(used))
                self.items.append((m, used, remap[m.tris[sel]]))
                self.names.append((m, used, None, m.tri_group[sel]))
        assert self.items, "empty collision group %s" % (names,)

    def of(self, tri):
        """Collision group name of a triangle (index into posed()'s faces)."""
        for m, used, tris, names in self.names:
            if tri < len(names):
                return str(names[tri])
            tri -= len(names)
        return "?"

    def posed(self, skinned):
        V, F, off = [], [], 0
        for m, used, tris in self.items:
            v = skinned[m.name][used]
            V.append(v)
            F.append(tris + off)
            off += len(used)
        return np.concatenate(V), np.concatenate(F)


def tree_of(v, f):
    return BVHTree.FromPolygons([tuple(p) for p in v], [tuple(int(i) for i in t) for t in f])


def cross_depth(a, b, ignore):
    """Triangle pairs of a and b that intersect (minus the ones joined at rest) and how deep a's
    vertices of those triangles sit behind b's surface."""
    va, fa = a
    vb, fb = b
    if (va.min(0) > vb.max(0)).any() or (vb.min(0) > va.max(0)).any():
        return 0, 0.0
    tb = tree_of(vb, fb)
    pairs = [p for p in tree_of(va, fa).overlap(tb) if p not in ignore]
    depth = 0.0
    for i in {k for p in pairs for k in fa[p[0]]}:
        loc, nrm, _, dist = tb.find_nearest(Vector(va[i]), 0.08)
        if loc is not None and (Vector(va[i]) - loc).dot(nrm) < 0:
            depth = max(depth, dist)
    return len(pairs), depth


def run(CH, sk, takes, home, meshes, quick, log):
    opaque = [m for m in meshes if not m.is_fx]
    cfg = CH.PROBES
    rest = {m.name: m.v for m in opaque}
    pairs = []
    for spec in cfg.get("cross", []):
        a, b = spec[0], spec[1]
        ga, gb = Group(opaque, a), Group(opaque, b)
        A, B = ga.posed(rest), gb.posed(rest)
        ignore = set(tree_of(*A).overlap(tree_of(*B)))
        pairs.append(("%s x %s" % (a if isinstance(a, str) else "+".join(a), b if isinstance(b, str) else "+".join(b)), ga, gb, ignore))
    home_v = {m.name: m.skin(home) for m in opaque}
    report = {"clips": {}}
    for name, (c, poses) in takes.items():
        sv = [{m.name: m.skin(p) for m in opaque} for p in poses]
        allv = [np.concatenate(list(s.values())) for s in sv]
        low = min(range(len(allv)), key=lambda f: allv[f][:, 2].min())
        only = os.environ.get("FAST", "")
        if only not in ("", "1") and name not in only.split(","):
            continue
        r = dict(frames=c.frames, floor_mm=round(float(allv[low][:, 2].min()) * 1000, 2), floor_frame=low)
        deep = min(opaque, key=lambda m: sv[low][m.name][:, 2].min())
        k = int(sv[low][deep.name][:, 2].argmin())
        r["floor_owner"] = "%s:%s" % (deep.name, deep.bones[int(deep.W[k].argmax())])
        steps = [np.linalg.norm(allv[f] - allv[f - 1], axis=1).max() for f in range(1, len(allv))]
        r["max_step_mm"] = round(float(max(steps)) * 1000, 1)
        r["max_step_frame"] = int(np.argmax(steps)) + 1
        f = r["max_step_frame"]
        fast = max(opaque, key=lambda m: np.linalg.norm(sv[f][m.name] - sv[f - 1][m.name], axis=1).max())
        k = int(np.linalg.norm(sv[f][fast.name] - sv[f - 1][fast.name], axis=1).argmax())
        r["step_owner"] = "%s:%s" % (fast.name, fast.bones[int(fast.W[k].argmax())])
        hv = np.concatenate([home_v[m.name] for m in opaque])
        if c.loop:
            r["seam_mm"] = round(float(np.linalg.norm(allv[0] - allv[-1], axis=1).max()) * 1000, 3)
            r["start_vs_home_mm"] = round(float(np.linalg.norm(allv[0] - hv, axis=1).max()) * 1000, 2)
        else:
            if not getattr(c, "free_start", False):
                r["start_vs_home_mm"] = round(float(np.linalg.norm(allv[0] - hv, axis=1).max()) * 1000, 2)
            if not c.hold:
                r["end_vs_home_mm"] = round(float(np.linalg.norm(allv[-1] - hv, axis=1).max()) * 1000, 2)
        cross = {}
        stride = 4 if quick else 2
        for label, ga, gb, ignore in pairs:
            frames, depth, worst = 0, 0.0, -1
            for f in range(0, c.frames, stride):
                n, d = cross_depth(ga.posed(sv[f]), gb.posed(sv[f]), ignore)
                if n:
                    frames += 1
                    if only:
                        va, fa = ga.posed(sv[f])
                        hit = [q for q in tree_of(va, fa).overlap(tree_of(*gb.posed(sv[f]))) if q not in ignore]
                        at = np.mean([va[k] for q in hit for k in fa[q[0]]], axis=0)
                        who = ["+".join(sorted({g.of(q[k]) for q in hit})) for k, g in ((0, ga), (1, gb))]
                        log("    %s f%-3d [%s] x [%s] %.1fmm %d tris at %s" % (name, f, who[0], who[1], d * 1000, len(hit), np.round(at, 3)))
                    if d >= depth:
                        depth, worst = d, f
            if frames:
                cross[label] = dict(frames=frames, depth_mm=round(float(depth) * 1000, 1), worst_frame=worst)
        r["crossings"] = cross
        if c.speed and "feet" in cfg:
            slide = 0.0
            for bone, point, stance in cfg["feet"]:
                w = [p.point(bone, point) for p in poses]
                for f in range(1, c.frames):
                    if stance(c, (f - 1) / FPS) and stance(c, f / FPS):
                        err = (w[f] - w[f - 1]) - np.array((0, c.speed / FPS, 0))
                        slide = max(slide, float(np.linalg.norm(err[:2])))
            r["foot_slide_mm"] = round(slide * 1000, 2)
        report["clips"][name] = r
        if r["floor_mm"] < -5:
            log("         below the floor:", r["floor_owner"])
        log("%-8s floor %6.1f mm @%-3d step %6.1f mm @%-3d %-16s %s%s%s" % (
            name, r["floor_mm"], low, r["max_step_mm"], r["max_step_frame"], r["step_owner"],
            " ".join("%s=%s" % (k[:-3], r[k]) for k in ("seam_mm", "start_vs_home_mm", "end_vs_home_mm", "foot_slide_mm") if k in r),
            "  CROSS " if cross else "  clean",
            "; ".join("%s %df %.1fmm @%d" % (k, v["frames"], v["depth_mm"], v["worst_frame"]) for k, v in cross.items())))
    return report
