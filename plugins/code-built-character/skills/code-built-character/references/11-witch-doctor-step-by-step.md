# 11 · Step by step: how the Witch Doctor was made

This is the long answer to "how did you make it?". The Witch Doctor is a fan study of Blizzard's character from
*Warcraft Rumble*, built entirely in code on the same kit as the original example, Sprout. Its source is in
`kit/chars/`:

| File | What is in it |
|---|---|
| `wd_model.py` | proportions, colours, joints, bones, every solid piece, the painted ramps per mass |
| `witchdoctor.py` | the module the build reads: effects list, springs, animation channels, pose, 8 clips, probes |
| `wd_fx.py` | the character's own effects: ground sigil, wisps, healing motes, spirit skull, potion bottle, ward |

Read this file next to the code. Every step names the function to open. For the reasoning behind each stage, the
chapters `01` to `08` go deeper; `09` is the short case study with the scores and the mistakes.

**What it is.** A hand-coded attempt to reproduce someone else's design, made by the author together with an AI
assistant that looked at the artwork and measured it, and written down as numbers and shapes. It is a replica in
intent, and it falls short of the reference: the critic scored the last scored round at 6.6 out of a target of 8.5
(see step 13), and the final round was built but never scored. The design belongs to Blizzard; the code is the
author's. `CREDITS.md` says plainly how the artwork was looked at, and the README says why this is an exception.

## Step 0 · Run it

```bash
cd plugins/code-built-character/skills/code-built-character/kit
npm install
FAST=1 ./build.sh witchdoctor      # animation and probes only, nothing saved: about 3 minutes, for tuning clips
QUICK=1 ./build.sh witchdoctor     # 256 px textures, coarser probes: saves little here (about 8 of 10 minutes)
./build.sh witchdoctor             # the real build: 2048 px textures, every probe, then all gates
node tools/serve.mjs               # http://localhost:8100/web/studio.html?id=witchdoctor
```

Expect about 6 minutes of Blender time (356 s on the machine this was written on) and about 10 minutes for the whole
command, because the verifier then plays the animator through its transition tests. A build that ends in
`all checks passed` has written the GLB, the FBX and the manifest into `out/` and `web/assets/`. The numbers quoted in
step 15 come from that build.

## Step 1 · Look, and write down what you saw

Chapter `01` is the full procedure. What it looked like here:

