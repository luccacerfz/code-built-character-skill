# 03 · Rig and animation

The skeleton is described in plain Python (`BONES`), built as a Rigify metarig in Blender, then reduced to a game
skeleton. The animation is also plain Python: named channels, keyed into clips, turned into bone motion by one
function, baked on the Rigify controls, and checked by probes.

## Skeleton

`lib/rig.py` offers `Bone`, `chain(names, pts, parent)`, `one(name, head, parent, tail=None, up=0.1)` and
`mirrored`. Positions are metres in character space: +Z up, -Y is the front, +X is the character's left.

```python
# Excerpts from bones() in wd_model.py
b = [one("Hips", HIPS, None, up=0.05),
     Bone("Spine", SPINE, CHEST, "Hips"),
     Bone("Chest", CHEST, NECK, "Spine"),
     one("Torso", TORSO, "Chest", up=0.09)]
# Once Head and Jaw are defined, attach the crest and beard.
b += chain(["crest.01", "crest.02", "crest.03"], CREST, "Head")
b += chain(["beard.01", "beard.02", "beard.03"], BEARD, "Jaw")
```

How the build treats them:

| Bone kind | Rigify rig type | Result |
|---|---|---|
| single bone (`one`, `Bone(..., kind="single")`) | `basic.super_copy` | One control, one game bone |
| a `chain(...)` | `limbs.simple_tentacle` | FK controls along the chain |

The game skeleton copies the transforms of the `ORG-` bones, not the controls, so the exported skeleton is clean
(no IK helpers, no custom shapes). The build checks that the rig reproduces the numpy pose: the **Rigify → numpy
round trip** must be under 0.6 mm; the Witch Doctor build measured 0.002 mm.

Eyes are a special case: `eye_bones(side, center, parent)` and `eye_parts(...)` in `lib/face.py` give a hinged lid and
a looking pupil from two bones per eye.

## Skin weights

- **Rigid:** pass a bone name as the part's weight.
- **Along a tube:** `chain_weights(arc / arc[-1], joints, bone_names, blends)` returns a dict of weight arrays.
  `joints` are the parameter values where one bone hands over to the next (0.547 for a knee at 55 % along the leg);
  `blends` are the smoothstep half-widths (0.10 is a soft joint). A joint that bends sharply wants a smaller blend.
- **Limits:** the exporter keeps at most four influences per vertex and normalises. `verify.mjs` fails if it finds
  a vertex that does not sum to one.

## Pose math (`lib/rig.py`, class `Pose`)

Each bone's pose is `D = D_parent @ T(head) @ T(move) @ rot @ T(-head) @ (rest @ scale @ rest⁻¹)`. The calls you use:

| Call | Does |
|---|---|
| `p.rot(n, p=, r=, w=)` | Pitch, roll, yaw in degrees about the bone's head |
| `p.move(n, x, y, z)` | Translate in world axes |
| `p.scale_world(n, x, y, z)` | Scale on a **leaf** bone, in world axes |
| `p.set_world_rot(n, R)` | Set an absolute rotation (a foot that must stay flat) |
| `p.ik(upper, lower, target, pole, soft=0.04)` | Two-bone IK with a pole vector; the soft knee avoids a pop at full reach |
| `p.aim(n, direction)`, `p.aim_at(n, target)` | Point a bone |

**Squash and stretch** (principle 1) is a scale on a leaf bone. In `pose_frame`, the Witch Doctor scales `Torso` and `Skull`
and moves adjacent parts to match. For the head, `HEAD_KIDS` lists the jaw, brows, ears, eye controls and crest
that receive the offset `(joint position − skull position) * (skull scale − 1)`.

**Planted feet** (principle 11, solid drawing) come from two-bone IK to the rest ankle. A crouch folds the knees
instead of sinking the boots; in the air the leg runs out of reach and the foot leaves the ground on its own.

## Springs

`Spring(bones, freqs, zeta, limit=45.0, gravity=0.0, wind=(0,0,0), floor=None, radius=0.0)` makes secondary chains
(leaves, tails, hair, cloth ribbons) follow the body with lag and overshoot (principle 5: follow-through).
`simulate(sk, spring, poses, fps, loop, preroll=75)` runs the chain after the primary pose is final;
`settle_ends(sk, springs, poses, home, fps, head_s=0.2, tail_s=0.45)` eases the first 0.2 s and the last 0.45 s of a
one-shot back to the idle home pose, spring state included, so every clip starts and ends where the idle does.

The simulation is deterministic and baked, so Blender, three.js and the engine play identical motion.

## The Clip API (`lib/anim.py`)

