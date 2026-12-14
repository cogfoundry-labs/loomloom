---
name: direction
description: Image Lab Pro experiment mode, stage 2a (Creative Direction). Turns one rich brief into 3 to 10 genuinely different creative directions (default 4) that serve the same product, audience and objective, specifies each one richly, and plans the variation inside each, then hands a Direction Sheet to the plan stage. Judgment only; scripts compute the matrix, the workbook and every price.
---

# direction

The planner (`skills/plan.md`) varies **within an idea**. This stage generates **the ideas worth varying**.

> Creative Direction expands the user's creative search space. It never replaces the user's starting idea.

Nothing here spends money. Your output is a **Direction Sheet** (shown to the user, then turned into `plan.json` by the plan stage).
Read `../references/plan-schema.md` for the plan shape. Run commands from the skill folder (on Windows set `PYTHONUTF8=1`: `PYTHONUTF8=1 python ...` in bash, `$env:PYTHONUTF8=1; python ...` in PowerShell).

## When this stage runs

Decided by SKILL.md (routing). In short: the user said explore, directions, concepts, campaign or ideas; or the brief is creatively
open-ended and the user chose "Explore creative directions" when asked once. If the user said "generate exactly this" or the prompt is a plain
single image, this stage does **not** run.

## Principles

1. **Your user's idea stays.** Direction 1 is their brief (every instruction kept, compressed where needed); the others are alternatives around it.
2. **Their copy is invariant** in every direction: every word they asked for, no new slogans.
3. **Richly specified, not necessarily long.** Resolve the creative decisions that matter for this brief; write N/A for the rest.
4. **Real diversity.** A direction counts only if its defining choices change the *picture* (medium, setting, composition, light, energy), not just adjectives.
5. **Say what you assumed.** Keep what the user said apart from what you inferred.

## Step A. Read the brief

If a Trend Scan ran (`trends.md`, before this stage), read `trends.json` first. Show one short table with four labels, plus a fifth when
there is a Trend Sheet:

| Label | Meaning | What you do with it |
|---|---|---|
| **Said** | facts and constraints the user stated: brand, product, audience, objective, mandatory words, aspect, "never" rules | goes into the shared opening and closing of every prompt; never varied |
| **Inferred** | your interpretation of the brief | shown on the direction cards; editable |
| **Brand assumptions** | general knowledge about the brand or audience used to make a direction appropriate, **always labelled as an assumption** | shown for accept or reject; never presented as fact |
| **Open gaps** | what the brief does not decide | stated as assumptions the user can correct |
| **Trend signals** | the Trend Sheet's opportunities (one line each: name, stage, strength, basis) and any convention worth breaking | candidate insights for Step B; never facts about the user's brand |

Collect the brief's own lists (colors, poses, framings, styles it names) as candidate values for Step D.

## Step B. Choose the directions

- **3 to 10, default 4.** Offer fewer if the brief honestly supports fewer; never pad with near-duplicates. Two only on the user's explicit request.
- **Direction 1 is the user's brief, kept faithfully.** A long brief cannot go in word for word, so apply the **coverage rule**: keep **every instruction**,
  compressed where needed, and keep **exact quotes for names, copy, numbers, proportions and "never" rules**. Direction 1 may be longer than the other
  directions (the dry run shows the prompt length against the model limit). Build a **coverage list**: the brief's named and numeric specifics (colors,
  proportions, counts, positions, ages, "never" rules) and where each one lives in the plan. Show how many are kept and say what was compressed. **Never write
  "exactly as you wrote it"** unless it is word for word.
- The other directions **contrast** with it and with each other, but they **keep every hard constraint of the brief**: its "never" rules, color foundation, crop and
  pose rules, aspect, product and copy. Contrast on **medium, setting, light, composition, energy, density and typography**, not on the rules. A night
  photograph, a flat color field or a print can all stay inside a black, white and off-white foundation with one accent.
