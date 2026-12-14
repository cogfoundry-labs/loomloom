# Build your first SkillApp

LoomCog allows developers to publish a private template version as a SkillApp.

A published SkillApp is created from an immutable execution snapshot of the selected private template version. The original private template remains private and continues to evolve independently.

After publishing:
- Changes to the private template do not affect the existing SkillApp.
- New template versions require a new publishing process before they become available as an updated SkillApp.
- Each SkillApp version remains tied to the exact template version used at publication time.


## Publish and manage your SkillApp

Developers can publish a private template version as a SkillApp, manage listings, track reviews, and monitor earnings.

```bash
# 1. Publish for review (the Server validates the required trial evidence)
loomcog listing publish <template-id> \
  --template-version-id <version-id> \
  --display-name "My SkillApp" \
  --task-fixed-fee 0.1

# Submit a new version for an existing SkillApp listing
loomcog listing publish <template-id> \
  --listing-id <listing-id> \
  --template-version-id <new-version-id> \
  --display-name "My SkillApp" \
  --task-fixed-fee 0.1

# 2. Track listings and review status
loomcog listing list
loomcog listing versions <listing-id>
loomcog creator review list

# 3. Manage listing status and public profile
loomcog listing unlist <listing-id>
loomcog listing relist <listing-id>
loomcog listing update <listing-id> --description "Updated description"
loomcog listing withdraw <listing-id>
loomcog creator review withdraw <review-request-id>

# 4. Review earnings and transactions
loomcog creator earnings
loomcog creator transactions
```

Read dynamic category codes with `loomcog market list` (the returned `categoryOptions`). Both
`listing publish` and `listing update` accept `--category <code>` and public
detail flags: `--target-audience`, `--problem-solved`, repeatable `--scenario`,
`--not-suitable-for`, and `--update-summary`. Category changes take effect after
approval. Omit `--category` to keep the effective classification; empty codes
cannot clear it. Partial value edits preserve other public value fields.
Submitting again supersedes the existing pending request.

The current creator review HTTP response omits the pending category. Use
`listing show` for the effective category after approval; do not mistake it for
candidate-category readback.

## Use a published SkillApp

```bash
# 1. Browse official and Market SkillApps together
loomcog market list --keyword "tweet" --sort-by usage --page 1 --page-size 15
loomcog market show <template-slug> --source official
loomcog market show <listing-id>

# 2A. JSON input: get the quote
loomcog market quote <listing-id> --input-file ./request.json

# 3A. JSON input: review the quote, confirm, and run
loomcog market run <listing-id> --input-file ./request.json --confirm --client-request-id <client-request-id>

# 2B. Workbook input: download, fill, validate, and get the quote
loomcog market workbook download <listing-id> --output-file ./market-input.xlsx
loomcog market workbook validate <listing-id> --file ./market-input.xlsx
loomcog market workbook quote <listing-id> --file ./market-input.xlsx

# 3B. Workbook input: review the quote, confirm, and run
loomcog market workbook run <listing-id> --file ./market-input.xlsx --confirm --client-request-id <client-request-id>

# 4. Review usage and download results
loomcog usage list
loomcog usage get <run-transaction-id>
loomcog run result-workbook <run-id> --output-file ./market-result.xlsx
```

Example `request.json`:

```json
{
  "inputRows": [
    {
      "prompt": "write a launch tweet"
    }
  ]
}
```

Use `market show` to understand public fields and examples before building JSON input. Show users `input.fields[].name`, submit `inputRows` with `input.fields[].key`, and treat `input.fields[].required` as required input. Enum choices are `input.fields[].options`, and examples are `sampleRows[].values`. Do not send `taskInputs`, `workflowDefinition`, `templateSpec`, or other hidden Core / TemplateSpec structures to Market buyer execution endpoints.

## Install a template or SkillApp as a local Agent Skill

For Market SkillApps, use the Skill Package installation command:

```bash
loomcog skill package install market <listing-id> --skill-root <current-agent-skill-root>
```

The CLI downloads the ZIP when needed, verifies it, and extracts it beneath the supplied Skill root. For official templates, use `loomcog skill package install official <template-slug> --skill-root <current-agent-skill-root>`. Installation does not execute the template or authorize a paid run.

### Legacy wrappers (compatibility)

The commands below remain available for the older local-wrapper workflow. They generate calling instructions locally rather than download a Skill Package ZIP. A private-template wrapper can target an exact version even when the template has no ZIP package. `skill uninstall` only removes these generated wrappers, not packages installed by `skill package install`.

These wrappers teach Codex, Claude Code, or OpenClaw how to use a specific template or SkillApp.

They define when to use it, what inputs to collect, and how to submit executions only after explicit confirmation. They do **not** include server-side execution logic, hidden prompts, model settings, credentials, or Market internals.


```bash
# Preview installation data before confirmation
loomcog skill install market <listing-id> \
  --agent codex \
  --output-dir /path/to/loomcog-one-skill-dir \
  --dry-run \
  --output json

# Install a SkillApp wrapper
loomcog skill install market <listing-id> \
  --agent codex \
  --output-dir /path/to/loomcog-one-skill-dir

# Install a private template wrapper
loomcog skill install template-spec <template-id> <version-id> \
  --agent codex \
  --output-dir /path/to/loomcog-one-skill-dir

# Preview uninstalling a local Agent Skill wrapper
loomcog skill uninstall \
  --dir /path/to/loomcog-one-skill-dir \
  --dry-run \
  --output json

# Uninstall a local Agent Skill wrapper
loomcog skill uninstall \
  --dir /path/to/loomcog-one-skill-dir
```

Notes:
- SkillApp wrappers are linked to a listed SkillApp. The installed Listing version is recorded for traceability only; executions always use the current public Listing through `market quote`/`run` or `market workbook quote`/`run`.
- Private template wrappers are linked to the exact `template_id` + `version_id` and do not enter the Market path.

## Notes

- `market run` creates a real paid run; agents should run `market quote` first and ask for explicit confirmation before executing.
- For Market workbook runs, validate and quote the workbook before execution, then download the result with `run result-workbook`.
- `listing publish` and `listing update` submit changes for review; they do not take effect until approved.
- `listing publish --listing-id <listing-id>` submits a new version for the existing listing. The currently published version stays active until the new review is approved.
- `listing update`, `listing unlist`, `listing relist`, and review withdrawal change remote state. Agents should summarize the action and ask for explicit confirmation before invoking them.
- The platform takes 10% from each call fee; creator net earnings are 90% of the call fee.
- Use a new `--client-request-id` for every newly confirmed Market execution. Reuse it only for an identical retry of the same confirmed request after an ambiguous failure.
- Workbook `content` is sent as Base64 inside JSON requests; do not print the full Base64. `accessUrl` values in result rows are temporary signed URLs; do not put them in long-lived logs or docs.
- User-facing monetary inputs and default text output use normal currency units, for example `--task-fixed-fee 0.1` and `CNY 0.1000000`. JSON output preserves raw `*FeeT` / `*AmountT` / `*PayableT` API fields where 10,000,000 units equal 1 currency unit.
- If a response does not include `currency`, do not guess CNY or USD; show the currency as unknown and preserve the raw `*T` value in that display.