A character declares named **channels** (`BASE`: home value of each), and `pose_frame` turns channel values into bone
motion. A clip keys channels:

```python
# Selected keys and cues from attack() in witchdoctor.py
c = Clip("attack", "Spirit skull", 1.6, BASE, DELAY)
c.k(0.39, "ease", bz=-0.090, sq=0.50, bw=-30)  # compress and twist back
c.k(0.54, bz=-0.030, sq=-0.40, bw=19)          # unwind into the throw
c.event("impact", 0.555)
c.cue("HexGlint", 0.555, at=STAFF_TOP, life=0.18, size=2.0)
c.lock(0.38, 0.82)
c.note(0.40, 0.66, 7, "the staff head draws a full arc")
```

| Method | Purpose |
|---|---|
| `k(t, mode, **channels)` | Key channels. Mode `auto` (smooth, monotone Hermite), `ease` (stops at the key), `flow`, or `[in, out]` tangents. A value can be `(value, mode)` to override per channel. |
| `wave(ch, amp, cycles, phase)` | A loop-safe sine (breathing, sway). |
| `pulse(ch, t, amp, up, hold, down)` | An additive bump with eased ramps (blinks, snaps). |
| `home(t, *chs)` | Key channels back to their home values. |
| `event`, `lock`, `cue`, `note` | Metadata: events and locks are exported to the manifest and used by the animator and the verifier. |

Durations must be whole frames at 30 fps (the constructor asserts it). Per-channel **delay** is the cheapest way to
get overlapping action (principle 5): keys land a few frames later on the channels that trail.

### The twelve principles in this vocabulary

| Principle | Where it appears on the Witch Doctor |
|---|---|
| 1 Squash and stretch | `sq` and `hsq` scale the torso and skull |
| 2 Anticipation | In `attack`, the body twists back before the staff swings |
| 3 Staging | The studio's `ref` camera and the clip notes |
| 4 Straight ahead and pose to pose | Pose to pose through `k()`, straight ahead through springs |
| 5 Follow through and overlap | `DELAY`, `Spring`, the `jelly` wobble after a landing |
| 6 Slow in and out | `ease` and `auto` modes; the eyes lead the head and settle (note 6 in `idle`) |
| 7 Arcs | Hermite curves on the channels; the staff head sweeps an arc during the throw |
| 8 Secondary action | Orbiting wisps, eye blinks and moving fingers during idle |
| 9 Timing | Clip durations and key spacing; `hit` is 0.6 s, `attack` is 1.6 s |
| 10 Exaggeration | Arms, staff and legs spread wide on each beat in `victory` |
| 11 Solid drawing | IK-planted feet and a twisted torso in the idle pose |
| 12 Appeal | In `idle`, the raised eyebrow and moving jaw suggest a muttered chant |

## Probes (`lib/probes.py`)

After every clip is baked, the build skins the meshes frame by frame and checks:

- **Collisions.** `PROBES = dict(cross=[(groupA, groupB), ...])`. Pairs of collision groups whose triangles must not
  cross, ignoring the overlaps that exist at rest (the joints). Probe what must never touch, not what overlaps by
  design: the Witch Doctor checks the staff against the face and crest, the left hand against the staff, and the beard against the poncho.
- **Floor.** The lowest vertex must stay within −5 mm of the floor (unless the character hovers: `HOVER`).
- **Planted feet.** A clip with a ground speed (`Clip(..., speed=metres_per_second)`) and a
  `PROBES["feet"] = [(bone, point, stance_fn), ...]` list measures how far a planted foot slides against the ground
  while `stance_fn` says it is down. The verifier fails above 1 mm. Not needed for in-place characters.
- **Start and end.** A one-shot must start and end on the home pose (a `hold` clip such as a death skips the end;
  a clip with `free_start` skips the start). A loop is compared with home at its start.
- **Loop seam.** A looping clip's last frame must meet its first frame.

Collisions are sampled every second frame (every fourth with `QUICK=1`). A clean clip prints `clean`; a failure
prints `CROSS` with the pair, the number of frames, the deepest penetration in mm and the worst frame. To see which
triangles cross, run only the clips you care about: `FAST=attack,hit ./build.sh` skips the paint and the export
and logs each crossing frame with the groups involved and where they meet.

## Clip checklist per character

At minimum: `idle` (loop, home pose), one locomotion or action clip, `hit`. For a game character the study used
`idle`, `run`, `attack`, `hit`, `death` (a hold clip), `deploy` (the spawn, cut short if interrupted), `ability`, and
`victory`. The viewer's animator knows these names (`web/animator.js`); other names still play, they just get no
special transition rule.
