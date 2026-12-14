# `trends.json` (the Trend Sheet)

Written by the agent in the Trend Scan (`skills/trends.md`), next to `plan.json`; read by the direction stage (`skills/direction.md`) and,
on request, by the planner (`skills/plan.md`). A complete example: `references/examples/trends.json`. Design:
`docs/proposal-trend-intelligence.md` section 6.

Nothing in it reaches a prompt. `image.py check --plan` validates it when the plan's directions link trends (`scripts/trend_sheet.py`): every
trend source says what it supports and how much of it was read, `strong` evidence has two sites read in full, and each trend-led direction's
`trend_use` quotes the sheet on one side and its own fragment on the other. A case study shows that whole trail per direction.

```json
{
  "schema_version": 1,
  "brief_digest": "sportswear campaign, young adult runners, Australia, summer, portrait social",
  "research": {
    "provider": "agent-web-search",
    "method": "5 questions, generalised queries, web search + fetch",
    "retrieved_at": "2026-12-13",
    "limits": null,
    "user_supplied": false,
    "questions": ["Which visual styles are growing in running apparel campaigns?"],
    "queries": ["running apparel campaign visual trends 2026"]
  },
  "conventions": [
    {"observation": "most recent running campaigns found use dark, high-contrast studio photography",
     "sources": [{"url": "https://…", "title": "…", "kind": "campaign gallery", "published": null, "observed_at": "2026-12-13", "window": null}]}
  ],
  "trends": [
    {
      "id": "t1",
      "name": "Documentary-style authenticity",
      "stage": "growing",
      "horizon": "medium-term",
      "evidence_strength": "moderate",
      "basis": "observed pattern",
      "relevance": "high",
      "traits": {"ground": "real outdoor environment", "medium": "documentary photography",
                 "layout": "candid off-centre framing, subject mid-stride", "type": "small integrated headline",
                 "density": "low", "palette": "natural muted colours"},
      "visual_mechanism": "Natural imperfection and candid composition read as real rather than staged.",
      "adaptation": "A coastal running track at dawn, the runner caught mid-stride, slight motion blur.",
      "avoid": "Recognisable compositions from competitor campaigns; staged studio poses.",
      "sources": [
        {"url": "https://…", "title": "…", "kind": "trade press", "published": "2026-11-02", "observed_at": null, "window": null,
         "read": "full", "supports": "one line: what this page says that backs the trend, in your words", "quote": "optional, under 15 words, exact"}
      ]
    }
  ]
}
```

## Fields

| Field | Required | Meaning and rule |
|---|---|---|
| `schema_version` | yes | `1` |
| `brief_digest` | yes | a generalised description only (category, audience, market, season, format). Never names, copy or numbers from the brief |
| `research.provider` | yes | the provider name from `references/trend-provider.md` (`agent-web-search`, `last30days`, `user-report`) |
| `research.method` | yes | one line: how many questions, which tools |
| `research.retrieved_at` | yes | the date the research ran (`YYYY-MM-DD`); one timestamp for the whole sheet |
| `research.limits` | yes | any capability limit ("search snippets only, no page fetch"), or `null` |
| `research.user_supplied` | yes | `true` when the evidence is the user's own report |
| `research.questions` | yes | the research questions (at most 5) |
| `research.queries` | yes | **every query actually sent, verbatim**, generalised by the privacy rule; empty for a user's report. Written before each query is sent |
| `conventions[]` | no | dominant conventions the research found: `observation` plus `sources` (same shape as below). Input for a counter-convention direction, not a trend |
| `trends[]` | yes (may be empty) | up to 6 opportunities, never padded; only `medium` or `high` relevance |
| `id` | yes | `t1`, `t2`, … unique in the sheet; plan values refer to it |
| `name` | yes | a short human name. Never written into a prompt |
| `stage` | yes | `emerging` · `growing` · `established` · `declining` · `seasonal`, judged from the evidence, not from an article's date |
| `horizon` | yes | `short-lived` (days to weeks) · `seasonal` (weeks to months) · `medium-term` (months to a year) · `long-term` (an enduring movement). An assessment, not a forecast |
| `evidence_strength` | yes | `strong` (at least two **independent** sources on different sites, **both read in full**; checked) · `moderate` · `weak` (one source: shown as **hypothesis**). A user's report is graded by the evidence it cites |
| `basis` | yes | `observed pattern` · `reported preference` · `measured behaviour`. Only `measured behaviour` may be described as audience response |
| `relevance` | yes | `high` · `medium` to this brief (`low` ones are left out). Judged on fit (audience, channel, the job of the picture), separately from `evidence_strength` |
| `restraint` | no | `true` when the trend's look is holding back (minimal, quiet, empty, muted); shown as "quiet look". Omit otherwise |
| `traits` | yes | exactly `ground`, `medium`, `layout`, `type`, `density`, `palette` (the keys `scripts/matrix.py` checks on directions), a few words each |
| `visual_mechanism` | yes | what makes it look distinct, in visible terms |
| `adaptation` | yes | how it would look for this brief, inside every hard constraint |
| `avoid` | yes | what not to copy or reproduce; carried into a direction's keep-out line |
| `sources[]` | yes, at least one | `url`, `title`, `kind` (trade press, platform trend page, campaign gallery, report, survey, social…), and dates: a published article needs `published`; a live page with no publish date needs `observed_at` and its `window` when shown; a user's report its own date if known. No usable date: the opportunity is dropped. Each trend source also needs `supports` and `read` (below) |
| `sources[].supports` | yes (trend sources) | one line, your paraphrase, of what **this page** says that backs the trend; at most 320 characters. Written while reading the page, never from memory |
| `sources[].quote` | no | at most one exact quote from the page, under 15 words, when a phrase matters |
| `sources[].read` | yes (trend sources) | `full` (the page was fetched and read), `partial` (fetch cut short or part read), `snippet` (only the search result) |

