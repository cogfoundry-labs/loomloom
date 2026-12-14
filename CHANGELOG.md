# Changelog

All notable changes to LoomCog are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> LoomCog is in beta (0.x). Minor versions may include breaking changes; these
> are called out under **Changed** and in the corresponding
> [release notes](https://github.com/cogfoundry-labs/LoomCog/releases).
> Entries below were reconstructed from git history and release tags.

## [Unreleased]

## [v0.11.0] - 2026-12-14

### Changed
- **Project and CLI rebrand (`loomloom` → `LoomCog`)**:
  - Renamed the repository identity to `cogfoundry-labs/LoomCog` (and Gitee/GitLab mirrors to `cogfoundry/LoomCog`).
  - Renamed the Go module path to `github.com/cogfoundry-labs/LoomCog/src/cli`, CLI binary and root command to `loomcog`, release archives to `loomcog-<os>-<arch>.tar.gz`/`.zip` and `loomcog-skills.tar.gz`/`.zip`, Homebrew formula to `cogfoundry-labs/tap/loomcog`, npm distribution packages to `@cogfoundry/loomcog` (plus `@cogfoundry/loomcog-<os>-<cpu>` platform packages), and bundled Agent Skill to `loomcog`.
  - Updated user configuration directory to `loomcog` while keeping existing `LOOMLOOM_*` environment variables and remote Server API endpoints unchanged. Previous `loomloom` installations are not migrated automatically; uninstall legacy `loomloom` packages/skills before installing `loomcog` (see [installation.md](docs/quick-start/installation.md#migrating-from-loomloom)).

## [v0.10.0] - 2026-12-09

Verified against LoomLoom Server `v0.24.0` and `v0.24.1`.

### Added
- `loomloom output list` and `loomloom output download`: unified deliverable
  read and batch download commands supporting both file deliverables and
  structured value deliverables (`file | value`) with cross-platform MIME
  extension resolution and keyset pagination.

### Changed
- `loomloom artifact list` and `loomloom artifact download` now traverse all
  result pages automatically instead of truncating at the first page, and align
  with the explicit `DeliverableSlot` contract (`outputKey` / `deliverables`).

### Added (historical unreleased)
- `run step-executions <run-id>` lists each node execution of your own
  template's Run: inputs, outputs, Code error tracebacks, model usage, and every
  Loop round's state and decision.
- Code and Loop authoring and run results: `template-spec docs code` walks
  through hosted Code steps, conditions, and bounded Loop rework, with valid and
  invalid examples; `run` reads Code values and Loop results. Previously only in
  the 0.6.2 betas.
- The bundled Agent Skill authors deterministic processing, conditions, and
  bounded rework as hosted Code and Loop steps when the target Server accepts
  them, instead of treating them as Agent-assisted local work.
- `template-spec preview` serves a tiny loopback page; the browser loads an independently published HTTPS viewer. Drafts and session credentials stay local, with no embedded UI package, cloud identity or contract lookup.
- `template-spec view-link` returns a Server-provided URL for one exact saved
  private version without creating a temporary preview. Agent guidance explains
  the separate viewing, validation, saving, and execution steps.
- `listing publish` and `listing payment-settings` accept
  `--subscription-tiers-file` to send initial monthly/yearly prices atomically
  with subscription mode. Strict JSON and money validation preserves explicit
  disabled tiers and zero prices; later repricing continues through the
  revision-checked bundle tier command.
- `template-spec authoring-context` now exposes dynamic Capability Profile
  definitions, operations defaults, default-model availability, and fixed
  input/output ports for text, image, and video authoring.
- The bundled LoomLoom Agent Skill now selects dynamic multimedia Profiles when
  callers need a replaceable model set, while retaining Fixed Model Contracts
  for exact-model or dedicated-interface workflows.

### Changed
- Release model: only `vX.Y.Z` and `vX.Y.Z-beta.N` tags; minor releases are cut
  from `main`, patch releases from `release/X.Y` with fixes cherry-picked from
  `main`, and a stable tag must point at its highest beta. See
  [RELEASING.md](RELEASING.md).
- Local draft preview defaults to the ShengSuanYun production viewer. Explicit
  `--viewer-url` overrides `LOOMLOOM_VIEWER_BOOTSTRAP_URL`, which overrides the
  built-in default; cloud Server and API credentials remain independent.
- Agent authoring now explicitly hands off the local draft preview link before
  review and saving. Setup documents the separate viewer URL and same-version
  CLI/Skill Beta installation; preview readiness is not browser rendering.
- `template-spec create` and `create-version` include the exact saved-version
  view link when available. Link lookup failures preserve save success and IDs,
  so callers can retry only `view-link` without duplicating a version.
- `creator earnings` now reads Billing-authoritative posted income, defaults to
  both pay-per-use and released subscription sources, and supports stable page
  tokens without switching to the subscription accrual endpoint.
- Subscription ID filtering remains transaction-specific; use
  `creator transactions --source subscription --subscription-id <id>` instead
  of the removed `creator earnings --subscription-id` combination.
- The text authoring-context table includes dynamic Profile details while
  retaining the existing identity and legacy contract columns.
- `capability resolve` text output no longer appends an empty revision suffix to
  dynamic Profile IDs.

### Fixed
- npm release uploads platform packages concurrently, retries stale dist-tag
  reads, and reuses the correct artifact when failed jobs are rerun.
- TemplateSpec docs, examples, and the bundled Skill now match the Server's
  Loop contract: `control` with a required `control.decision` is the only exit
  form, and the retired top-level `until`/`decision` are rejected. Code docs
  describe the single `python@1` runtime (Pillow, numpy, pydantic, jinja2,
  PyAV), `resourceClass`, Loop `when`, and outer-step reads. 0.7.0-beta.1
  still documented `until`/`decision`.

### Security
- Updated npm release tooling to npm 11.21.1 and replaced Verdaccio with a
  loopback-only Registry fixture for offline distribution tests. CI and
  publication use the same pinned npm version and retain the security audit.

## [0.9.0-beta.1] - 2026-12-04

### Added
- `loomloom input-asset upload` sends files directly to object storage when
  the server supports direct upload, then registers the asset for use in task
  inputs. It falls back to streaming when the server does not support direct
  upload or has disabled it.

### Fixed
- Input uploads accept audio files up to 50 MiB. The limits for video and
  other files are 200 MiB and 10 MiB, respectively.
- Direct uploads apply timeouts to each network phase, retry transient
  registration failures with backoff, and keep signed upload URLs out of
  transport errors.

## [0.8.0-beta.2] - 2026-11-19

### Added
- TemplateSpec documentation, examples, and the bundled Agent Skill now cover
  optional `deliveryOutputs`: authors can name final deliverables by selecting
  a root step and its output port. Templates without this declaration remain
  supported; changing the selection requires a new template version.
- Regression coverage verifies that validation, creation, export, editing,
  version saving, and local preview preserve the declaration. Opt-in integration
  tests cover server authoring and declared-output execution.

## [0.8.0-beta.1] - 2026-11-10

### Added
- `market check-balance` checks the current balance against the creator call fee.
- `market model-cost-range` and `template model-cost-range` query historical
  per-task model fee ranges for Market SkillApps and official templates.

### Changed
- Market usage output shows actual creator call fees, model fees, the final
  payable amount, and settlement status.
- Updated the bundled Agent Skill's confirmation flow, balance checks, and
  platform-specific recharge guidance.

### Removed
- The legacy `run submit` command. Use `run validate`, `run precheck`, and
  `run execute` for validation, precheck, and submission respectively.

## [0.3.3] - 2026-08-26

### Added
- Capability-oriented template discovery: `loomloom capability resolve` surfaces
  the capability inputs a template requires before you run it.

### Changed
- TemplateSpec v1 → v2 upgrades now preserve the original semantics instead of
  silently normalizing them.

### Fixed
- Vision profile artifact ports (e.g. image inputs) are no longer dropped when a
  spec is compiled.
- Stopped emitting model-availability fields that were removed from the catalog.

### Community examples
- redesign-lab: reconstruct the full "before" hero (not just its video) for
  sites whose CSP blocks framing.

## [0.3.2] - 2026-08-25

### Documentation
- Clarified where the loomloom Agent Skill must be installed for each agent
  (the `--skill-dir` root), across the README and installation guide.

## [0.3.1] - 2026-08-25

### Added
- Authoring context now exposes model step types.

### Documentation
- Added a migration guide for v1 media templates.

### Community examples
- redesign-lab: added the tabbyml.com case study; decoupled the compare
  widget's before/after content types and added a video fallback for
  CSP-blocked embeds.

## [0.3.0] - 2026-08-24

### Added
- TemplateSpec v2, now server-authoritative.
- Redesign Lab community example under `examples/community/redesign-lab`.

### Documentation
- RFC-0003: model catalog strategy.
- Complete CLI flag and shell-completion reference.
- README: CI/activity badges, DeepWiki, and a "Hot topics" section.

## [0.2.2] - 2026-08-11

### Changed
- Repository reorganized (phase I) around a single, unified loomloom skill
  distribution path (`skills/loomloom`).

### Documentation
- RFC-0001 (intent-first CLI) and RFC-0002 (command model, output, migration),
  plus a CLI cheat sheet.
- README and reference-doc restructure.

### Fixed
- Hardened the release mirror CI; extended Gitee synchronization timeouts.

## [0.2.1] - 2026-08-06

First public beta release.

### Added
- Multi-platform browser authentication (`loomloom login` / `loomloom logout`).

### Documentation
- Gitee fallback and platform API guidance.

### Fixed
- Uninstall preserves user files.
- Homebrew release downloads are resilient to transient failures.
- Release-tag commits are compared across mirrors before publishing.

## [0.2.0] - 2026-08-03

### Added
- Multiple named server profiles; `loomloom server list` / `use` / `remove`.
- Credentials (browser and token) are bound to the selected server.
- CogFoundry platform setup guidance.

### Fixed
- Safer uninstall path handling; clean uninstall state.
- Gitee prerelease publish and install.
- Skill responses match the user's language.
- Market public input schema is preserved through authoring.

## [0.1.5] - 2026-07-24

Consolidates the 0.1.1–0.1.5 patch series.

### Added
- Browser-based login (`loomloom login` / `loomloom logout`).
- Staged official template execution.
- Skill test-execution mode, gated on a confirmed non-zero precheck.

### Documentation
- Bilingual (English / Simplified Chinese) TemplateSpec handbook.
- Reference-doc restructure; added community health files.

### Fixed
- Numerous Gitee release-mirror reliability fixes (idempotent republishing,
  interrupted-transfer retries, empty-response handling).
- Published release assets are kept immutable.
- Removed the ripgrep release dependency.

## [0.1.0] - 2026-07-09

Initial release.

### Added
- loomloom CLI and the bundled loomloom Agent Skill.
- TemplateSpec authoring and execution.
- Market pricing shown in user-facing money units.

[Unreleased]: https://github.com/cogfoundry-labs/LoomCog/compare/v0.11.0...HEAD
[v0.11.0]: https://github.com/cogfoundry-labs/LoomCog/compare/v0.10.0...v0.11.0
[v0.10.0]: https://github.com/cogfoundry-labs/LoomCog/compare/v0.9.0...v0.10.0
[0.9.0-beta.1]: https://github.com/cogfoundry-labs/loomloom/compare/v0.8.0...v0.9.0-beta.1
[0.8.0-beta.1]: https://github.com/cogfoundry-labs/loomloom/releases/tag/v0.8.0-beta.1
[0.3.3]: https://github.com/cogfoundry-labs/loomloom/compare/v0.3.2...v0.3.3
[0.3.2]: https://github.com/cogfoundry-labs/loomloom/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/cogfoundry-labs/loomloom/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/cogfoundry-labs/loomloom/compare/v0.2.2...v0.3.0
[0.2.2]: https://github.com/cogfoundry-labs/loomloom/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/cogfoundry-labs/loomloom/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/cogfoundry-labs/loomloom/compare/v0.1.5...v0.2.0
[0.1.5]: https://github.com/cogfoundry-labs/loomloom/compare/v0.1.0...v0.1.5
[0.1.0]: https://github.com/cogfoundry-labs/loomloom/releases/tag/v0.1.0
