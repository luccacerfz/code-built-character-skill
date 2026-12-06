# Build the Witch Doctor in Blender

A 3D miniature inspired by the Witch Doctor from *Warcraft Rumble*. This kit builds the model, paints its textures and animates it entirely in code.

| three.js | Unity 6 URP |
|:---:|:---:|
| ![Witch Doctor holding his staff, front and back three-quarter views in three.js](docs/images/witchdoctor-three.jpg) | ![Painted Witch Doctor rendered in Unity](docs/images/witchdoctor-unity.jpg) |

![Witch Doctor animation reel showing the staff, spells and poses from round four](docs/video/witchdoctor-animations.webp)

[Download the animation reel from round 4 (MP4, 23 seconds, 720p)](https://github.com/luccacerfz/code-built-character-skill/raw/refs/heads/main/docs/video/witchdoctor_animacoes_rodada4.mp4)

| Front, side and back | Face and staff detail | Clay render |
|:---:|:---:|:---:|
| ![Witch Doctor silhouette from three angles](docs/images/witchdoctor-turnaround.jpg) | ![Close view of the crest, beard and carved staff](docs/images/witchdoctor-face.jpg) | ![Unpainted model showing the sculpted forms](docs/images/witchdoctor-clay.jpg) |

## Build and view the model

Install **Blender 4.4 or newer, including Blender 5.x** and **Node.js 18 or newer**. The kit uses Blender’s bundled Rigify add-on and exporters and has been tested on 4.5.12 LTS and 5.2.2 LTS.
Run these commands from a clone of this repository. Set `BLENDER` to the path of the Blender executable if the script cannot find it.

```bash
cd plugins/code-built-character/skills/code-built-character/kit
npm ci
./build.sh
node tools/serve.mjs
```

The build ends with `all checks passed`. Open the [three.js studio](http://localhost:8100/) and select **Play clips** to see the eight animations, including the spirit-skull attack and the healing totem. Select **Turnaround** to inspect the silhouette or **Clay** to see the geometry under the paint.

| Build output (relative to `kit/`) | What to open |
|---|---|
| `work/witchdoctor/witchdoctor.blend` | Rigged character and animation in Blender |
| `web/assets/witchdoctor.glb` | Animated model used by the three.js studio |
| `out/witchdoctor/WITCHDOCTOR.fbx` | Export for Unity, alongside its manifest and textures |

To render the Unity images on macOS, run `./unity.sh` from the kit after building. It uses a Unity 6 editor and writes the stills to `review/unity/`.

## How the character is assembled

1. **Block out the silhouette.** Start with `H`, the height from the soles to the tip of the crest. The skull width, beard length and poncho width are fractions of that height. Follow `parts()` from the torso to the hands, back bundle and staff. [Model and proportions](plugins/code-built-character/skills/code-built-character/kit/chars/wd_model.py)
2. **Rig the model and pose the clips.** The staff follows the right hand. The ears, beard and hanging charms each have a spring so they settle after the body stops. Open `attack()` to see the wind-up, the strike and the recovery. [Rig settings and animation](plugins/code-built-character/skills/code-built-character/kit/chars/witchdoctor.py)
3. **Add the spell effects.** The attack launches a spirit skull from the staff. The ability clip throws a potion and raises a healing totem. Each clip schedules its effects with `c.cue(...)`. [Effect geometry and motion](plugins/code-built-character/skills/code-built-character/kit/chars/wd_fx.py)
4. **Paint and verify.** The build bakes colour and ambient occlusion into textures, exports the rig, and checks the exported motion against Blender. When editing a clip, `FAST=attack ./build.sh` runs its animation probes. Run `./build.sh` again to export the result. [Export checks](plugins/code-built-character/skills/code-built-character/references/05-verify-gates.md)

The [illustrated walkthrough](plugins/code-built-character/skills/code-built-character/references/11-witch-doctor-step-by-step.md) follows each stage down to the Python functions. The [build notes](plugins/code-built-character/skills/code-built-character/references/09-case-study-witch-doctor.md) explain how to diagnose an inside-out staff head and stale emissive textures.

## Use with Claude Code

```bash
claude plugin marketplace add luccacerfz/code-built-character-skill
claude plugin install code-built-character@code-built-character-skill
```

Copy the installed skill's `kit/` folder into your project before editing it. Plugin updates replace the installed copy.

The repository code is licensed under the [MIT License](LICENSE). [Software credits](CREDITS.md)
