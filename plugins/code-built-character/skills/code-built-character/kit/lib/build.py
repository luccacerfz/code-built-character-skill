"""Build one character end to end.

blender -b --factory-startup -P lib/build.py -- witchdoctor [--quick]

  metarig -> Rigify control rig -> game skeleton -> meshes (painted textures, LOD1) -> clips (pose,
  springs, effects) -> baked onto the Rigify controls -> probes -> work/<id>.blend, web GLB, engine FBX
"""
import importlib
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

if bpy.app.version < (4, 4, 0):
    raise SystemExit("Blender 4.4 or newer is required, this is %s: the animation baking writes layered actions "
                     "(slots, layers, channelbags), which older versions do not have. Install Blender 4.5 LTS or "
                     "newer and point BLENDER at it." % bpy.app.version_string)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + "/lib", ROOT + "/chars"]

import addon_utils  # noqa: E402

import anim  # noqa: E402
import core  # noqa: E402
import fx as fxmod  # noqa: E402
import probes  # noqa: E402
import rig as rigmod  # noqa: E402
import export as exporter  # noqa: E402

FPS = anim.FPS
ARGS = sys.argv[sys.argv.index("--") + 1:]
CID = ARGS[0]
QUICK = "--quick" in ARGS
CH = importlib.import_module(CID)
ID = CH.ID
WORK = ROOT + "/work/" + CID
os.makedirs(WORK, exist_ok=True)
T0 = time.time()


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


def np4(m):
    return np.array([[m[i][j] for j in range(4)] for i in range(4)], float)


def select(ob):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


# ================================================================ rig
def build_rig(bones):
    arm = bpy.data.armatures.new(ID + "_metarig")
    meta = bpy.data.objects.new(ID + "_metarig", arm)
    bpy.context.scene.collection.objects.link(meta)
    select(meta)
    bpy.ops.object.mode_set(mode="EDIT")
    for b in bones:
        e = arm.edit_bones.new(b.name)
        e.head, e.tail = Vector(b.head), Vector(b.tail)
        d = (b.tail - b.head) / np.linalg.norm(b.tail - b.head)
        e.align_roll(Vector((0, -1, 0)) if abs(d[2]) > 0.7 else Vector((0, 0, 1)))
        if b.parent:
            e.parent = arm.edit_bones[b.parent]
            e.use_connect = b.kind == "link"
    bpy.ops.object.mode_set(mode="OBJECT")
    coll = arm.collections.new("Controls")           # Rigify refuses to generate without a UI row
    for bone in arm.bones:
        coll.assign(bone)
    coll.rigify_ui_row = 1
    for b in bones:
        pb = meta.pose.bones[b.name]
        if b.kind == "single":
            pb.rigify_type = "basic.super_copy"
        elif b.kind == "chain":
            pb.rigify_type = "limbs.simple_tentacle"
            pb.rigify_parameters.copy_rotation_axes = (False, False, False)
    select(meta)
    bpy.ops.pose.rigify_generate()
    rg = bpy.context.object
    rg.name = ID + "_Rig"
    for b in rg.data.bones:
        if b.use_deform:
            b.bbone_segments = 1
    for b in bones:
        assert b.name in rg.pose.bones, "Rigify made no control called " + b.name
        assert "ORG-" + b.name in rg.pose.bones, b.name
        rg.pose.bones[b.name].rotation_mode = "QUATERNION"
    meta.hide_set(True)
    meta.hide_render = True
    return meta, rg


