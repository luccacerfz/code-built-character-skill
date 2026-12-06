---
name: code-built-character
description: Build a stylized, rigged, fully animated 3D character from code, with no sculpting and no AI-generated mesh. Signed distance fields become a closed mesh, Blender 4.4 or newer, headless, adds a Rigify rig and baked clips, a numpy pass paints the texture, numeric gates fail the build on broken geometry or motion, and the result is shown in three.js and Unity 6 URP and scored by an independent critic loop. Starts from a reference set (front, side and back views, plus a colour image) and ships a runnable kit with an original example character (Sprout) and a large fan-study character (the Witch Doctor) with a step-by-step guide. Use when the user wants to make or polish a game-ready mini or figurine in a studied style, needs a repeatable character pipeline with measurable exit gates, or asks how the Witch Doctor fan study was made. Not for photoreal humans, high-res sculpts, or characters that must come from an image-to-3D service.
---

# Code-built character

A method plus a runnable kit for making one character at a time, entirely from code, and for knowing when it is
good enough. Everything is a script: the shape, the skeleton, the texture, the animation, the checks and the
renders. That makes every step repeatable and every claim measurable. It also means the character is only as good
as the shapes you can describe in code. See **Honest limits** before you promise a result.

The kit lives next to this file, in `kit/`. It builds an original example, **Sprout** (a turnip with a satchel),
end to end in about 30 seconds.

## What to bring: a reference set

Before you model anything, get the **reference images**, and ask for them if the user has not given them:

- **Front, side and back** views of the character, at the same scale and with the same lens. A turnaround sheet is
  ideal. Front and back give widths, the side gives depths and the profile; without them the back and the depth are
  guesses.
- **One colour image in light** (a 3/4 view or an in-game shot), for palette and value.
- **Close crops** of the face, hands and any prop that matters, and a **clay or neutral-light view** if one exists.

If a view is missing, say so and choose: ask for it, use another image that shows it, or declare it invented and write
that down. The studio pages render the same views to compare (`front`, `side`, `back`, and a `turn` sheet), and Unity
writes `turnaround.png`. Details, and what you may and may not do with someone else's artwork, are in
`references/01-study-a-reference.md`.

## The pipeline

| # | Stage | What it produces | Exit gate | Read |
|---|---|---|---|---|
| 1 | Study a reference | Written observations and measured proportions from front, side and back views, kept private | Every shape you will build has a measured size in px or `H` (character heights); missing views are named | `references/01-study-a-reference.md` |
| 2 | Model | Closed meshes from SDFs, one `Part` per mass | Every welded piece of 200+ triangles has positive signed volume; closed meshes have 0 open edges | `references/02-model-with-sdfs.md` |
| 3 | Rig and animate | Rigify rig, skin weights, springs, baked clips | Probes: no part crossings, floor within 5 mm, loops close, no quaternion flips | `references/03-rig-and-animation.md` |
| 4 | Paint | Albedo, AO, region, emissive textures from the surface itself | Crease 15–20 % darker in L* than the 2 cm mean, rim at most 8 % lighter | `references/04-paint-in-texel-space.md` |
| 5 | Verify | GLB, FBX, manifest, round trips | `node tools/verify.mjs` prints "all checks passed" | `references/05-verify-gates.md` |
| 6 | Render in three.js | Studio stills, clay view, record mode | Pixel samples agree with the paint targets, not only the eye | `references/06-render-in-threejs.md` |
| 7 | Render in Unity | URP studio scene, area-shadow shader, stills | Same checks as stage 6, plus no stale emissive maps | `references/07-render-in-unity.md` |
| 8 | Critic loop | Weighted rubric score per round | Target score reached, or two rounds in a row gain under 0.3: show the user and ask | `references/08-critic-loop.md` |

Stages 2 to 5 run in one command. The gates of stages 2, 3 and 5 fail the build. Stage 4's targets are measured
(`PAINTSTATS=1`) and judged by you; stages 1, 6, 7 and 8 are procedures with a recorded result. Stages 6 and 7 are
separate because they need a browser and the Unity editor. Stage 8 wraps the others and is what turns "I changed
things" into "the score went from 5.5 to 6.6".

