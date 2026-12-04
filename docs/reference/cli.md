# loomloom CLI command reference

This document provides a complete reference for the loomloom CLI.

If you are new, start with:

- `loomloom doctor` (check setup)
- `loomloom template list` (see available workflows)
- `loomloom template download` (get your first workbook workflow)

For how to install, configure, and uninstall loomloom CLI on your local development machine using different options, check the [installation guide](../quick-start/installation.md).

## How to read this CLI

loomloom's CLI is organized into the following command groups, in the order they appear below:

1. **Configuration and diagnostics** → authenticate, manage servers, and check system health
2. **Inputs** → upload data for workflows
3. **Official templates** → run official workflows (Excel-based)
4. **Runs** → monitor execution results
5. **Artifacts** → download generated files
6. **Catalog** → list available models and assets
7. **Private templates** → build your own workflows with TemplateSpec
8. **Local agent skills** → install/uninstall workflows as agent skills
9. **Market — Buy** → discover and run SkillApps, buy and renew subscriptions
10. **Market — Create** → publish SkillApps and manage subscription bundles

Most users only need:

> template download → fill Excel → validate-file → precheck-file → confirm → submit-file → watch → result-workbook

Useful inspection commands:

- `loomloom <command> --help` shows positional arguments and flags.
- `loomloom template schema <template-id> --output json` shows official template fields.
- `loomloom market show <listing-id> --output json` shows a Market SkillApp's public input schema.
- `loomloom template-spec docs spec|examples|conversation` shows TemplateSpec authoring docs.
- Use `--output json` when one command feeds another, and preserve returned IDs exactly.

## Global flags

These flags are available to LoomLoom subcommands:

| Flag | Description |
|---|---|
| `--server <url>` / `-s` | Use the specified LoomLoom Server for this command. |
| `--token <token>` / `-t` | Use the specified Bearer Token for authentication. Treat tokens as sensitive credentials. |
| `--timeout <duration>` | Set the per-request HTTP timeout. The default is `30s`; `input-asset upload` defaults to `65m` unless explicitly overridden. |
| `--output text|json` / `-o` | Select text or JSON output. The default is `text`. |
| `--verbose` / `-v` | Write diagnostic logs to stderr. |

`input-asset upload` also uses `--timeout` as the overall command deadline; authorization and completion requests have shorter limits. For direct object-storage network failures, `--verbose` reports an error category such as `timeout`, `dns`, `tls`, or `connection_reset` without printing the signed upload URL.

`loomloom --version` prints the CLI version and exits.

## Monetary values

> [!IMPORTANT]
> Some commands involve pricing (Market / Usage / Billing).

### Unit system

All monetary fields like `taskFixedFeeT` and `amountT` use:

> 10,000,000 API units = 1 currency unit

## What you see in CLI output

### Human-readable mode (default)
- Prices are shown as normal currency: `USD 0.5000000`
- Raw `*T` fields are not shown as primary text output
- If a response does not include `currency`, the CLI must not guess CNY or USD; keep the raw `*T` value in the currency-unknown display.
- Market, listing, usage, and creator commands convert returned `*T` fields when rendering text.

### JSON mode (`--output json`)
- Returns raw backend values only
- No conversion is applied

### Affected commands

These commands show monetary values:

- Market execution: `market list/show/quote/run`
- Workbook execution: `market workbook quote/run`
- Listings: `listing list/show/versions`
- Usage tracking: `usage list/get`
- Creator earnings: `creator earnings [--source all|pay-per-use|subscription]`; transaction facts: `creator transactions`

## 1. Configuration and diagnostics

Authenticate, manage verified server profiles, and check whether the CLI is correctly configured.

