# Image Lab Pro (beta)

**One brief, several creative directions, and a controlled way to find out which one works.**

Image Lab Pro is a skill for coding agents (tested with Claude Code) that turns a creative brief into structured image experiments through the
CogFoundry gateway. Instead of tweaking a prompt and generating one image at a time, it works in three layers:

- **Explore what could work.** Creative Direction proposes distinct ideas for the same brief: your brief as written, original ideas, and
  optionally ideas inspired by current trends.
- **Find out what works.** Each direction is varied in a controlled way (layout, colour, lighting, angle, ...): one image per row of an Excel
  workbook where you tick what you want, and every image read against the plan's visual checks.
- **Control how it runs.** Every paid batch is quoted first and runs only after you approve that exact batch; a ledger records every attempt
  and what it was billed, so nothing is billed twice by accident.

## Three ways to work

The agent picks the workflow from what you ask:

| Mode | The question it answers | What happens |
|---|---|---|
| **Creative Direction** | What different ideas could work? | 3 to 10 distinct directions for an open brief (Direction 1 is your brief as written), then details varied inside each |
| **Variation** | What happens if we change specific things? | controlled variables (say, three lighting styles and three camera angles, a reference photo, or more than 8 images): a covering batch and an Excel workbook |
| **Quick** | Can you make this prompt as it is? | a finished prompt used as written: a few images (4 unless you say how many), spread across the 2 or 3 best-fit models |

Creative Direction and Variation work together: first compare different ideas, then vary the details inside the directions worth keeping.

## Optional: Trend Scan

Before Creative Direction, Image Lab Pro can offer a short Trend Scan. It turns your brief into up to five research questions, gathers dated
evidence and writes up to six trend opportunities (`trends.json`), each with its sources, an evidence grade, a stage (emerging to declining)
and a description of how it looks. Trends can inspire some of the alternative directions; Direction 1 stays your brief, and at least one
alternative stays an original idea.

**Skipping is the recommended default.** In blind tests on nine briefs, bold original directions did better than research-led ones (one
judge, so a hint, not a verdict), so the scan is offered as outside inspiration, not proof.

- No image spend, at most one question, and never in Quick mode.
- The searches run through your coding agent's own search tool, so its search provider receives them. They use general terms only
  (category, audience, market, season), never your product names, copy or reference photos, and every query is listed for you.
- A trend needs a dated source found in this run; a single source is shown as a hypothesis.
- After you have picked, `python scripts/image.py sheet --dir <experiment> --provenance` shows where each image came from.

Stage: [`skills/trends.md`](skills/trends.md). Sources: [`references/trend-provider.md`](references/trend-provider.md). Design and test
results: [`docs/proposal-trend-intelligence.md`](docs/proposal-trend-intelligence.md).

## In action: one photograph, four creative directions

