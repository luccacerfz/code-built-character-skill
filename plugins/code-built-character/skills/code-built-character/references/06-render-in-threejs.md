# 06 · Render in three.js

The studio page (`kit/web/studio.html`, `studio.js`) shows a built character like a collectible-figurine product
plate: a grey sweep, a long lens a little above eye level, a soft key, a faint rim, matte painted surfaces, ambient
occlusion, no bloom. It is where a critic looks, so it must be honest: it should show what the build made, not
disguise it.

```bash
node tools/serve.mjs                     # PORT=8100 by default
open "http://localhost:8100/web/studio.html?id=sprout&view=ref"
```

Query parameters: `id`, `view` (`front`, `side` and `back` are true 0°, 90° and 180° turns, to hold against a
front / side / back reference plate; `turn` puts the three side by side like a turnaround sheet; `ref` is a 3/4 front
and a 3/4 back; `three` is one 3/4; `face`; or a close view from the character's own `VIEW`), `clay=1`, `ao=0`, `tone=neutral|agx|aces`, `clip`, `t`, `play=1`, `spin=1`.
`window.studio` drives it from outside (`set`, `save(name)`, `record`); `studio.save("name")` writes
`review/studio/name.png` through the local server (it accepts PNGs only, to that folder only).

## The rig of the shot

| Element | Setting | Why |
|---|---|---|
| Camera | Perspective, **18°** field of view | A long lens reads as a product photograph and flattens perspective distortion on a small figure |
| Background | Radial grey gradient on a canvas texture | The same family of framing as the plates a figurine is judged on |
| Ambient | `RoomEnvironment` through PMREM, `environmentIntensity` **0.42** | Soft fill without a HDR file |
| Key | `DirectionalLight` `#fff0dc`, intensity **2.35**, PCF shadows, radius 7, 2048 map | The form light |
| Rim | `DirectionalLight` `#cddcff`, **1.5**, behind | A faint separation from the sweep |
| Hemisphere | `#e6ebf5` / `#8d6f5e`, **0.85** | Sky and ground bounce |
| Ambient occlusion | `GTAOPass`, radius 0.16, 24 samples | Seats one piece against another |
| Tone mapping | **Neutral** | See below |
| Grade | `HueSaturationShader`, saturation −0.08 | A small pull-down: AO and the environment push chroma up |
| Supersampling | Render 2× and reduce | Clean edges without MSAA artefacts on the AO |
| Contact | A `ShadowMaterial` plane plus a radial blob | Feet on the ground |

Every distance in that table was tuned on a **1.5 m** figure. The page scales the AO radius and thickness and the
shadow normal bias by `height / 1.5`, taken from the manifest. A 0.52 m figure rendered with unscaled settings has an AO
radius larger than its torso and looks smudged.

## The surface: matte vinyl with a region switch

`figurine(material, shine)` patches a `MeshStandardMaterial` in `onBeforeCompile`:

- roughness 0.8 and metalness 0 by default, overridden per **region** from the baked `_REGION` vertex attribute
  (`metal` 0.45 rough / 0.72 metal, `eyes` 0.22, `glass` and `liquid` 0.14, `skin` and `hair` 0.7, `feather` 0.55);
- a faint view-dependent rim light (`rimPower` 3.2, `rimGain` 0.16) added before `opaque_fragment`, to separate the
  silhouette from the sweep.

The clay view swaps every material for one grey: it is how you compare *form* with a sculpt or a clay render in the
reference, free of paint.

## Tone mapping: compare, do not assume

The page has a selector. In the study, AgX washed out the saturated blue and red, and Neutral kept them, so Neutral
is the default. This is a statement about that palette. If yours is desaturated and warm, run the comparison again:
render the same view with each mode and read pixels.

## Measure the render, not your memory of it

A critic's colour estimate by eye was good to about ±15 %. Before you accept or reject a colour complaint:

1. Render the view with `studio.save("name")`.
2. Sample 11 × 11 px on the surface (a small window averages out noise) in the render.
3. Convert to CIELAB and compare with the reference's base–lit band (ΔE76), or just compare sRGB hex values.

The study's numbers: average ΔE 7.7 across eleven surfaces in three.js; individual surfaces ranged from 5 to 20 (gold
was washed out, rope too dark). Two critic complaints were withdrawn after the render was sampled: a shaft that "looked
too yellow" and a size target for one foot. Both were inside the reference's own range once measured.

Two practical consequences:

- Put the numbers in your round notes (`templates/loop.json` has a `note` field).
- Do not fix the paint for a complaint you have not measured.

## Close views and the face

`VIEW = dict(close={name: dict(at=[x, y], span=, pitch=, turn=)})` in a character module adds a close view framed on a
fraction of the figure's box. `face` exists by default. Close views are where secondary shapes are judged, and where
a face stops reading if its eyes lack an aperture and a lid.

## Play mode and recording

`play=1` plays the real clips with the viewer's `Animator`, under the same light, with the camera framed once over
every clip so it never pumps. `studio.record(w, h, fps, reel)` writes frames of a showreel. It uses
`canvas.toDataURL`, not `toBlob`: a background tab delays `toBlob` by up to a second per frame, and the browser pane
of an app usually counts as a background tab when it is hidden.

## Common mistakes

| Symptom | Cause |
|---|---|
| The model looks see-through | An inside-out part (see `05`); back-face culling shows the far wall from inside |
| Colours look washed | Wrong tone mapping, or double-applied saturation. Check `tone` and the grade |
| AO halo around the figure | AO radius not scaled with `height / 1.5` |
| Shadow acne on a small figure | Shadow `normalBias` not scaled |
| Nothing moves in `play=1` | The page is hidden: the browser does not run animation frames for a hidden tab |
| A clip stutters between two others | The animator transition rules (`web/animator.js`) are not met; see check 12 in `05` |

## What this studio does not do

It is a product-plate studio, not a full renderer. The rig above is everything it has: one key light with PCF shadows,
a rim, a hemisphere light, an environment, GTAO, a contact shadow and the region-driven matte material. There is no
bloom or depth of field, no subsurface scattering for skin, no special hair or eye shader, no normal maps (the shapes
and the paint carry the form), no baked light, and effects are cards that only appear in play mode. The study also had a
separate night-scene viewer with one roughness value; it is not shipped, because the studio page is the viewer the critic
uses.
