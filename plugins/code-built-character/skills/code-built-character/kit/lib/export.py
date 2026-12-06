"""Web GLB (for the viewer) and an FBX with its manifest, then the FBX is re-imported into an empty file and
measured against the authored poses. The manifest it writes is a plain description of the take list, the events and
the meshes: map it to your own engine's import rules."""
import json
import math
import os
import shutil

import bpy
import numpy as np
from mathutils import Matrix, Vector

import anim
import core

FPS = anim.FPS


def continuous_quaternions(path):
    """The glTF exporter re-samples rotations and may flip signs between keys; undo that in the file."""
    data = bytearray(open(path, "rb").read())
    jlen = int.from_bytes(data[12:16], "little")
    doc = json.loads(data[20:20 + jlen])
    start = 20 + jlen + 8
    done, fixed = set(), 0
    for an in doc["animations"]:
        for ch in an["channels"]:
            ai = an["samplers"][ch["sampler"]]["output"]
            if ch["target"]["path"] != "rotation" or ai in done:
                continue
            done.add(ai)
            acc = doc["accessors"][ai]
            view = doc["bufferViews"][acc["bufferView"]]
            assert acc["componentType"] == 5126 and view.get("byteStride", 16) == 16
            o = start + view.get("byteOffset", 0) + acc.get("byteOffset", 0)
            q = np.frombuffer(bytes(data[o:o + acc["count"] * 16]), np.float32).reshape(-1, 4).copy()
            for k in range(1, len(q)):
                if np.dot(q[k], q[k - 1]) < 0:
                    q[k] = -q[k]
                    fixed += 1
            data[o:o + q.nbytes] = q.tobytes()
    open(path, "wb").write(data)
    return fixed


def sample_frames(c):
    return sorted({0, c.frames - 1} | {int(round(k * (c.frames - 1) / 6)) for k in range(1, 6)})


def select_only(obs):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in obs:
        o.hide_set(False)
        o.hide_viewport = False
        o.hide_select = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def events_of(c):
    return {k: int(round(v * FPS)) + 1 for k, v in c.events.items()}