## Link from the plan

A plan value built on a trend carries `"trend": {"id": "t1", "name": "..."}` and `"trend_use"`, and the plan's top level `"research":
{"trends_file": "trends.json", "provider": "...", "retrieved_at": "..."}` (`references/plan-schema.md`). `trend_use` is the trail from the trend
to the prompt: a list of `{"from": words copied from this trend's visual_mechanism, adaptation, avoid or traits, "prompt": the words of this
value's fragment they became}`. `plan` refuses a trend-led value without it or with a `prompt` that is not in the fragment; `check --plan`
also checks each `from` against the sheet. These fields are metadata: the compiler, the matrix and preflight do not read them, so they never
change a prompt or a fingerprint.

## JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Image Lab Pro Trend Sheet",
  "type": "object",
  "required": ["schema_version", "brief_digest", "research", "trends"],
  "properties": {
    "schema_version": {"const": 1},
    "brief_digest": {"type": "string", "minLength": 1},
    "research": {
      "type": "object",
      "required": ["provider", "method", "retrieved_at", "limits", "user_supplied", "questions", "queries"],
      "properties": {
        "provider": {"type": "string"},
        "method": {"type": "string"},
        "retrieved_at": {"type": "string", "format": "date"},
        "limits": {"type": ["string", "null"]},
        "user_supplied": {"type": "boolean"},
        "questions": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "queries": {"type": "array", "items": {"type": "string"}}
      }
    },
    "conventions": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["observation", "sources"],
        "properties": {"observation": {"type": "string"}, "sources": {"$ref": "#/$defs/sources"}}
      }
    },
    "trends": {"type": "array", "maxItems": 6, "items": {"$ref": "#/$defs/trend"}}
  },
  "$defs": {
    "source": {
      "type": "object",
      "required": ["url", "title", "kind"],
      "properties": {
        "url": {"type": "string"},
        "title": {"type": "string"},
        "kind": {"type": "string"},
        "published": {"type": ["string", "null"], "format": "date"},
        "observed_at": {"type": ["string", "null"], "format": "date"},
        "window": {"type": ["string", "null"]},
        "supports": {"type": "string", "maxLength": 320},
        "quote": {"type": "string"},
        "read": {"enum": ["full", "partial", "snippet"]}
      },
      "anyOf": [
        {"required": ["published"], "properties": {"published": {"type": "string"}}},
        {"required": ["observed_at"], "properties": {"observed_at": {"type": "string"}}}
      ]
    },
    "sources": {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/source"}},
    "trend": {
      "type": "object",
      "required": ["id", "name", "stage", "horizon", "evidence_strength", "basis", "relevance", "traits",
                   "visual_mechanism", "adaptation", "avoid", "sources"],
      "properties": {
        "id": {"type": "string", "pattern": "^t[0-9]+$"},
        "name": {"type": "string"},
        "stage": {"enum": ["emerging", "growing", "established", "declining", "seasonal"]},
        "horizon": {"enum": ["short-lived", "seasonal", "medium-term", "long-term"]},
        "evidence_strength": {"enum": ["strong", "moderate", "weak"]},
        "basis": {"enum": ["observed pattern", "reported preference", "measured behaviour"]},
        "relevance": {"enum": ["high", "medium"]},
        "traits": {
          "type": "object",
          "required": ["ground", "medium", "layout", "type", "density", "palette"],
          "additionalProperties": false,
          "properties": {
            "ground": {"type": "string"}, "medium": {"type": "string"}, "layout": {"type": "string"},
            "type": {"type": "string"}, "density": {"type": "string"}, "palette": {"type": "string"}
          }
        },
        "restraint": {"type": "boolean"},
        "visual_mechanism": {"type": "string"},
        "adaptation": {"type": "string"},
        "avoid": {"type": "string"},
        "sources": {"$ref": "#/$defs/sources"}
      }
    }
  }
}
```

The schema cannot check what needs judgment: that two `strong` sources are independent, that queries are generalised, that a `stage` fits the
evidence. Those are the stage's rules.