| Command | Description |
|---|---|
| `loomloom login [--server <url>] [--no-browser] [--login-timeout <duration>]` | Log in through a preset platform's website, verify the credential, and save it to the active server profile. |
| `loomloom logout` | Remove the saved browser credential for the selected profile; the profile and any environment token remain. |
| `loomloom doctor [--server <url>] [--name <profile>]` | Validate CLI configuration, server connectivity, token wiring, and version info. When verifying a Server, `--name` sets the saved local profile name. |
| `loomloom server list` | List verified server profiles. |
| `loomloom server use <name-or-server>` | Select a verified server profile. |
| `loomloom server remove <name-or-server>` | Remove a profile and its saved browser credential; any environment token remains. |

Browser login supports the CogFoundry and ShengSuanYun presets. Custom servers use API token authentication. Bare `loomloom login` offers the preset selector only in an interactive terminal when no profile is selected; non-interactive use must pass the selected server explicitly.

Use `--no-browser` to print the authorization URL without opening it automatically. Browser authorization waits up to five minutes by default; use `--login-timeout` to change that window. The global `--timeout` flag controls individual HTTP requests and is separate from `--login-timeout`.

### Shell completion

| Command | Description |
|---|---|
| `loomloom completion bash` | Generate the Bash completion script. |
| `loomloom completion fish` | Generate the Fish completion script. |
| `loomloom completion powershell` | Generate the PowerShell completion script. |
| `loomloom completion zsh` | Generate the Zsh completion script. |

Use `--no-descriptions` to generate completion candidates without description text. Run the selected command with `--help` for shell-specific installation instructions.

## 2. Inputs (optional advanced)

Use these when you are not working directly with Excel workflows.

| Command | Description |
|---|---|
| `loomloom input-asset upload <file>` | Upload reusable raw assets (text/image) and return `input_asset_id`. |
| `loomloom orchestration-input upload <file.jsonl>` | Upload flat JSONL rows and get the `input_file_id` required by `template-spec precheck` and `template-spec run`. |

## 3. Official templates

This is the **recommended starting point for most users**.

### Typical flow
> download → fill Excel → validate → precheck → confirm → submit → watch → download results

| Command | Description |
|---|---|
| `loomloom template list` | List available official templates. |
| `loomloom template schema <id>` | Show template input schema. |
| `loomloom template download <id>` | Download Excel workbook template. |
| `loomloom template validate-file <id> <xlsx>` | Validate workbook input. |
| `loomloom template precheck-file <id> <xlsx>` | Check workbook input and balance without execution. |
| `loomloom template submit-file <id> <xlsx> --client-request-id <id>` | Execute template from workbook after confirmation. |
| `loomloom template backfill-results <run-id> <xlsx>` | Backfill results into a local workbook (legacy). |

## 4. Runs

Use these commands for programmatic official-template JSON or JSONL input and for monitoring hosted runs. Validate and precheck the input, obtain confirmation, and then execute.

| Command | Description |
|---|---|
| `loomloom run validate <template-id> -f <rows.json-or-jsonl>` | Validate official-template rows without submitting. |
| `loomloom run precheck <template-id> -f <rows.json-or-jsonl>` | Check official-template rows and balance without submitting. |
| `loomloom run execute <template-id> -f <rows.json-or-jsonl> --client-request-id <id>` | Submit prechecked rows after confirmation. |
| `loomloom run list` | List runs with optional Market context. |
| `loomloom run get <run-id>` | Show one run's detail. |
| `loomloom run step-executions <run-id>` | Debug your own template run: each node's inputs, outputs, Code errors with traceback, model usage, and every Loop round's state and decision. Market buyers cannot read it. |
| `loomloom run watch <run-id>` | Watch run progress until a terminal state. |
| `loomloom run result-rows <run-id>` | Show aligned input rows and results. |
| `loomloom run result-workbook <run-id>` | Download a server-generated result workbook. |

## 5. Artifacts (outputs)

Generated files from workflows (images, videos, documents, etc.)

| Command | Description |
|---|---|
| `loomloom artifact list <run-id>` | List generated artifacts. |
| `loomloom artifact download <run-id>` | Download generated artifacts. |

## 6. Catalog (advanced system info)

