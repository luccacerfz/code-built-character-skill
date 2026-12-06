# 12 · Polish rounds: what to change, and in what order

A first build that passes every gate is a block-out, not a finished character. In the Witch Doctor study (`09`) and on a
later character built with the kit, the look came from rounds: each one changed one kind of thing and was gated, and
the rounds that were scored were judged by a critic who had not read the notes (`08`). This file is the playbook for
those rounds, in the order that worked. The **benchmark** below is a finished character you hold yours to: in this repository, the
Witch Doctor.

## The order

| Round | Change | Looks like when it is done | Rubric rows it moves |
|---|---|---|---|
| 1 | **Masses and pose.** Outline, proportions, the stance. Every gate green. | The silhouette matches the reference's at thumbnail size. | `silhouette_proportions`, `part_shapes` |
| 2 | **Form.** Thickness, bevels and sub-forms on every part. | Nothing is paper-thin from the side; every area has several small readable shapes. | `part_shapes` |
| 3 | **Paint by mass.** One light-to-shadow ramp per mass, not per piece. | A sleeve, a leg or a staff reads as one object with one light. | `painted_texture` |
| 4 | **Marks.** Cracks, holes, wear, stitches, emblems. Palette corrected from pixel samples. | Close up, no surface is a flat colour. | `painted_texture`, `palette` |
| 5 | **Face and hands.** The two places a viewer looks first. | The face has a brow, a lid line, an iris, a mouth with a shape; hands have chunky fingers and nails. | `part_shapes` |
| 6 | **Light and glow.** Emissive ramps, rim light, bevel highlights. | Glowing parts read as light, not as pastel paint. | `material_light_presentation` |

Do not skip ahead. A round that paints cracks on a shape that is still wrong gains nothing (`10`).

Animation has its own pass at the end of every round: look at four frames of each clip side by side (a contact sheet)
before you trust the numbers. See "Animation" below.

## Round 2 in detail: form is what the eye reads as "detail"

On a later character built with the kit, the first independent critic scored the first build 5.0 and then **measured
the Witch Doctor with the same tools**. The colour statistics of the two were the same (hue spread of the skin 2.0°
against 3.2°, of the bone 1.9° against 2.5°). So the gap was not colour variation. It was form:

1. **Thickness and bevel.** Every part of the better character had a rounded edge of about 1 to 2 % of the body's
   height: cloth hems, strap bands, the ends of bones. The weaker one had armour plates, skirts and trim at 0.3 to
   1 %, which is paper-thin and shows from the side. Fix: raise `flatten` on swept tubes (`tube`, `02`), raise `thick`
   on cloth slabs (`sheet` in `chars/wd_model.py`), and end a tube at a small radius (3 to 7 mm), not at a point.
2. **Sub-forms.** The better character carried many small readable parts: twisted rope, stacked straps, knuckle ends,
   a skull, stitched hems. The weaker one had one flat shape per area. Fix: add the small parts as separate solids on
   the right bone: bezels round gems, rivets, a second layer of plate under the first, a rolled hem. The Witch Doctor
   source has ready examples: `braid` (twisted rope), `leather_bands` (stacked straps) and `hem_lip` (a rolled hem) in
   `chars/wd_model.py`.
3. **Volume from every angle.** If a part reduces to a thin sheet in the side or back view, the critic will say so even
   when the reference never shows that view. Build volume.
4. **Face as a character.** A brow, an eyelid, a coloured iris, a mouth with lips. A half-lidded blank stare reads as
   "asleep".
5. **Hands.** Chunky fingers with knuckles and nails beat many tiny fingers.

Measure the benchmark too, with the same crops and the same method. A critic that only measures your work will tell
you to add colour variation that the benchmark does not have.

## Round 4 in detail: marks as accent functions

