# 01 · Study a reference

Goal: leave this stage with numbers, not impressions. Every later stage (shapes, paint, light) is judged against
what you wrote down here.

## What to bring: the reference set

The method is only as good as what you measure it against, and a single picture hides two thirds of the character.
Ask for a **reference set** before you model anything.

| View | Why it matters | What you read from it |
|---|---|---|
| **Front** | Widths and left-right placement | Shoulder, head and hand width; where props sit; symmetry |
| **Side** | Depths, and the whole profile | Belly and back curve, how far the head leans, how far a prop sticks out, thickness of limbs |
| **Back** | Everything the front hides | Capes, packs, hair, tails, the back of the head |
| **3/4 view, in colour, in light** | Colour and value in context | Base, shadow and lit colours; where the light falls |
| **Close crops** (face, hands, one prop) | Secondary detail | Eye shape, fingers, knots, stitching |
| **A clay or neutral-light view** (if one exists) | Form without paint | Whether a bump is geometry or painted |

The best front / side / back set is a **turnaround**: three views of the same pose at the same scale, drawn or
rendered with the same lens, feet on one line. If you have it, the three share one height `H` in pixels, which is what
lets you turn pixels into ratios.

**If the user gives you only some of these, say what is missing and what you will do about it.** In the order of
preference: ask for the missing view; use another image that shows it; or state in `reference.md` that the view is
invented. An invented side or back is a legitimate choice, but write it down, because the critic cannot score what it
cannot compare. The Witch Doctor study had in-game, posed, concept and clay images but no clean turnaround, so its back and
depth were partly inferred, and the first critic did not see the clay sculpt at all (`08`, `09`).

How the studio helps: `view=front`, `side` and `back` render true 0°, 90° and 180° turns on the same 18° lens, and
`view=turn` puts the three side by side like a turnaround sheet. Unity writes the same sheet to
`review/unity/turnaround.png`. Hold them next to the plates at the same height and compare outlines.

**When you are the agent:** ask the user for these images in the conversation (attach or link) before building. Put
copies the user supplies in a study folder that is not committed (`studies/<id>/ref/`, already in the repo's
`.gitignore`), and record which view each file is and how it was measured.

## What you may do with a reference

A reference is something you study, not something you copy. These rules held in the Witch Doctor study and should
hold in yours.

- **Observe, do not extract.** Look at the page in a browser. Do not download the images, trace over them, project
  them onto geometry, run them through an image-to-3D tool, or upload them anywhere.
- **Respect the artist's terms.** If the page carries a NoAI tag or a licence that forbids derivative use, your
  study stays private. Do not publish the replica, its proportions table, its colour table or its renders.
- **Publish the technique, not the replica.** The method in this skill is publishable. A model built to match one
  artist's design is not, even when it is hand-built. When you want to ship a character, design an original one
  with the same method (the kit's `Sprout` is one). This repository's own Witch Doctor is the author's exception: a
  fan study published as a worked example, with the credits and the NoAI tag stated in `CREDITS.md` and an honest
  account of how the artwork was looked at. The risks are real (a rights holder can ask for it to come down, and a
  published copy is forked and cached), so do not read it as permission.
- **Credit what you studied.** Name the artists and the source in your own notes and in `CREDITS.md` when a
  public repo mentions the study.
- **Keep the study folder out of version control.** Put the reference notes, scores and renders of a study in a
  folder that your `.gitignore` excludes.

## Which image governs what

A reference page usually has several images. Decide which one wins for each question before you build, and write
it down; otherwise two images will pull the model in two directions.

| Question | Usually governed by |
|---|---|
| Outline, big masses, costume intent | Concept art, or the clay / high-poly view |
| Proportions as the player sees them | The in-game or posed render |
| Colour in light | The in-game render (concept paintings often differ in saturation) |
| Side and back of the character | The turnaround plates; if there are none, say so and design them yourself |
| Secondary detail (knots, stitching, notches) | The closest crop of the sculpt |
| Motion, timing, poses | The animation reel, if there is one |

When images disagree, record which one you follow and why.

## What to observe

Fill `templates/observation-checklist.md`. It has these sections:

1. **Silhouette.** Front, side and back outlines. Count the big masses (5 to 9 is typical for a miniature). Name
   the three that make the shape readable at thumbnail size.
2. **Proportions.** Define `H` as sole to the highest point. Measure every major part as a ratio of `H`:
   head width, hand size, the longest prop, the widest cloth edge. Read widths from the front and back plates and
   depths from the side plate. Use projected pixels on the plate, then divide.
   Write the tolerance you will accept (for example ±0.02 H).
3. **Colour.** For each surface, three sRGB values: base, shadow, lit. These are estimates by eye, good to about
   ±15 %. Mark them as such, and plan to verify them against pixel samples of your own render (see
   `06-render-in-threejs.md`).
4. **Material.** For each surface, a family from the kit's region table (`skin`, `nail`, `hair`, `bone`, `wood`,
   `leather`, `cloth`, `rope`, `feather`, `metal`, `glass`, `liquid`, `eyes`, `mouth`, `stone`). It sets default
   roughness and metalness in the studio.
5. **Light.** Direction of the key, temperature, how soft the shadow edge is, whether there is a rim.
6. **Shape language.** Rounded or faceted, symmetric or not, where the chunky parts are. Say it in words a
   critic can check: "the satchel is a hard-edged box on a soft body".
7. **Secondary detail.** A list with a priority. Details are what separate 5.5 from 6.5 in the critic's score, but
   only after the big shapes are accepted.
8. **Motion.** Per clip: the key poses, the timing, which parts overlap or trail. Name which of the twelve
   animation principles each clip must show.

## Measuring a plate

Open the plate at a known zoom and read the pixel coordinates of the extremes. A browser's JavaScript console is
enough for this if the page lets you read coordinates; otherwise work from on-screen rulers. Write:

```
H (sole to top)       NNN px
longest prop          NN px    = 0.NN H
widest cloth edge     NN px    = 0.NN H
```

Then build, render the same view from the studio page (`ref` view, 2x supersampled), and measure the same extremes
on your render with the same method. Put the two columns side by side:

| part | target (H) | ours (H) | reading |
|---|---|---|---|
| ... | ... | ... | short / long / within range |

A part within ±15 % of the target is "within range". Fix the largest deviations first; fixing a small one before a
large one wastes a round.

## Output of this stage

- `reference.md` in the character's study folder (private): the checklist filled in, the image-governs-what table,
  the proportions table, the colour table.
- A list of shapes to build, ordered by their weight in the rubric (silhouette and part shapes first).
- The rubric you will score against (`08-critic-loop.md`), copied from `templates/loop.json`.