[**Original Photograph × Fiber Embroidery**](https://maxaibuilds.github.io/embroidery-creative-directions/) is a complete run, published as a case-study page. The brief: a 3:4 poster with
the uploaded photograph in the top half and the same scene reinterpreted as contemporary hand embroidery in the bottom half. Creative
Direction turned it into four directions, then varied layout, accent thread and thread finish inside each:

<p>
<a href="https://maxaibuilds.github.io/embroidery-creative-directions/"><img src="https://maxaibuilds.github.io/embroidery-creative-directions/assets/d1-alternative-01.jpg" width="24%" alt="Direction 1, Your brief: rice-white linen, an expressive serif headline"></a>
<a href="https://maxaibuilds.github.io/embroidery-creative-directions/"><img src="https://maxaibuilds.github.io/embroidery-creative-directions/assets/d2-alternative-01.jpg" width="24%" alt="Direction 2, Stitched ransom note: mismatched fabric letters on oatmeal canvas"></a>
<a href="https://maxaibuilds.github.io/embroidery-creative-directions/"><img src="https://maxaibuilds.github.io/embroidery-creative-directions/assets/d3-alternative-01.jpg" width="24%" alt="Direction 3, Still being stitched: the background left as blue pen lines"></a>
<a href="https://maxaibuilds.github.io/embroidery-creative-directions/"><img src="https://maxaibuilds.github.io/embroidery-creative-directions/assets/d4-alternative-01.jpg" width="24%" alt="Direction 4, Folk sampler: olive linen, folk motifs, a cross-stitch headline"></a>
</p>

1. **Your brief**, as written. 2. **Stitched ransom note**, inspired by a type-collage trend. 3. **Still being stitched**, an original
idea (the wildcard). 4. **Folk sampler**, inspired by an elemental-folk trend.

- **What it cost, measured:** a calibration of 4 images (one per direction), then 28 more: **32 images for $0.84** on GPT Image 2.5
  Sunburst, each batch quoted first and run only after its approval.
- **Checked, and honest about it:** every image was read at full size against six checks. All 32 passed five of them; **none achieved
  the exact 50/50 split** (the model put it at 40 to 46% of the height). The results are published as they were, including the failure.
- **Traceable:** for every direction the page shows where it came from (the brief, an original idea or a trend, with its dated sources)
  down to the exact words sent to the model, and each image's own options, with filters.

The page was built with `python scripts/image.py case-study` (see [`references/case-study/README.md`](references/case-study/README.md)). It
shows a real person and was published only after the right to publish it was confirmed (`acknowledge-person --publish`).

## The workbook is the control surface

The agent builds `experiment.xlsx`, and you work in it:

- Each row is one potential image. You tick the ones you want and ignore the rest.
- You can change a row's values or its prompt; `refresh` merges your edits into the ledger.
- Finished rows show the image (with a hover preview), its status, its cost and how it did on the plan's checks.
- **Ticking starts nothing.** A paid run happens only after the agent has quoted the ticked rows and you have approved that quote.

Below, three rows of the Folk sampler direction from the case study above:

![The experiment workbook: two ticked, completed rows with their images, costs and check results, and an unticked draft row](docs/showcase/workbook.jpg)

## How it works

**Plan → Workbook → Preflight (a quote) → your approval → Run → Review and ledger**

1. The agent writes a **plan** (`plan.json`): what stays fixed, what varies, which models.
2. It builds the **workbook** from the plan, where you tick rows and edit them.
3. **Preflight** reads the ticked rows, checks them and prices them. It writes an immutable **snapshot** named by a **fingerprint**: a hash of exactly what would be sent (prompts, models, sizes, reference photos) and the quoted cost.
4. You approve that fingerprint. `run --confirm <fingerprint> --max-usd N` submits exactly that snapshot and nothing else. If you change a row afterwards, the fingerprint changes and the old approval no longer covers it.
5. A **calibration** (`preflight --one-per direction`) is a cheap first batch with one image per direction; it is quoted and approved on its own, like every other paid batch.

**An approval authorizes one specific snapshot, never an open-ended instruction to generate images.** Creative Direction is the first stage
of this flow for an open brief: it chooses the directions to compare before any variables are set.

## Who is it for

People who already work with a coding agent and need more than one AI image:

- **designers and creative teams** comparing concepts before committing to one;
- **marketing teams** developing campaign ideas, then testing variations of the ones they keep;
- **product and e-commerce teams** trying a product photo in different settings, lights and angles;
- **developers** comparing models and prompts in reproducible experiments with known costs.

## Requirements and install

**You need:**

- Python 3 (tested on 3.13) and `pip install -r requirements.txt` (XlsxWriter, openpyxl, allpairspy and **Pillow**, which draws the workbook's thumbnails and is used by `montage`, `review` and `case-study`).
- A CogFoundry API key from https://console.cogfoundry.ai/api-keys, needed for `run` and other paid commands (quotes are free). The token is read from `LOOMLOOM_TOKEN_COGFOUNDRY`, then `LOOMLOOM_TOKEN`, then the LoomCog CLI's config file (`loomcog/config.json`, or `loomloom/config.json` from an older install).
- A coding agent: tested with Claude Code. Other agents can follow [`SKILL.md`](SKILL.md) but have been tested less.
- Excel for the workbook (the hover preview is verified in desktop Excel only; LibreOffice and Excel for the web are untested).

### Option A: install the skill (recommended)

```bash
npx skills add cogfoundry-labs/loomloom --skill image-lab-pro -a claude-code -g -y
pip install -r requirements.txt     # run it in the installed folder (for Claude Code, ~/.claude/skills/image-lab-pro/): the installer does not install Python packages
export LOOMLOOM_TOKEN_COGFOUNDRY=...        # PowerShell: $env:LOOMLOOM_TOKEN_COGFOUNDRY = "..."
```

### Option B: run from source

For inspecting, changing or contributing to Image Lab Pro:

```bash
git clone https://github.com/cogfoundry-labs/loomloom
cd loomloom/examples/community/image-lab-pro
pip install -r requirements.txt
export LOOMLOOM_TOKEN_COGFOUNDRY=...        # PowerShell: $env:LOOMLOOM_TOKEN_COGFOUNDRY = "..."
```

Then copy or symlink this folder to `~/.claude/skills/image-lab-pro/`, or point another agent at [`SKILL.md`](SKILL.md). On Windows run Python with `PYTHONUTF8=1`.

**Then ask in plain words:**

- `8 options of this with Image Lab Pro: "<finished prompt>"`
- `with Image Lab Pro, try three lighting styles and three camera angles of this product photo`
- `with Image Lab Pro, explore four creative directions for this campaign brief: ...`

## Status and limitations

**Beta status**

- The installer lists and copies this skill; a full first run from an installed copy has not been done yet.
- Reference photos of people were tested as a flow (the notice, the two acknowledgements) and end to end on one real portrait (the case study above), not on a range of portraits.
- `image-lab` (v0.1, quick mode only) is a separate skill and both can be installed: a request that only says "Image Lab" goes to v0.1 (which hands variations, creative directions and reference photos over to this skill), so say "Image Lab Pro" to reach this one.

**Known limitations**

- `--max-usd` limits how much new work is submitted; it is **not a hard cap** on what the gateway may bill.
- Tested on Windows 11 with desktop Excel; Mac and Linux are untested.
- Model advice comes from measured runs on a small set of briefs: suggestive, not proof.

## Safety, in short

- Each paid batch is approved once, and an approval authorizes exactly one snapshot. Plan confirmation (no spend) is not spend approval.
- `run --confirm` is the only command that spends on images. `retry`, `add-takes` and `recover` only prepare a quote. A vision-model `review --confirm` (a few cents to read the finished images against the plan's checks) is its own, separately approved spend.
- A result whose outcome is Unknown (it may have been billed) is never retried automatically.
- The ledger records every attempt and what it was billed (an Unknown outcome is marked as such: it may or may not have been billed); the workbook is a view of it and can be regenerated.

## Which assistant model suits each step

`python scripts/image.py llm-advice` (free) reports how well the model behind your coding agent suits each step, from the evidence collected so far: Creative Direction, reviewing images, and writing plans. It is advice only; the evidence is in [`docs/design-v2.md`](docs/design-v2.md) and [`references/llm-fit/`](references/llm-fit).

## Files

**For you**

| Where | What |
|---|---|
| [`references/quickstart.md`](references/quickstart.md) | your first plan on one page, with complete example plans (`references/examples/`) |
| [`references/plan-schema.md`](references/plan-schema.md) | the plan file |
| [`references/trend-schema.md`](references/trend-schema.md) | the Trend Sheet (`trends.json`), with an illustrative example (`references/examples/trends.json`) |
| [`docs/design-v2.md`](docs/design-v2.md) | the design, decisions and status |
| [`references/case-study/README.md`](references/case-study/README.md) | turn a finished run into a shareable case-study page |
| [`docs/v0.1-readme.md`](docs/v0.1-readme.md) | the README of Image Lab v0.1 (quick mode only, the published install, its case studies) |

**For the agent**

| Where | What |
|---|---|
| [`SKILL.md`](SKILL.md) | the rules, and the experiment steps |
| [`skills/quick.md`](skills/quick.md), [`skills/trends.md`](skills/trends.md), [`skills/plan.md`](skills/plan.md), [`skills/direction.md`](skills/direction.md), [`skills/results.md`](skills/results.md) | one file per stage |
| `scripts/`, `tests/` | the engine (`image.py`) and 540+ offline tests (`python -m unittest discover -s tests`; they spend nothing) |

## Feedback

Open an issue on [cogfoundry-labs/loomloom](https://github.com/cogfoundry-labs/loomloom/issues) and say which mode you used and what the agent did.

Apache-2.0, like the rest of loomloom.