| Command | Description |
|---|---|
| `loomloom capability resolve --input <modality> --output-modality <modality>` | Resolve task modalities to current TemplateSpec authoring choices. |
| `loomloom model list --step-type <type>` | List executable models for a step type. |
| `loomloom balance` | Show the currently observable settled LoomLoom balance. Gateway remains the final model-request admission authority. |
| `loomloom asset list` | Aggregated list of my private templates and available Market SkillApps; does not include official templates. |

## 7. Private templates (created via TemplateSpec)

For building your own private workflows.

`template-spec create` and `template-spec create-version` create or change remote template resources. Agents should summarize the action and ask for explicit confirmation before invoking them.

| Command | Description |
|---|---|
| `loomloom capability resolve --input <modality> --output-modality <modality>` | Primary capability-oriented discovery for private-template authoring. |
| `loomloom template-spec check <spec.json>` | Validate a TemplateSpec with the current Server authority used by version creation. |
| `loomloom template-spec docs [topic]` | Show bundled TemplateSpec documentation. |
| `loomloom template-spec models <step-type>` | List models for a step type. |
| `loomloom template-spec authoring-context` | Show current Capability Profiles, including fixed input/output interfaces, default-model availability, and the live eligible-model set. |
| `loomloom template-spec contracts <model-id>` | List enabled TemplateSpec v2 contracts and their input ports for one model. |
| `loomloom template-spec create <spec.json>` | Create a private template; successful output includes its saved-version viewUrl when available. |
| `loomloom template-spec create-version <template-id> <spec.json>` | Add an immutable version; successful output includes its viewUrl when available. |
| `loomloom template-spec list` | List my private templates. |
| `loomloom template-spec get <template-id>` | Show one private template and its versions. |
| `loomloom template-spec versions <template-id>` | List versions of a private template. |
| `loomloom template-spec get-version <template-id> <version-id> [-f spec.json]` | Read or export one owner-visible historical authoring spec. |
| `loomloom template-spec preview <spec.json> [--viewer-url <HTTPS bootstrap>] [--no-open] [--title <title>]` | Watch a local file in a loopback page using the ShengSuanYun production viewer by default. Override order: `--viewer-url`, then `LOOMLOOM_VIEWER_BOOTSTRAP_URL`. No draft upload or browser login. `--output json` streams NDJSON events; this does not save or run a template. |
| `loomloom template-spec view-link <template-id> <version-id>` | Get the Server-provided workbench link for an exact saved private version; no watcher or file upload. |
| `loomloom template-spec download-workbook <template-id> <version-id>` | Download a user-template workbook. |
| `loomloom template-spec validate-workbook <template-id> <version-id> <xlsx>` | Validate a user-template workbook. |
| `loomloom template-spec precheck-workbook <template-id> <version-id> <xlsx>` | Check a user-template workbook and balance without submitting. |
| `loomloom template-spec submit-workbook <template-id> <version-id> <xlsx> --client-request-id <id>` | Submit a user-template workbook after confirmation. |
| `loomloom template-spec precheck <template-id> --version-id <id> --input-file-id <id>` | Check uploaded JSONL input and balance without submitting. |
| `loomloom template-spec run <template-id> --version-id <id> --input-file-id <id> --client-request-id <id>` | Run a private template version from an uploaded JSONL input after confirmation. |

CLI money output uses currency-unit Money objects such as `{"amount":"2000","currency":"CNY"}`. Raw `T` fields (ten-millionths of one currency unit) remain an internal/API precision detail and are not emitted by precheck or balance CLI JSON.

## 8. Local agent skills

Install Skill Package ZIPs as local tools for AI agents. The older local-wrapper commands remain available as a separate compatibility workflow.

### Install Skill Package ZIPs

Use these commands for Market and official-template installation. They download the ZIP when needed, verify it, and extract it beneath the current Agent's Skill root; an up-to-date installation is left unchanged.

| Command | Description |
|---|---|
| `loomloom skill package install market <listing-id> --skill-root <skill-root>` | Install or update a Market SkillApp's ZIP package. |
| `loomloom skill package install official <template-slug> --skill-root <skill-root>` | Install or update an official template's ZIP package. |

