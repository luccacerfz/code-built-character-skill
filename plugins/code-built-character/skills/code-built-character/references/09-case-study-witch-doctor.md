# 09 · Case study: the Witch Doctor study

The model is inspired by the Witch Doctor from *Warcraft Rumble*. This chapter records how its silhouette, textures
and animation changed across five builds. For the implementation, follow the [step-by-step guide](11-witch-doctor-step-by-step.md).

## Why a code pipeline

The owner wanted a character that was fluid, rigged with Rigify, animated by the twelve principles, rendered in
three.js, and later polished in Unity. Building the shapes in code gave three things an AI-generated mesh would
not: exact closed solids, a rig that matched the mesh by construction, and numbers the build could check.

## The rounds

| Round | What changed | Result |
|---|---|---|
| 1 | Shapes and paint rebuilt; studio and Unity stills. 58 of 58 gates passed | No score yet |
| 2 | Secondary sculpt detail on every part, LOD0 337k → 471k triangles | Critic 5.53 three.js / 5.38 Unity |
| 3 | Per-mass paint ramps at 2048 px, chunkier shapes from the critic's list, area-light shadows in Unity | 6.26 / 6.23 |
| 4 | Orientation fix, paint by texel-space masks, staff wood, hair tips, cloth hems, face lids, clips | 6.60 / 6.63 |
| 5 | Smooth curvature paint, face aperture and crease, beard, hands, staff head | Built, 63 checks passed, 8 clips clean. **Not rendered or scored** |

Row scores in round 4: silhouette 7.3, part shapes 6.4, palette 7.2, painted texture 5.8, material and light 6.5 /
6.7, animation 6.0. The weakest row was painted texture throughout (4.0, 5.0, 5.8).

## Incidents worth learning from

1. **The inside-out staff head.** The head looked see-through in three.js and near-black in Unity. The first
   diagnosis was thin walls with holes. The shell was closed. The cause was a mesh meshed in a mirrored local frame,
   which reverses every triangle. Found by `gl_FrontFacing` in a shader and by a signed-volume calculation. It became
   gate 3 in `verify.mjs` and a negative control (see `05`).
2. **Stale emissive maps.** A red blotch on a skull and an orange stripe on a cork, only in Unity. The texture folder
   still held emissive maps from an earlier model. The Unity script now trusts only the manifest.
3. **Dihedral masks painted nothing.** Round 4's crease masks darkened skin creases by 1.8 % because soft geometry
   has almost no sharp dihedrals. Round 5 replaced them with a smooth curvature field and reached 16.8 % (see `04`).
4. **Single-vertex stars.** A tip or a hem corner interpolated into a four-point star in the texels. `despike` fixed
   it (see `04`).
5. **Colour by eye.** The critic's colour estimates were good to ±15 %. Pixel samples of the render ended two
   disputes and moved one palette score from 7.0 to 7.2.
6. **Hard shadow blotches in Unity.** A single shadow tap threw light and dark patches on the arms. A 20-tap area
   shadow fixed it (see `07`).
7. **Open edges as a gate.** The first version failed every build on edges that were buried in host solids by
   design. It became a report, with a hard gate only on the body.

## What the numbers looked like at the end of round 5

LOD0 467,536 triangles (body 123,984; gear 174,868; eyes 5,712; hair 63,836; staff 99,136), LOD1 168,310. FBX
re-imported with a worst vertex of 0.002 mm. The final study build took about 400 s of Blender time.

## What it proves and what it does not

- It proves a repeatable pipeline: a character, its rig, its paint and its clips come out of one command, with
  gates that fail on the mistakes that actually happened.
- It proves a critic loop can move a score (5.5 → 6.6) with measured changes.
- It does **not** prove that code-built shapes reach the quality of a hand sculpt. The critic's gap to 8.5 was about
  1.9 points at round 4, and round 5 was never scored. Painted texture, hair, cloth folds and hands were the rows
  where code was furthest from the sculpt.
