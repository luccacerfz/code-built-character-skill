# 10 · Pitfalls

A flat list. Each entry: symptom, cause, fix. Most were real, from the study or from building the example.

## Geometry

| Symptom | Cause | Fix |
|---|---|---|
| A part is see-through in three.js and black in an engine | Inside out: it was built in a mirrored local frame (`det(R) < 0`) | Reverse each face's vertex order after the transform, or `orient_outward`. Gate: signed volume per welded component |
| Stair-steps along every diagonal of a block | Dual contouring on a carved shape | Mesh it with surface nets (`sharp=False`) |
| Hard edges look rounded | Surface nets on a shape with a crease | Use `sharp=True`, or put the crease in the SDF with a hard union |
| Tiny floating shell under a tip | A disconnected island from a thin feature | Drop shells under a few dozen faces (the study had a 52-face one) |
| Mesh looks lumpy | Grid step `h` too coarse for the feature | Lower `h` only on that part; triangles scale with 1/h² |
| Open edges everywhere | Parts that overlap on purpose (bands, wraps, sleeves) | Report only; gate only meshes in `CLOSED_MESHES` |

## Rig and animation

| Symptom | Cause | Fix |
|---|---|---|
| Children shear when the body squashes | A non-leaf bone was scaled | Scale a leaf bone and move the rest by explicit offsets (`FOLLOW`) |
| An arm passes through the torso at some frame | No probe for that pair, or the pair overlaps at rest and is ignored | Add the pair, or probe hands and not arm roots |
| A foot sinks in a crouch | The leg is not IK to the ankle | `p.ik(thigh, shin, rest_ankle, pole)` and lift the target for a tuck |
| A bone spins the long way round | Quaternion sign flip between consecutive keys | Gate 6 catches it. Split a very large single-step rotation into two keys |
| A loop pops once per cycle | The first and last frames differ | `wave()` loops; keys must end where they started. Gate 7 |
| A one-shot snaps when it starts | It does not start on the idle pose | `settle_ends` and `home()` |
| A cross-fade between two clips moves a vertex too far in one frame | Two poses far apart blended too quickly | Gate 12 measures it against what the clips reach alone; soften the extreme pose or lengthen the fade |

## Paint

| Symptom | Cause | Fix |
|---|---|---|
| Four-point stars | A spike from one sharp vertex | `despike`, lower rim gain |
| Straight value step across a joint | Two parts with separate level fits | Same tone, `fit_exclude` the odd one |
| Muddy everything after adding structure | The median dropped | `PIVOT_TONE` for that tone |
| Colour differs between three.js and Unity | Tone mapping and grade differ | Compare pixel samples, not looks |
| Blotches only in the engine | Stale emissive maps | Trust the manifest. Empty the texture folder before baking |
| Rim looks like a halo | Rim gain too high for a thin ridge | `rim_part` on that group |

## Rendering

| Symptom | Cause | Fix |
|---|---|---|
| Smudged AO on a small figure | AO radius tuned for 1.5 m | Scale by `height / 1.5` |
| Harsh shadow patches on a limb | One shadow tap | A multi-tap area average |
| Colours washed | Wrong tone mapping | Compare Neutral, AgX, ACES on your palette |
| `play=1` does nothing | The page is hidden | Show the tab; hidden tabs do not run animation frames |
| Record mode is slow | `toBlob` in a background tab | Use `toDataURL` |

## Process

| Symptom | Cause | Fix |
|---|---|---|
| A round gains nothing | The big shapes are wrong and you are polishing | Work the weights: silhouette and shapes first |
| The back or the profile looks wrong to the critic and you cannot say why | The reference had no side or back plate, so depth was guessed | Ask for a turnaround; if there is none, record the view as invented and tell the critic |
| The critic and you disagree about colour | By-eye vs measured | Sample 11 × 11 px in the render |
| The same fix twice | You did not record the first | Write every round into `loop.json` |
| A wrong diagnosis | You trusted the first plausible cause | Build a negative control that reproduces it, then fix, then confirm the control is cured |
| Two Blender runs corrupt `work/` | Parallel builds | One Blender at a time per kit |
| The score does not move for two rounds | The method's ceiling | Stop. Show the user and ask |

## IP and publishing

| Symptom | Cause | Fix |
|---|---|---|
| You are about to publish a replica | The study reproduces someone's design | Publish the technique and an original example only; keep the study private. (This repo's Witch Doctor is the author's exception, not a precedent: see `CREDITS.md`) |
| The reference page says NoAI | The artist's terms | Study privately; no image-to-3D, no training, no upload |
| Personal paths and names in a public repo | Notes copied from a working folder | Grep for `/Users/`, your name and your email before the first push |