- **Only the wildcard may relax a rule.** From 4 directions up you may add **one** wildcard: a direction that deliberately leaves one rule of the brief (for example its
  palette or setting). Mark it in the plan data (`"wildcard": true, "relaxes": ["the rule it leaves"]` on its value; `check` refuses more than one flagged value
  in the whole plan) and on its card as **"wildcard, relaxes: ... (needs your OK)"**. No other direction relaxes anything. If you are tempted to relax a rule to make a
  direction different enough, change its medium or setting instead.
- At least one direction deliberately contrasts with the user's own style (within the hard constraints).
- **Write every alternative bold and unexpected, with the product and the headline instantly clear.** Each alternative should be a picture
  this category has not shown: a surprising setting, scale, material or visual device (the product as a sundial's pointer, a bed on a
  seabed, noise drawn as ink scribbles), never a restyled version of the usual shot. Direction 1 stays the brief, literally. In a blind
  three-arm test, bold originals were kept 4 times out of 6 directions, trend-led ones once and counter-convention ones never
  (`../docs/proposal-trend-intelligence.md`, 9.7; one judge, a hint).
- **Break a convention with a bolder idea, not a quieter one.** Directions that broke a bright category look by going dark, grey, empty or
  still lost in two test rounds; if a convention is worth breaking, replace it with a different strong idea, not its absence.
- **Look traits (the distinctness check, enforced by `check`).** For every direction write six traits, in a few words each, describing the picture at
  thumbnail size: **ground** (the surface or background), **medium** (photograph, print, collage, illustration, graphic), **layout** (where the subject, camera
  and negative space sit: viewpoint, subject placement, how much empty space), **type** (headline scale and placement), **density** (how many graphic elements)
  and **palette**. Put them in the plan as `traits` on each direction value. `check` refuses a plan where **any two directions differ in fewer than three of the
  six**, or where **more than two share a palette**. A direction that only changes the ground and the color of the same poster (a cutout subject, stacked headline
  on the left, brush shape behind) fails on layout, type and density, which is exactly the failure to avoid.
- **Contrast the picture structure, not just the surface.** At most **one** direction may be "a cutout subject on a poster ground with a stacked headline". Where the
  brief allows, include at least one **full-bleed photograph with the subject in the scene** (no cutout, small or integrated type), and at least one with **large
  negative space** (a third of the frame or more) and a quiet, small headline. The space must frame a bold idea (a bed on a summit under a vast
  sky), never stand in for one: an empty, dim or muted picture is the "quieter" break that lost in testing (see the rule above). Directions
  should differ in viewpoint, subject scale, headline scale and graphic density as much as in color.
- **Each direction owns its palette.** No palette is shared by more than two directions. If the brief names accent colors, give each direction a different dominant
  one and use the others as the within-direction color lever (Step D).
- **Five feel axes (an extra guardrail, not proof):** medium or treatment, setting, energy, graphic density, typographic voice. Aim for at least 3 axes of
  difference between any two directions (2 above six directions).
- Each direction gets one line saying **which brand or audience insight it serves**, labelled **assumption** when it comes from general knowledge, or
  **trend (sources)** when it comes from the Trend Sheet.
- **With a Trend Sheet, allocate** ("alternatives" are the directions other than Direction 1; see "Trend-inspired directions" below): no relevant
  trends, none are invented; one alternative, trend-led only if the user asked for trends; two or more alternatives, at least one is an
  **original exploration**, trend-led ones are **at most half, rounded up**, and at least one is trend-led. Examples: 3 directions, 1
  trend-led and 1 original; 4, up to 2 trend-led and at least 1 original.
- Do not invent facts about a brand. Do not add logos, slogans or text beyond what the brief names.
- Above 6 directions, show a one-line-per-direction map first.
- **Record where every direction came from (with or without a Trend Sheet).** Save the user's brief word for word as `brief.txt` next to
  the plan and set `"brief_file": "brief.txt"`. Give direction 1 and every original direction `"brief_use"`: pairs
  `{"from": words copied from the brief, "prompt": the exact words of the fragment they became}` (a trend-led one may carry them too).
  `plan` and `check --plan` verify both ends; the case study shows the trail for every direction, and "not recorded" where it is missing.