### Legacy wrappers (compatibility)

These commands generate local calling instructions, not download ZIPs. The private-template command can create a wrapper for an exact template version without an existing Skill Package ZIP. ZIP download commands do not replace that capability.

| Command | Description |
|---|---|
| `loomloom skill install market <listing-id> --agent <agent> --output-dir <skill-dir>` | Compatibility: generate a local wrapper for a Market Listing. |
| `loomloom skill install template-spec <template-id> <version-id> --agent <agent> --output-dir <skill-dir>` | Compatibility: generate a local wrapper pinned to a private template version. |
| `loomloom skill uninstall --dir <skill-dir>` | Compatibility: remove a wrapper generated by the two commands above; does not support installed ZIP packages. |

#### Wrapper notes

- For install, use `--dry-run --output json` before writing final Skill files when an agent needs a stable installation preview for a confirmation card. Dry-run does not create the final `--output-dir` or write `SKILL.md` / `loomloom-skill.json`; it may create and immediately remove a temporary probe directory to verify writability.
- `--output-dir` is the directory for one generated Skill, not an agent skills root directory.
- Generated Skill names always use the `loomloom-` prefix, and the final `--output-dir` basename must match the previewed `skillName`.
- Installation only writes local wrapper files; it does not execute a template, quote/precheck costs, or create billable model/API usage.
- For wrapper uninstall, run `loomloom skill uninstall --dir <skill-dir> --dry-run --output json` first. The command requires valid `loomloom-skill.json` metadata. `--force` permits extra files in a valid wrapper directory; it does not add support for ZIP packages installed by `skill package install`.

### Download Skill Package ZIPs

| Command | Description |
|---|---|
| `loomloom skill package private download <template-id> --output-file <zip>` | Download the current package associated with one of my private templates. |
| `loomloom listing download-skill-package <listing-id> --version-id <skill-package-version-id> --output-file <zip>` | Download a specific Skill Package version of one of my Listings, subject to server authorization. |

These commands only save ZIP files; they do not extract, install, generate packages, or execute tasks. `--output-file` (`-f`) is required and accepts a file path or directory. For a directory, the server filename is used, with `private-skill-package.zip` or `listing-skill-package.zip` as a fallback. Existing output files are replaced only after download and local staging succeed. Text output reports identifiers, `path`, and byte `size`; `--output json` returns `templateId` or `listingId`/`skillPackageVersionId`, plus `path`, `filename`, and `size`.

The Listing command's `--version-id` is **not** a Listing version or template version ID. Read the Skill Package version from the server response, for example `skillPackage.skillPackageVersionId` or `skillPackageReview.pending.id` in `loomloom listing show <listing-id> --output json`. The creator endpoint can also handle non-public package versions when authorized; it is not a public-market historical download command. Missing packages and permission failures are reported as errors.

## 9. Market (Buy workflows)

Typical flow
> list → show → quote → confirm → run

| Command | Description |
|---|---|
| `loomloom market list [--keyword <text>] [--category <code>] [--sort-by default\|usage\|newest] [--page <n>] [--page-size <1-15>]` | Browse the unified official-template and Market SkillApp catalog, including dynamic category options. |
| `loomloom market show <resource-id> [--source market\|official]` | Show public inputs, outputs, and prices. Defaults to Market; use `official` for an official-template slug. |
| `loomloom market quote <listing-id> --input-file <json>` | Read call fees and payment details. |
| `loomloom market run <listing-id> --input-file <json> --confirm --client-request-id <id>` | Execute a SkillApp from JSON input rows (paid). |
| `loomloom market workbook download <listing-id> --output-file <xlsx>` | Download a Market workbook template. |
| `loomloom market workbook validate <listing-id> --file <xlsx>` | Validate a filled Market workbook. |
| `loomloom market workbook quote <listing-id> --file <xlsx>` | Read call fees and payment details for a workbook. |
| `loomloom market workbook run <listing-id> --file <xlsx> --confirm --client-request-id <id>` | Execute a SkillApp from a workbook (paid). |
| `loomloom usage list` | List my Market SkillApp usage records. |
| `loomloom usage get <run-transaction-id>` | Show one usage record. |

