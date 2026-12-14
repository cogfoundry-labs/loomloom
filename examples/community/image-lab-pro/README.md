# Image Lab Pro (work in progress)

Image Lab Pro is a skill for a coding agent that generates images through the CogFoundry gateway without making you guess. It shows the **price before any spend**, generates **one image per row** of an Excel workbook where you **tick what you want**, and keeps a **ledger of every attempt**, so nothing is billed twice by accident.

It has three ways to work, and the agent picks one from what you ask:

| You ask for | Mode | What happens |
|---|---|---|
| "different creative directions for this brief" | **Creative Direction** | the agent proposes 3 to 10 distinct directions, then varies details inside each |
| "try three lighting styles and three camera angles", a reference photo, or more than 8 images | **Variation** | controlled variables, a covering batch, an Excel workbook |
| one finished prompt, a few options | **Quick** | the prompt is used as written, once per model |

## New in Pro: Trend Scan (optional)

Before Creative Direction, Image Lab Pro can **offer** a short **Trend Scan** (skipping is the recommended default): it turns your brief into up to five research questions, searches
the web with your agent's own tools (or reads a trend report you paste), and writes `trends.json`, up to six **trend opportunities**, each
with dated sources, a stage (emerging to declining), an evidence grade and a description of how it *looks*. Some directions then build on
those opportunities; Direction 1 stays your brief, and at least one alternative stays an original idea.

- **One question at most**, and only on the Creative Direction route (or when you ask in Variation). Never in Quick mode.
- **Inspiration, not proof:** in blind tests on nine briefs, bold original directions did better than research-led ones, so
  the scan is offered as outside inspiration and skipping is recommended.
- **No image spend.** It takes a few minutes and never blocks a plan.
- **Privacy:** searches use general terms (category, audience, market, season), never your product names, copy or reference photos, and
  every query sent is listed for you.
- **Evidence, not guesses:** a trend needs a dated source found in this run; one source is shown as a hypothesis; the model's own
  knowledge is never passed off as research.
- **See where each image came from:** after you have picked from the blind grid, `python scripts/image.py sheet --dir <experiment>
  --provenance` labels every image *From the brief*, *Original idea* or *Trend-inspired*, with the trend's evidence and its dated sources.

Stage: [`skills/trends.md`](skills/trends.md). Sources: [`references/trend-provider.md`](references/trend-provider.md). Design:
[`docs/proposal-trend-intelligence.md`](docs/proposal-trend-intelligence.md). Tested end to end on nine briefs in three rounds (section 9 of the
design: one judge, so a hint, not a verdict).

## In action: four directions of one brief

An invented brief, run end to end with [`references/examples/direction-plan.json`](references/examples/direction-plan.json): *a poster for a public library's summer reading challenge, for children aged 6 to 10, headline READ THE SUMMER, portrait*. Creative Direction turned it into four directions (Direction 1 is the brief as written); each direction then varies its own layout, accent color and headline style. (The run used an earlier version of the plan in which every headline style applied to every direction; the plan now scopes each style to the directions it suits.)

**One image per direction first (a calibration), to check the directions really look different:**

![The four calibration images, one per direction](docs/showcase/calibration.jpg)

Then the other 20 of the 24 planned images, one grid per direction. Every grid keeps its direction's look and varies only inside it.

![Direction 1: a flat illustration, a stack of books on a meadow](docs/showcase/direction-1-stack.jpg)
![Direction 2: a photograph inside a blanket fort](docs/showcase/direction-2-fort.jpg)
![Direction 3: a hand-drawn treasure map where each island is a book](docs/showcase/direction-3-map.jpg)
![Direction 4: cut-paper shapes on one color with huge letters](docs/showcase/direction-4-shapes.jpg)

**What it cost, measured:** 4 calibration images $0.0446, then 20 images $0.2229 (the quote was $0.2230), so **24 images for $0.2675** on GPT Image 2.5 Sunburst at medium quality, 1024x1536. Each paid batch was quoted first and generated only after one approval. The headline was spelled correctly in all 24 images (checked by eye; image models follow "no other text" loosely, which is why the plan carries visual checks).

## The workbook is the control surface

The agent builds `experiment.xlsx`. Each row is one image. You tick the rows you want and ignore the rest; finished rows show their thumbnail, status and cost (a hover preview shows the full image).

![The experiment workbook: ticked rows with images, an unticked draft row](docs/showcase/workbook.jpg)