def build_skeleton(bones, fx_bones, rg):
    arm = bpy.data.armatures.new(ID + "_skeleton")
    ob = bpy.data.objects.new(ID + "_skeleton", arm)
    bpy.context.scene.collection.objects.link(ob)
    select(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    r = arm.edit_bones.new("root")
    r.head, r.tail, r.roll = (0, 0, 0), (0, 0.25, 0), 0.0
    for b in bones:
        src = rg.data.bones["ORG-" + b.name]
        e = arm.edit_bones.new(b.name)
        e.head, e.tail = src.head_local, src.tail_local
        e.matrix = src.matrix_local.copy()
        e.length = src.length
        e.parent = arm.edit_bones[b.parent or "root"]
    for b in fx_bones:
        e = arm.edit_bones.new(b.name)
        e.head, e.tail = Vector(b.head), Vector(b.tail)
        e.align_roll(Vector((0, -1, 0)))
        e.parent = r
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for b in bones:
        c = ob.pose.bones[b.name].constraints.new("COPY_TRANSFORMS")
        c.target, c.subtarget = rg, "ORG-" + b.name
        c.target_space = c.owner_space = "POSE"
    return ob


# ================================================================ meshes
def finalize_weights(W, n):
    names = list(W)
    M = np.stack([W[k] for k in names], 1)
    M[M < 0.004] = 0
    if M.shape[1] > 4:
        order = np.argsort(-M, 1)[:, 4:]
        np.put_along_axis(M, order, 0, 1)
    tot = M.sum(1)
    assert tot.min() > 1e-3, "unweighted vertices: %d" % (tot <= 1e-3).sum()
    return names, M / tot[:, None]


class Mesh:
    def __init__(self, name, parts, skel):
        self.name = name
        self.v = np.concatenate([p.v for p in parts])
        self.faces, self.group, off = [], [], 0
        for p in parts:
            self.faces += [[i + off for i in f] for f in p.f]
            self.group += [p.group] * len(p.f)
            off += len(p.v)
        self.c = np.concatenate([p.c for p in parts])
        self.glow = np.concatenate([p.glow for p in parts])
        regs = []
        for p in parts:
            assert p.region or p.group == "fx", "%s/%s: a part without a material region" % (name, p.group)
            regs += [core.REGION_NAMES.index(p.region or "fx")] * len(p.v)
        self.region = np.array(regs, int)
        n = len(self.v)
        # what the texture paint needs: whose vertex it is, its shadow and light tints, its height within its piece
        self.parts = parts
        self.part_id = np.concatenate([np.full(len(p.v), i) for i, p in enumerate(parts)])
        ratios = [core.tint_ratios(p.tone or core.REGION_TONE.get(p.region)) for p in parts]
        self.sratio = np.concatenate([np.tile(r[0], (len(p.v), 1)) for p, r in zip(parts, ratios)])
        self.lratio = np.concatenate([np.tile(r[1], (len(p.v), 1)) for p, r in zip(parts, ratios)])
        self.cratio = np.concatenate([np.tile(core.crease_ratio(p.tone or core.REGION_TONE.get(p.region)), (len(p.v), 1)) for p in parts])
        self.grad = np.concatenate([(p.v[:, 2] - p.v[:, 2].min()) / max(np.ptp(p.v[:, 2]), 0.03) if p.ramp is None
                                    else np.clip(p.ramp[0](p.v), 0.0, 1.0) for p in parts])
        # how strongly the ramp pulls towards shadow and towards light: a mass ramp is broad and deliberate, the
        # default per-piece ramp stays the quiet 0.40 / 0.30 it always was
        self.ramp_k = np.concatenate([np.tile((0.40, 0.30) if p.ramp is None else p.ramp[1:3], (len(p.v), 1)) for p in parts])
        W, off = {}, 0
        for p in parts:
            for b, w in p.w.items():
                W.setdefault(b, np.zeros(n))[off:off + len(p.v)] += w
            off += len(p.v)
        self.bones, self.W = finalize_weights(W, n)
        self.is_fx = parts[0].group == "fx"
        flat = []
        for p in parts:
            flat += [p.flat] * len(p.f)

        me = bpy.data.meshes.new(ID + "_" + name)
        me.from_pydata([tuple(v) for v in self.v], [], [tuple(f) for f in self.faces])
        assert not me.validate(), name + ": invalid geometry was removed"
        me.polygons.foreach_set("use_smooth", np.array([not f for f in flat], bool))
        vid = me.attributes.new("_VID", "FLOAT", "POINT")
        vid.data.foreach_set("value", np.arange(n, dtype=np.float32))
        reg = me.attributes.new("_REGION", "FLOAT", "POINT")
        reg.data.foreach_set("value", self.region.astype(np.float32))
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        col.data.foreach_set("color", np.concatenate([self.c, np.ones((n, 1))], 1).astype(np.float32).ravel())
        self.ob = bpy.data.objects.new(ID + "_" + name, me)
        bpy.context.scene.collection.objects.link(self.ob)
        for i, b in enumerate(self.bones):
            assert b in skel.data.bones, b
            g = self.ob.vertex_groups.new(name=b)
            for k in np.nonzero(self.W[:, i])[0]:
                g.add([int(k)], float(self.W[k, i]), "REPLACE")
        self.ob.parent = skel
        mod = self.ob.modifiers.new("Skin", "ARMATURE")
        mod.object = skel
        if any(p.uv is not None for p in parts):
            uv = np.concatenate([p.uv for p in parts])
            lay = me.uv_layers.new(name="UVMap")
            li = np.zeros(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", li)
            lay.data.foreach_set("uv", uv[li].astype(np.float32).ravel())
        me.calc_loop_triangles()
        self.tris = np.array([list(t.vertices) for t in me.loop_triangles], int)
        self.tri_group = np.array([self.group[t.polygon_index] for t in me.loop_triangles])

    def skin(self, pose, v=None, W=None):
        v = self.v if v is None else v
        W = self.W if W is None else W
        out = np.zeros_like(v)
        for i, b in enumerate(self.bones):
            w = W[:, i]
            nz = w > 0
            if nz.any():
                M = pose.D(b)
                out[nz] += w[nz, None] * (v[nz] @ M[:3, :3].T + M[:3, 3])
        return out


# ================================================================ painted textures
def neighbours(m):
    """Directed edges (from, to) of a mesh and how many leave each vertex."""
    e = np.concatenate([m.tris[:, [0, 1]], m.tris[:, [1, 2]], m.tris[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    return e[:, 0], e[:, 1], np.maximum(np.bincount(e[:, 0], minlength=len(m.v)), 1)


def relax(x, nb, times):
    """Average a per-vertex value with its neighbours, a few times over."""
    i, j, count = nb
    for _ in range(times):
        x = 0.5 * x + 0.5 * np.bincount(i, weights=x[j], minlength=len(x)) / count
    return x


SHORT_REACH = 0.03                                      # m: the radius of the crease occlusion mask


def vertex_ao(meshes, samples=36, reach=0.20):
    """Ambient occlusion per vertex against the opaque meshes at rest, lightly smoothed."""
    verts, tris, off = [], [], 0
    for m in meshes:
        verts.append(m.v)
        tris.append(m.tris + off)
        off += len(m.v)
    verts = np.concatenate(verts)
    tree = BVHTree.FromPolygons([tuple(v) for v in verts], [tuple(t) for t in np.concatenate(tris)])
    k = np.arange(samples)                                   # an even spiral over the hemisphere: no sampling blotches
    u1, u2 = (k + 0.5) / samples, (k * 0.6180339887) % 1.0
    local = np.stack([np.sqrt(u1) * np.cos(core.TAU * u2), np.sqrt(u1) * np.sin(core.TAU * u2), np.sqrt(1 - u1)], 1)
    for m in meshes:
        nrm = np.zeros(len(m.v) * 3, np.float32)
        m.ob.data.vertex_normals.foreach_get("vector", nrm)
        m.nrm = nrm.reshape(-1, 3).astype(float)
        ao = np.ones(len(m.v))
        ao_s = np.ones(len(m.v))
        for k in range(len(m.v)):
            n = m.nrm[k]
            a = np.cross(n, (0, 0, 1) if abs(n[2]) < 0.9 else (1, 0, 0))
            a /= np.linalg.norm(a)
            F = np.stack([a, np.cross(n, a), n], 1)
            o = Vector(m.v[k] + n * 0.004)
            hit = hit_s = 0.0
            for d in local @ F.T:
                loc, _, _, dist = tree.ray_cast(o, Vector(d), reach)
                if loc is not None:
                    hit += 1 - 0.6 * dist / reach
                    if dist < SHORT_REACH:                  # the same rays, read at 3 cm: creases and folds only
                        hit_s += 1 - dist / SHORT_REACH
            ao[k] = 1 - 0.74 * hit / samples
            ao_s[k] = 1 - hit_s / samples
        nb = neighbours(m)
        m.ao = relax(ao, nb, 3)
        m.ao_s = relax(ao_s, nb, 2)


CURV_NEAR, CURV_AROUND = 0.006, 0.018        # m: the width a fold or a rim is read at, and the surface around it
CAV_LO, CAV_HI = 12.0, 55.0                   # 1/m, curvature sharper than the surroundings: where a fold starts to hold shadow
CVX_LO, CVX_HI = 22.0, 85.0                   # and where a rim or a ridge starts to catch light


def despike(x, nb, times=2, over=0.33):
    """relax(), after clipping every vertex to within `over` of the mean of its neighbours: spikes of a single vertex
    go, plateaus and ridges that run over several vertices stay."""
    i, j, count = nb
    for _ in range(times):
        mean = np.bincount(i, weights=x[j], minlength=len(x)) / count
        x = relax(np.clip(x, mean - over, mean + over), nb, 1)
    return x


def relax_to(x, nb, sigma, h):
    """relax() by a smoothing length in metres: a Gaussian of that width on a mesh whose edges are h long."""
    return relax(x, nb, int(np.clip(round((2.0 * sigma / h) ** 2), 1, 90)))


def vertex_curvature(m):
    """(convex, concave) per vertex, 0..1: the mean curvature of the surface smoothed over about 6 mm, set against the
    same curvature smoothed over about 2 cm. A smooth FIELD baked into the texels: it answers on a soft cheek, a
    finger or a knuckle as on a hard-edged block, where per-triangle dihedral edges answer only on hard-edged
    geometry (and draw sawtooth halos on organic meshes). Rounded bevels and ridges catch light, folds hold
    shadow; a plain cylinder or ball gets neither."""
    nb = neighbours(m)
    i, j, count = nb
    e = m.v[j] - m.v[i]
    d2 = np.maximum((e * e).sum(1), 2.0e-6)                   # a sliver of an edge says nothing about the surface
    k = np.clip(-2 * (m.nrm[i] * e).sum(1) / d2, -250, 250)               # about 1 / radius, convex positive
    k = np.bincount(i, weights=k, minlength=len(m.v)) / count
    h = float(np.median(np.sqrt(d2)))
    hp = relax_to(k, nb, CURV_NEAR, h) - relax_to(k, nb, CURV_AROUND, h)
    # one sharp vertex (a tip, a hem corner) is a spike, and a spike interpolated over the triangles around
    # it is a four-point star in the texels: the two fields are smoothed once more, and a vertex may not stand more than
    # a third from the mean of its neighbours
    cvx, cav = core.smoothstep(CVX_LO, CVX_HI, hp), core.smoothstep(CAV_LO, CAV_HI, -hp)
    return despike(cvx, nb), despike(cav, nb)


def unwrap(m):
    select(m.ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(75), island_margin=0.0015)
    split = [(i, p.uv_split) for i, p in enumerate(m.parts) if getattr(p, "uv_split", None)]
    if split:
        # deep narrow grooves can land on top of each other in a wide island: unwrap those faces again, tighter
        bpy.ops.object.mode_set(mode="OBJECT")
        me = m.ob.data
        centre = np.zeros(len(me.polygons) * 3, np.float32)
        me.polygons.foreach_get("center", centre)
        centre = centre.reshape(-1, 3).astype(float)
        owner = m.part_id[[q.vertices[0] for q in me.polygons]]
        pick = np.zeros(len(me.polygons), bool)
        for i, fn in split:
            pick[owner == i] = fn(centre[owner == i])
        me.vertices.foreach_set("select", np.zeros(len(me.vertices), bool))
        me.edges.foreach_set("select", np.zeros(len(me.edges), bool))
        me.polygons.foreach_set("select", pick)
        bpy.context.tool_settings.mesh_select_mode = (False, False, True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(34), island_margin=0.0015)
        bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()                        # then packed by outline: nearly three times the texels
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=0.0015, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")




def edge_masks(m, lo=math.radians(26.0), hi=math.radians(62.0)):
    """The exact geometry of the surface for the texel paint, per triangle and per edge (the edge opposite vertex k):
    how strongly the edge folds out (a convex edge catches light) or in (a crease holds shadow), by the angle between
    the two triangles that share it, and the world altitude of the triangle over that edge, so that a texel can read
    its true distance to the edge in metres instead of a value interpolated from the vertices."""
    v, T = m.v, m.tris
    a, b, c = v[T[:, 0]], v[T[:, 1]], v[T[:, 2]]
    nrm = np.cross(b - a, c - a)
    area2 = np.linalg.norm(nrm, axis=1)
    nrm /= np.maximum(area2, 1e-12)[:, None]
    n = len(T)
    E = np.concatenate([T[:, [1, 2]], T[:, [2, 0]], T[:, [0, 1]]])          # slot k = the edge opposite vertex k
    tri_of, slot = np.tile(np.arange(n), 3), np.repeat(np.arange(3), n)
    key = np.sort(E, 1)
    key = key[:, 0].astype(np.int64) * len(v) + key[:, 1]
    order = np.argsort(key, kind="stable")
    ks = key[order]
    same = ks[1:] == ks[:-1]
    first = order[:-1][same]
    second = order[1:][same]
    t1, t2, s1, s2 = tri_of[first], tri_of[second], slot[first], slot[second]
    angle = np.arccos(np.clip((nrm[t1] * nrm[t2]).sum(1), -1, 1))
    opp2 = v[T[t2, s2]]                                                       # the far vertex of the neighbour
    convex = ((opp2 - a[t1]) * nrm[t1]).sum(1) < 0
    st = core.smoothstep(lo, hi, angle)
    cx, cv = np.zeros((n, 3), np.float32), np.zeros((n, 3), np.float32)
    for tt, ss in ((t1, s1), (t2, s2)):
        cx[tt, ss] = np.where(convex, st, 0.0)
        cv[tt, ss] = np.where(convex, 0.0, st)
    ev = np.stack([c - b, a - c, b - a], 1)                                   # edge k is opposite vertex k
    alt = (area2[:, None] / np.maximum(np.linalg.norm(ev, axis=2), 1e-9)).astype(np.float32)
    return cx, cv, alt


SHADE_CREASE, SHADE_OCC, EDGE_LIFT, DEEP_CREASE, DEEP_OCC, DEEP_STROKE = 0.40, 0.55, 0.22, 0.25, 0.35, 0.25
TOP_LIGHT, UNDER_SHADE, RAMP_SHADE = 0.85, 0.30, 0.85
LEVELS = True
PIVOT_SHIFT = -2.2          # L*: the plain paint has no occlusion, so its median sits ~2 L* above the structured paint's: pinned back there
# Per-character paint tuning, all optional (a dict named PAINT in the character module):
#   pivot_tone   {tone: shift}   tones whose median must not fall (a smaller shift than PIVOT_SHIFT)
#   fit_exclude  {tone: (group, ...)}   groups left out of that tone's level fit
#   up_part      {group: k}      compress the lit half of one group (it shares a tone but must not get brighter)
#   depth_part   {group: k}      scale the crease depth of one group
#   rim_part     {group: k}      scale the rim light of one group (a thin ridge reads twice as bright as a plane)
#   groups       {label: (group, ...)}   named groups whose L* and crease contrast are printed by PAINTSTATS=1
PAINT = getattr(CH, "PAINT", {})
PIVOT_TONE = PAINT.get("pivot_tone", {})
FIT_EXCLUDE = PAINT.get("fit_exclude", {})
UP_PART = PAINT.get("up_part", {})
DEPTH_PART = PAINT.get("depth_part", {})
RIM_PART = PAINT.get("rim_part", {})
PAINT_GROUPS = PAINT.get("groups", {})
# how much a material's creases are pushed: skin has few and soft ones, bone, rope, hair and wood are already dark
CREASE_GAIN = dict(skin=3.0, nail=2.0, bone=0.75, wood=0.80, leather=1.5, cloth=1.4, rope=0.90, hair=0.95, metal=1.5,
                   feather=2.0, mouth=1.0, eyes=0.0)
# how deep the shade in a crease goes (the gain above is how WIDE it is), and how much rim light each material takes:
# calibrated on the albedo so that creases come out 15 to 20 % darker than the surface within 2 cm, rims at most 8 % lighter
CREASE_DEPTH = dict(skin=1.0, nail=0.85, bone=1.4, wood=0.38, leather=1.2, cloth=1.0, rope=0.8, hair=0.68, metal=1.2,
                    feather=0.3, mouth=1.0, eyes=1.0)
RIM_GAIN = dict(skin=0.85, nail=1.0, bone=1.0, wood=0.75, leather=1.0, cloth=1.0, rope=1.0, hair=0.4, metal=1.0,
                feather=1.0, mouth=1.0, eyes=1.0)


def lstar(rgb):
    """CIE L* of sRGB values 0..1."""
    c = np.asarray(rgb, float)
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    y = lin @ np.array((0.2126, 0.7152, 0.0722))
    return np.where(y > 216 / 24389, 116 * np.cbrt(y) - 16, 903.3 * y)


def box_sum(a, r):
    """Sum of a (h, w) image over (2r+1)^2 windows, by integral image."""
    c = np.pad(a, ((r + 1, r), (r + 1, r)), mode="constant").cumsum(0).cumsum(1)
    k = 2 * r + 1
    return c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]


def dihedral_report(m, lo_deg=26.0, hi_deg=62.0):
    """How many concave and convex mesh edges fold by more than lo (and hi) degrees, per material region: dihedral
    masks come from these, and they exist only where the geometry has hard edges (PAINTSTATS=1)."""
    cx, cv, _ = edge_masks(m, math.radians(lo_deg), math.radians(hi_deg))
    reg = m.region[m.tris[:, 0]]
    for k in np.unique(reg):
        sel = reg == k
        edges = 3 * sel.sum() / 2.0
        if edges < 2000:
            continue
        n = lambda a, t: int((a[sel] > t).sum() / 2)
        log("DIHEDRAL %-5s %-8s edges %7d  concave > %2.0f deg %6d (%.1f per 1000) > %2.0f deg %6d | convex > %2.0f deg %6d (%.1f per 1000)" % (
            m.name, core.REGION_NAMES[k], edges, lo_deg, n(cv, 0.0), 1000 * n(cv, 0.0) / edges, hi_deg, n(cv, 0.999), lo_deg,
            n(cx, 0.0), 1000 * n(cx, 0.0) / edges))


def report_paint(m, size, ys, xs, region, who, paint_, crease_all, edge_all, occ_s, stroke_d, no_rim=None):
    """Per region and per named group (the hands, the face): L* p5/p50/p95 of the albedo; how much darker its crease
    and cavity texels are than the open plane texels within about 2 cm (a 2 cm window, from the true texel size); how
    much lighter its rim texels are; and, from the albedo alone, the 5th and 95th percentile of every texel against the
    mean of its 2 cm window (PAINTSTATS=1)."""
    dihedral_report(m)
    a, b, c = (m.v[m.tris[:, i]] for i in range(3))
    pitch = math.sqrt(float(0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1).sum()) / max(len(ys), 1))
    rad = int(np.clip(round(0.010 / pitch), 2, 40))
    L = np.zeros((size, size))
    L[ys, xs] = lstar(paint_)
    Lq = np.zeros((size, size))                                 # the same paint with the rim light left out
    Lq[ys, xs] = lstar(no_rim if no_rim is not None else paint_)
    chan = {}
    for key, v in (("C", np.maximum(crease_all, np.clip(1.5 * stroke_d, 0, 1))), ("E", edge_all), ("O", occ_s)):
        img = np.zeros((size, size))
        img[ys, xs] = v
        chan[key] = img
    names = np.array([p.group for p in m.parts])
    groups = {core.REGION_NAMES[k]: (region == k, region == k) for k in np.unique(region)}
    for label, gs in PAINT_GROUPS.items():
        groups[label] = (np.isin(names[who], gs), np.isin(names[who], gs))
    for label, (flat_sel, flat_base) in groups.items():
        if flat_sel.sum() < 2000:
            continue
        sel = np.zeros((size, size), bool)
        sel[ys, xs] = flat_sel
        base = np.zeros((size, size), bool)
        base[ys, xs] = flat_base
        plane = base & (chan["C"] < 0.10) & (chan["E"] < 0.10) & (chan["O"] < 0.10)
        num, den = box_sum(L * plane, rad), box_sum(plane.astype(float), rad)
        ok = den > 0.15 * (2 * rad + 1) ** 2
        loc = np.where(ok, num / np.maximum(den, 1), np.nan)
        cre = sel & ((chan["C"] > 0.3) | (chan["O"] > 0.3)) & ok
        if os.environ.get("MASKDEBUG"):
            for key in ("C", "O", "E"):
                hit = sel & (chan[key] > 0.3) & ok
                log("   mask %-4s %-8s texels >0.3: %6d (%.1f %% of region) mean L/loc %+.1f %%" % (key, label, hit.sum(), 100 * hit.sum() / max(sel.sum(), 1),
                    100 * (L[hit] / loc[hit] - 1).mean() if hit.sum() > 30 else float("nan")))
        edg = sel & (chan["E"] > 0.6) & ok
        if os.environ.get("MASKDEBUG") and edg.sum() > 0:
            wimg = np.zeros((size, size), np.int32)
            wimg[ys, xs] = who
            ratio = L[edg] / loc[edg] - 1
            for gname in np.unique(names[wimg[edg]]):
                pick_ = names[wimg[edg]] == gname
                log("   rim %-8s %-10s texels %5d mean %+6.1f %% median %+6.1f %%" % (label, gname, pick_.sum(), 100 * ratio[pick_].mean(), 100 * np.median(ratio[pick_])))
        cm = 100 * (L[cre] / loc[cre] - 1).mean() if cre.sum() > 60 else float("nan")
        em = 100 * (L[edg] / loc[edg] - 1).mean() if edg.sum() > 60 else float("nan")
        et = 100 * (L[edg] / np.maximum(Lq[edg], 1e-3) - 1).mean() if edg.sum() > 60 else float("nan")     # the rim term alone
        alln, alld = box_sum(L * base, rad), box_sum(base.astype(float), rad)
        ok2 = sel & (alld > 0.15 * (2 * rad + 1) ** 2)
        rel = 100 * (L[ok2] / (alln[ok2] / alld[ok2]) - 1)
        lo5, hi95 = np.percentile(rel, (5, 95)) if len(rel) else (float("nan"),) * 2
        rgb_g = paint_[flat_sel]
        og = np.argsort(lstar(rgb_g))
        hexes = "/".join("#%02x%02x%02x" % tuple(int(round(255 * x)) for x in rgb_g[og[int(q / 100 * (len(og) - 1))]]) for q in (5, 50, 90, 95))
        log("PAINT %-5s %-13s n=%7d  L* p5 %5.1f p50 %5.1f p95 %5.1f | crease %+6.1f%% (%d) rim %+6.1f%% (%d) rim-term %+5.1f%% | vs 2 cm mean p5 %+5.1f%% p95 %+5.1f%%  [window %d px = %.0f mm]  albedo p5/p50/p90/p95 %s" % (
            m.name, label, sel.sum(), *np.percentile(L[sel], (5, 50, 95)), cm, cre.sum(), em, edg.sum(), et, lo5, hi95, 2 * rad + 1, 1000 * pitch * (2 * rad + 1), hexes))


def from_lstar(L, ref_rgb):
    """sRGB with the hue of ref_rgb at CIE lightness L (a scaling of linear light, then back)."""
    lin = np.where(ref_rgb <= 0.04045, ref_rgb / 12.92, ((ref_rgb + 0.055) / 1.055) ** 2.4)
    y0 = np.maximum(lin @ np.array((0.2126, 0.7152, 0.0722)), 1e-6)
    y = np.where(L > 8, ((L + 16) / 116) ** 3, L / 903.3)
    lin = np.clip(lin * (y / y0)[:, None], 0, 1)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)


def tone_L(hexc):
    return float(lstar(np.array([int(hexc[i:i + 2], 16) for i in (1, 3, 5)], float) / 255.0))


def levels(m, who, paint_, calm, min_texels=3000, max_gain=1.7, plain=None):
    """The painted range of every tone, set by its own colours: the 5th percentile of its lightness goes to the L* of
    its shadow tone and the 95th to the L* of its lit tone (a piecewise-linear curve through the median, hue kept).
    Gradients and masks decide WHERE the dark and light go; this decides that the dark and the light are the ones the
    tone names, so a plane never ends up paler than the lit colour or a fold darker than the shadow colour. With
    `plain` (the same paint without the crease, occlusion and rim terms) the median of every tone stays where the plain
    paint had it: the structure adds value spread (darker folds, lighter planes) and never a darker mean."""
    if not LEVELS:
        return paint_
    L = lstar(paint_)
    out = paint_.copy()
    tones = np.array([(p.tone or core.REGION_TONE.get(p.region) or "") for p in m.parts])
    tone_of = tones[who]
    names = np.array([p.group for p in m.parts])[who]
    for t in np.unique(tone_of):
        if t not in core.TONES or t in ("eye", "mouth"):
            continue
        sel = (tone_of == t) & (calm > 0.99)
        fit = sel & ~np.isin(names, FIT_EXCLUDE.get(t, ()))
        if fit.sum() < min_texels:
            continue
        lo_t, hi_t = tone_L(core.TONES[t][1]), tone_L(core.TONES[t][2])
        p5, p50, p95 = np.percentile(L[fit], (5, 50, 95))
        if p95 - p50 < 1.0 or p50 - p5 < 1.0:
            continue
        pivot = float(np.percentile(lstar(plain[fit]), 50)) + PIVOT_TONE.get(t, PIVOT_SHIFT) if plain is not None else p50
        up = np.clip((hi_t - pivot) / (p95 - p50), 0.5, max_gain)
        dn = np.clip((pivot - lo_t) / (p50 - p5), 0.5, max_gain)
        x = L[sel]
        scale = np.ones(len(x))
        for g, k in UP_PART.items():
            scale[names[sel] == g] = k
        new = np.where(x >= p50, pivot + (x - p50) * up * scale, pivot - (p50 - x) * dn)
        out[sel] = np.clip(from_lstar(np.clip(new, 0, 100), paint_[sel]), 0, 1)
    return out


def tint(c, ratio, amount):
    """Move a colour towards its shadow or light hue (never towards grey or black)."""
    return c * (1 + (ratio - 1) * amount[..., None])


def rasterize(m, size):
    """Paint the mesh into its texture, like a figurine: flat colour per surface, a soft gradient up each piece,
    shadow gathered in creases and light caught on edges, a few broad strokes; then occlusion and a top light."""
    me = m.ob.data
    me.calc_loop_triangles()
    luv = np.zeros(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", luv)
    luv = luv.reshape(-1, 2).astype(float)
    edge, cavity = vertex_curvature(m)
    nb = neighbours(m)
    ao_v, ao_sv = despike(m.ao, nb, 2, 0.04), despike(m.ao_s, nb, 2, 0.04)   # no star from a single sharp vertex
    attrs = np.concatenate([m.c, m.v, m.nrm, ao_v[:, None], m.glow[:, None], m.sratio, m.lratio, m.grad[:, None],
                            edge[:, None], cavity[:, None], m.ramp_k, ao_sv[:, None], m.cratio], 1).astype(np.float32)
    # columns:                3    3    3        1             1           3        3        1          1          1        2          1          3
    NA = attrs.shape[1]

    ids = np.zeros((size, size), np.uint8)
    owner = np.zeros((size, size), np.int32)
    seen = np.zeros((size, size), bool)
    buf = np.zeros((size, size, NA), np.float32)
    have = np.zeros((size, size), bool)
    # texels a triangle only touches: a sliver or a tiny island may cover no texel centre, and would then be
    # filled from whatever island lies next to it (a dark speck on a pale edge)
    rim_buf = np.zeros((size, size, NA), np.float32)
    rim_ids, rim_owner = np.zeros((size, size), np.uint8), np.zeros((size, size), np.int32)
    rim_d = np.full((size, size), 9.0, np.float32)
    for ti, t in enumerate(me.loop_triangles):
        p = luv[list(t.loops)] * size - 0.5
        a = attrs[list(t.vertices)]
        x0, y0 = np.floor(p.min(0) - 1).astype(int)
        x1, y1 = np.ceil(p.max(0) + 1).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, size - 1), min(y1, size - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        d = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
        if abs(d) < 1e-9:
            continue
        l0 = ((p[1, 1] - p[2, 1]) * (gx - p[2, 0]) + (p[2, 0] - p[1, 0]) * (gy - p[2, 1])) / d
        l1 = ((p[2, 1] - p[0, 1]) * (gx - p[2, 0]) + (p[0, 0] - p[2, 0]) * (gy - p[2, 1])) / d
        l2 = 1 - l0 - l1
        inside = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        side = np.array([np.linalg.norm(p[1] - p[2]), np.linalg.norm(p[2] - p[0]), np.linalg.norm(p[0] - p[1])])
        alt = abs(d) / np.maximum(side, 1e-9)                                     # pixels from each corner to its edge
        out_ = np.maximum(np.maximum(-l0 * alt[0], -l1 * alt[1]), -l2 * alt[2])   # pixels outside the triangle
        near = ~inside & (out_ < 1.0) & (out_ < rim_d[gy, gx])
        if near.any():
            lr_ = np.clip(np.stack([l0[near], l1[near], l2[near]], 1), 0, None)
            lr_ /= lr_.sum(1)[:, None]
            rim_buf[gy[near], gx[near]] = lr_ @ a
            rim_ids[gy[near], gx[near]] = m.region[t.vertices[0]]
            rim_owner[gy[near], gx[near]] = m.part_id[t.vertices[0]]
            rim_d[gy[near], gx[near]] = out_[near]
        if not inside.any():
            continue
        val = l0[inside, None] * a[0] + l1[inside, None] * a[1] + l2[inside, None] * a[2]
        buf[gy[inside], gx[inside]] = val
        have[gy[inside], gx[inside]] = True
        ids[gy[inside], gx[inside]] = m.region[t.vertices[0]]
        owner[gy[inside], gx[inside]] = m.part_id[t.vertices[0]]
        seen[gy[inside], gx[inside]] = True
    rim = (rim_d < 9.0) & ~have
    buf[rim], ids[rim], owner[rim] = rim_buf[rim], rim_ids[rim], rim_owner[rim]
    have |= rim
    seen |= rim
    for _ in range(10):                                        # region and owner ids grow by copying, never averaging
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            s = np.roll(seen, (dy, dx), (0, 1)) & ~seen
            ids[s] = np.roll(ids, (dy, dx), (0, 1))[s]
            owner[s] = np.roll(owner, (dy, dx), (0, 1))[s]
            seen |= s
    for _ in range(10):                                        # grow the islands past their seams
        acc = np.zeros_like(buf)
        cnt = np.zeros((size, size), np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            s = np.roll(have, (dy, dx), (0, 1))
            acc += np.roll(buf, (dy, dx), (0, 1)) * s[..., None]
            cnt += s
        new = ~have & (cnt > 0)
        buf[new] = acc[new] / cnt[new][:, None]
        have |= new
    ys, xs = np.nonzero(have)
    q = buf[ys, xs].astype(float)
    col, pos, nrm, ao, glow = q[:, 0:3], q[:, 3:6], q[:, 6:9], q[:, 9], q[:, 10]
    sr, lr, grad, edge, cavity = q[:, 11:14], q[:, 14:17], np.clip(q[:, 17], 0, 1), q[:, 18], q[:, 19]
    k_shade, k_light = q[:, 20], q[:, 21]
    ao_s, cr = q[:, 22], q[:, 23:26]
    stroke_d, stroke_l = np.zeros(len(q)), np.zeros(len(q))
    who = owner[ys, xs]
    for k, part in enumerate(m.parts):                         # broad strokes are evaluated texel by texel
        if part.accent is not None:
            sel = who == k
            if sel.any():
                stroke_d[sel], stroke_l[sel] = part.accent(pos[sel])
    region = ids[ys, xs]
    calm = np.where(region == core.REGION_NAMES.index("eyes"), 0.2, 1.0)          # eyes keep their own painting
    # the masks, all in texel space and all smooth: the curvature field for rims and folds (rim light and crease),
    # occlusion at 3 cm for gaps, the painted accents (a knuckle, a fingertip, the crease under an eye) and a slow painterly
    # wobble of value
    gain = np.array([CREASE_GAIN.get(nm, 1.0) for nm in core.REGION_NAMES])[region]     # calibrated per material
    depth = np.array([CREASE_DEPTH.get(nm, 1.0) for nm in core.REGION_NAMES])[region] \
        * np.array([DEPTH_PART.get(p.group, 1.0) for p in m.parts])[who]
    rim = np.array([RIM_GAIN.get(nm, 1.0) for nm in core.REGION_NAMES])[region] \
        * np.array([RIM_PART.get(p.group, 1.0) for p in m.parts])[who]
    edge_all = edge
    crease_all = np.clip(cavity * gain, 0, 1)
    occ_s = np.clip((1 - ao_s) * 2.4 - 0.04, 0, 1)                                      # (not scaled: its sampling noise would grow)
    nz = nrm[:, 2] / np.maximum(np.linalg.norm(nrm, axis=-1), 1e-9)
    top = core.smoothstep(0.30, 0.92, nz)                                              # the up-facing gradient
    under = core.smoothstep(0.05, 0.75, -nz)
    wob = 0.5 * (np.sin(pos[:, 0] * 41.0 + 1.3 * np.sin(pos[:, 2] * 23.0)) + np.sin(pos[:, 1] * 37.0 + pos[:, 2] * 19.0 + 0.7)) \
        * np.sin(pos[:, 2] * 31.0 + 2.1 + np.sin(pos[:, 0] * 17.0))
    flat = core.to_srgb(col)
    ramp_dark = np.clip(k_shade * (1 - grad) ** 1.5, 0, 1)

    def compose(k, rim_on=1.0):
        """The paint with the structure terms (crease, occlusion, rim, painted marks) at strength k, 0 = the plain one;
        rim_on = 0 leaves the rim light out (the measurement of what the rim term alone does)."""
        shade = np.clip(RAMP_SHADE * ramp_dark + k * (SHADE_CREASE * depth * crease_all + SHADE_OCC * depth * occ_s)
                        + stroke_d + UNDER_SHADE * under + 0.04 * wob, 0, 1) * calm
        light = np.clip(k_light * grad ** 2 + TOP_LIGHT * top + stroke_l - 0.04 * wob, 0, 1) * calm
        out = tint(tint(flat, sr, shade), lr, light)                                   # value and hue from the masks
        # the rim light goes to the LIT colour itself (a mix, not a multiplier, so it still reaches it where the ramp
        # has darkened the plane), a little less where the ramp is dark on purpose (a hand, a hem)
        edge_k = np.clip(k * rim_on * EDGE_LIFT * rim * edge_all, 0, 1) * (1 - 0.55 * ramp_dark) * calm
        out = out * (1 - edge_k[:, None]) + np.clip(flat * lr, 0, 1) * edge_k[:, None]
        light = np.maximum(light, edge_k)
        deep = np.clip(k * (DEEP_CREASE * depth * crease_all + DEEP_OCC * depth * occ_s + DEEP_STROKE * stroke_d), 0, 1) * calm * (1 - 0.6 * light)
        out = np.clip(tint(out, cr, deep), 0, 1)                                       # the crease colour of each material
        return np.clip(out * (1 + 0.045 * wob * calm)[:, None], 0, 1)

    plain = compose(0.0)
    paint_ = levels(m, who, compose(1.0), calm, plain=plain)                          # p5 / p95 of each tone to its dark and lit tone, median kept
    n = nrm / np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-9)
    occ = np.clip((1 - ao) * 1.30 - 0.04, 0, 1) * np.where(calm < 1, 0.5, 1.0)
    lit = tint(paint_, sr ** 1.20, occ)                                               # occlusion shifts hue
    lit = tint(lit, lr, 0.12 * np.clip(n[:, 2], 0, 1) ** 2 * (1 - occ) * calm)        # a little more top light
    lit = tint(lit, sr, 0.30 * np.clip(-n[:, 2], 0, 1) ** 0.8 * calm)                 # and the dusk underneath, deeper
    lit = lit * (1 - glow[:, None]) + flat * glow[:, None]
    if os.environ.get("PAINTSTATS"):
        report_paint(m, size, ys, xs, region, who, paint_, crease_all, edge_all, occ_s, stroke_d,
                     levels(m, who, compose(1.0, 0.0), calm, plain=plain))

    def image(values, fill):
        out = np.full((size, size, 3), fill, float)
        out[ys, xs] = values
        return out

    base = image(np.clip(lit, 0, 1), 0.2)
    emis = image(core.to_srgb(col * glow[:, None]), 0.0)
    # clean inputs for a physically based pass: paint without the light and occlusion, occlusion and region ids apart
    albedo = image(paint_, 0.2)
    occl = image(np.repeat(ao[:, None], 3, 1), 1.0)
    regmap = np.repeat((np.where(seen, ids, 0) * 16 / 255.0)[..., None], 3, 2)
    extra = dict(albedo=albedo, ao=occl, region=regmap)
    return base, emis if glow.max() > 0.02 else None, extra


def save_png(path, rgba):
    h, w = rgba.shape[:2]
    if rgba.shape[2] == 3:
        rgba = np.concatenate([rgba, np.ones((h, w, 1))], 2)
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=True)
    img.alpha_mode = "STRAIGHT"
    img.pixels.foreach_set(np.clip(rgba, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    img = bpy.data.images.load(path)
    img.name = os.path.basename(path)
    return img


def textured_material(name, base, emis=None, emis_strength=1.0, blend=None, strength=1.0, rough=0.72):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = base
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    if emis is not None:
        e = nt.nodes.new("ShaderNodeTexImage")
        e.image = emis
        nt.links.new(e.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emis_strength
    if blend:                                       # effects are unlit: the picture is the light
        nt.links.remove(bsdf.inputs["Base Color"].links[0])
        bsdf.inputs["Base Color"].default_value = (0, 0, 0, 1)
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = strength if blend == "additive" else 0.92
        bsdf.inputs["Roughness"].default_value = 1.0
        bsdf.inputs["Specular IOR Level"].default_value = 0.0
        mat.surface_render_method = "BLENDED"
        mat.use_backface_culling = False
    return mat


def paint(meshes, effects):
    tex_dir = WORK + "/textures"
    os.makedirs(tex_dir, exist_ok=True)
    for f in os.listdir(tex_dir):                       # a map this model no longer has must not survive and be exported
        if f.startswith(ID + "_") and f.endswith(".png"):
            os.remove(os.path.join(tex_dir, f))
    opaque = [m for m in meshes if not m.is_fx]
    vertex_ao(opaque)
    log("ambient occlusion done")
    solid = [m for m in meshes if m.is_fx and effects[m.name].blend == "solid"]
    for m in solid:
        vertex_ao([m], samples=10)
    materials = []
    for m in opaque + solid:
        unwrap(m)
        size = getattr(CH, "TEX", {}).get(m.name, 256 if m.is_fx else 512)
        if QUICK:
            size = min(size, 256)
        base, emis, extra = rasterize(m, size)
        mname = "%s_%s" % (ID, m.name)
        entry = dict(name=mname, mesh=m.name, basecolor=mname + "_basecolor.png")
        bimg = save_png("%s/%s" % (tex_dir, entry["basecolor"]), base)
        for key, img in extra.items():
            entry[key] = "%s_%s.png" % (mname, key)
            ex = save_png("%s/%s" % (tex_dir, entry[key]), img)
            bpy.data.images.remove(ex)
        eimg = None
        if emis is not None:
            entry["emissive"] = mname + "_emissive.png"
            entry["emissive_strength"] = 1.6
            eimg = save_png("%s/%s" % (tex_dir, entry["emissive"]), emis)
        m.ob.data.materials.append(textured_material(mname, bimg, eimg, 1.6))
        materials.append(entry)
    for m in meshes:
        if m.is_fx and effects[m.name].blend != "solid":
            e = effects[m.name]
            mname = "%s_%s" % (ID, m.name)
            rgba = e.texture().copy()
            entry = dict(name=mname, mesh=m.name, basecolor=mname + "_basecolor.png", blend=e.blend)
            if e.blend == "additive":
                entry["strength"] = e.strength
            img = save_png("%s/%s" % (tex_dir, entry["basecolor"]), rgba[::1])
            m.ob.data.materials.append(textured_material(mname, img, blend=e.blend, strength=e.strength))
            materials.append(entry)
    log("textures painted:", len(materials))
    return materials


# ================================================================ levels of detail
def make_lod(m, skel, ratio):
    ob = m.ob.copy()
    ob.data = m.ob.data.copy()
    ob.name = ob.data.name = m.ob.name + "_LOD1"
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new("Decimate", "DECIMATE")
    mod.ratio = ratio
    select(ob)
    bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    n = len(ob.data.vertices)
    gnames = [g.name for g in ob.vertex_groups]
    M = np.zeros((n, len(gnames)))
    for v in ob.data.vertices:
        for g in v.groups:
            M[v.index, g.group] = g.weight
    names, M = finalize_weights({k: M[:, i] for i, k in enumerate(gnames)}, n)
    for g in list(ob.vertex_groups):
        ob.vertex_groups.remove(g)
    for i, b in enumerate(names):
        g = ob.vertex_groups.new(name=b)
        for k in np.nonzero(M[:, i])[0]:
            g.add([int(k)], float(M[k, i]), "REPLACE")
    ob.parent = skel
    ob.hide_set(True)
    ob.hide_render = True
    ob.data.calc_loop_triangles()
    lt = ob.data.loop_triangles
    tri = np.zeros(len(lt) * 3, np.int32)
    lt.foreach_get("vertices", tri)
    co = np.zeros(n * 3, np.float32)
    ob.data.vertices.foreach_get("co", co)
    n_open, n_nonman, comps = core.solid_report(co.reshape(-1, 3), tri.reshape(-1, 3))
    solids = dict(open=n_open, non_manifold=n_nonman, components=len(comps),
                  inward=[dict(tris=c["tris"], volume="%.3e" % c["volume"]) for c in comps if c["volume"] < 0])
    return ob, dict(vertices=n, tris=len(lt), max_influences=int((M > 0).sum(1).max()), solids=solids)


# ================================================================ clips
def animate(sk, effects):
    clips = CH.clips()
    names = [c.name for c in clips]
    assert names[0] == "idle", "idle must come first: it is the home pose"
    out, home = {}, None
    for c in clips:
        poses = CH.animate(sk, c)
        assert len(poses) == c.frames, (c.name, len(poses), c.frames)
        for sp in CH.SPRINGS:
            rigmod.simulate(sk, sp, poses, FPS, c.loop)
        if home is None:
            home = poses[0].copy()
        elif not c.loop:
            rigmod.settle_ends(sk, CH.SPRINGS, poses, home, FPS,
                               head_s=0.0 if getattr(c, "free_start", False) else 0.2,
                               tail_s=0.0 if c.hold else 0.45)
        if hasattr(CH, "post"):
            CH.post(sk, c, poses)             # detached pieces: applied after the springs
        for e in effects.values():
            e.key(c, poses, FPS)
        out[c.name] = (c, poses)
    log("posed clips:", ", ".join("%s %d" % (n, out[n][0].frames) for n in names))
    return out, out["idle"][1][0]            # what the player sees: idle's first frame after post()


def channels(sk, poses, bones):
    """Per bone: location (n,3), quaternion (n,4, continuous), scale (n,3)."""
    n = len(poses)
    out = {}
    for b in bones:
        loc, quat, sca = np.zeros((n, 3)), np.zeros((n, 4)), np.ones((n, 3))
        prev = None
        for f, p in enumerate(poses):
            M = Matrix(p.basis(b).tolist())
            l, q, s = M.decompose()
            if prev is not None and q.dot(prev) < 0:
                q.negate()
            elif prev is None and q.w < 0:
                q.negate()
            prev = q.copy()
            loc[f], quat[f], sca[f] = l, q, s
        out[b] = (loc, quat, sca)
    return out


def write_action(name, data, first=0):
    """One action with one layer, one keyframe strip and one slot: the layered-action API of Blender 4.4 and newer
    (Blender 5 removed the old Action.fcurves, so the curves live in the strip's channelbag)."""
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    slot = act.slots.new(id_type="OBJECT", name="Armature")
    strip = act.layers.new("Layer").strips.new(type="KEYFRAME")
    bag = strip.channelbag(slot, ensure=True)
    for b, (loc, quat, sca) in data.items():
        group = bag.groups.new(b)                        # fcurves.new(group_name=) exists only from Blender 5
        for prop, arr in (("location", loc), ("rotation_quaternion", quat), ("scale", sca)):
            for i in range(arr.shape[1]):
                fc = bag.fcurves.new('pose.bones["%s"].%s' % (b, prop), index=i)
                fc.group = group
                n = len(arr)
                fc.keyframe_points.add(n)
                co = np.stack([np.arange(n) + first, arr[:, i]], 1).astype(np.float32).ravel()
                fc.keyframe_points.foreach_set("co", co)
                fc.keyframe_points.foreach_set("interpolation", np.ones(n, np.int32))
                fc.update()
    return act


def assign(ob, act):
    ad = ob.animation_data or ob.animation_data_create()
    ad.action = act
    if act is not None and act.slots:
        ad.action_slot = act.slots[0]


def round_trip(sk, rg, skel, takes, acts, meshes):
    """Blender's own evaluation (Rigify controls -> ORG -> game skeleton) against the numpy skinning."""
    worst = (0.0, "")
    for name, (c, poses) in takes.items():
        rig_act, fx_act = acts[name]
        assign(rg, rig_act)
        assign(skel, fx_act)
        for f in sorted(set(list(range(0, c.frames, max(1, c.frames // 7))) + [c.frames - 1])):
            bpy.context.scene.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            for m in meshes:
                ev = m.ob.evaluated_get(dg)
                co = np.zeros(len(m.v) * 3, np.float32)
                ev.data.vertices.foreach_get("co", co)
                err = np.linalg.norm(co.reshape(-1, 3) - m.skin(poses[f]), axis=1).max()
                if err > worst[0]:
                    worst = (float(err), "%s f%d %s" % (name, f, m.name))
    log("round trip Rigify -> skeleton -> mesh: worst %.3f mm (%s)" % (worst[0] * 1000, worst[1]))
    assert worst[0] < 0.0006, "the Blender rig does not reproduce the authored pose"
    return worst


def showreel(rg, skel, takes, acts):
    scene = bpy.context.scene
    start = 0
    scene.timeline_markers.clear()
    for ob, k in ((rg, 0), (skel, 1)):
        ad = ob.animation_data or ob.animation_data_create()
        ad.action = None
        for t in list(ad.nla_tracks):
            ad.nla_tracks.remove(t)
    tr_r = rg.animation_data.nla_tracks.new()
    tr_s = skel.animation_data.nla_tracks.new()
    tr_r.name = tr_s.name = "show"
    for name, (c, poses) in takes.items():
        reps = 3 if c.loop and c.dur < 1.5 else 1
        scene.timeline_markers.new(name, frame=start)
        for tr, act in ((tr_r, acts[name][0]), (tr_s, acts[name][1])):
            if act is None:
                continue
            st = tr.strips.new("%s_%d" % (name, start), start, act)
            if act.slots:
                st.action_slot = act.slots[0]
            st.repeat = reps
            st.extrapolation = "NOTHING" if reps else "HOLD"
        start += (c.frames - 1) * reps + 1
    scene.frame_start, scene.frame_end = 0, start - 1
    scene.frame_set(0)


def stage():
    """Camera, lights and floor so the .blend opens ready to play."""
    scene = bpy.context.scene
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 70
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    h = CH.HEIGHT
    target = Vector((0, 0, h * 0.5))
    cam.location = target + Vector((1.9, -3.4, 1.7)) * (h / 1.3)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    for name, kind, energy, rot, color in (("Sun", "SUN", 3.2, (42, 0, -38), (1.0, 0.95, 0.86)),
                                           ("Rim", "SUN", 2.2, (-52, 0, 28), (0.62, 0.72, 1.0)),
                                           ("Fill", "SUN", 0.8, (70, 0, 65), (0.8, 0.85, 1.0))):
        d = bpy.data.lights.new(name, kind)
        d.energy, d.color = energy, color
        o = bpy.data.objects.new(name, d)
        o.rotation_euler = [math.radians(a) for a in rot]
        scene.collection.objects.link(o)
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=2.2, fill_type="NGON", location=(0, 0, -0.001))
    floor = bpy.context.object
    floor.name = "Floor"
    fm = bpy.data.materials.new("Floor")
    fm.use_nodes = True
    next(n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.09, 0.11, 0.1, 1)
    floor.data.materials.append(fm)
    world = scene.world or bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.055, 0.065, 0.095, 1)
    bg.inputs["Strength"].default_value = 1.0
    scene.render.fps = FPS
    scene.view_settings.view_transform = "Standard"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.shading.type = "MATERIAL"


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable("rigify", default_set=True)
    effects = {e.name: e for e in CH.EFFECTS}
    bones = list(CH.BONES)
    fx_bones = [b for e in CH.EFFECTS for b in e.make_bones()]
    sk = rigmod.Skeleton(bones + fx_bones)
    meta, rg = build_rig(bones)
    skel = build_skeleton(bones, fx_bones, rg)
    for n in sk.order:
        sk.rest[n] = np4(skel.data.bones[n].matrix_local)
        assert np.linalg.norm(sk.rest[n][:3, 3] - sk.head(n)) < 1e-5, n
    log("Rigify rig generated:", len(bones), "controls;", len(fx_bones), "effect bones")

    parts = CH.parts()
    for e in CH.EFFECTS:
        parts += e.parts()
    order = []
    for p in parts:
        if p.mesh not in order:
            order.append(p.mesh)
    meshes = [Mesh(n, [p for p in parts if p.mesh == n], skel) for n in order]
    log("meshes:", ", ".join("%s %dv/%dt" % (m.name, len(m.v), len(m.tris)) for m in meshes))
    fast = os.environ.get("FAST")            # animation pass only: pose, probe, stop (no paint, no export)
    materials = [] if fast else paint(meshes, effects)

    takes, home = animate(sk, effects)
    acts = {}
    char_names = [b.name for b in bones]
    fx_names = [b.name for b in fx_bones]
    for name, (c, poses) in takes.items():
        rig_act = write_action("%s|%s" % (ID, name), channels(sk, poses, char_names))
        fx_act = write_action("%s|fx|%s" % (ID, name), channels(sk, poses, fx_names)) if fx_names else None
        acts[name] = (rig_act, fx_act)
    log("actions written")
    rt = (0.0, "") if fast else round_trip(sk, rg, skel, takes, acts, meshes)

    report = probes.run(CH, sk, takes, home, meshes, QUICK, log)
    report["round_trip_mm"] = round(rt[0] * 1000, 4)
    if fast:
        log("fast pass done (nothing saved)")
        return
    json.dump(report, open(WORK + "/probes.json", "w"), indent=1)

    stage()
    showreel(rg, skel, takes, acts)
    rg.show_in_front = False
    skel.hide_set(True)
    for ob in bpy.data.objects:
        if ob.name.startswith("WGT-"):
            ob.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=WORK + "/%s.blend" % CID)
    log("saved", WORK + "/%s.blend" % CID)

    lods = []
    for m in meshes:
        if not m.is_fx:
            lods.append((m, *make_lod(m, skel, CH.LOD_RATIO)))
    log("LOD1:", ", ".join("%s %dt" % (m.name, info["tris"]) for m, ob, info in lods))

    exporter.run(dict(CH=CH, cid=CID, ID=ID, root=ROOT, work=WORK, sk=sk, rg=rg, skel=skel, takes=takes,
                      meshes=meshes, lods=lods, materials=materials, effects=effects, report=report,
                      channels=channels, write_action=write_action, assign=assign, log=log))
    log("done")


main()