def run(x):
    CH, ID, cid, root, work = x["CH"], x["ID"], x["cid"], x["root"], x["work"]
    sk, skel, takes, meshes, lods, log = x["sk"], x["skel"], x["takes"], x["meshes"], x["lods"], x["log"]
    out_dir = root + "/out/" + cid
    web = root + "/web/assets"
    os.makedirs(out_dir + "/textures", exist_ok=True)
    os.makedirs(web, exist_ok=True)

    # ---------------------------------------------------- skeleton without constraints, every bone baked
    for pb in skel.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)
    ad = skel.animation_data or skel.animation_data_create()
    ad.action = None
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    bone_names = [n for n in sk.order]
    for name, (c, poses) in takes.items():
        data = x["channels"](sk, poses, bone_names)
        n = len(poses)
        data["root"] = (np.zeros((n, 3)), np.tile((1.0, 0, 0, 0), (n, 1)), np.ones((n, 3)))
        act = x["write_action"]("%s_out|%s" % (ID, name), data)
        tr = ad.nla_tracks.new()
        tr.name = name
        st = tr.strips.new(name, 0, act)
        if act.slots:
            st.action_slot = act.slots[0]
    bpy.context.scene.timeline_markers.clear()
    for pb in skel.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)

    for m in meshes:
        if not m.is_fx:
            m.ob.name = m.ob.data.name = "%s_%s_LOD0" % (ID, m.name)
    lod_of = {m.name: (ob, info) for m, ob, info in lods}
    for m, ob, info in lods:
        ob.name = ob.data.name = "%s_%s_LOD1" % (ID, m.name)

    # ---------------------------------------------------- web
    select_only([skel] + [m.ob for m in meshes])
    glb = web + "/%s.glb" % cid
    bpy.ops.export_scene.gltf(
        filepath=glb, export_format="GLB", use_selection=True, export_yup=True,
        export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=False,
        export_anim_slide_to_zero=True, export_reset_pose_bones=True, export_apply=False,
        export_attributes=True, export_vertex_color="NONE")
    log("GLB %.2f MB, quaternion signs fixed: %d" % (os.path.getsize(glb) / 1e6, continuous_quaternions(glb)))
    meta = dict(id=cid, name=ID, title=CH.TITLE, tagline=CH.TAGLINE, height=CH.HEIGHT, hover=getattr(CH, "HOVER", 0.0),
                view=getattr(CH, "VIEW", {}), credits=getattr(CH, "CREDITS", []),
                closed=getattr(CH, "CLOSED_MESHES", ["Body"]), open_edge_budget=getattr(CH, "OPEN_EDGE_BUDGET", {}),
                regions=[dict(id=i, name=n, roughness=v[0], metalness=v[1], subsurface=v[2]) for i, (n, v) in enumerate(core.REGIONS.items())],
                materials=[{k: v for k, v in m.items() if k in ("name", "mesh", "blend", "strength", "basecolor", "emissive", "albedo", "ao", "region")} for m in x["materials"]],
                clips={n: dict(title=c.title, duration=c.dur, frames=c.frames, loop=c.loop, hold=c.hold, speed=c.speed,
                               notes=c.notes, locks=c.locks, events=c.events) for n, (c, p) in takes.items()},
                tris={m.name: len(m.tris) for m in meshes}, bones=len(sk.order))
    os.makedirs(web + "/tex", exist_ok=True)                  # effect pictures for the viewer, alpha intact
    for f in os.listdir(web + "/tex"):                        # drop copies of maps this build did not paint
        if f.startswith(ID + "_") and f.endswith(".png") and not os.path.exists("%s/textures/%s" % (work, f)):
            os.remove("%s/tex/%s" % (web, f))
    for m in x["materials"]:
        for key in (("basecolor",) if m.get("blend") else ("albedo", "ao", "region", "emissive")):
            if m.get(key):                                    # effect pictures, and the clean maps of the solids
                shutil.copy("%s/textures/%s" % (work, m[key]), "%s/tex/%s" % (web, m[key]))
    json.dump(meta, open(web + "/%s.json" % cid, "w"), ensure_ascii=False)

    blob, index, off = [], {}, 0
    for name, (c, poses) in takes.items():
        index[name] = []
        for f in sample_frames(c):
            row = dict(frame=f, meshes={})
            for m in meshes:
                v = m.skin(poses[f])
                g = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1).astype(np.float32)       # glTF axes
                row["meshes"][m.name] = [off, len(g)]
                off += len(g)
                blob.append(g)
            index[name].append(row)
    np.concatenate(blob).tofile(work + "/truth.bin")
    json.dump(index, open(work + "/truth.json", "w"))

    # ---------------------------------------------------- engine: the half turn goes into the data
    flip = Matrix.Rotation(math.pi, 4, "Z")
    skel.data.transform(flip)
    for m in meshes:
        m.ob.data.transform(flip)
    for m, ob, info in lods:
        ob.data.transform(flip)
    F = np.array(flip)
    for n in sk.order:
        got = np.array(skel.data.bones[n].matrix_local)
        assert np.abs(got - F @ sk.rest[n]).max() < 1e-4, "the half turn changed the roll of " + n
    obs = [skel] + [m.ob for m in meshes] + [ob for m, ob, info in lods]
    select_only(obs)
    fbx = out_dir + "/%s.fbx" % ID
    bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                             bake_anim=True, bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False,
                             bake_anim_use_all_bones=True, bake_anim_force_startend_keying=True,
                             bake_anim_simplify_factor=0.0, use_armature_deform_only=False, mesh_smooth_type="FACE",
                             apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y",
                             path_mode="AUTO", use_triangles=True)
    for f in os.listdir(out_dir + "/textures"):
        if f.startswith(ID + "_") and f.endswith(".png") and not os.path.exists(work + "/textures/" + f):
            os.remove(out_dir + "/textures/" + f)
    for f in os.listdir(work + "/textures"):
        shutil.copy(work + "/textures/" + f, out_dir + "/textures/" + f)

    # ---------------------------------------------------- manifest
    mesh_names, renderers, skin, tris, materials = [], [], {}, {}, []
    by_mesh = {m["mesh"]: m for m in x["materials"]}
    for m in meshes:
        mat = by_mesh[m.name]
        entry = {k: v for k, v in mat.items() if k != "mesh"}
        names = []
        if m.is_fx:
            nm = "%s_%s" % (ID, m.name)
            names = [(nm, -1, len(m.tris), len(m.v), int((m.W > 0).sum(1).max()))]
        else:
            ob, info = lod_of[m.name]
            names = [("%s_%s_LOD0" % (ID, m.name), 0, len(m.tris), len(m.v), int((m.W > 0).sum(1).max())),
                     ("%s_%s_LOD1" % (ID, m.name), 1, info["tris"], info["vertices"], info["max_influences"])]
        entry["meshes"] = [n[0] for n in names]
        materials.append(entry)
        for n, lod, t, v, inf in names:
            mesh_names.append(n)
            renderers.append(dict(mesh=n, materials=[mat["name"]], lod=lod, fx=m.is_fx, tris=t))
            tris[n] = t
            skin[n] = dict(vertices=v, max_influences=inf, over_4=0)
    rest_v = np.concatenate([m.v for m in meshes if not m.is_fx])
    height = round(float(rest_v[:, 2].max()), 4)
    clips = {}
    for name, (c, poses) in takes.items():
        d = dict(frames=c.frames, first_frame=1, kind="loop" if c.loop else "oneshot", loop=c.loop, seconds=c.dur,
                 events=events_of(c), hold_last_frame=c.hold)
        if c.loop:
            d.update(period_frames=c.frames - 1, repeats_first_frame=True)
        if c.speed:
            d["ground_speed_m_s"] = c.speed
        clips[name] = d
    manifest = dict(character=ID, fbx="%s.fbx" % ID, size_mb=round(os.path.getsize(fbx) / 1e6, 2),
                    bones=len(skel.data.bones),
                    hierarchy={b.name: (b.parent.name if b.parent else None) for b in skel.data.bones},
                    root="identity in every take: clips are in place; a walk's ground speed is clips.<clip>.ground_speed_m_s",
                    loops="a loop is delivered as period_frames + 1 frames (the last frame IS the first)",
                    events="frames of the take, 1-based (frame 1 = the take's first frame)",
                    fps=FPS, clips=clips, home_clip="idle", meshes=mesh_names,
                    props=[n for n in mesh_names if "_Body_" not in n and "_LOD" in n],
                    fx=[r["mesh"] for r in renderers if r["fx"]], materials=materials, skin=skin, tris=tris,
                    lod1_solids={n: ob_info["solids"] for n, ob_info in (("%s_%s_LOD1" % (ID, m.name), lod_of[m.name][1]) for m in meshes if not m.is_fx)},
                    rig_bones=getattr(CH, "RIG_BONES", dict(hips="Hips")),
                    faces="+Y (engine forward)", height_m=height, submeshes={}, regions=core.REGION_NAMES)

    # ---------------------------------------------------- round trip of the FBX
    truth = {n: [(f, {m.name: m.skin(p[f]) @ F[:3, :3].T for m in meshes}) for f in sample_frames(c)]
             for n, (c, p) in takes.items()}
    expect = {}
    for m in meshes:
        if m.is_fx:
            expect["%s_%s" % (ID, m.name)] = m.name
        else:
            expect["%s_%s_LOD0" % (ID, m.name)] = m.name
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    bpy.ops.import_scene.fbx(filepath=fbx, use_anim=True)
    objs = list(bpy.context.scene.objects)
    imp = next(o for o in objs if o.type == "ARMATURE")
    got_meshes = {o.name: o for o in objs if o.type == "MESH"}
    # Blender's importer guesses bone tails and marks a child "connected" when they meet, which silently
    # drops that child's translation. Engines read the local curves as they are, so undo the guess.
    bpy.context.view_layer.objects.active = imp
    bpy.ops.object.mode_set(mode="EDIT")
    guessed = [b.name for b in imp.data.edit_bones if b.use_connect]
    for b in imp.data.edit_bones:
        b.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    log("FBX importer had glued %d bones to their parents (released)" % len(guessed))
    missing = [n for n in mesh_names if n not in got_meshes]
    assert not missing, "missing in the FBX: %s" % missing
    worst, takes_found = (0.0, ""), []
    for name, rows in truth.items():
        acts = [a for a in bpy.data.actions if name in a.name.split("|")]
        assert acts, "take missing in the FBX: %s (%s)" % (name, [a.name for a in bpy.data.actions][:8])
        act = acts[0]
        takes_found.append(act.name)
        ad = imp.animation_data or imp.animation_data_create()
        ad.action = act
        if act.slots:
            ad.action_slot = act.slots[0]
        first = int(round(act.frame_range[0]))
        assert int(round(act.frame_range[1])) - first == takes[name][0].frames - 1, (name, tuple(act.frame_range))
        for f, want in rows:
            bpy.context.scene.frame_set(first + f)
            dg = bpy.context.evaluated_depsgraph_get()
            for obname, mname in expect.items():
                ev_ob = got_meshes[obname].evaluated_get(dg)
                n = len(ev_ob.data.vertices)
                assert n == len(want[mname]), (obname, n, len(want[mname]))
                co = np.zeros(n * 3, np.float32)
                ev_ob.data.vertices.foreach_get("co", co)
                W = np.array(ev_ob.matrix_world)
                with np.errstate(all="ignore"):          # a hidden effect sits at 1e-5 scale: denormals warn on some BLAS
                    co = co.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
                d = np.linalg.norm(co - want[mname], axis=1)
                assert np.isfinite(d).all(), "non-finite vertex in the re-imported " + obname
                err = float(d.max())
                if err > worst[0]:
                    m = next(m for m in meshes if m.name == mname)
                    bad = int(d.argmax())
                    owner = m.bones[int(m.W[bad].argmax())]
                    worst = (err, "%s f%d %s bone %s" % (name, f, obname, owner))
    log("FBX re-imported: %d takes, worst vertex %.3f mm (%s)" % (len(takes_found), worst[0] * 1000, worst[1]))
    assert worst[0] < 0.004, "the FBX does not reproduce the animation"
    manifest["round_trip"] = dict(checked=True, worst_vertex_mm=round(worst[0] * 1000, 3), where=worst[1])
    json.dump(manifest, open(out_dir + "/%s.json" % ID, "w"), indent=1, ensure_ascii=False)
    log("manifest", out_dir + "/%s.json" % ID)