`Part(accent=fn)` takes a function of the texel positions of the part and returns two arrays in 0..1: "towards
shadow" and "towards lit". The build calls `fn(pos)` once per part with every texel of that part at once: `pos` is an
`(N, 3)` array of rest-pose positions in metres, z up, the same space as the part's vertices; the return value is a
pair of `(N,)` arrays. The paint pass adds them to the shadow and light terms of the texture and clips the sum at 1
(`04`), so keep the strengths modest. Three recipes need no hand painting.

- **Cracks in bone.** A jittered-grid (Worley) distance field: with F1 and F2 the distances to the nearest and
  second-nearest feature point, `F2 - F1` is small along cell borders. `smoothstep(0.002, 0.0004, F2 - F1)` is a
  hairline; multiply by a slow noise mask so only a third of the surface cracks; add a pale lip beside each crack for a
  chipped edge.
- **Holes and burn spots in cloth.** Dark discs of radius `r` = 6 to 14 mm where `F1 < r`, plus fine fray lines. A closed cloth slab
  cannot have real holes, so paint them; if the silhouette matters, cut notches in the hem profile instead.
- **Wear on metal.** Sparse pale flecks and a few scratches.

The kit has no ready-made functions for these marks; the sketches below are self-contained. First the grid field. Each cell of a grid of `cell`
metres holds one feature point, jittered by a hash of the integer cell (not by a random stream, so the field does not
depend on which texels are asked for). The loop over the 27 neighbouring cells keeps a running F1 and F2 and never
builds an `(N, 27, 3)` array, which would cost gigabytes on a part that covers much of a 2048 px texture.

```python
import numpy as np

def smoothstep(a, b, x):                          # as in lib/core.py: the edges may run backwards (a > b)
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)

def cell_points(ijk, seed):                       # (N, 4) in 0..1: a jittered point and a random id per integer cell
    h = ijk.astype(np.int64).astype(np.uint64)
    out = np.empty((len(h), 4))
    for k in range(4):
        x = (h[:, 0] * np.uint64(73856093)) ^ (h[:, 1] * np.uint64(19349663)) ^ (h[:, 2] * np.uint64(83492791))
        x ^= np.uint64((seed * 7919 + k * 104729) & 0xFFFFFFFF)
        for mul in (0xff51afd7ed558ccd, 0xc4ceb9fe1a85ec53):          # a 64-bit integer mix
            x ^= x >> np.uint64(33)
            x *= np.uint64(mul)
        x ^= x >> np.uint64(33)
        out[:, k] = (x >> np.uint64(11)).astype(float) / float(1 << 53)
    return out

def worley(p, cell, seed=0):                      # F1, F2 (metres) and the id of the nearest feature point
    q = p / cell
    base = np.floor(q).astype(np.int64)
    f1, f2, rid = np.full(len(p), 9.0), np.full(len(p), 9.0), np.zeros(len(p))
    for off in np.ndindex(3, 3, 3):
        c = base + np.array(off) - 1
        pts = cell_points(c, seed)
        d = np.linalg.norm(q - (c + pts[:, :3]), axis=1)
        f2 = np.minimum(f2, np.maximum(f1, d))
        rid = np.where(d < f1, pts[:, 3], rid)
        f1 = np.minimum(f1, d)
    return f1 * cell, f2 * cell, rid
```

Cracks. The slow mask is a smooth product of sines; its threshold is tuned so that roughly a third of the surface
carries cracks. A cell of 3.5 cm gives a network a bone-sized part can hold.

```python
def bone_cracks(cell=0.035, seed=1, dark=0.65, light=0.28):
    def f(p):
        f1, f2, _ = worley(p, cell, seed)
        gap = f2 - f1                                                     # about 0 on the borders between cells
        q = p / 0.10
        slow = 0.5 + 0.5 * np.sin(q[:, 0] + 1.3 * np.sin(0.7 * q[:, 2] + seed)) * np.sin(1.1 * q[:, 1] + q[:, 2] + 0.7)
        mask = smoothstep(0.54, 0.66, slow)                               # roughly a third of the surface
        line = smoothstep(0.002, 0.0004, gap) * mask                      # the hairline
        lip = smoothstep(0.008, 0.003, gap) * mask * (1 - line)           # a pale chipped edge beside it
        return line * dark, lip * light
    return f
```

