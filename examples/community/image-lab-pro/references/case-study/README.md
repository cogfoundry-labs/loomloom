# Case study meta file

`python scripts/image.py case-study --dir <experiment> --out <folder> --meta <meta.json> [--force]` builds a static page from a finished experiment
(free, needs Pillow). The page's CSS and script are in [`template.html`](template.html); everything that can be derived comes from the experiment:
the images (JPEG q95, full resolution, at most 2048 px on the long side), their cost, time and size, the batches, the model, the plan's brief and the
verdicts recorded by `image.py review` (the caption under each image). You write the text that cannot be derived.

```json
{
  "slug": "woolworths-editorial-catalogue",
  "title": "Woolworths Editorial Catalogue",
  "summary": "One brief. Five creative directions. Thirty-five images from one model: what each direction gave, and what it cost.",
  "page_title": "optional: the browser title, default the title",
  "eyebrow": "optional HTML: the line above the title",
  "wordmark": "Image Lab Pro",
  "group_by": "direction",
  "prompt_file": "woolworths-editorial-catalogue.prompt.txt",
  "trigger": "use Image Lab Pro, and explore creative directions",
  "generated_on": "2026-10-10",
  "canonical_url": "https://example.github.io/<repo>/",
  "project_url": "https://github.com/cogfoundry-labs/loomloom/tree/main/examples/community/image-lab-pro",
  "groups": {
    "1 Your brief": {"name": "Your brief", "idea": "...", "gives_up": "...", "outcome": "...", "wildcard": false}
  },
  "row_tags": {"r272": "new line"},
  "batches": {"1": {"title": "Calibration", "note": "5 planned, one per direction; 3 finished."}},
  "check_labels": ["Only the allowed text, spelled exactly", "The trolley is the hero"],
  "review_note": "optional: a sentence for the method section",
  "caveats": [{"title": "The logo is the model's approximation.", "text": "..."}],
  "cover": "optional: the row shown in the header (default: a row tagged as a pick in row_tags, else the first image)",
  "takeaway": {"title": "optional: a closing line you write", "text": "one or two sentences"},
  "how": ["optional: your own three reuse steps (HTML)"]
}
```

| Field | Needed | What it does |
|---|---|---|
| `slug`, `title`, `summary` | yes | the folder's identity, the heading and the one-line summary (also the link-preview text) |
| `group_by` | no | the dimension the switcher steps through (default `direction` when the experiment has one). One group, or `null`, gives a plain gallery |
| `groups` | no | per value of `group_by`: `name`, `idea` (what the picture is), `gives_up`, `outcome` (how it turned out, in your words, from the verdicts), `wildcard` (adds the wildcard badge) |
| `prompt` or `prompt_file` | no | the exact brief shown with a Copy button (default: the plan's `brief`, which is usually a summary, so give the user's real prompt). `prompt_file` is relative to the meta file |
| `canonical_url` | no | the deploy address: makes `og:image` and the canonical link absolute, so link previews find the picture and the Share buttons use the stable URL |
| `check_labels`, `review_note` | no | short names for the plan's checks in the review panel; a sentence of your own for the method section |
| `row_tags` | no | a short tag on a thumbnail's caption (`r272 · new line`) |
| `batches` | no | a title and note per batch number; the numbers and costs come from the ledger |
| `caveats` | no | the "What to know" list: say what a reader must know before using the images |
| `cover` | no | the row id of the header picture; default a row whose `row_tags` entry says "pick", else the first image |
| `takeaway` | no | `{title, text}`: a closing section in your words. Never generated; keep claims to what the page shows (the checks are AI readings, not independent verification) |

