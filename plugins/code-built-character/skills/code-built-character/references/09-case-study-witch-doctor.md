# 09 · Case study: the Witch Doctor study

This method came out of one study. This file tells what happened, in order, with numbers. The study's character is in
`kit/chars/` and `11-witch-doctor-step-by-step.md` walks through how it was made; this file is the short account of the
rounds, the scores and the mistakes. The study's private notes, which describe someone else's design in detail (its
reference checklist and the critics' lists), are not in the repository.

## What it was

A hand-built interpretation of a game miniature, made for study and testing and never used in a game. It was kept
private while it was built and published afterwards as a worked example. The reference was an artwork page showing
the figure in-game, posed, as concept art and as a clay sculpt. The goal the owner set: "very close in art, texture and 3D", with a critic score of 8.5 as the bar.

**Credit.** The reference artwork is "Witch Doctor" by Angelo Buenaseda (concept David Sladek, poses Mustazar Essa)
for *Warcraft Rumble*, Blizzard Entertainment, as shown on ArtStation. The page carries a NoAI tag. It was looked at in
a browser by an AI assistant, which measured and described it, and the browser pane kept its own screenshots of the
page. No image file was downloaded, and nothing was traced, projected or sent to an image-to-3D tool. That is not the
same as respecting the tag: an assistant looking at the artwork is the kind of use the tag asks against. An earlier
version of this file said the study "respected" it, which was wrong. This repository publishes the technique that the
study produced and, as an exception the author chose, the character itself: see `CREDITS.md`.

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
re-imported with a worst vertex of 0.002 mm. The final build took about 400 s of Blender time; the example
character in this repo builds in about 30 s because it is far simpler.

## What it proves and what it does not

- It proves a repeatable pipeline: a character, its rig, its paint and its clips come out of one command, with
  gates that fail on the mistakes that actually happened.
- It proves a critic loop can move a score (5.5 → 6.6) with measured changes.
- It does **not** prove that code-built shapes reach the quality of a hand sculpt. The critic's gap to 8.5 was about
  1.9 points at round 4, and round 5 was never scored. Painted texture, hair, cloth folds and hands were the rows
  where code was furthest from the sculpt.
- It does not prove the method generalises to every character type. The study was a humanoid with a prop, a beard,
  hair, a poncho and bones; the example here is a simple creature. Quadrupeds, flying characters and heavy
  armour will need new parts, new probes and likely new paint rules.

## How to use this study

- Copy the **process**: a measured reference, a rubric, a round log, gates added when something breaks.
- Copy the **numbers** only as starting points and re-measure on your character.
- Do not copy the design. If you want to ship a character, make an original one. The kit's example, Sprout, shows
  the whole pipeline on an original design.