## Trend-inspired directions (only with a Trend Sheet)

- Direction 1 is the user's brief: a trend never changes it.
- Two trend-led directions use **different** trends (or one uses a combination); the traits check still applies to them like any other.
- Carry the trend's `traits` into the direction's `traits` and adapt them to the brief; write the `fragment` from the trend's
  `visual_mechanism` and `adaptation` in your own concrete words, and add the trend's `avoid` to the keep-out line. **Never put the trend's
  name, a source or a campaign name in the fragment.**
- **Choose trends for the picture they give, not their grade.** The evidence grade decides what may be called a trend; which trends become
  directions is decided by the **most distinct, unexpected visual idea for this brief** (does its adaptation make an image the other
  directions cannot?). In a three-brief test the one trend-led direction picked in each brief was always the boldest, whatever its
  evidence (`docs/proposal-trend-intelligence.md`, 9.5; one judge, a hint).
- **A `restraint` trend** (quiet look) only becomes a direction when the channel rewards quiet (print, packaging, a premium shelf, a long
  read) or the user asks; for a crowded feed, prefer another trend, and if you use it say "quiet look" on its card.
- A trend never relaxes a hard constraint, and is never the reason for the wildcard.
- An original exploration **may** deliberately break a convention from the Trend Sheet ("counter-convention"): its insight line names the
  convention and its source. Optional; it needs no extra field.
