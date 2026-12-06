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
builds end to end in about 30 seconds. The method came out of a long study of a game-miniature artwork, and the kit
also carries that study's character: a **Witch Doctor** fan study, with a
[step-by-step guide](plugins/code-built-character/skills/code-built-character/references/11-witch-doctor-step-by-step.md)
to how it was made and a [case study](plugins/code-built-character/skills/code-built-character/references/09-case-study-witch-doctor.md)
with the scores, the numbers and the mistakes. Read [About the Witch Doctor](#about-the-witch-doctor) before you reuse it.

## What is in here

```
plugins/code-built-character/skills/code-built-character/
├── SKILL.md                 the pipeline, quick start, operating rules, honest limits
├── references/              one file per stage, a case study and a list of pitfalls (01 to 10)
├── templates/               observation checklist, critic brief, loop.json
└── kit/                     the runnable pipeline
    ├── lib/                 SDF meshing, rig, animation, paint, probes, export (Python, run inside Blender)
    ├── chars/sprout.py      the original example: read it as the template for a new character
    ├── chars/witchdoctor.py, wd_model.py, wd_fx.py     the large example: a fan study of a game character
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

- **Blender 4.4 or newer.** Rigify and the glTF/FBX exporters ship with it. Sprout and the Witch Doctor were each built
  on 4.5.12 LTS and on 5.2.2 LTS and pass every gate on both. The animation baking uses layered actions, so anything older than 4.4 stops with a message.
- **Node 18 or newer**, for the studio page and the verifier (`npm install` pulls three.js).
- **Unity 6** (6000.x, Universal Render Pipeline), optional, for the Unity stage.
- macOS is what it was built and tested on. Nothing in the Python or JavaScript is macOS-specific; `unity.sh` and
  the Blender lookup in `build.sh` assume macOS paths and take `UNITY=` and `BLENDER=` overrides.

## Try it

```bash
cd plugins/code-built-character/skills/code-built-character/kit      # in a clone of this repository
npm install
./build.sh                    # builds Sprout: model, rig, paint, clips, export, then all gates
./build.sh witchdoctor        # the large example: minutes, not seconds (see the step-by-step guide)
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

## About the Witch Doctor

<p align="center">
  <img src="docs/images/witchdoctor-three.jpg" alt="The Witch Doctor fan study in the three.js studio" width="49%">
  <img src="docs/images/witchdoctor-unity.jpg" alt="The Witch Doctor fan study in the Unity 6 URP studio" width="49%">
</p>
<p align="center"><sub>The fan study, built by this kit: three.js (left) and Unity 6 URP (right). Round 5 source, never scored.</sub></p>

`kit/chars/witchdoctor.py`, `wd_model.py` and `wd_fx.py` are a hand-built interpretation of the Witch Doctor from
*Warcraft Rumble*. The character, its name and its design belong to Blizzard Entertainment. The reference artwork is by
Angelo Buenaseda (concept David Sladek, poses Mustazar Essa), as shown on ArtStation. This project is not affiliated
with or endorsed by Blizzard or by the artists.

- **It was looked at by an AI assistant.** The artwork's page carries a NoAI tag. The study was done with Claude looking at
  the page in a browser, and the browser pane kept its own screenshots. No image was downloaded, traced, projected or
  sent to an image-to-3D tool, but the tag asks that the work stay out of AI tooling, and this is not that.
  An earlier version of these docs said the tag was "respected"; that was wrong, and [CREDITS.md](CREDITS.md) says so.
- **It is the author's exception, not a precedent.** The skill's own advice (rule 2 in `SKILL.md`, and
  `references/01-study-a-reference.md`) is to keep a study of someone else's design private and to publish the
  technique with an original character. Here the author chose to publish the study as a worked example. If you want to
  ship a character, make an original one; Sprout is the template.
- **The licence covers the code, not the character.** The MIT licence below applies to the code in this repository. It
  gives no rights in Blizzard's character, name or designs. The model is a fan study: not for sale, not for use in a game.
- **It is not finished.** The best scored round was 6.6 out of a target of 8.5, and the last round (the source here) was
  built and gated but never scored. The proportions and colours in the source are readings of the picture, made with an AI
  assistant (they are by eye, to about 15 %, and not a measurement of anyone's files), and the comments in the source
  carry the measured values.

## License

[MIT](LICENSE), for the code. It does not cover Blizzard's Witch Doctor character, name or designs (see above). The kit
installs three.js (MIT) through npm. Blender, Rigify and Unity are not redistributed.
