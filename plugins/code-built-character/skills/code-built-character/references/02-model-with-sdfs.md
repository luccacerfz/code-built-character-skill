# 02 · Model with signed distance fields

Every mass is a function `f(p)` that returns a signed distance (negative inside). The kit turns `f` into a closed
triangle mesh. This gives smooth blends, exact booleans and closed meshes by construction, and costs you the
freedom of a sculpt: you describe a shape instead of pushing it.

## Primitives and blends (`lib/core.py`)

| Function | Use |
|---|---|
| `sd_sphere(p, c, r)`, `sd_ellipsoid(p, c, r, R=None)` | Heads, bellies, bulbs. `R` is an optional rotation. |
| `sd_capsule(p, a, b, ra, rb)` | Limbs, horns, stems, any tapered rod. |
| `sd_rbox` (in `chars/sprout.py`) | A rounded box, the one hard-edged primitive the example needs. Copy it. |
| `smin(a, b, k)` | Smooth union. `k` is the blend width in metres. |
| `np.minimum(a, b)` | Hard union: a real crease. |
| `sd_union(p, items, k)` | Fold a list of fields with `smin`. |

A blend width of 0.03 to 0.05 m on a 0.5 m character reads as one soft mass. Smaller reads as two masses pressed
together. Use that deliberately: a belly and a body merged, a satchel flap that stays a separate block.

## Meshing: soft or sharp

`blob(f, lo, hi, h, iters=5, sharp=False)` returns `(vertices, faces)`. `lo` and `hi` are the corners of the box to
sample; `h` is the grid step in metres.

- **Soft (`sharp=False`): naive surface nets, then `relax`.** Skin, cloth, hair, any organic mass. The relax step
  smooths and projects the vertices back onto the surface.
- **Sharp (`sharp=True`): dual contouring.** Each vertex sits where the tangent planes at its edge crossings meet, so
  a bevel edge stays a line. Same triangle count as surface nets. Use it for leather, boxes, blades, anything with a
  crease.
- **Do not use dual contouring on a block that must look carved.** It leaves a stair-step row along every diagonal
  (the Witch Doctor staff head showed it on its lip, its notch and the band edge). Mesh that part with surface nets
  and accept softer edges, or put the crease into the field itself.

## Other shapes

| Function | Use |
|---|---|
| `tube(path, radii, sides=10, n=None, cap=True, up=(0,0,1), flatten=1.0)` | A circle swept along a Catmull-Rom spline. Returns `(verts, faces, arc)`. `arc` is the arc length of every vertex: feed it to `chain_weights`. `flatten < 1` makes a leaf or a ribbon. |
| `lathe(profile, sides, c, R, wobble)` | A profile revolved: bottles, cups, rings. |
| `ellipsoid(c, r, nu, nv, R)` | A cheap UV ellipsoid for hands and small balls. |
| `superbox`, `disc`, `rock` | Rounded boxes, annuli, lumpy stones. |
| `merge(*chunks)` | Join mesh chunks. |

Tubes are the right tool for anything long and thin that bends: limbs, leaves, rope, tails, hair locks. They carry
their own parameter, so skin weights along them are exact (see `03-rig-and-animation.md`).

## Choosing the grid step `h`

Pick `h` from the smallest feature that must read at the render distance, then check the triangle count. These
numbers come from a 1.5 m character, LOD0 (mesh time and peak memory are for the meshing alone, in numpy):

| Part | `h` used | Triangles | at h/1.5 | at h/2 |
|---|---|---|---|---|
| Head (head, nose, chin, brow) | 4.2–6.0 mm | 22,804 | 51,540 (0.7 s, 34 MB) | 91,848 (1.4 s, 80 MB) |
| Body (torso, hands, feet) | 5.6–9.5 mm | 44,832 | 101,308 (1.8 s, 75 MB) | 180,360 (3.3 s, 176 MB) |
| Beard | 5.4 mm | 16,096 | 36,404 (0.7 s, 116 MB) | 64,828 (1.4 s, 273 MB) |
| Staff (shaft, head, orb, blade) | 4.3–6.8 mm | 62,516 | 140,780 (2.4 s, 151 MB) | 250,988 (4.7 s, 352 MB) |

Triangles scale with 1/h². Paint, UV, AO, probes, export and verify all grow with vertex count and were not
measured at finer `h`. The whole study stayed under about 520k LOD0 triangles on purpose; LOD1 comes from
Blender's decimate at `LOD_RATIO` (0.40 in the example).

Scale `h` with the character: the example is 0.52 m tall and uses 5.5 mm for soft masses and 3.5 mm for sharp ones.

## Parts, meshes, groups, regions, tones

A `Part` is one mass with everything the later stages need:

```python
Part(v, f, None, weights, mesh="Body", group="satchel", region="leather", tone="satchel")
```

| Field | Meaning |
|---|---|
| `mesh` | The Blender object it is merged into. Split by texture budget: the example puts the eyes in `Eyes` (128 px) and the rest in `Body` (1024 px). |
| `group` | Collision group name used by the probes (`03`). Name groups after what must not touch. |
| `region` | Material family (a key of `core.REGIONS`). Drives roughness, metalness and the paint's crease depth. |
| `tone` | A key of `core.TONES` (base, shadow, lit) and `core.CREASE` (the crease colour). Declare both in your character file. |
| weights | A bone name (rigid) or a dict `{bone: array}` from `chain_weights`. |
| `accent`, `ramp` | Optional per-texel strokes and a single ramp across a mass. See `04`. |

Rules of thumb:

- **One tone per material mass**, not per object: a boot and a satchel share nothing, a hand and a face share skin.
- **Declare creases as colours, not as black.** A crease is a darker, more saturated version of the shadow colour.
- **Keep every closed solid closed.** The build reports open and non-manifold edges per mesh; `CLOSED_MESHES` lists the
  meshes that must have zero.
- **Orient outward.** A mesh built from a field has the right winding. A mesh you build in a local frame and then
  carry into place with a mirroring matrix (`det(R) < 0`) has every face flipped, so it renders see-through with
  back-face culling and gets inverted normals in the paint. Reverse each face's vertex order after such a
  transform, or call `orient_outward(verts, faces)` on a closed result (`tube` does it for its caps). The
  signed-volume gate in the build catches the cases you forget.

## Procedure for a new mass

1. Write `sdf(p)` as a union of primitives at the target size.
2. `blob(sdf, lo, hi, h)` with a box a few cells larger than the shape.
3. Build once with `QUICK=1 ./build.sh <id>`, look at the clay view in the studio page, compare with the reference
   plate at the same camera.
4. Adjust until the silhouette and the big breaks match, *then* add the secondary shapes (knobs, notches, hems).
5. Never add secondary detail to a mass whose silhouette a critic has not accepted.
