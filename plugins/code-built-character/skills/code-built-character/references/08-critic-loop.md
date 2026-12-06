# 08 · The critic loop

The numeric gates (`05`) tell you the character is intact. They say nothing about whether it looks like what you
meant. For that you need a score from someone who is not you, taken the same way every round, with a rule for when
to stop.

## Why an independent critic

You wrote the code, so you see what you intended. A critic that opens the reference and your renders and has no stake
in your notes sees what is there. Use a person, or a separate agent session that has not read your notes. Give it
the rubric, the reference and the stills, and nothing else.

The critic does not replace measurement. It tells you *what to look at*; you verify its claims with pixel samples and
proportion measurements (`06`) before changing anything.

## The rubric

Weights add up to 100. Score every row 0 to 10; the round's score is the weighted mean.

| Row | Weight | Looks at |
|---|---|---|
| `silhouette_proportions` | 25 | Outline from front, side and back; ratios of the big masses |
| `part_shapes` | 25 | The shape language of each part: knobs, hems, hair, hands, props |
| `palette` | 10 | Base, shadow and lit colours of each surface |
| `painted_texture` | 15 | Value structure: creases, rims, gradients, accents |
| `material_light_presentation` | 15 | Matte vs shiny, light direction, shadows, framing. Score three.js and Unity separately |
| `animation_and_integrity` | 10 | Clips: timing, overlap, no breakage; the numeric gates |

The weights say where the points are. Shapes and silhouette are half the score: do not spend a round on paint while
they are wrong.

## Stop rules

- **Target.** The score you promised the user (8.5 in the study).
- **Plateau.** Two consecutive rounds that each gain **less than 0.3** mean this method has reached its ceiling for
  this character. Stop looping. Show the user the stills and the score table and ask what they want next.
- **Honest ceiling.** A character built from code sits below a ZBrush sculpt. Say so before the loop starts.

## A round

1. **Brief.** From the previous critic's list, pick the items by weight times how fixable they are. Write the brief
   in `loop.json` (`what`).
2. **Change.** One writer per file. Do not run two Blender builds at once.
3. **Gate.** Run the full build and `node tools/verify.mjs`. Never skip it: it is the regression test for every
   other change you made.
4. **Render.** Studio stills in three.js (front 3/4, back 3/4, face, clay view, a posed frame) and, if you use Unity, the
   same views there.
5. **Measure.** `PAINTSTATS=1` for the paint, pixel samples for colours, a proportions table for shapes.
6. **Critique.** Send the critic the stills, the rubric and `templates/critic-brief.md`.
7. **Check the critique.** Re-sample every colour claim. Check every "near-black" or "see-through" claim in the
   studio render, not only in a debug sheet. Record what you accepted, what you disputed, and what the critic withdrew.
8. **Record.** Add the round to `loop.json`: what changed, the gate result, the per-row scores, the notes.
9. **Decide.** Target reached, plateau, or next round.

## What to ask the critic

`templates/critic-brief.md` has the full text. The essentials:

- Open the reference yourself. Do not rely on my description of it.
- Score each row 0 to 10 and give the weighted total.
- For every colour or proportion claim, say how you measured it. A by-eye colour is good to about ±15 %.
- List differences in order of rubric weight, each with a concrete fix and the row it would raise.
- Say which images you did **not** see; a critic that never saw the back cannot score the back.

## How the critic's input limits its score

In the study the first critic saw the in-game, posed and concept images only. It had not seen the clay sculpt or the
turntable. Its round-2 score was 5.53. After seeing the sculpt and a second posed render it re-scored the *same* build
at a higher number, and its list changed. The lesson: give the critic every plate the reference has, and note
which ones it saw next to the score.

## Disputing a claim, with numbers

Two complaints disappeared when the render was sampled:

- "The staff shaft is too yellow." Sampling the render at three points along the shaft (lit, mid, shadow) gave values
  that fell inside the reference's own base-to-lit band, and the critic withdrew the complaint.
- "The right foot is too small." The measured ratio of the far foot to the near foot, on the render, fell inside the
  range the reference plate itself shows for that pose. Withdrawn.

The pattern is the same each time: take the numbers from the render and from the plate with the same method, then
compare them as a range, not as a single target.

Two others came from the wrong image: a "near-black leg" and a "ring defect" were visible only in a raw Blender
Eevee contact sheet, not in the studio-lit frames. They were dropped from the list instead of fixed.

A critic's claim has three states: **confirmed by a measurement**, **withdrawn after one**, **not measurable** (then
treat it as a judgement and weigh it that way).

## Using agents

Agents are good at writing a script to a brief and at reviewing a render. Hard-won rules:

- **Narrow briefs.** Say which files they may touch and what they must not change. In the study a modelling agent
  once changed a character's stance without being asked.
- **One writer per file.**
- **You measure.** Do not relay an agent's claim without checking it. Several of the study's worst diagnoses came
  from a plausible-sounding claim that nobody measured.
- **Read the build log.** An agent's "build passed" is not the gate. Run `verify.mjs` yourself.

## Score table from the study (for scale)

| Round | Score | Notes |
|---|---|---|
| 1 | not scored | Shapes and paint rebuilt; animation delivered |
| 2 | 5.53 three.js / 5.38 Unity | Secondary detail added; critic saw three images only |
| 3 | 6.26 / 6.23 | Per-mass paint ramps, chunkier shapes, soft area shadows in Unity |
| 4 | 6.60 / 6.63 | Orientation fix, paint by texel masks, staff and hair. Gain 0.32 / 0.38 (> 0.3, no plateau) |
| 5 | built and gated, **not scored** | Smooth curvature paint, face, beard, hands. No render by the critic |

The gap between 6.6 and the 8.5 target was about 1.9. The study stopped at round 5 on the owner's request; the
plateau rule had not fired yet.