## Quick start

Requirements: **Blender 4.4 or newer** (Rigify and the glTF/FBX exporters ship with it; tested on 4.5.12 LTS and
5.2.2 LTS), Node 18 or newer, and optionally Unity 6 (6000.x with the Universal Render Pipeline) for stage 7. Python
needs nothing beyond Blender's bundled numpy. The animation baking writes layered actions (layer, strip, slot,
channelbag), the API that Blender 4.4 introduced and 5.0 made the only one; older Blenders stop with a message.
`build.sh` uses `BLENDER=/path/to/Blender` if you set it, then the `blender` on the PATH, then any `Blender*.app` in
`/Applications` or `~/Applications`. The same character builds on both tested versions and passes the same gates, but
the UV packing differs between versions, so textures and GLB are equivalent and not byte-identical.

Work in your own copy of the kit. A marketplace install puts the skill in a cache folder that is replaced on every
update, so anything you build or author there can be lost. Copy `kit/` (the folder next to this file) into your project
and keep your characters in `chars/` of the copy.

```bash
cp -R <folder containing this SKILL.md>/kit ./character-kit
cd character-kit
npm install                     # three.js, for the studio page and the verifier
./build.sh                      # builds sprout (set BLENDER=/path/to/blender if it is not on the PATH)
./build.sh witchdoctor          # the large example character: minutes, and the guide in references/11
node tools/serve.mjs            # http://localhost:8100 opens the studio page
```

The build prints one line per clip (`clean` means the probes found nothing), the round-trip errors, and then the
verifier's checks. Expect `all checks passed` at the end.

To make a new character:

```bash
cp chars/sprout.py chars/mychar.py     # edit ID, HEIGHT, BONES, parts(), clips() ... see the docstring
QUICK=1 ./build.sh mychar              # 256 px textures, coarser probe sampling: a rough pass (it saved 20 % on the Witch Doctor: 8 of 10 minutes)
./build.sh mychar                      # the full build and the gates
open "http://localhost:8100/web/studio.html?id=mychar&view=turn"     # front / side / back sheet
./unity.sh mychar                      # optional: Unity 6 studio stills into review/unity/
```

`FAST=1 ./build.sh mychar` stops after the animation and the probes: no paint, no export, nothing saved, and the
verifier is skipped (the Witch Doctor takes 3 minutes this way, against 10 for the full build). Use it while you tune clips; `FAST=hop,hit` limits the probes to those clips and logs each
crossing. The character module contract is documented at the top of `chars/sprout.py`.

## Operating rules

Each rule has a reason and a number from the Witch Doctor study. Follow them in order of appearance.

1. **Get the reference set first, then study it and measure it.** Front, side and back views, a colour image and
   close crops (see above). Write what you see as ratios of the character's height `H`, widths from front and back,
   depths from the side. A shape you only "feel" will drift by 20 % or more. Template:
   `templates/observation-checklist.md`.
2. **Keep the reference private and original work original.** Observe in a browser; do not download, trace,
   project, or feed it to an image-to-3D tool. Respect NoAI tags. Publish the technique, not a replica. (This kit's
   own Witch Doctor is the author's exception to the last two sentences: a fan study the author chose to publish, with
   the credits and the NoAI tag stated in `CREDITS.md`. It is not a precedent for yours.)
3. **Few big masses first.** Silhouette and proportion carry 25 % of the score, part shapes another 25 %. Do not
   paint or rig a body whose silhouette a critic has not accepted.
4. **Pick the voxel step `h` from the smallest feature you want to read.** On a 1.5 m character 4–9 mm worked;
   triangles grow as 1/h² and memory with them (a 62k-triangle staff became 141k at h/1.5, 151 MB, and 251k at h/2, 352 MB).
5. **Soft shapes by surface nets, hard shapes by dual contouring, and never mix the two on one part.** Dual
   contouring leaves a stair-step row along every diagonal of a block; use surface nets where a block must look
   carved.
