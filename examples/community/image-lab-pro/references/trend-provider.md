# Trend provider

Which research source the Trend Scan (`skills/trends.md`) uses. One flat declaration, resolved once per run and not mixed mid-run, in
the style of redesign-lab's `design-authority.md`: a declaration, not a plugin system.

Image Lab Pro runs inside a coding agent (Claude Code, Codex, Cursor and others) and talks to the image gateway itself. Research uses the
tools **that agent** has, which differ between agents and permission settings, so the stage checks them first (step 0).

## Active provider

```yaml
name: agent-web-search
status: default
role: industry, category, competitor and design-trend evidence
needs: the agent's own web search (page fetch recommended)
cost: no image spend; no API key
```

## The providers

| Name | Status | Role | Use it how |
|---|---|---|---|
| `agent-web-search` | **default** | industry, category, competitor and design-trend evidence | The agent's own search and fetch tools. Prefer visual sources when reachable: Pinterest Trends, TikTok Creative Center, design and advertising trade press, colour, packaging and campaign trend reports, recent campaign galleries. These are preferred **sites**, not integrations. |
| `last30days` | optional | **social signals only**: what communities discuss and react to now | [`mvanhorn/last30days-skill`](https://github.com/mvanhorn/last30days-skill) (MIT; v4.10.0 when this was written). See below. Never defines a trend on its own: a visual trend still needs visual evidence. |
| `user-report` | always available | the user's own or an agency's trend research | Read locally, never sent anywhere. Graded by the evidence it cites; trends labelled **from your report**. |
| `none` | always available | research skipped | The direction stage runs exactly as without a scan. |

To make another provider the active one, change the YAML block above. A user's report in the conversation always wins for that run.

## Capability check (step 0 of the stage)

| The agent has | Then |
|---|---|
| web search and page fetch | use both |
| web search only | use results and snippets; record it in `research.limits`; no trend may be `strong` |
| neither | offer `user-report` or `none`. Ideas from the model's own knowledge are **assumptions**, never trends |

**Never substitute model knowledge for live research.** Anything not backed by a source retrieved in this run (or by the user's report)
has no `sources`, no `stage`, and is never `strong`.

## `last30days` (optional, social signals)

A conversation-research engine across Reddit, X, YouTube, TikTok, Hacker News and more: good for *what people are discussing*, not for
*how ideas look*. Use it, when it is installed and the user wants social signals, as one source among others:

- Its versioned agent JSON export (`--emit=json --json-profile agent`) is the interface to read.
- Keep browser cookies off (`--no-browser-cookies`, documented in its `CONFIGURATION.md`). It can ask to read browser cookies and to search
  Reddit as the user's logged-in account: never accept either on the user's behalf.
- Some of its sources need the user's own paid API keys: say so before using it (the one question in `skills/trends.md`).
- The topic you pass is a query: generalise it and record it in `research.queries` like any other.
- **Not yet tested with Image Lab Pro.** The exact command line is fixed here only after one test run against the installed version; until
  then, run it as its own `SKILL.md` describes, with the rules above.

## Later, not now

Direct Pinterest Trends or TikTok Creative Center access; the `deep-research` skill as an opt-in "deep" mode.
