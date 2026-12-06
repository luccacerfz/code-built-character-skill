# 04 · Paint in texel space

The texture is not painted by hand and not baked from a lighting simulation. The build computes, for every texel of
the unwrapped surface, a handful of smooth fields (occlusion, curvature, a ramp up each mass, painted accents) and
combines them into a figurine-style paint: a flat colour per surface, a soft gradient up each piece, shadow gathered
in creases, light caught on rims. There is no normal map. The shapes carry the form; the paint carries the value
structure.

Everything lives in `lib/build.py` (`rasterize`, `levels`, `vertex_curvature`, `vertex_ao`).

## Inputs, per vertex, interpolated into texels

| Field | How it is made | What it paints |
|---|---|---|
| Colour | The part's `tone` (base colour) | The flat colour |
| Shadow and light tints | `core.TONES[tone] = (base, shadow, lit)` | The hue shift towards shadow and towards light: never towards grey or black |
| Crease colour | `core.CREASE[tone]` | The deepest value in folds; darker and more saturated than the shadow |
| Ambient occlusion | 36 rays per vertex over the hemisphere, reach 0.20 m, an even spiral, lightly smoothed | Broad contact shadow between masses |
| Short occlusion | The same rays read at 3 cm (`SHORT_REACH`) | Gaps and folds only |
| Curvature field | Mean curvature smoothed at ~6 mm minus the same at ~1.8 cm, then `smoothstep` | Rims that catch light (convex) and folds that hold shadow (concave) |
| Ramp (`grad`) | A fraction up each piece or, with `Part.ramp`, one ramp over a whole mass | The gradient from shadow side to lit side |
| Accents | `Part.accent(points) → (towards shadow, towards lit)` | Painted strokes: a knuckle, a fingertip, the crease under an eye |
| Glow | Per-vertex 0 to 1 | The emissive map |

## Why a smooth field and not edge angles

The obvious way to find creases is the dihedral angle between neighbouring triangles. It only fires where the
geometry has a hard edge. Skin, leather and nails built from tubes and soft SDFs have almost none:

| Region (Witch Doctor study) | Edges | Concave > 26° | Per thousand |
|---|---|---|---|
| Skin | 170,472 | 1,310 | 7.7 |
| Nail | 7,920 | 0 | 0.0 |
| Leather | 21,132 | 0 | 0.0 |
| Wood (staff) | 102,966 | 1,879 | 18.2 |

With dihedral masks, skin creases came out **1.8 %** darker than their surroundings in L*. With the curvature field
they came out **16.8 %** darker, on the same mesh. The field answered on a soft cheek and a finger; the dihedral mask
answered only on a block. Dihedral masks also draw sawtooth halos on organic meshes, which is why the kit keeps only
the field. `edge_masks` and `dihedral_report` stay in `lib/build.py` so you can count concave edges per region and
see for yourself whether a mesh has anything for a dihedral mask to paint.

Constants worth knowing (all in `lib/build.py`): `CURV_NEAR = 0.006`, `CURV_AROUND = 0.018` metres;
`CAV_LO/HI = 12/55` and `CVX_LO/HI = 22/85` in 1/m for where a fold starts to hold shadow and a rim starts to catch
light. They were tuned on a 1.5 m character; scale them with your character's height.

## No stars, no specks

Interpolating a single sharp vertex over its triangles paints a four-point star in the texels. Two defences are built
in, and you should keep them when you change the paint:

- `despike(x, nb, times, over)` clips every vertex to within `over` of the mean of its neighbours (0.33 for curvature,
  0.04 for AO), then relaxes. Single-vertex spikes go; plateaus and ridges that run over several vertices stay.
- Texels that a sliver triangle only touches are painted from the nearest triangle (`rim_buf`), and island borders grow
  ten texels past the seams by averaging colour, while region and owner ids grow by **copying** (never averaging).
  Without this, a tiny island is filled from whatever lies next to it and shows as a dark speck on a pale edge.

## Tone triples and `levels()`

Gradients and masks decide *where* the dark and the light go. `levels()` decides *how dark and how light*: for every
tone, the 5th percentile of lightness is mapped to the L* of that tone's shadow colour and the 95th to the L* of its lit
colour, piecewise-linearly through the median, hue kept. A plane never ends up paler than the lit colour; a fold
never ends up darker than the shadow colour.

The median is pinned to the plain paint (the same paint without crease, occlusion and rim terms), shifted by
`PIVOT_SHIFT = -2.2` L*. The structure therefore adds value *spread*; it never makes the mean darker. When the paint
looks muddy after you add structure, this is the first place to look.

## Per-material calibration

Skin has few and soft creases; bone, rope and wood are already dark. The kit calibrates three tables per region
(`lib/build.py`). The values are starting points measured on the study's character:

| Region | `CREASE_GAIN` (how wide) | `CREASE_DEPTH` (how deep) | `RIM_GAIN` |
|---|---|---|---|
| skin | 3.0 | 1.0 | 0.85 |
| nail | 2.0 | 0.85 | 1.0 |
| bone | 0.75 | 1.4 | 1.0 |
| wood | 0.80 | 0.38 | 0.75 |
| leather | 1.5 | 1.2 | 1.0 |
| cloth | 1.4 | 1.0 | 1.0 |
| rope | 0.90 | 0.8 | 1.0 |
| hair | 0.95 | 0.68 | 0.4 |
| metal | 1.5 | 1.2 | 1.0 |
| feather | 2.0 | 0.3 | 1.0 |

A character can override them for single groups through a `PAINT` dict in its module:

```python
PAINT = dict(
    pivot_tone={"wood": -0.9},          # tones whose median must not fall as far as PIVOT_SHIFT
    fit_exclude={"wood": ("head",)},    # groups left out of a tone's level fit (they share the tone, not the range)
    up_part={"head": 0.5},              # compress the lit half of one group
    depth_part={"cape": 1.45},          # deeper, softer creases on one group
    rim_part={"head": 0.5},             # a thin ridge reads twice as bright as a plane: halve its rim light
    groups={"hands": ("handL", "handR")},   # named groups printed by PAINTSTATS=1
)
```

## Targets, and how to measure them

The paint is calibrated on the **albedo that ships**, not on a render:

| Target | Value |
|---|---|
| Crease darker than the mean within 2 cm, in L* | **15 to 20 %** |
| Wood crease | at most 20 % |
| Rim light, measured against the flat plane | at most **+8 %** (the rim term alone adds less than +2.5 %; the rest is the top light) |
| Median L* of a tone | not below the previous round's median |

`PAINTSTATS=1 ./build.sh <id>` prints, per region and per named group: L* p5/p50/p95, the albedo colours at p5/p50/p90/
p95, the crease contrast, the rim contrast and the rim term alone. `MASKDEBUG=1` lists the rim light per part.
Run it once per round and write the table in your notes: it is the only way to know the paint moved.

In the study the same skin went from −1.8 % to −16.8 %, cloth was already at −19 % and stayed at −18 %, and bone
moved from −11 % to −16 %. The critic's `painted_texture` row followed: 4.0 → 5.0 → 5.8 over three scored rounds.

## Painted accents: where geometry has no crease

A knuckle on a soft finger, the corner of an eye, the inside of an elbow: the surface has no concavity there, so the
field is silent. Paint them by position. `Part.accent` receives the texel positions and returns two values per texel:

```python
def finger_marks(pts):                       # nearer to the joint → darker; a pale tip
    d = np.linalg.norm(pts - KNUCKLE, axis=1)
    return np.clip(1 - d / 0.012, 0, 1) * 0.7, np.clip(1 - np.linalg.norm(pts - TIP, axis=1) / 0.01, 0, 1) * 0.3
```

Keep accents few and justified by the reference. They are the cheapest way to add the "hand-painted" feel and the
easiest way to add noise.

## Output maps

| File | Content | Use |
|---|---|---|
| `<ID>_<Mesh>_basecolor.png` | Albedo with AO and top light baked in | What the viewer shows |
| `<ID>_<Mesh>_albedo.png` | The paint without light and occlusion | A physically based pass in an engine |
| `<ID>_<Mesh>_ao.png` | Occlusion | Engine ambient occlusion input |
| `<ID>_<Mesh>_region.png` | Region id × 16 / 255 | Per-region roughness and metalness in the shaders |
| `<ID>_<Mesh>_emissive.png` | Colour × glow | Only when a part has glow; listed in the manifest |

`TEX` in the character file sets the size per mesh (1024 for the example body, 2048 in the study). `QUICK=1` caps
every map at 256 px so a rough pass is fast.

## When the paint looks wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| Four-point stars, light 1 px polylines | A single sharp vertex or a thin triangle | More `despike`, lower `h` only where needed, check `rim_buf` growth |
| Halo along an edge | Rim term too strong, or dihedral masks re-enabled | Lower `RIM_GAIN` or `rim_part` for that group |
| Blocky planar shading on a large face | The mesh has facets (dual contouring) and the field is flat across each | Mesh that part with surface nets, or add a ramp |
| A straight value step at a joint between two parts | The two parts have separate `levels()` ranges | Give them the same tone and `fit_exclude` the odd one out |
| Everything got darker after adding structure | `PIVOT_SHIFT` or `PIVOT_TONE` too low | Raise the pivot for that tone |
| Colour in Unity blotchy where three.js is clean | A stale `_emissive.png` from an earlier model | Read emissive maps from the manifest (see `07`) |
| Colour too yellow or too blue in the render | You compared with your eye | Sample the render's pixels (see `06`) |

## Sources

- Blizzard's own write-up on making a miniature names a readable silhouette, one or two big colour breaks and a
  limited palette: <https://news.blizzard.com/en-gb/article/23899627/inside-warcraft-rumble-creating-a-mini>
- A hand-painted texture guide that layers base colour, occlusion, curvature edge highlights, deep shadow and
  painted light: <https://80.lv/articles/001agt-hand-painted-texture-guide-from-vsquad/>

The first is a statement about a studio's practice; the numbers in this file are measurements from the study, not
from either article.