Official entries discovered through `market list` execute through `template`;
Market entries execute through `market`. Catalog prices and subscription offers
are public pricing, not an execution quote or the current user's entitlement.

### Subscription purchases and renewal

| Command | Description |
|---|---|
| `loomloom market bundle list [--creator-id <user-id>] [--name <name>]` | Browse published subscription bundles. |
| `loomloom market bundle show <bundle-id>` | Inspect a published bundle, its current revision and tier prices. |
| `loomloom market bundle items <bundle-id>` | List the SkillApps currently in a published bundle. |
| `loomloom market subscribe <listing-id> --tier monthly\|yearly` | Preview the Listing's automatic single-SkillApp subscription; add confirmation flags to purchase. |
| `loomloom subscription list` | List my subscriptions. |
| `loomloom subscription show <subscription-id>` | Inspect a subscription's returned state and details. |
| `loomloom subscription items <subscription-id> [--snapshot]` | List current members, or immutable purchase membership with `--snapshot`. |
| `loomloom subscription buy <bundle-id> --tier monthly\|yearly` | Preview a bundle subscription; add confirmation flags to purchase. |
| `loomloom subscription renew <subscription-id> --tier monthly\|yearly` | Preview renewal of an expired subscription against its bundle's current prices. |

Without `--confirm`, purchase and renewal commands return the selected tier and
bundle without submitting a purchase. Inspect the price/currency, duration,
members and bundle revision, then obtain explicit confirmation before adding
`--confirm --expected-revision <bundle-revision> --client-request-id <id>`.
`buy` takes a bundle ID; `renew` takes a subscription ID. `market subscribe`
resolves only the selected Listing's automatic bundle; use `subscription buy`
for a selected manual bundle.

On a revision/price conflict, inspect the new state and confirm it again. Keep
the request ID stable only for an identical retry of the confirmed purchase,
and check subscription state before retrying an ambiguous result. Purchase or
renewal does not execute a SkillApp: subscription coverage waives applicable
creator call fees, while model/API usage remains billed separately. Later
execution still requires the normal quote and confirmation flow.

Bundle/subscription lists and member lists use `--page-size` (default 20,
1–100) and `--page-token` from the returned `nextPageToken`. This token contract
is separate from the unified catalog's `--page`/`--page-size` pagination.

## 10. Market (Create workflows)

Typical flow
> confirm → publish → review → earnings

| Command | Description |
|---|---|
| `loomloom listing publish <template-id> --template-version-id <id> --display-name <name> --task-fixed-fee <amount>` | Submit a template version for Market review after confirmation. Use normal currency units such as `--task-fixed-fee 0.5`. |
| `loomloom listing publish <template-id> --listing-id <listing-id> --template-version-id <new-id> ...` | Submit a new version for an existing listing after confirmation. |
| `loomloom listing publish <template-id> --template-version-id <id> --display-name <name> --task-fixed-fee 0 --pay-per-use=false --subscription=true --subscription-tiers-file <tiers.json>` | Submit a subscription-only first publication with initial prices in the same request. |
| `loomloom listing payment-settings <listing-id> --pay-per-use=<bool> --subscription=<bool> --expected-revision <revision> [--subscription-tiers-file <tiers.json>]` | Update payment modes; initial tiers only initialize an automatic bundle without existing prices. Use the payment-settings revision. |
| `loomloom listing list` | List my Market listings. |
| `loomloom listing show <listing-id>` | Show one of my listings. |
| `loomloom listing versions <listing-id>` | List versions of one of my listings. |
| `loomloom listing download-skill-package <listing-id> --version-id <skill-package-version-id> --output-file <zip>` | Save a specific Skill Package version ZIP of one of my listings without installing it. |
| `loomloom listing update-skill-package <listing-id> [--skill-package-archive-hash <hash> --skill-package-validation-id <id>] [--request-id <id>]` | Submit a Skill Package update for an already published Listing. Supply archive hash and validation ID together for an exact candidate; omit both for `auto`. A request ID is generated if omitted. |
| `loomloom listing update <listing-id>` | Submit public name, description, category, value details or update summary for review after confirmation. |
| `loomloom listing unlist <listing-id>` | Stop new executions of a listing after confirmation. |
| `loomloom listing relist <listing-id>` | Restore a previously unlisted listing after confirmation. |
| `loomloom listing withdraw <listing-id>` | Withdraw the pending review request for a listing after confirmation. |
| `loomloom creator earnings [--source all\|pay-per-use\|subscription]` | List Billing-posted creator income. The default `all` includes settled pay-per-use income and released subscription income. |
| `loomloom creator transactions` | List Market transaction facts; use `--source subscription` for subscription purchase/release/reversal projections. |
| `loomloom creator review list` | List my review requests. |
| `loomloom creator review get <review-request-id>` | Show one review request. |
| `loomloom creator review withdraw <review-request-id>` | Withdraw a pending review request after confirmation. |