Holes. In 40 % of the cells a sphere of radius 6 to 14 mm (drawn from the cell's id) is centred on the feature point,
and the part's surface shows where it cuts that sphere. A hole is therefore a disc of at most that radius, and a cell
the surface only grazes gives a small one or none. A faint dark ring just outside each disc stands for the frayed
edge.

```python
def cloth_holes(cell=0.05, seed=2, r_lo=0.006, r_hi=0.014, share=0.4, dark=0.8):
    def f(p):
        f1, _, rid = worley(p, cell, seed)
        r = np.where(rid < share, r_lo + (r_hi - r_lo) * rid / share, 0.0)   # 0 = no hole in this cell
        disc = smoothstep(r, r - 0.0015, f1) * (r > 0)
        fray = smoothstep(r + 0.004, r, f1) * (r > 0) * (1 - disc)
        return np.maximum(disc * dark, fray * 0.3 * dark), np.zeros(len(p))
    return f
```

`Part` takes one accent. To use two on one part, take the larger of each output:

```python
def combine(*fns):
    def f(p):
        out = [fn(p) for fn in fns]
        return np.maximum.reduce([o[0] for o in out]), np.maximum.reduce([o[1] for o in out])
    return f

# Part(v, f, None, "pack", mesh="Gear", group="pack", region="bone", tone="bone", accent=bone_cracks())
```

Check a recipe before building. Call it on a grid of points that follows a surface of your part (or, for a first look,
a flat square) and assert that both outputs have shape `(N,)` and lie in 0..1. On a flat 30 cm square sampled every
0.25 mm, the defaults above gave the crack hairline on about 5 % of the surface and the chipped lip on about 15 %; the
holes covered about 2 %, as 6 to 10 discs of radius 2 to 12 mm. The share that cracks varies with the part's size,
because the slow mask is about 10 cm across. A recipe that covers a large part of the surface is noise, not a mark.

Palette: sample the render and the reference with the same method (median of an eroded hue-class mask) and correct
the tone's three hex values (`TONES[tone] = (base, shadow, lit)`, `04`). A critic's by-eye colours are good to about
±15 %; a pixel sample is not.

## Animation

- **Amplitude.** Compare your idle's amplitudes with the benchmark's, channel by channel (the `c.wave(...)` lines in
  `idle()` in `chars/witchdoctor.py` list the Witch Doctor's). A first idle that moves a third less than the
  benchmark's reads as stiff. Raise the waves (squash, bob, sway, head and chest twist) before adding new keys.
- **A beat of personality.** The Witch Doctor's idle mutters a chant and raises one brow (the `pulse("jaw", ...)` and
  `pulse("brow", ...)` lines of the same function). Give every idle one or two small facial beats that do not repeat
  in the loop.
- **Stance.** A pose with the head over the belt and level shoulders reads as a doll. Lean the chest, roll the
  shoulder line, turn and tilt the head: measure the head's offset from the belt as a fraction of the height in the
  reference and match it.
- **Contact sheet.** Four frames of every clip in one image: render them with the studio's `clip` and `t` parameters
  (`06`) and tile them yourself. If frame 1 and frame 3 look the same, the clip is not acting.
- **Probes bend the animation, not the other way round** (`03`, `05`). Hair, cloth and hanging trim are not collision
  bodies: a head turn swings a lock into the shoulder. Fix by moving the lock back in the rest pose, then by reducing
  the turn.

## Log it

Every round goes into `loop.json` (`templates/loop.json`): what changed, the gate result, the scores, and what the
critic said that you disputed. Two rounds in a row that gain less than 0.3 are a plateau (`08`).