Ticking starts nothing. A paid run happens only after the agent has quoted the ticked rows and you have approved that quote.

## How it works, in a few lines

1. The agent writes a **plan** (`plan.json`): what stays fixed, what varies, which models.
2. It builds the **workbook** from the plan. You can edit it (tick rows, change a prompt); `refresh` merges your edits into the ledger.
3. **Preflight** reads the ticked rows, checks them and prices them. It writes an immutable **snapshot** named by a **fingerprint**: a hash of exactly what would be sent (prompts, models, sizes, reference photos) and the quoted cost.
4. You approve that fingerprint. `run --confirm <fingerprint> --max-usd N` generates exactly that snapshot and nothing else. If you change a row afterwards, the fingerprint changes and the old approval no longer covers it.
5. A **calibration** (`preflight --one-per direction`) is a cheap first batch with one image per direction; it is quoted and approved on its own, like every other paid batch.

**Creative Direction** is the first stage of that flow for an open brief: it chooses the directions to compare before any variables are set.

## Requirements and install

- Python 3 (tested on 3.13), `pip install -r requirements.txt` (XlsxWriter, openpyxl, allpairspy and **Pillow**, which draws the workbook's thumbnails and is used by `montage`, `review` and `case-study`).
- Excel to use the workbook (the hover preview is verified in desktop Excel only; LibreOffice and Excel for the web are untested).
- An API key from https://console.cogfoundry.ai/api-keys, needed for `run` and other paid commands (a `quick` quote is free). The token is read from `LOOMLOOM_TOKEN_COGFOUNDRY`, then `LOOMLOOM_TOKEN`, then the loomloom config file.

```bash
git clone https://github.com/cogfoundry-labs/loomloom
cd loomloom/examples/community/image-lab-pro
pip install -r requirements.txt
export LOOMLOOM_TOKEN_COGFOUNDRY=...        # PowerShell: $env:LOOMLOOM_TOKEN_COGFOUNDRY = "..."
```

**Give it to your agent.** Claude Code, with the skills installer:

```bash
npx skills add cogfoundry-labs/loomloom --skill image-lab-pro -a claude-code -g -y
pip install -r requirements.txt     # run it in the installed folder (for Claude Code, ~/.claude/skills/image-lab-pro/): the installer does not install Python packages
```

Or use the checkout above: copy or symlink this folder to `~/.claude/skills/image-lab-pro/`. Other agents: point them at [`SKILL.md`](SKILL.md). On Windows run Python with `PYTHONUTF8=1`.

Then ask in plain words:

- `8 options of this with Image Lab Pro: "<finished prompt>"`
- `with Image Lab Pro, try three lighting styles and three camera angles of this product photo`
- `with Image Lab Pro, explore four creative directions for this campaign brief: ...`

## Status and limitations

- A **beta**. The installer lists and copies this skill; a full first run from an installed copy has not been done yet. `image-lab` (v0.1, quick mode only) is a separate skill and both can be installed: a request that only says "Image Lab" goes to v0.1 (which hands variations, creative directions and reference photos over to this skill), so say "Image Lab Pro" to reach this one.
- Tested on Windows 11 with desktop Excel. Mac and Linux are untested.
- Reference photos of people were tested as a flow (the notice, the acknowledgement), not on a range of real portraits.
- `--max-usd` limits how much new work is submitted; it is **not a hard cap** on what the gateway may bill.
- Model advice comes from measured runs on a small set of briefs: suggestive, not proof.

## Safety, in short

- Each paid batch is approved once, and an approval authorizes exactly one snapshot. Plan confirmation (no spend) is not spend approval.
- `run --confirm` is the only command that spends on images. `retry`, `add-takes` and `recover` only prepare a quote. A vision-model `review --confirm` (a few cents to read the finished images against the plan's checks) is its own, separately approved spend.
- A result whose outcome is Unknown (it may have been billed) is never retried automatically.
- The ledger records every attempt and its cost; the workbook is a view of it and can be regenerated.

## Assistant fit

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
| `scripts/`, `tests/` | the engine (`image.py`) and 400+ offline tests (`python -m unittest discover -s tests`; they spend nothing) |

## Feedback

Open an issue on [cogfoundry-labs/loomloom](https://github.com/cogfoundry-labs/loomloom/issues) and say which mode you used and what the agent did.

Apache-2.0, like the rest of loomloom.