6. **Only leaf bones are scaled.** Scale on a bone with children shears everything below it as soon as the
   children rotate. Squash is done on a leaf bone (`Body` in the example), and whatever sits on the body rides it
   through explicit offsets (the `FOLLOW` list in `chars/sprout.py`).
7. **A mirrored frame flips winding.** If `det(R) < 0` the faces of that part point inward. The signed-volume
   gate exists because this happened: an entire staff head rendered see-through and the first diagnosis ("holes")
   was wrong.
8. **Gate the animation, not just the geometry.** Probes cross-check collision groups, floor contact, loop seams and
   transitions in the engine. A clip that looks fine in a viewer can still pass an arm through the torso.
9. **Paint from the surface, in texel space.** Per-triangle dihedral masks only fire on hard edges: on a smooth
   skin they darkened creases by 1.8 %. A smooth curvature field darkened them by 16.8 %.
10. **Tone mapping: compare, do not assume.** Neutral beat AgX in the study: AgX washed out the saturated blue and
    red. The studio page has a selector (Neutral, AgX, ACES) so the comparison is one click.
11. **Soft area shadows.** A 20-tap shadow average on the figure (24 mm disc on a 1.5 m figure) removed the hard
    blotches that a single shadow tap produced; the floor uses 32 taps on a 9 cm disc.
12. **Measure the render, not the memory of it.** A critic's by-eye colour estimates were good to about ±15 %. When
    the render's pixels were sampled, the critic withdrew two complaints (a "too yellow" shaft and a wrong foot ratio).
13. **Never trust a stale texture.** Emissive maps left over from an earlier model produced a red blotch and an orange
    band only in Unity. Read maps from the manifest, never from a folder listing.
14. **One writer per file, one Blender at a time.** The study ran this way: parallel Blender builds on one machine
    compete for memory and overwrite each other's `work/` folder.
15. **The critic is independent.** It sees the reference and your renders, not your intentions. Give it the
    rubric (`templates/critic-brief.md`), ask it to quote the pixels it sampled, and score every row.
16. **Stop on a plateau.** Two consecutive rounds that gain less than 0.3 mean the method has hit its ceiling:
    show the user the stills and ask, instead of looping.

## Honest limits

- A character built from code sits below a ZBrush sculpt. In the Witch Doctor study the critic score went
  5.5 → 6.3 → 6.6 over three scored rounds against a target of 8.5. Round 5 was built and gated but never
  re-rendered or scored. Do not promise "indistinguishable from the reference".
- Painted texture is the weakest row (4.0 → 5.0 → 5.8). Hand-painted brush variation and hue shifts inside a mass are
  not something a procedural bake gives you for free.
- The kit has no automated visual evals, only numeric gates. The critic loop needs a person or an independent agent.
- Blender 4.4 or newer (see Quick start); results are equivalent across versions, not byte-identical. Unity 6 needs a signed-in editor, and its first run imports the
  project for several minutes.
- The example character is deliberately simple. Humanoid characters with hands, faces and clothing take far more
  parts and far more rounds than Sprout.

## References

- `references/01-study-a-reference.md` — what to observe, what to measure, what you may and may not do with a reference
- `references/02-model-with-sdfs.md` — SDF primitives, surface nets vs dual contouring, tubes, resolution table
- `references/03-rig-and-animation.md` — Rigify metarig, pose math, IK, springs, the Clip API, probes
- `references/04-paint-in-texel-space.md` — AO, curvature field, tone triples, levels, measured targets
- `references/05-verify-gates.md` — every gate in the build and in `verify.mjs`, with the failure each one caught
- `references/06-render-in-threejs.md` — studio lighting, materials, tone mapping, record mode
- `references/07-render-in-unity.md` — URP scene from nothing, shaders, supersampling, headless run
- `references/08-critic-loop.md` — rubric, critic brief, plateau rule, how to verify a critic's claims
- `references/09-case-study-witch-doctor.md` — the study this method came from: rounds, scores, incidents, limits
- `references/11-witch-doctor-step-by-step.md` — how the Witch Doctor was made, step by step, with the file and function of each step
- `references/10-pitfalls.md` — a flat list of mistakes with their cause and fix
- `templates/` — observation checklist, critic brief, `loop.json` state file