- In `plan.json`, a trend-led direction value carries `"trend": {"id": "t1", "name": "..."}` and `"trend_use"`: the pairs of words taken,
  `{"from": words copied from the trend's visual_mechanism, adaptation, avoid or traits, "prompt": the exact words of the fragment they became}`.
  (Every direction's `brief_use` and the `brief_file` are described above.)
  (`plan` and `check --plan` verify both ends; the case study shows them). The plan gets a top-level
  `"research": {"trends_file": "trends.json", "provider": "...", "retrieved_at": "..."}` (metadata: they never reach a prompt). Worked example: `../references/examples/trend-direction-plan.json` with `../references/examples/trends.json`.

## Step C. Specify each direction (adaptive completeness)

For each direction resolve every item that matters for this brief and write **N/A** for the rest:

idea (one line) · subject and action · visual treatment (medium, finish, texture) · composition · color and light · relevant graphic or typographic
treatment · emotional intent · differentiation from the other directions · **keep out**

**Keep out is always required.** One sentence naming what this direction must not contain (for example "no city skyline inside the collage: the pieces are
paper, ink and texture"). Without it, directions leak into each other.

**Write concise, visual wording.** Each direction states what the picture looks like, in the fewest concrete phrases; a long list of ingredients ("hairline
grid, registration marks, measurement ticks, halftone dots...") reads as vague. A portrait brief needs no graphic system or exact typography; a campaign key
visual does. The criterion is "every relevant decision resolved", not a count.

**Coherence check.** After writing each direction, reread it for self-contradiction (a coarse halftone subject next to a sharp, detailed one; a flat
minimal field next to a layered collage; "no people" next to a subject who is a person). Fix it before moving on.

## Step D. Variation inside each direction

A direction's **defining traits are fixed**; they live in its own wording. Vary only where variation does not weaken the direction.

- Each direction needs **at least three variable levers**, one of them **composition or layout**, and **at least one lever with three or more values**.
  The composition lever's values must change where the subject, the camera and the type sit (for example centered break, diagonal flow, edge-framed, deep
  perspective), not mirror the same layout; the first test's images all had the headline stacked on the left because no direction had a layout lever.
- **Layout values belong to the direction.** Give each direction its **own** composition values, written as physical, spatial instructions (where the camera is, how big the
  subject is, where the type physically sits: "stencilled on the ground in perspective", "the shoe huge in the foreground", "headline filling the frame with the subject small
  in a lower corner"). A composition lever shared by every direction ("rising diagonal" for all) gets drowned by the shared opening and produces the same poster in each: in
  the second paid test the plan with a shared layout lever rendered three of four directions alike, while the plan with direction-specific layouts rendered five different pictures.
- If the brief names colors, add a **color lever** (the brief's own colors) inside each direction.
- Variation must be **visible at thumbnail size**: if two values of a lever would produce nearly the same picture, replace one.
- Levers come from the brief's own lists first, then a standard set: composition, movement or pose, color accent, graphic language, typography treatment,
  texture or light. Give values wording that states the visible result, with the proportions the brief uses (negative space, element counts, type scale); strong
  concrete cues are seen, mild ones are not.
- Mark where a value belongs to **one direction only** with `only_in` on the value: `{"value": "camera low in the books", "fragment": "...",
  "only_in": {"direction": ["2 Reading fort"]}}` means it is never combined with another direction. Every name in `only_in` must exist (`check` refuses
  unknown ones). Use `constraints` (`exclude`) only for pairs `only_in` cannot say.
- Keep the total workable: the plan may have more than four variable dimensions and more than 150 valid combinations here (the direction dimension multiplies
  the rest), and the batch is chosen per direction (below). The hard limits are the validity ones (`check`), not the planner's usual four.
- A single-value `aspect` is not a variable and does not count.

**Fake-diversity guard.** If two directions would compile to the same camera, pose, framing, background and hierarchy, merge them or change what defines them. The `traits` check catches the obvious cases; also ask whether the six images of one direction would still look related but not identical.

## Step E. Write `plan.json`

- Dimension `direction` first, one value per direction. Each value's `fragment` is that direction's full wording (idea, treatment, composition, light,
  graphics, typography, keep out), written as a plain description of the visible result. For Direction 1 apply the coverage rule (Step B): every instruction kept, exact quotes for names, copy, numbers and "never" rules.
- The **shared opening** goes in `prompt.text_prefix`: the Said items (brand, product, audience, objective, quality bar, "no other brand"). The **shared closing**
  goes in `prompt.text_suffix` and **lists the only allowed text** (write the copy in quotation marks, `the headline "STAY BRIGHT"`: a bare
  `headline, STAY BRIGHT. Portrait 4:5.` made the model print the sentence's full stop in 16 of 26 test images) (the user's copy, small numerals or data marks if the brief wants them) followed by
  "do not add any other words, slogans or taglines". When people, clothing or products are pictured, the closing also asks for **plain,
  unbranded clothing and shoes** (image models add logo-like marks, measured in a test run), and, unless the brief names a place, for **no
  recognisable landmarks** (a model given "an Australian city" drew the Sydney Opera House unasked in three of eight images; its image is
  commercially restricted).
- Every direction value carries its **`traits`** (six keys, Step B); `check` enforces the differences.
- **One cast for the campaign.** If the brief has a recurring subject (a person, a character, a mascot) but does not say who it is, choose one description (for a person: age range, build, hair, apparel) and put it in
  the shared opening so the campaign has one cast; state the choice under Open gaps. Vary it only if the user asks for variety.
- Flags live in the plan data: the wildcard value carries `wildcard: true` and `relaxes: [...]`, so anyone reading `plan.json` sees them.
- Then the variation dimensions (Step D) with `fragment` wording; `aspect` as a single ratio if the brief fixes one.
- `batch_by: "direction"` so the first batch is split evenly and each direction gets its own covering design. Choose the batch size with
  `plan --target max(30, 4 x directions)` (the default target is 30; it is rounded up to an equal share per direction, so 4 directions give 32); each direction needs at least 4 images.
- `intent`: pick from the intent list by what the image is for. `model_strategy`: `single`. `quality`: set it (see plan.md) so cost is predictable.
- `fixed`: record the Said items for the user's reading (the compiler uses `prompt.text_prefix`).
- `visual_checks` (at most six): the copy is spelled exactly with no other text; the product is clearly visible and plausible; the subject's anatomy; each
  direction is unmistakable from its description; graphics and type never hide the subject; the variation levers match what was asked.
- Run `check` and `plan --dry-run` as in plan.md, read the sample prompt, and read the dry run's `Why` line (the per-direction shares).

## Step F. The one confirmation

One message with: the **Said / Inferred / Brand assumptions / Open gaps** table (and **Trend signals**, with the queries that were sent, when a Trend Scan ran); the **direction cards** (name, one-line idea, the insight it serves, what makes it
different, keep out, the copy, and the one "wildcard, relaxes: ... (needs your OK)" mark if there is a wildcard; a trend-led card adds the trend's name, stage, "quiet look" when it has `restraint`,
strength, basis, **hypothesis** for a single source, and its source links; an original exploration says so, or "counter-convention"); the **traits table** (ground, medium, layout, type, density and palette per direction, from the plan's `traits`); the **Direction 1 coverage line** (how many of the brief's specifics are kept and what was compressed); for each direction **what is fixed and what varies**; the dry-run numbers (images per direction, model, size, price basis,
limits); and that **the first spend is a calibration with one image per direction**, which doubles as the check that the directions really look different.
The calibration needs no second plan: create the experiment with the full target, run `preflight --dir <experiment> --one-per direction` (it prices only the
first ticked row of each direction; the other ticked rows stay ticked), show that quote and get one approval, `run` it, look at the images (`montage --dir <experiment> --by direction` writes one labelled grid per direction; add `--blind` for
a shuffled grid with a key), fix any direction that came out alike, and only then run a plain `preflight` for the rest. When a Trend Scan ran,
let the user judge the blind grid first, then show `sheet --dir <experiment> --provenance`: every image labelled *From the brief*, *Original idea* or
*Trend-inspired* (with the trend's evidence, mechanism and dated sources), so they can see which picks came from a trend. On a fresh clone there may be no observed price yet: the
quote then says "unverified" and adds an "Indicative" range and a safe limit (from `references/price-hints.json`; a hint, not a quote). Tell the user both,
and pass that `--max-usd` to `run`: the first image then sets the real price.
Say plainly that image models follow wording loosely, so the first batch is how you find out. Ask for **one** confirmation or edits, in one turn.
Show the full lever matrix only if asked.

## What not to do

- Do not replace the user's idea, change their copy, relax a hard constraint in any direction except the one marked wildcard, or invent brand facts.
- Do not write directions that differ only in ground and color while sharing layout, type and density, or that share a palette beyond two.
- Do not claim a direction is "exactly as you wrote it" unless it is word for word.
- Do not pad to the requested count with near-duplicates.
- Do not leave a keep-out line empty.
- Do not rely on "no X" alone: a model may draw what you name. Say what the picture has instead where you can, and keep the "no X" as the last
  sentence of the direction; the `visual_checks` catch the leaks after the first images.
- Do not edit `experiment.xlsx`, put a price in the plan, or run `acknowledge-person` yourself.
- Do not make every alternative trend-led, present a trend as a fact about the user's brand, or let a trend's name reach a prompt.

## A worked example (different domain)

A complete plan is `../references/examples/direction-plan.json` (a library's summer reading poster: four directions with traits, `only_in` layouts, three
shared levers, `batch_by`, visual checks). Run `check` and `plan --dry-run` on it to see the Look table and the per-direction shares. Its shape:

| Direction | Idea | Differs on | Keep out |
|---|---|---|---|
| 1 Your brief | a flat illustration, a tall stack of books on a meadow | the baseline | no photographs |
| 2 Reading fort | a photograph inside a blanket fort, lamplight | medium (photograph), setting, light | no drawn or illustrated elements |
| 3 Adventure map | a hand-drawn treasure map, each island an open book | medium, layout (bird's-eye, empty sea), density | no photographs, no people |
| 4 Bold shapes | cut-paper shapes on one color, huge letters | density, typography, ground | no scenery, no gradients |

Every keep-out only says what the direction leaves out of itself; none removes something the brief asked for (books, the headline, the portrait format), so
none is a wildcard. Each direction varies a layout lever of its own plus the shared accent color and headline style.