1. **What the page offered.** Front and back three-quarter views in one pose, two posed renders, a turntable video,
   sculpt views of the figure, the staff and the back bundle, splash art and a concept sheet. There were no orthographic
   front, side and back plates. That matters: every proportion was measured in the *projected* picture, so the
   renders had to be measured the same way (the studio's `ref` camera: 18° lens, eye level slightly above).
2. **A unit.** `H` is the sole of the front foot to the tip of the hair. Every size in `wd_model.py` is written as a
   fraction of `H` or in metres once `H = 1.265` is fixed. Open the top of the file: `HAIR_H`, `SKULL_HALF`, `EAR_HALF`,
   `BEARD_LEN`, `PONCHO_HALF`, `ORB_R`, `BLADE_LEN` are the observations, in code, each with the measured value in a
   comment.
3. **Words before numbers.** The silhouette was written as sentences first: one fat flame of hair on a short gold
   ring, a V of two giant bones on the back, a long staff that rises above the hair, a squat bent-knee stance. If
   a shape cannot be said in a sentence, it is not ready to be built.
4. **What I could not know.** Whatever no image showed was invented and written down as invented
   (`templates/observation-checklist.md`, section 9). A critic that is told which parts were invented will not score
   them against a picture that does not exist.

## Step 2 · Place the joints: the skeleton is data

Open `wd_model.py`, section `joints`, then `bones()`.

- Every joint is a 3-vector in metres: `HIPS`, `SPINE`, `CHEST`, `NECK`, `HEAD`, `SKULL`, `SH`/`EL`/`WR`/`TIP` for the
  arm, `HIP`/`KNEE`/`ANK`/`BALL`/`TOE` for the leg. Left-side joints are written; the right side is `mirror(p, -1)`.
- The skeleton is built from those points: `one(...)` for a single bone, `chain(...)` for a run. `bones()` lists
  the main body, brows, two-segment ears, a three-bone crest, a three-bone beard, arms, three fat fingers and a thumb,
  the staff as a bone parented to the right hand, a three-bone charm chain on the staff, the back bundle, two fangs,
  front and back loincloth flaps, legs, feet, toes and the eye bones from `face.eye_bones`. The character itself has 57 bones
  (`len(bones())`). The exported file has 306 because every effect instance carries its own bone (`FxDust1`,
  `FxHandTrail7`, ...: 249 of them), plus a root.
- The hands are described by a small class, `Hand`: the direction down the hand, the side toward the thumb and the
  normal out of the back. Everything about a hand (palm, finger joints, nails, knuckles) is placed in that frame, so a
  change to the wrist joint moves the whole hand correctly.
- The staff is not a prop glued to a hand. It is a bone with the right hand as its parent and a rest point `STAFF`
  that is the grip, so that the grip can be moved and the staff swings around it.

## Step 3 · Block out the big masses (round 1)

The look the notes asked for: *a chunky collectible figurine, few big rounded shapes with soft bevels, flat colour
blocks*. The first round only got the big masses right. `parts()` at the bottom of `wd_model.py` is the list:

```
torso_parts, head_parts, brow_parts, tusk_parts, ear_parts, limb (x2), left_hand, right_hand, leg (x2), eye_set,
hair_parts, beard_parts, poncho_parts, flap_parts (x2), pelvis_parts, belt_parts, pack_parts, staff_parts
```

Each function returns `Part` objects: a mesh plus the bone it follows, a **material region** (skin, cloth, bone, wood,
leather, rope, hair, metal, eyes), a **tone** (base, shadow and lit colour), a **collision group** and, optionally,
a **ramp** (see step 10). Four ways of making a mass are used:

- **A signed distance field, meshed softly.** `blob(...)` (surface nets, relaxed) for masses that should read as clay:
  the torso, the jaw, the nose, the open left palm, the pelvis and the staff head.
- **A signed distance field, meshed sharply.** `blob(..., sharp=True)` uses dual contouring, which keeps a bevel and an
  edge on the same grid. The skull and its heavy brow, the flame of hair, the beard, the fist on the staff, the feet,
  the two skulls, the staff's shaft and blade, and (through `blob_in`, which defaults to sharp) the big bones use it.
  The beard is a wedge: broad planes swept sideways in an S, three creases, a thick edge (`beard_planes`,
  `beard_sdf`). The nose started sharp and was moved to the soft mesher in round 5, where its ridge stopped zigzagging.
- **A parametric sheet.** The poncho is not an SDF: `sheet(fn, ...)` sweeps a surface from a function of two
  parameters, `poncho_fold(u, w)` shapes it, `hem_lip` bevels the hem, and `poncho_weights` skins it to the chest, the
  upper arms.
- **Tubes and lathes.** The rope on the bones (`braid`, a three-strand twist with a knot and a tassel at each end), the
  leather bands (`band`, `leather_bands`), the orb on the staff (`turned_ball`), sleeves with torn hems (`sleeve`).

The rule that cost the most to learn: **a bevel or an edge radius smaller than about 1.5 grid steps looks serrated in
every mesher.** Choose `h` for the smallest feature you want to keep (step 4), and do not ask a mesh for detail below
it.

## Step 4 · Pick a grid step per mass

Chapter `02`. The Witch Doctor uses a different `h` for each mass, because a head needs four millimetres and a poncho
does not need an `h` at all. From the first version of the study (LOD0 triangles per mass at that `h`):

| Mass | `h` (mm) | Triangles |
|---|---|---|
| head (skull, nose, jaw, brow) | 4.2 to 6.0 | 22,804 |
| body (torso, hands, feet) | 5.6 to 9.5 | 44,832 |
| beard | 5.4 | 16,096 |
| hair flame | 5.8 | 17,682 |
| bones and back skull | 8.2 and 5.8 | 38,180 |
| staff (shaft, head, orb, blade) | 4.3 to 6.8 | 62,516 |
| poncho | parametric | 29,208 |

Triangles grow as 1/h²: `h/1.5` gave about 2.3 times as many, `h/2` about 4 times as many. At `h/2` the meshing step
alone took 1.4 to 5.2 s and up to 378 MB for one mass, so a finer grid is a budget, not a default. Paint, UV,
occlusion, probes and export grow with the vertex count too, and were what made the full build take minutes.

## Step 5 · Secondary forms (round 2)

Round 2 changed no outline and no pose. It added the relief that makes a shape read as carved, folded or wrapped
and not as a smooth lump. It raised LOD0 from 337,374 to 471,014 triangles. The techniques, each with where to find it:

- **V-grooves with a rounded bottom.** A V groove whose bottom is a sharp edge stitches (dotted artefacts) in any
  mesher, so the bottom is rounded by about 2.2 mm (`slot(...)`). Used on the beard (one central crease and one on each
  side), the shaft of the staff (two long twisting veins) and between the lobes of each bone knob.
- **Planes between creases.** Broad flat faces between a few deep creases read as a hand-carved surface; many tiny
  cuts read as noise. The beard has three creases and wide planes, not forty cuts.
- **Stacked bands.** The staff has four stacks of four or five flat wraps, each stack at a different tilt; the gold
  hair ring is two bevelled bands with a channel between them.
- **Knots, ties and tassels** on the rope, sitting on the turns of the braid (`rope_knot`, `tassel`).
- **Lips and returns.** The staff head has a cup mouth with a bevelled lip and a carved square spiral sunk 8 mm. The
  poncho hem is a swept bevelled lip (`hem_lip`), not a tube, which looked like a pipe.
- **Pleats and folds** on the poncho (pleats at the collar), the loincloth (a V fold in the centre) and the trousers
  (two slanted pleats per knee).
- **Digit detail**: nails as raised plates with a hard edge inside a roll of skin, knuckle marks on the right fist
  (`fist_marks`, `knuckled`), a crease over each toe.
- **Leather bands** on the arm cuffs and the boots (`leather_bands`), each tilted about 5° from its neighbour.

Two hard lessons from this round: a shape that grew too much failed a probe (the cork flange, the foot of the staff,
the second layer on the poncho shoulder) and was **made smaller, not the probe looser**; and thin triangles that
cover no texel centre inherit the colour of the neighbouring island, which looked like dark specks until `rasterize`
was changed to also write the texels a triangle only touches.

## Step 6 · Groups, regions and weights

- `Part.group` is the name the probes use (`staff`, `beard`, `handL`, `shawl`, `pack`, ...). The tuples at the end of
  `witchdoctor.py` (`STICK`, `FACE`, `LEG_L`, `LEG_R`) are collections of groups.
- `Part.region` is the material family the paint treats the same way.
- Skin weights come from `chain_weights` along each chain or limb: the parameter is the height or the arc length, the
  joints are where one bone hands over to the next, and each hand-over has its own blend width (the knee blends over
  0.030, a finger joint over 0.009). The poncho has its own function, `poncho_weights`: it follows the torso and, over
  the shoulders, gives up to 62 % of the weight to the upper arms, so lifting an arm lifts the cloth.

## Step 7 · Rig

Chapter `03`. The build writes a Rigify metarig (`basic.super_copy` for single bones, `limbs.simple_tentacle` for
chains), generates the rig, then builds the game skeleton from the `ORG-` bones so the exported file carries a clean
hierarchy. After export it reads the rig back into numpy and compares it with the numpy skeleton: under 0.6 mm or the
build stops.

Springs, written in `witchdoctor.py` as `SPRINGS`, are what make the secondary parts follow through: the ears (two
bones each), the three-bone crest, the three-bone beard (floor and radius so it never goes through the belt), the
charm chain on the staff (it swings up to 20°), each fang, the front and back loincloth flaps, and the pack on the back.
A spring chain simulates in the build and is baked into the clips, so the game needs no physics.

## Step 8 · Animate: channels first, clips second

Chapter `03` has the Clip API. What the Witch Doctor adds:

1. **Channels, not bones.** `BASE` in `witchdoctor.py` is a dictionary of 77 named channels (`sq` squash, `hsq`
   head squash, `cp`/`cr`/`cw` chest pitch/roll/yaw, `hp`... for the head, `jaw`, `brow`, `earU`, `lkw`/`lkp` for where
   the eyes look, `curl` and `spread` for the fingers, `qx/qy/qz` for the staff...). A clip keys channels; `pose_frame`
   turns them into bone rotations and positions every frame.
2. **Overlap in one table.** `DELAY` says how many seconds later a channel follows (the neck 0.015 s, the head
   0.035 s, the ears 0.065 s, the fingers 0.07 to 0.075 s). That is follow-through and overlapping action for the
   whole character in a three-line table.
3. **A fixed stance under everything.** `STANCE` holds where the feet stand at rest. Every clip adds its foot channels
   on top, so the wide, bent-knee stance never has to be re-keyed.
4. **Secondary placement.** The beard and the loincloth flaps are aimed by code, not keyed. `aim_beard` blends the
   head's and the chest's direction for each beard bone, and `keep_out_beard` keeps every tip in front of a limit in the
   chest's frame, so the beard always hangs in front of the chest. `keep_out_flaps` models the thighs and shins as a row
   of spheres and moves a flap's tip out of any it would enter, every frame.
5. **A gait generator.** `gait_foot(t, key)` returns the position, lift and heel pitch of one foot on a treadmill for
   the run, from a duty factor and a hermite swing. The run's ground speed is `RUN_SPEED` (1.05 m/s), and the manifest reports it as `ground_speed_m_s`.

The eight clips, each with the principles it is meant to show written into the clip itself (`c.note(start, end,
principle, text)`):

| Clip | Length | What it shows |
|---|---|---|
| `idle` | 3.2 s loop | breathing, weight on one leg, eyes and head easing in and out, an ear twitch, a mutter, fingers rippling, spirits orbiting the staff |
| `run` | 0.7 s loop | a swamp trot: squash on every footfall, stretch in the stride, the bundle and charms arriving late |
| `attack` | 1.6 s | twist back and gather spirits, point, strike with a full arc, overshoot, slow recovery with a step back |
| `hit` | 0.6 s | an almost instant reaction, head and torso squash, the open hand shielding the face, bones and beard still shaking |
| `death` | 2.4 s, held | a jump before the collapse, the staff escaping in an arc, a slow stagger, the fall accelerating, the bundle settling last, a spirit rising |
| `deploy` | 2.0 s | arrives from the other side: falls curled up, the hardest squash on landing, looks around, fills his chest, a shoulder laugh |
| `ability` | 3.4 s | looks at the flask, a wind-up, the arm and potion draw arcs, the staff raised on one foot, the totem strike |
| `victory` | 2.4 s | four beats, squash on each, a hop, arms and staff thrown wide, winks and spirits in a ring |

Effects are keyed from the clips with `c.cue("Wisp", t, at=..., ...)`, and every cue is baked into the take, so the
GLB carries the effects as meshes and nothing needs a particle system.

**Probes bend the animation, not the other way round.** After every shape change the build ran the probes: no
pair of groups in the `cross` list may interpenetrate in any frame of any clip, the floor must stay within 5 mm, planted
feet must not slide, loops must close. When round 3's new shapes created crossings in the attack, the fix was in the
clip (the body leans less, the head turns less, the mouth opens 0.78 and not 1.0), never in the probe.

## Step 9 · Effects

`EFFECTS` in `witchdoctor.py` lists puffs (dust, spirit, hex, splash), rings (heal, hex), flashes (glint, hex glint,
pop), sparks, a trail on the staff and one on the hand, shards of the potion, plus the effects only this character has in
`wd_fx.py`: a rune `Sigil` on the ground, `Orbit` wisps, `Helix` motes that rise and wind, a `Ghost` (the spirit skull
that flies in the attack), the thrown `Bottle` and the healing `Ward` totem. All are meshes on their own bones with
a texture made in numpy (`tex_orb`, `tex_plus`, `tex_ghost`, `tex_sigil`).

## Step 10 · Paint in texel space

Chapter `04` has the method. The Witch Doctor's own choices:

1. **Tones** (`core.TONES` in `wd_model.py`): base, shadow and lit sRGB for every surface (skin, hair, beard, poncho,
   leather, bone, rope, wood, gold, blade, trousers...), plus a **crease colour** per material (`core.CREASE`): cool and
   a little violet for skin, wine for hair, a warm brown-violet for bone.
2. **Ramps by mass, not by piece** (`mass_ramps`). The eye reads a gradient over a whole mass: a flame goes from a dark
   root to orange tips, a bone from a pale knob to an end shaded by the sleeve, an arm from the shoulder to a cold blue
   hand, the poncho from the neck to a dark hem, the staff from a dark foot to a pale top. One piece per ramp left a step
   at the wrist; one ramp per group removed it. The staff head continues the shaft's ramp at the neck so no step shows
   where they meet.
3. **A curvature field, not edge angles.** Round 4 painted creases from the dihedral angle between triangles; on soft
   geometry that darkened skin creases by 1.8 %. Round 5 replaced it with a smooth field (curvature measured on a
   6 mm and an 18 mm neighbourhood), which darkened them by 16.8 %, inside the 15 to 20 % target.
4. **Occlusion as paint.** 36 rays with a reach of 0.20 m, plus a 3 cm short-reach term for gaps; both despiked so a
   single sharp vertex (a beard tip, a hem corner) does not draw a four-point star in the texels.
5. **Per-character tuning** goes in one dictionary, `PAINT` in `witchdoctor.py`:
   - `pivot_tone`: tones whose median must not fall (poncho, cloth, wood, hair, beard use a shift of -0.3 to -0.8 L*
     instead of the global -2.2).
   - `fit_exclude`: the staff head's texels are left out of the wood level fit, because a third of the wood texels, lighter,
     pulled the shaft's 95th percentile up and the shaft's render down by 2.7 L*.
   - `up_part`: the lit half of the staff head is compressed to 0.88.
   - `depth_part`: the poncho's folds are soft and wide, so its creases are deepened by 1.45.
   - `rim_part`: a ridge the size of the nose bridge, and the lip of the staff head, read twice as bright as a plane, so
     their rim light is cut to 0.35 and 0.5.
   - `groups`: named groups whose L* and crease contrast `PAINTSTATS=1` prints (hands, face, beard, staff head, poncho).
6. **Textures are 2048 px** for the four big meshes (`TEX`). Against 1024 the only visible gain was cleaner light
   edges, at a cost of +6 MB of GLB and +16 MB of textures, so a character with less detail can go back to 1024 by
   changing `TEX`.

## Step 11 · The gates

Chapter `05`. They were added one at a time, each after a real failure:

- **Signed volume per welded piece.** The staff head shipped inside out until round 4 found it: 27,172 triangles whose
  winding pointed inward, because the head was meshed in a mirrored local frame (`det(R) < 0`), and a mirror reverses
  every triangle. It looked like see-through plastic in three.js and near-black in Unity. The first theory (thin walls
  with holes) was wrong: the shell was closed. `blob_in` now flips the winding when the frame is mirrored, `core.solid_report`
  checks it in the build, `tools/solids.mjs` checks it in the file, and the negative control (the old GLB) prints exactly one
  `NEGATIVE` component.
- **Open edges are a report, a hard gate only on the body.** The first version failed on edges that are buried in a host
  solid by design (wraps, bands, sleeve ends). `OPEN_EDGE_BUDGET` in `witchdoctor.py` records the baseline per mesh;
  `CLOSED_MESHES = ["Body"]` is the gate.
- **Round trips.** The FBX re-imports to within 0.002 mm of the baked pose, the GLB to under 0.8 mm of Blender.
- **Transitions.** `verify.mjs` plays random click storms through the animator: no vertex may move more than 1.25 times
  the faster of the two clips (or 60 mm) per frame, and a request made inside a committed motion has to wait.

## Step 12 · Render

Chapters `06` and `07`. `web/studio.html?id=witchdoctor&view=ref` is the three.js plate (`front`, `side`, `back`, `turn`,
`face` and `clay=1` are the others) and `./unity.sh witchdoctor` is the Unity 6 URP one. The stills below come from
the kit build of this exact source.

<p align="center">
  <img src="../../../../../docs/images/witchdoctor-three.jpg" alt="The Witch Doctor in the three.js studio, front and back three-quarter views" width="92%">
</p>
<p align="center"><sub>three.js studio, <code>view=ref</code>: front and back three-quarter, the same pose.</sub></p>
<p align="center">
  <img src="../../../../../docs/images/witchdoctor-turnaround.jpg" alt="Turnaround sheet: front, side and back" width="92%">
</p>
<p align="center"><sub><code>view=turn</code>: true front, side and back.</sub></p>
<p align="center">
  <img src="../../../../../docs/images/witchdoctor-face.jpg" alt="Close view of the head, hair, beard, bones and staff" width="92%">
</p>
<p align="center"><sub><code>view=face</code>: the secondary relief of step 5 (hair lobes, rope, bone knobs, carved staff).</sub></p>
<p align="center">
  <img src="../../../../../docs/images/witchdoctor-clay.jpg" alt="The same view with a clay material" width="92%">
</p>
<p align="center"><sub><code>clay=1</code>: the shapes without paint. This is the view to hold against a sculpt.</sub></p>

<p align="center">
  <img src="../../../../../docs/images/witchdoctor-unity.jpg" alt="The Witch Doctor in the Unity 6 URP studio, front and back three-quarter views" width="92%">
</p>
<p align="center"><sub>The Unity 6 URP studio (<code>./unity.sh witchdoctor</code>): the same pose, soft area shadows, effects and LOD1 off.</sub></p>

Two lessons from this stage. Stale emissive maps from an earlier model painted red blotches on a skull in Unity only,
so the Unity script now trusts only the manifest and never a folder listing. And the three.js Neutral tone map was
chosen by comparing it with AgX on the same frame: AgX washed out the saturated blue and red.

## Step 13 · The critic loop and the honest score

Chapter `08`. Five rounds, one writer per file, a build and a gate after every change:

| Round | What changed | Result |
|---|---|---|
| 1 | shapes and paint rebuilt, studio and Unity stills | 58 of 58 checks, not scored |
| 2 | secondary relief on every part | critic 5.53 (three.js) / 5.38 (Unity) |
| 3 | per-mass ramps, chunkier shapes from the critic's list, 2048 px, area shadows in Unity | 6.26 / 6.23 |
| 4 | orientation fix, paint by texel masks, staff, hair tips, cloth hems, face | 6.60 / 6.63 |
| 5 | curvature paint, face aperture and crease, beard, hands, staff head | **built, gated, never scored** |

The source in this repository is round 5 plus one later edit to the staff paint (a rebuild of the study's own
round-5 output differs from it in the staff texture, by at most 14 of 255 on any channel and 0.9 on average, and in the
ward's texture by at most 3). No critic has scored it. The best scored round was 6.6 out of a target
of 8.5, with painted texture the weakest row (5.8) and animation integrity at 6.0. What the author's own notes listed as
still different from the picture after the early rounds: the staff head is a rounded block where the picture shows a
more open, forked shape; the hair is four lobes where the picture has one continuous gesture; the poncho folds read as
soft waves, not deep creases; the hands read as parallel bands; and the paint is a procedural bake with no brush work.

## Step 14 · Make your own

1. Copy `chars/sprout.py` (small) or this character (large) and rename it.
2. Do step 1 on your reference, with front, side and back if you can get them.
3. Put the proportions at the top as constants in one unit.
4. Write the joints, then `bones()`.
5. Write one function per mass that returns `Part`s. Build the three masses that decide the silhouette first.
6. Run `QUICK=1 ./build.sh yourid` after each mass until the closed-solid gate passes.
7. Add springs and one clip (the idle). Add the probes your pieces need.
8. Paint: tones, a crease colour, ramps by mass.
9. Render with the studio, measure with `PAINTSTATS=1` and pixel samples, then ask an independent critic.
10. Add the secondary relief last, and only after the critic has accepted the big shapes.

## Step 15 · What it cost

Measured on the kit build of the source in this repository (Blender 4.5.12, macOS; the same build also passes every gate on Blender 5.2.2 LTS, in about the same time (10 min 24 s against 10 min 20 s on 4.5.12)):

| What | Value |
|---|---|
| LOD0 triangles | 467,536 (Body 123,984; Gear 174,868; Eyes 5,712; Hair 63,836; Staff 99,136) |
| Skeleton | 306 bones (57 for the character, 249 for the effects), plus a root; 8 clips; a loop is delivered as period frames + 1 |
| Textures | 45 PNG files; 2048 px for Body, Gear, Hair and Staff, 256 px for the eyes, 512 px for the ward |
| Files | GLB 39.5 MB, FBX 52.2 MB, textures about 18 MB for the web build |
| Blender time | 356 s; the whole `./build.sh witchdoctor`, verifier included, about 10 min 20 s |
| Checks | 62 `ok` lines from the verifier, then `all checks passed` |
| Round trips | Rigify to numpy skeleton, worst vertex 0.002 mm; FBX re-import 0.002 mm; GLB against Blender at most 0.005 mm |
| Probes | all 8 clips print `clean`; the lowest floor contact is deploy at -4.1 mm (the limit is -5 mm); the run's planted feet slide 0 mm |
| Fastest vertex through the animator | 797 mm per screen frame, in attack, the same as the clip alone |

**A check on the port.** The study first lived in a private copy of the lib. When it was moved onto the kit, the two
were built from the same source and compared: the triangle counts per mesh and the GLB size are identical, all 45
texture maps are identical pixel for pixel, and the manifests differ only in the two fields the kit adds (`closed`
and `open_edge_budget`). The kit verifier runs 62 checks where the study's own ran 63. The one it dropped was specific
to this character ("the staff head, found by its position in the mesh, is a closed shell facing outward"). Its
orientation half is covered by the general rule that every welded piece of 200 or more triangles faces outward; its
open-edge half now lives in the open-edge report and its `OPEN_EDGE_BUDGET`.
