# Critic brief

Send this to an independent critic: a person, or a fresh agent session that has not read your notes. Fill in the
brackets. Do not add your own opinion of the work.

---

You are reviewing a 3D character built from code against a reference. Be specific and measure what you can.

**The reference.** Open [link to the reference] yourself. Do not rely on any description of it. Note which images on
that page you looked at.

**The work.** These are renders of the current build, all under the same studio light:
[list: front, side and back (true 0°, 90°, 180°, or the `turn` sheet), 3/4 front and back, face, clay view, a posed
frame, and for Unity the same]. Compare each one with the reference's matching view.
[If a view is missing, say so. Do not hide which images the critic did not get.]

**Score** each row from 0 to 10, then give the weighted total.

| Row | Weight |
|---|---|
| silhouette_proportions | 25 |
| part_shapes | 25 |
| palette | 10 |
| painted_texture | 15 |
| material_light_presentation | 15 (score three.js and Unity separately if both are given) |
| animation_and_integrity | 10 |

**For each difference you list:**

1. Which part and which view.
2. What the reference shows, and what the render shows.
3. How you know: a measurement (pixels, ratio of the character's height `H`, a sampled colour) or an estimate by eye
   (colour estimates by eye are good to about ±15 %).
4. A concrete fix, in the same units.
5. Which rubric row it raises, and by how much you expect.

**Order** the list by rubric weight, largest first. Put the three changes that would raise the score most at the top.

**Say what you did not see.** If you never saw the back, the sculpt or the animation, say so and do not score what you
did not see.

**Do not** suggest changes that need the reference's own files. Do not suggest downloading, tracing or projecting
the reference. If the image you are judging by comes from a debug sheet and not a studio render, say so.

[Optional: the previous round's list and scores, only if you want the critic to say what improved. Remove them
otherwise: a critic that has seen the last score tends to anchor on it.]

---

When the critic answers:

- Re-measure every colour and ratio claim before you change anything.
- Record what you accepted, what you disputed (with your numbers) and what the critic withdrew.
- Add the scores and notes to `loop.json`.