### Creator subscription bundles

| Command | Description |
|---|---|
| `loomloom creator bundle list [--name <name>] [--status draft\|published\|unlisted]` | List my automatic and manual bundles. |
| `loomloom creator bundle show <bundle-id>` | Read saved prices, state and current bundle revision. |
| `loomloom creator bundle list-available` | List owned SkillApps eligible for manual bundle membership. |
| `loomloom creator bundle create --name <name> --client-request-id <id> [--description <text>]` | Create an empty manual draft; retain the request ID for identical retries. |
| `loomloom creator bundle items <bundle-id>` | List current bundle members. |
| `loomloom creator bundle update <bundle-id> --name <name> --expected-revision <revision> [--description <text>]` | Replace the name and description; omission of description sends an empty string. |
| `loomloom creator bundle add-item <bundle-id> --listing-id <listing-id> --expected-revision <revision>` | Atomically add eligible members to a manual bundle; repeat the Listing flag or use comma-separated IDs. |
| `loomloom creator bundle set-tier <bundle-id> --tier monthly\|yearly --price <amount> --currency CNY --enabled=<bool> --expected-revision <revision>` | Create or change an automatic/manual bundle's tier price or enabled state. |
| `loomloom creator bundle publish <bundle-id> --expected-revision <revision>` | Publish or reopen sales, subject to current member and enabled-tier checks. |
| `loomloom creator bundle unlist <bundle-id> --expected-revision <revision> [--reason <text>]` | Stop new sales while preserving existing subscriptions; reason defaults to `creator_unlisted`. |

Automatic bundles identify their one source Listing with `sourceListingId` and
are initialized through Listing payment settings/publication. For a manual
bundle, follow `list-available` → confirm/create → confirm/add-item →
confirm/set-tier → confirm/publish. Each mutation needs its own current bundle
revision: use the returned revision or read `creator bundle show` before the
next change. Never guess or automatically increment a revision after conflict.
The bundle revision is distinct from the Listing payment-settings revision.

Confirm creator bundle mutations before executing them. Creating a draft is
not publication, changing a tier does not reprice existing purchases, and
unlisting sales does not revoke existing subscription rights. To preserve a
bundle description during `update`, pass its current value explicitly.
Creator bundle `list`, `list-available`, and `items` use token pagination
(`--page-size` default 20, range 1–100; `--page-token` from `nextPageToken`).

### Initial subscription prices

`--subscription` selects a payment mode. `--task-fixed-fee` sets the creator's
pay-per-use call fee; it is not a monthly or yearly subscription price.
Publication still requires an explicit `--task-fixed-fee`, even when
`--pay-per-use=false`; use `--task-fixed-fee 0` when no per-call fee is intended.

