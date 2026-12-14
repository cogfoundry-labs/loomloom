# CLI

Use this reference whenever an exact CLI command, flag, returned ID, JSON output, supported capability, or error-recovery decision is needed.

## Contents

- [Inspect current syntax and inputs](#inspect-current-syntax-and-inputs)
- [Command chaining](#command-chaining)
- [Error recovery](#error-recovery)
- [Current CLI capabilities](#current-cli-capabilities)

## Inspect Current Syntax And Inputs

- Command syntax, positional arguments, and flags: `loomcog <command> --help`
- TemplateSpec JSON contract: `loomcog template-spec docs spec`
- TemplateSpec patterns: `loomcog template-spec docs examples`
- Natural-language authoring: `loomcog template-spec docs conversation`
- Official-template fields: `loomcog template schema <template-id> --output json`
- Market public fields: `loomcog market show <listing-id> --output json`
- Workbook input shape: download the workbook and inspect its headers/instructions
- Machine-readable chaining: use `--output json`

Common persistent flags:

- `--server <url>` / `-s`: use the specified LoomCog Server for this command
- `--token <token>` / `-t`: use the specified Bearer Token for authentication; treat it as a sensitive credential
- `--timeout <duration>`: set the per-request HTTP timeout; the default is `30s`
- `--output text|json` / `-o`: select text or JSON output
- `--verbose` / `-v`: write diagnostic logs to stderr

`loomcog --version` prints the CLI version and exits.

Treat CLI help and returned service data as authoritative for syntax, IDs, state, and available fields. Do not invent a flag or field from memory.

## Command Chaining

Preserve exact values:

- `orchestration-input upload` → `inputFileId` → private precheck/run `--input-file-id`
- hosted submission → `runId` → `run watch`, `run get`, `run result-rows`, `run result-workbook`; author debugging → `run step-executions`
- `listing publish` → `reviewRequestId` → creator review commands
- `market run` / `market workbook run` → `runTransactionId` and `runId` → usage/run/result commands

Never convert `inputAssetId` (`ia_xxx`) into `inputFileId`, and never guess an ID from a display name.

For execution commands, pass an explicit `--client-request-id`. Reuse it only for an identical retry of the same confirmed request after an ambiguous failure. A new confirmation or changed payload requires a new ID.

## Error Recovery

- Failed `market model-cost-range` lookup: use the unavailable-history fallback in `billing.md` and continue confirmation.
- Local flag, file, JSON, workbook, or schema error: correct the input and retry; do not run `doctor` automatically.
- Authentication, endpoint, network, service-version, or unexpected service error: run `loomcog doctor`.
- Ambiguous paid or remote-state-changing failure: query the relevant run, Listing, usage transaction, or review state before retrying.
- Never invent missing IDs, hidden step IDs, fee fields, server state, or a successful outcome.

Translate developer fields into user-facing language unless raw JSON/API details were requested. For example:

- `forced_unlisted` → forcibly removed from the Market and currently unavailable
- `reviewStatus=rejected` → review was not approved
- `executionAvailabilityStatus=blocked` → currently unavailable to run

Keep raw field names for internal command chaining, not ordinary user summaries.

## Current CLI Capabilities

### Environment and inputs

- `loomcog login [--no-browser] [--login-timeout <duration>]`
- `loomcog logout`
- `loomcog doctor`
- `loomcog balance`
- `loomcog doctor --server <url> [--name <profile>] --output json`
- `loomcog server list`
- `loomcog server use <name-or-server>`
- `loomcog server remove <name-or-server>`
- `loomcog input-asset upload <file>`
- `loomcog orchestration-input upload <file.jsonl>`

When no Server profile is selected, bare `loomcog login` offers the preset-platform selector only in an interactive terminal. Agents, CI jobs, piped commands, and `--output json` invocations must first obtain the user's platform choice and then pass the matching preset Server with `--server`; never treat an implicit fallback as platform selection. Browser login is supported for the ShengSuanYun and CogFoundry presets. Custom Servers use explicit API Token authentication.

`login` waits up to five minutes for browser authorization by default. `--login-timeout` changes that human authorization window. The global `--timeout` flag remains the per-request HTTP timeout and applies to both the authorization-code exchange and credential verification. Non-positive values are invalid. A login profile is saved and activated only after the returned credential passes verification against the selected Server.

On successful `login --output json`, the `token` field is masked and is not a reusable credential. Do not extract, persist, or present it as an API Token. Login failures use a non-zero exit status and stderr; do not assume every failure is a JSON object.

`logout` removes only the saved browser credential for the selected Server profile. It does not remove the profile or any environment API Token; follow the cleanup rules in `setup.md` when the user requests those additional changes.

### Official templates

- `loomcog template list`
- `loomcog template schema <template-id>`
- `loomcog template model-cost-range <template-id> [--version <vN>]`
- `loomcog template download <template-id>`
- `loomcog template validate-file <template-id> <xlsx-path>`
- `loomcog template precheck-file <template-id> <xlsx-path>`
- `loomcog template submit-file <template-id> <xlsx-path> --client-request-id <id>`
- `loomcog template backfill-results <run-id> <xlsx-path>`

### TemplateSpec and private templates

- `loomcog capability resolve --input <modality> --output-modality <modality> --output json`
- `loomcog template-spec docs [spec|authoring|examples|conversation|all]`
- `loomcog template-spec check <spec.json>`
- `loomcog template-spec models <text-generate|image-generate|video-generate>`
- `loomcog template-spec authoring-context --output json`
- `loomcog model types --output json`
- `loomcog model list --step-type <step-type> --output json`
- `loomcog template-spec contracts <model-id>`
- `loomcog template-spec create <spec.json>`
- `loomcog template-spec create-version <template-id> <spec.json>`
- `loomcog template-spec list`
- `loomcog template-spec get <template-id>`
- `loomcog template-spec versions <template-id>`
- `loomcog template-spec get-version <template-id> <version-id> [-f spec.json]`
- `loomcog template-spec preview <spec.json> [--viewer-url <HTTPS bootstrap>] [--no-open] [--title <title>]`
- `loomcog template-spec view-link <template-id> <version-id>`
- `loomcog template-spec download-workbook <template-id> <version-id>`
- `loomcog template-spec validate-workbook <template-id> <version-id> <xlsx-path>`
- `loomcog template-spec precheck-workbook <template-id> <version-id> <xlsx-path>`
- `loomcog template-spec submit-workbook <template-id> <version-id> <xlsx-path> --client-request-id <id>`
- `loomcog template-spec precheck <template-id> --version-id <version-id> --input-file-id <input_file_id>`
- `loomcog template-spec run <template-id> --version-id <version-id> --input-file-id <input_file_id> --client-request-id <id>`

`capability resolve` is the primary task-oriented discovery entry. It asks the
current Server to map input/output modalities to authorable Capability Profiles
and Fixed Model Contracts. A `supported` result describes TemplateSpec
authoring eligibility, not balance, channel capacity, or instantaneous provider
availability. Agents should use the returned match before choosing lower-level
commands.

`template-spec preview --output json` is a long-running NDJSON stream, not a
single JSON response. Keep its process alive while editing; return `ready.viewUrl`
before waiting for completion. Preview uses the ShengSuanYun production viewer
by default; `--viewer-url` overrides `LOOMLOOM_VIEWER_BOOTSTRAP_URL`, which
overrides that default. It does not save or run the draft. Read
[workflow-preview.md](workflow-preview.md) for lifecycle, errors, and cleanup.
`view-link` returns one exact saved version's link and needs no active preview.

`template-spec authoring-context` is the lower-level target-environment query
for all Capability Profiles. For a dynamic Profile it returns the stable
`profileId`, fixed input/output `definition`, current operational default and
`defaultModelAvailable`, plus the live `eligibleModels`. Dynamic Profiles have
no authoring revision; normal authoring submits only `profileId` and omits
`profileRevision`. Use this command for diagnosis or full Profile inventory;
normal authoring should consume the Profile returned by `capability resolve`.

`template-spec contracts` lists enabled per-model `fixedModelContract`
authoring contracts. It is not a general model-usability check. In particular,
`text-generate` models normally return no per-model contracts because private
text Steps use the shared `capabilityProfile` shown by
`loomcog template-spec docs examples`. Do not report text authoring as
unavailable solely because `template-spec contracts <text-model-id>` is empty.

`template-spec check` calls the selected LoomCog Server and uses the same
current contract-authority resolver as version creation. It is not an offline
schema check. A successful check is evidence for that Server at that time;
version creation validates again because authoring authority can change.

`template-spec get-version` returns the stored owner-visible authoring spec for
one immutable historical version. It intentionally does not return the frozen
execution bundle or apply current TemplateSpec rules to historical authoring.
Successful readback means only that the stored authoring is a JSON object. Use
`-f` to save `canonicalSpec` as a JSON file before a manual v1-to-v2 rewrite;
run `check` separately only for the rewritten v2 candidate, and never overwrite
the historical version.

### Runs and artifacts

- `loomcog run validate <template-id> -f <rows.json-or-jsonl>`
- `loomcog run precheck <template-id> -f <rows.json-or-jsonl>`
- `loomcog run execute <template-id> -f <rows.json-or-jsonl> --client-request-id <id>`
- `loomcog run list`
- `loomcog run get <run-id>`
- `loomcog run step-executions <run-id> [--task-id <id>] [--page-size <n>] [--page-token <token>]` (own template runs only: node inputs/outputs, Code error traceback, Loop rounds)
- `loomcog run watch <run-id>`
- `loomcog run result-rows <run-id>`
- `loomcog run result-workbook <run-id>`
- `loomcog artifact list <run-id>`
- `loomcog artifact download <run-id>`

### Catalog

- `loomcog model list --step-type <step-type>`
- `loomcog asset list`

`asset list` aggregates private templates and Market SkillApps; it does not include official templates.

### Market buyer and usage

- `loomcog market list [--keyword <text>] [--category <code>] [--sort-by default|usage|newest] [--page <n>] [--page-size <1-15>]`
- `loomcog market show <resource-id> [--source market|official]`
- `loomcog market quote <listing-id> --input-file <request.json>`
- `loomcog market check-balance --call-fee <amount> --currency <currency>`
- `loomcog market model-cost-range <listing-id> [--listing-version-id <version-id>]`
- `loomcog market run <listing-id> --input-file <request.json> --confirm --client-request-id <id>`
- `loomcog market workbook download <listing-id> --output-file <xlsx>`
- `loomcog market workbook validate <listing-id> --file <xlsx>`
- `loomcog market workbook quote <listing-id> --file <xlsx>`
- `loomcog market workbook run <listing-id> --file <xlsx> --confirm --client-request-id <id>`
- `loomcog usage list`
- `loomcog usage get <run-transaction-id>`

### Subscription buyers

- `loomcog market bundle list [--creator-id <user-id>] [--name <name>]`
- `loomcog market bundle show <bundle-id>`
- `loomcog market bundle items <bundle-id>`
- `loomcog market subscribe <listing-id> --tier monthly|yearly [--confirm --expected-revision <bundle-revision> --client-request-id <id>]`
- `loomcog subscription list`
- `loomcog subscription show <subscription-id>`
- `loomcog subscription items <subscription-id> [--snapshot]`
- `loomcog subscription buy <bundle-id> --tier monthly|yearly [--confirm --expected-revision <bundle-revision> --client-request-id <id>]`
- `loomcog subscription renew <subscription-id> --tier monthly|yearly [--confirm --expected-revision <bundle-revision> --client-request-id <id>]`

Without `--confirm`, purchase and renewal commands return the selected tier and
bundle for price inspection without submitting a purchase. Read `market.md`
and `billing.md` before confirming a purchase or renewal. Renewal takes a
subscription ID, while purchase takes a bundle ID; `market subscribe` resolves
the Listing's automatic bundle. `subscription items --snapshot` reads the
immutable purchase membership rather than current bundle members.

Subscription and bundle lists, `market bundle items`,
`creator bundle list-available`, `creator bundle items`, and
`subscription items` use `--page-size` (default 20,
1–100) and `--page-token`. Read `nextPageToken` from the previous response;
these commands do not use `market list`'s page-number pagination.

### Market creator

- `loomcog listing publish <template-id> --template-version-id <id> --display-name <name> --task-fixed-fee <amount>`
- `loomcog listing publish <template-id> --template-version-id <id> --display-name <name> --task-fixed-fee 0 --pay-per-use=false --subscription=true --subscription-tiers-file <tiers.json>`
- `loomcog listing payment-settings <listing-id> --pay-per-use=<bool> --subscription=<bool> --expected-revision <revision> [--subscription-tiers-file <tiers.json>]`
- `loomcog creator bundle list`
- `loomcog creator bundle show <bundle-id>`
- `loomcog creator bundle set-tier <bundle-id> --tier monthly|yearly --price <amount> --currency CNY --enabled=<bool> --expected-revision <bundle-revision>`
- `loomcog creator bundle list-available`
- `loomcog creator bundle create --name <name> --client-request-id <id> [--description <text>]`
- `loomcog creator bundle items <bundle-id>`
- `loomcog creator bundle update <bundle-id> --name <name> --expected-revision <bundle-revision> [--description <text>]`
- `loomcog creator bundle add-item <bundle-id> --listing-id <listing-id> --expected-revision <bundle-revision>`
- `loomcog creator bundle publish <bundle-id> --expected-revision <bundle-revision>`
- `loomcog creator bundle unlist <bundle-id> --expected-revision <bundle-revision> [--reason <text>]`
- `loomcog listing list`
- `loomcog listing show <listing-id>`
- `loomcog listing versions <listing-id>`
- `loomcog listing download-skill-package <listing-id> --version-id <skill-package-version-id> --output-file <zip>`
- `loomcog listing update-skill-package <listing-id> [--skill-package-archive-hash <hash> --skill-package-validation-id <id>] [--request-id <id>]`
- `loomcog listing update <listing-id>`
- `loomcog listing unlist <listing-id>`
- `loomcog listing relist <listing-id>`
- `loomcog listing withdraw <listing-id>`
- `loomcog creator earnings [--source all|pay-per-use|subscription] [--limit 1..100] [--page-token <token>]`
- `loomcog creator transactions [--source pay-per-use|subscription]`
- `loomcog creator review list`
- `loomcog creator review get <review-request-id>`
- `loomcog creator review withdraw <review-request-id>`

`listing publish` and `listing update` accept `--category`, `--target-audience`,
`--problem-solved`, repeatable `--scenario`, `--not-suitable-for`, and
`--update-summary` for review. Read `market.md` for omission, clearing, merging,
and the pending-category readback limitation.

`creator bundle list` also accepts `--name` and `--status draft|published|unlisted`.
Read current bundle revision before each mutation; it is distinct from the
Listing's payment-settings revision. `add-item` accepts repeated `--listing-id`
flags or comma-separated IDs and applies only to manual bundles. `update`
requires a name and sends an empty description when `--description` is omitted;
pass the current description explicitly to preserve it. Follow `market.md` for
bundle creation, publication, and existing-subscription behavior. Read
`local-skills.md` before `listing update-skill-package`; archive hash and
validation ID must be supplied together, and omission selects `auto` mode.

### Local Agent Skills

- `loomcog skill package private upload <template-id> --file <agent-created.zip>`
- `loomcog skill package private show <template-id>`
- `loomcog skill package private download <template-id> --output-file <zip>`
- `loomcog skill package private detach <template-id> [--expected-archive-hash <hash> --expected-validation-id <id>]`
- `loomcog skill package install market <listing-id> --skill-root <current-agent-skill-root>`
- `loomcog skill package install official <template-slug> --skill-root <current-agent-skill-root>`

#### Legacy wrappers (compatibility)

These commands belong to the local-wrapper workflow described in [local-skills.md](local-skills.md). Use the ZIP commands above for Market and official-template package installation; wrapper uninstall does not support installed ZIP packages.

- `loomcog skill install market <listing-id> --agent <agent> --output-dir <dir>`
- `loomcog skill install template-spec <template-id> <version-id> --agent <agent> --output-dir <dir>`
- `loomcog skill uninstall --dir <skill-dir>`
