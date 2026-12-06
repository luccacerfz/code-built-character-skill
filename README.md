# Code-built character — a Claude Code skill

A method, and a runnable kit, for building one stylized 3D character **entirely from code** and for knowing when it
is good enough. No sculpting and no AI-generated mesh: signed distance fields become a closed mesh, Blender builds a
Rigify rig and bakes the clips, a numpy pass paints the texture from the surface itself, numeric gates fail the build on
broken geometry or motion, and the result is shown in three.js and in Unity and scored by an independent critic.

<p align="center">
  <img src="docs/images/sprout-three.jpg" alt="Sprout, the example character, in the three.js studio: front and back" width="49%">
  <img src="docs/images/sprout-unity.jpg" alt="Sprout in the Unity 6 URP studio: front and back" width="49%">
</p>
<p align="center"><sub>Sprout, rendered by the kit's own studios: three.js (left) and Unity 6 URP (right).</sub></p>
<p align="center">
  <img src="docs/images/sprout-turnaround.jpg" alt="Sprout turnaround sheet: front, side and back" width="80%">
</p>
<p align="center"><sub>The same studio's turnaround sheet: true front, side and back, to hold against a reference plate.</sub></p>

The picture is **Sprout**, an original example character that ships with the kit. It exercises every stage and
builds end to end in about 30 seconds. The method came out of a long private study of a game-miniature artwork; the
[case study](plugins/code-built-character/skills/code-built-character/references/09-case-study-witch-doctor.md) tells
what happened, with numbers and with the mistakes. This repository does not contain that study's model.

## What is in here

```
plugins/code-built-character/skills/code-built-character/
├── SKILL.md                 the pipeline, quick start, operating rules, honest limits
├── references/              one file per stage, a case study and a list of pitfalls (01 to 10)
├── templates/               observation checklist, critic brief, loop.json
└── kit/                     the runnable pipeline
    ├── lib/                 SDF meshing, rig, animation, paint, probes, export (Python, run inside Blender)
    ├── chars/sprout.py      the original example: read it as the template for a new character
    ├── tools/               verify.mjs (the gates), solids.mjs, serve.mjs
    ├── web/                 the three.js studio page and the animator
    └── unity/               a Unity 6 URP studio that builds its own scene and renders stills
```

## Install

```bash
claude plugin marketplace add luccacerfz/code-built-character-skill
claude plugin install code-built-character@code-built-character-skill
```

Or copy `plugins/code-built-character/skills/code-built-character` into your project's `.claude/skills/`.
The kit is plain files; you can also use it without Claude Code. Work in a copy of `kit/` in your own project: an
installed plugin lives in a cache that is replaced on update.

## Requirements

- **Blender 4.5 LTS.** Rigify and the glTF/FBX exporters ship with it. Blender 5 is not supported yet (the animation
  baking writes `Action.fcurves`, which 5.0 removed); the build stops with a message if it finds it.
- **Node 18 or newer**, for the studio page and the verifier (`npm install` pulls three.js).
- **Unity 6** (6000.x, Universal Render Pipeline), optional, for the Unity stage.
- macOS is what it was built and tested on. Nothing in the Python or JavaScript is macOS-specific; `unity.sh` and
  the Blender lookup in `build.sh` assume macOS paths and take `UNITY=` and `BLENDER=` overrides.

## Try it

```bash
cd plugins/code-built-character/skills/code-built-character/kit      # in a clone of this repository
npm install
./build.sh                    # builds Sprout: model, rig, paint, clips, export, then all gates
node tools/serve.mjs          # http://localhost:8100: the studio page
./unity.sh                    # optional: Unity stills into review/unity/
```

`./build.sh` should end with `all checks passed`. To make your own character, copy `chars/sprout.py` and follow the
docstring at its top; `SKILL.md` has the details and the commands for quick passes (`QUICK=1`, `FAST=1`).

## The pipeline in one table

| Stage | Produces | Exit gate |
|---|---|---|
| 1 Study a reference | Observations and measured proportions from front, side and back views, kept private | Every shape has a measured size; missing views are named |
| 2 Model | Closed meshes from SDFs | Positive signed volume; closed meshes have 0 open edges |
| 3 Rig and animate | Rigify rig, weights, springs, baked clips | No part crossings, floor within 5 mm, loops close |
| 4 Paint | Albedo, AO, region and emissive maps | Crease 15–20 % darker in L*, rim at most 8 % lighter |
| 5 Verify | GLB, FBX, manifest, round trips | `all checks passed` |
| 6 Render in three.js | Studio stills, clay view, recordings | Pixel samples agree with the targets |
| 7 Render in Unity | URP stills with soft area shadows | Same checks, no stale maps |
| 8 Critic loop | A weighted score per round | Target reached, or a plateau: ask the user |

## Honest limits

- A character built from code sits below a hand sculpt. In the study the critic's score went 5.5 → 6.3 → 6.6 over
  three scored rounds against a target of 8.5; the fifth round was built and gated but never scored.
- Painted texture was the weakest row throughout (4.0 → 5.0 → 5.8). Hand-painted brush variation is not something
  a procedural bake gives for free.
- The gates are numeric. There are no automated visual evals; the critic loop needs a person or an independent agent.
- The example is a simple creature. A humanoid with hands, a face and clothing takes many more parts and rounds.

## What this repository does not contain

The study this method came from reproduced a published artwork for private learning. That model, its proportions and
colour tables, its notes and its renders are **not** here and are not meant to be published: the artwork's page carries a
NoAI tag. The skill teaches the technique and shows it on an original character. See [CREDITS.md](CREDITS.md).

## License

[MIT](LICENSE). The kit installs three.js (MIT) through npm. Blender, Rigify and Unity are not redistributed.