Use `--subscription-tiers-file` on `listing publish` for a new Listing, or on
`listing payment-settings` to initialize a missing or empty automatic bundle.
It requires `--subscription=true` and a file containing one JSON array:

```json
[
  {"tierType":"monthly","price":{"amount":"0.01","currency":"CNY"},"enabled":true},
  {"tierType":"yearly","price":{"amount":"0.02","currency":"CNY"},"enabled":false}
]
```

See [the initial-tier example](../../examples/subscriptions/initial-tiers.json).
Only `monthly` and `yearly` are supported, each at most once. Amounts must be
non-negative decimal **strings** with at most four decimal places and currency
`CNY`. A free tier must explicitly set `"amount":"0"`. Every tier must explicitly
set boolean `enabled`; omission or `null` is a local input error. Invalid files,
unknown fields, duplicate types, missing prices, other currencies, negative
amounts, excess precision, and overflow fail locally before any HTTP request.
An explicitly supplied `null` or empty array is rejected locally; omitting the
flag omits `subscriptionTiers` from the request.

A zero subscription price does not imply zero model/API execution cost. Inspect
the selected subscription price before purchase, and obtain an execution quote
before a later hosted run.

The CLI sends initial tiers and payment modes together; it does not first enable
subscription and then issue separate price writes. At least one tier must be
enabled. The Server enforces this rule and returns HTTP 409 with business code
`subscription_tier_required` when no usable tier exists, including an all-disabled
file. The CLI exits non-zero and preserves the Server's message and code.

Existing Listings cannot pass initial tiers to `listing publish`. For an
automatic bundle that already has prices, use `creator bundle set-tier` with its
current **bundle** `--expected-revision`; `payment-settings` uses a separate
payment-settings revision. The Server rejects initial prices that would overwrite
saved tiers. It also rejects stale revisions; the CLI does not retry with a newer
revision automatically. When publishing a new version of an existing Listing,
omit unchanged payment flags to preserve its saved modes; the Server still
checks its existing subscription prices.

After submission, read the returned `reviewRequestId` with `creator review get`.
Use `creator bundle list` and `creator bundle show` to read saved amounts,
currency, enabled state, and bundle revision; match `sourceListingId` to the
Listing. Pending review and an initialized draft bundle do not mean the product
is sellable. An initialized automatic bundle remains draft until an authorized
publication/approval makes it sellable. Public profile and Skill Package reviews
are separate from formal publication.

## Multi-step workflows

When building multi-step workflows, agents must treat CLI commands as a deterministic pipeline.

### General rules
- Use `--output json` when command output is passed into another command
- Never modify IDs (treat them as opaque values)
- Do not infer missing IDs — always read them from output
- Use returned identifiers exactly as provided by the CLI

### 1. TemplateSpec execution flow
> orchestration-input upload → inputFileId → required template-spec precheck → confirm → template-spec run

### 2. Run lifecycle flow
> confirmed template-spec run / run execute → runId → run watch / result commands

### 3. Listing review flow
> confirm → listing publish → reviewRequestId → creator review get/withdraw

Confirm before any listing or review state change, including `listing publish`, `listing update`, `listing unlist`, `listing relist`, `listing withdraw`, and `creator review withdraw`.

### 4. Market (JSON input) flow
> market quote → confirm → market run → runTransactionId and runId → usage get / run watch

### 5. Market (Workbook) flow
> market workbook quote → confirm → market workbook run → runTransactionId and runId → usage get / run watch / result-workbook

### Notes

- Text output uses labels such as `input_file_id`; JSON output uses Product API field names such as `inputFileId`.

- For `template submit-file`, `template-spec submit-workbook`, `run execute`, `template-spec run`, `market run`, and `market workbook run`, pass an explicit `--client-request-id`, retain it with the request, and reuse it only when retrying the identical payload.
- Use a new ID if the payload changes.
- Do not blindly retry paid or remote-state-changing commands after an ambiguous failure — first check whether the original request succeeded.
