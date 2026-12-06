# 07 · Render in Unity (URP)

The Unity stage answers a different question than three.js does: *how does this character look in an engine, under a
real shader, with real shadows?* The kit builds a Unity 6 project that contains no content of its own. A script
imports the FBX and the textures, builds a render pipeline, lights a sweep, renders stills and quits.

```bash
./build.sh sprout           # the FBX and textures must exist in out/sprout
./unity.sh sprout           # opens the editor, renders, writes review/unity/*.png and unity/report.txt
UNITY=/Applications/Unity/Hub/Editor/6000.x.y/Unity.app ./unity.sh sprout     # pick an editor
```

Requirements: Unity 6 (6000.x) with the Universal Render Pipeline (the project's `Packages/manifest.json` asks for
URP 17.4.0), a signed-in licence, and several minutes on the first run while the project imports. The launcher opens the
editor window instead of using `-batchmode`: on the author's machine batch mode found no licence, while the same
sign-in worked in the window. If yours has one, you can add `-batchmode` (not `-nographics`: the renders need a GPU).
Follow progress in `unity/unity.log`; the run ends when `unity/report.txt` says
`DONE` or `FAILED`.

## What the script does (`unity/Assets/Editor/CharacterStudio.cs`)

1. Sets linear colour space and disables async shader compilation (never photograph a placeholder shader).
2. Reads `out/<id>/*.json`, the build's manifest: character name, `height_m`, and which maps every material really has.
3. Builds a URP asset and renderer, a post-processing profile (Neutral tone mapping, post-exposure +0.12, contrast 8,
   saturation 2), and an SSAO renderer feature, added by reflection so the script compiles on any URP 17.x.
4. Imports the FBX and the textures, creates materials with `Study/Figurine`, a floor with `Study/Floor`, and a set
   with `Study/Set` (a sweep).
5. Lights the scene with a key directional light and a faint rim, and renders each view with
   `RenderPipeline.SubmitRenderRequest` into a render texture twice the output size, then reduces it.
6. Writes `review/unity/ref.png` (a 3/4 front and a 3/4 back side by side, 1600 × 900), `front.png` and `back.png`
   (3/4 views), `face.png` (about 1000 px), `turnaround.png` (true front, side and back in a row, 2100 × 900: the one to
   hold against a turnaround reference) and `unity/report.txt`. If the file `unity/debug.flag` exists, three diagnostic stills are added
   (`dbg_paint`, `dbg_noterm`, `dbg_noao`) to tell paint problems from light problems.

Distances in metres (AO radius, soft-shadow discs) are scaled by `height / 1.5`, as in three.js.

## The shaders

| Shader | Purpose |
|---|---|
| `Study/Figurine` | Wrapped diffuse, a terminator that warms where light turns to shade, rim light, per-region gloss from the region map, and a **20-tap soft area shadow** |
| `Study/Floor` | Invisible except for the key light's shadow; a **32-tap** soft contact shadow over a disc (`_ShadowRadius`), or a round blob |
| `Study/Set` | The sweep behind the figure |

### The area shadow

A single shadow-map tap gives a hard edge that falls across a small figure as blotches: light and dark patches on an
arm, exactly where the surface faces the light at a grazing angle. The fix in the study:

- `AreaShadow` in the figurine shader averages **20 taps** on a golden-angle spiral in the plane tangent to the
  surface, radius `_ShadowRadius`. On a 1.5 m figure that is a 24 mm disc; the script scales it with `height / 1.5`.
- The floor does the same with 32 taps on a **9 cm** disc, so the shadow under the feet is a soft contact shade.

It is a stand-in for a softbox. It costs 20 shadow lookups per pixel, which is fine for stills and for a hero
character, not for a crowd.

## Colour grade and a warning about maps

The study measured colour on the Unity render with the same 11 × 11 px window as three.js. Before the grade
(post-exposure 0, contrast 9, saturation −9) the average ΔE to the reference band was **13.8**; after
(+0.22, 3, 6) it was **9.3**. Skin and trousers were still too dark in Unity and gold was washed out in three.js. The
kit ships a milder grade (+0.12, 8, 2): tune it against pixel samples of your own character, not by eye.

**Never read emissive maps from a folder listing.** The study had a red blotch on a belt skull and an orange stripe
on a bottle cork, visible only in Unity. Cause: `work/<id>/textures` still held `*_emissive.png` from an earlier
version of the model, and the Unity script imported everything in the folder. The script now enables an emissive map
only for materials whose manifest entry lists one. The build script should also empty the texture folder before
baking.

## Checks specific to this stage

1. `unity/report.txt` ends in `DONE`. Anything else is a failure; read the exception it recorded.
2. Open `review/unity/ref.png` next to `review/studio/*.png` of the same view. Form should agree; colour and
   shadow will differ because the shader and the grade differ.
3. Sample pixels on three or four surfaces and compare with three.js. A surface more than ΔE 10 off in Unity but fine in
   three.js is a grade or shader problem; one off in both is a paint problem.
4. Look at the face and hands at 100 %. Lids and knuckles are where a missing region or a flipped normal shows first.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Unity asks "which version?" and waits | `unity/ProjectSettings/ProjectVersion.txt` is missing or wrong. `unity.sh` writes it from the editor folder name. |
| The run never writes a report | The first import can take 5 to 10 minutes. Check `unity/unity.log` for the last line. If the editor sits at 0 % CPU with an empty `unity/Library`, it is waiting on a dialog: close that Unity instance, delete `unity/Library` and `unity/Temp`, and run `./unity.sh` again. |
| `error CS0246 … 'GUID'` in `com.unity.shadergraph` in the log | Seen once on the first import, from a package compiled before the project's assemblies. Harmless if `unity/report.txt` ends in `DONE`. |
| `Invalid version provided … got H` in the log | A bad `ProjectVersion.txt` from an older launcher. Delete it and run `./unity.sh` again. |
| Black figure | Back faces: the shader is two-sided and hides an inside-out mesh. Run `node tools/solids.mjs` on the GLB. |
| Soft shadow too blurry on a tiny figure | `_ShadowRadius` is not scaled; check `height_m` in the manifest. |
| Blotches of colour that three.js does not show | Stale emissive maps (above). |
| `Library/` appears in git status | It should be ignored. See the repository's `.gitignore`. |

## What this stage does not do

The three shaders in `unity/Assets/Shaders` (`Study/Figurine`, `Study/Floor`, `Study/Sweep`) are the ones the study used,
and the lighting, area shadows and SSAO above are the whole set. Not included: any effect rendering (LOD1 and the
effect meshes are switched off for the stills, so dust, rings and bolts do not appear), subsurface scattering, a hair
or eye shader, normal maps, additional lights, and animation (every still is the first frame of `idle`). If you need a
shader for those, write it next to these and register it in `CharacterStudio.cs`.
