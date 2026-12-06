# 05 · Verify gates

A character that "looks fine in the viewer" can still be inside out, tear a seam on the loop, or pass an arm through
its torso at frame 17. The build and the verifier make those failures loud. This file lists every gate, its
threshold, and where it came from.

Two programs check the work:

1. **The Blender build** (`lib/build.py`, `lib/export.py`, `lib/probes.py`) asserts while it builds. A failed assert
   stops the build with a message.
2. **The verifier** (`node tools/verify.mjs [id...]`) opens the shipped GLB in three.js and measures it the way a
   player's browser will see it. It prints one line per check and `all checks passed` at the end, or the number of
   failures.

Run `./build.sh <id>` for both. It prints the round-trip numbers, then the verifier.

## Build-time asserts

| Gate | Threshold | What it protects |
|---|---|---|
| The rig has every control and every `ORG-` bone | exact | A bone name that Rigify renamed or did not make |
| Skin weights | every vertex weighted (> 1e-3) | A vertex left on no bone drifts to the origin |
| Every part has a material `region` | exact | Unpainted geometry |
| Mesh validity | `mesh.validate()` removes nothing | Zero-area faces, duplicated vertices |
| `idle` is the first clip | exact | It is the home pose: every one-shot starts and ends on it |
| Frames per clip | `len(poses) == c.frames` | A clip that disagrees with its declared length |
| **Rigify → skeleton → mesh round trip** | worst vertex < **0.6 mm** | Blender's rig reproduces the pose you authored in numpy |
| Rest bones | `rest` head equals declared head within 1e-5 m | A rig that moved a bone |
| The half-turn conversion for FBX | roll unchanged within 1e-4 | An axis conversion that rolls a bone |
| **FBX round trip** | worst vertex < **4 mm** | An engine import reproduces the animation |
| Non-finite vertex in the re-imported FBX | none | A NaN introduced by a degenerate bone |

The numeric round trips run on a sample of frames of every clip (about seven per clip plus the last). On the example
the Rigify round trip is 0.000 mm and the FBX round trip 0.007 mm.

## Probes (per clip, in the build log)

Probes skin every mesh in every clip and report: floor height, the largest per-frame step (mm), seam error for
loops, start and end versus home, planted-foot slide and part crossings. See `03-rig-and-animation.md`. A clip is
`clean` when no pair of collision groups crosses.

## `verify.mjs`

| # | Check | Threshold | Why |
|---|---|---|---|
| 1 | Every mesh carries vertex ids (`_vid`) | exact | Needed to compare with the Blender ground truth |
| 2 | Skin weights sum to 1 | ±0.02 | Mis-weighted vertices stretch |
| 3 | **Every LOD0 welded piece of 200+ triangles has positive signed volume** | > 0 | Catches inside-out geometry (see below) |
| 4 | Meshes in `CLOSED_MESHES` have 0 open edges | 0 | The body must be a closed solid. Other meshes only report their open and non-manifold counts (wraps and bands are buried in a host solid) |
| 5 | Clip durations match the manifest | 0.02 s | Export dropped or retimed a clip |
| 6 | No quaternion sign flips between keys | 0 | A flip makes a bone spin the long way round |
| 7 | Loop tracks close | seam < 0.5 | A visible pop every cycle |
| 8 | **Blender ↔ three.js max vertex error** per clip | < **0.8 mm** | What you see in the browser is what Blender computed |
| 9 | No parts passing through each other | 0 crossings | From the probes |
| 10 | Nothing sinks into the floor | ≥ −5 mm (unless `HOVER`) | |
| 11 | Planted feet do not slide | < 1 mm | Clips with a ground speed |
| 12 | Transitions: `idle → clip → idle` | fastest vertex ≤ 1.25 × the larger of 60 mm and the fastest vertex the clips reach alone, and blend weights sum > 0.999 | A cross-fade that snaps or doubles |
| 13 | A request inside a committed (`lock`) window waits | exactly one queued request | The animator respects `c.lock(t0, t1)` |
| 14 | `attack` interrupted by `hit`, `death` interrupting anything | same speed limit, and the last clip played is `death` | Interruptions look right |
| 15 | `deploy` and `death` in the same frame | within 60 mm of the spawn pose | A spawn animation cut by an immediate death |
| 16 | Click storm | same speed limit | Spamming requests does not break the animator |
| 17 | FBX re-imported: worst vertex | < 4 mm | The engine file plays the same motion |
| 18 | LOD1 solids measured and outward | positive volume on every piece of 200+ triangles | The decimated mesh did not invert |

Checks 12 to 16 only run for the clips a character has. A character with only `idle`, `hop` and `hit` runs the
generic ones and skips the `attack`/`death`/`deploy` cases.

## The gate that earned its place: signed volume

The study's staff head shipped inside out. With back-face culling it looked like see-through plastic in three.js, and
near-black in Unity, because every shader that draws two sides flips the normal on back faces and hid it. The first
guess was holes in thin walls. That was wrong: the shell was closed, with zero open edges. The cause was a mesh built
in a local frame with a mirrored rotation (`det(R) < 0`), which reverses every triangle.

What made it findable: `solid_report` welds vertices at 0.01 mm, builds connected components, and computes each
component's signed volume about its own centroid. A negative volume means inward-facing. The same function runs in
the build (`core.solid_report`), so the failure happens before export, and `node tools/solids.mjs model.glb` runs it
on any GLB. A negative control confirmed the gate: the old GLB prints exactly one `NEGATIVE` component (27,172
triangles, volume −5.113e−3), and the fixed one prints none.

Lesson: an error that comes from the *wrong side* corrupts everything computed on it. Ambient occlusion, curvature and
the up-facing light were all computed from inverted normals, which is why the head also came out almost black.

## Open and non-manifold edges

These are a report, not a gate, except for the meshes the character lists in `CLOSED_MESHES`. Wraps, bands, sleeve
ends and iris caps are buried in a host solid, so they have open edges by design. In the study the first version of
the gate failed on every build; making it a report for most meshes and a gate for the body kept the signal.

The optional `OPEN_EDGE_BUDGET = {"Gear": dict(open=1300, nonManifold=18)}` in a character module prints the budget next
to the measured count so a regression is visible without being a failure.

## Adding a gate

Add a check when something broke once and you never want to find it by eye again:

1. Reproduce the failure on a negative control (an old build, or a switch that disables the fix).
2. Write the check so it fails on the control and passes on the fix.
3. Put the number you tolerate next to it with the reason.
4. Re-run the whole verifier. A new gate that you only run in isolation will rot.

Do not loosen a threshold to make a round pass. If you must, write the reason in the round's notes.