**The page, top to bottom.** Header: title, summary, key numbers (directions, images, total cost), one line summing up the checks
of the whole run ("Across all 32 images: 5 of 6 checks passed every time; all 32 missed …"), and the cover picture, captioned "Cover ·
Creator's pick · Folk sampler (Direction 4) · r055"; clicking it opens that image full size in its own direction. Then every direction at a
glance: a card each with a picture (the creator's pick in it, else its first image), name, origin badge and idea; clicking one shows that
direction. Per direction: its idea (keep it true of every image in the direction: it describes the direction's prompt, not one layout),
badges (*From the brief*, *Original idea*, *Trend-inspired · name*: a trend inspires a direction, its sources are not proof), a "How they checked out" block (a headline that separates "how each check went" from "how many images met every check", then
one line per check with its counts), and for a trend-led direction a short trail (inspiration and evidence, the prompt words taken, what was
kept out) with the full five-step trail folded beneath it. Gallery: the picture, a status line (FAIL / UNSURE / OK and the checks
concerned), the image's options, the details line, the caption, the six-check panel folded under "Inspect the checks", the thumbnails and
filters, and a note when fewer images were generated than the direction planned (ids are workbook rows). Then caveats, the takeaway, the
reuse section (Copy prompt visible, the brief folded), and the run details, method and provenance, each with a one-line summary and its
detail folded.

**The review on the page** appears when the experiment has verdicts (`image.py review`): a panel under each picture with the verdict on every check that applies (a check recorded as `na` is not
shown, and the panel says it does not apply), a badge on each thumbnail, a filter (All / Clean / Failed a check / Doubtful), a "how they checked out" card per group and a "How the images were checked"
section that lists the checks and says who read them. If the ledger also holds a model's reading (`row["model_review"]`, from a `review --confirm` run), each panel offers it as a second reading beside the
first with the differences marked, and the method section states how often the two agree. `check_labels` gives each check a short name for the panel (default: the check's own words); `review_note` is a
sentence of your own for the method section, for example how the second reader differs. Without verdicts none of this appears and the page is the plain gallery.

**Full-size view.** Opening an image full size browses the whole run, ignoring the gallery filters: the arrows (or ← / →) run past a
direction's last image into the next direction and from the last back to the first, buttons along the top (or keys 1–9) jump to a
direction, the bar says which direction and image it is ("Direction 2 · Stitched ransom note · A", "9 / 32"), and on closing the page
shows the gallery of the direction you ended on.

**Where each direction came from.** For a Creative Direction run each direction gets a badge (`"provenance": false` in the meta file leaves them out):
*From the brief* (direction 1), *Original idea*, or *Trend-inspired · name*, and a trend-led one gets a "Trend evidence" card (stage, evidence strength, relevance, its dated sources as
links, and how it was adapted) from the Trend Sheet (the plan's `research.trends_file`, or `trends_file` in the meta file, relative to it).
A direction from the brief or an original idea gets the same kind of block: the inspiration (your brief; or the assistant's idea, approved
in the plan), the rule a wildcard relaxes, what it took from the brief (`brief_use` pairs, the brief's words marked in the full brief), what it
kept out (the fragment's keep-out clause) and the exact words sent. A `from` that is not in the brief shows "not found in the brief". The full
brief comes from the plan's `brief_file`; with it and no `prompt` in the meta file, the reuse section shows that brief too.

**A pictured person.** The builder refuses unless the plan records the user's confirmation (`consent_acknowledged`). With it, the page is for local viewing until the user also
confirms the right to publish (`publish_consent_acknowledged`, written by `acknowledge-person --publish`): no Share cluster, no link-preview tags or canonical link, `noindex`, and a
"not for publishing" note at the top. `case-study-data.json` records `"private": true`.

Rules: the page never states a verdict that is not in the ledger (an image with no review has no caption).
Text in the meta file is HTML-escaped on the page except `eyebrow` and `how`, which are HTML you write yourself.
Look at the page before it goes anywhere. A worked example is `case-studies/woolworths-editorial-catalogue.meta.json` (with its prompt file and the recorded verdicts in `...verdicts.json`). Built from the experiment those verdicts were recorded on, it gave the published page; the page design has changed since (cover and key numbers, check results, folded sections), so a rebuild now differs from the published copy.
