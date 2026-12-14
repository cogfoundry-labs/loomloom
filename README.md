# LoomCog

<p align="center">
    <img src="assets/images/banners/cover-loomloom-dark.svg" alt="LoomCog">
</p>

<div align="center">

<b>From gacha to mass production.</b><br>
AI workflow compiler and runtime.<br>
Compile prompts, skills, and agent workflows into versioned pipelines —<br>
run them in parallel, check every result, re-run only what fails.

[![Status: Beta](https://img.shields.io/badge/status-Beta-orange.svg)](#status)
[![CI](https://github.com/cogfoundry-labs/LoomCog/actions/workflows/ci.yml/badge.svg)](https://github.com/cogfoundry-labs/LoomCog/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/cogfoundry-labs/LoomCog)](https://github.com/cogfoundry-labs/LoomCog/releases)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://www.apache.org/licenses/LICENSE-2.0)
[![Last commit](https://img.shields.io/github/last-commit/cogfoundry-labs/LoomCog)](https://github.com/cogfoundry-labs/LoomCog/commits/main)
[![Open issues](https://img.shields.io/github/issues/cogfoundry-labs/LoomCog)](https://github.com/cogfoundry-labs/LoomCog/issues)
[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/cogfoundry-labs/LoomCog)

[Website](https://cogfoundry.ai) · [Docs](https://docs.cogfoundry.ai/documentation/overview/quickstart) · [Examples](#see-it-in-action) · [Discussions](https://github.com/orgs/cogfoundry-labs/discussions)

English | [简体中文](README.zh-CN.md)

</div>

---

> **Renamed:** `loomloom` is now **LoomCog**, and the CLI command is now `loomcog`. Existing `loomloom` installations keep working; to switch, uninstall `loomloom` before installing `loomcog`.

Generating one result with AI is easy. Delivering ten thousand that pass review is hard.

Code agents write new code every time they run. Workflow builders make you draw the graph by hand. **LoomCog compiles governed model calls**: every model or tool call becomes a managed unit with typed inputs, a cost budget, and a quality check, and the whole workflow is compiled into an explicit execution graph *before* anything runs. That is what makes batch AI work inspectable, recoverable, and cheaper the more you run it.

| | What we measured |
|---|---|
| **10x+ faster** | Concurrent scheduling across a wider model supply, measured on e-commerce image-set production |
| **20 → 4 issues per 100** | Same models, same inputs, side by side with a general-purpose agent — quality checks compiled in, failures re-run automatically |
| **Up to 80% lower compute cost** | Smart routing, prompt caching, and intermediate-result reuse; component-level benchmarks, savings depend on workload and history |

<sub>Internal benchmarks, 2026. Methodology available on request.</sub>

## Contents

- [Why LoomCog](#why-loomcog)
- [How LoomCog compares](#how-loomcog-compares)
- [What's new](#whats-new)
- [See it in action](#see-it-in-action)
- [Two levels of reusable capability](#two-levels-of-reusable-capability)
- [What's in this repository](#whats-in-this-repository)
- [Quick start](#quick-start)
- [Core concept: ManagedCall](#core-concept-managedcall)
- [How LoomCog works](#how-loomcog-works)
- [Your data](#your-data)
- [Status](#status)
- [Documentation](#documentation)
- [Contributing](#contributing)

## Why LoomCog

Foundation models are absorbing more of the work inside a single task: reasoning, structured output, tool loops, and even audio and video synthesis are collapsing into fewer, stronger model calls. LoomCog does not compete with that. The problems it addresses sit outside the model, around the *batch*:

1. **Defects leak through at scale.** At 95% accuracy per step, a batch of 1,000 ungated items still ships about 50 defective ones (simple arithmetic, for illustration).
2. **Models are poor judges of their own work.** A model grading its own output tends to favor it, so production sign-off requires deterministic rules and independent cross-model checks.
3. **The last mile can't be guaranteed by prompts alone.** Packaging text, logo and product drift, platform duplicate-content limits, and AI-content provenance and labeling rules that vary by region all need explicit checks and records.
4. **Model supply keeps changing.** APIs are deprecated, endpoints shut down, and prices shift; pipelines hardcoded to one vendor break.

LoomCog is the execution and governance layer beneath models and agents. Let Claude Code, Codex, or a frontier model do the reasoning and generation; hand batch delivery, independent checks, and run records to LoomCog.

## How LoomCog compares

| | Chatbot / MaaS | General agents (Claude Code, Codex) | Workflow builders (n8n, Dify) | **LoomCog** |
|---|---|---|---|---|
| **Execution** | Single-turn prompt | Plans at runtime, differently each run | Nodes wired by hand | **Compile once, run every row** |
| **Quality** | Human eyeballing | The agent grades itself | Custom scripts per flow | **Checks compiled into the pipeline** |
| **Failure recovery** | Re-prompt by hand | Restart the whole chain | Basic node retry | **Re-run only the failed row or step** |
| **Model coupling** | Single vendor | Tied to the agent's prompts and SDK | Per-node API bindings | **Routed across models; swap without rewriting the workflow** |

## What's new

- 🔍 **Workflow inspection** — [live local-file previews and saved-version Web links](docs/guides/workflow-preview.md). Local preview uses the ShengSuanYun hosted production viewer by default and needs no cloud Server or API key; an explicit `--viewer-url` can override it.
- 🖼️ [**image-lab**](examples/community/image-lab/) — a community skill: one image prompt → several alternatives across the best-fit models, behind one cost gate → [See the runs](#image-lab)
- 🎨 [**redesign-lab**](examples/community/redesign-lab/) — a community skill for exploring and building website redesigns → [See the runs](#redesign-lab)
- 🚀 **0.5.0** — SkillApp bundles now support subscriptions → [Release notes](https://github.com/cogfoundry-labs/LoomCog/releases/tag/v0.5.0)
- 💬 How should AI-native tools choose the right model for the work? → [Join the discussion](https://github.com/orgs/cogfoundry-labs/discussions/28)

## See it in action

Real AI work built with LoomCog. Every example links to its source.

### [Redesign Lab](examples/community/redesign-lab/)

Explore → choose → build

<table>
<tr>
<td width="50%">
<video src="https://github.com/user-attachments/assets/3c2c8fb7-68db-4e67-9514-fb93b91612b3" width="100%" controls></video>
<br>
<b><a href="https://maxaibuilds.github.io/aider-redesign/">Aider</a></b><br>
Website redesign
</td>
<td width="50%">
<video src="https://github.com/user-attachments/assets/9c00a067-a4d4-414f-ab00-efb7f8714600" width="100%" controls></video>
<br>
<b><a href="https://maxaibuilds.github.io/tabbyml-redesign/">TabbyML</a></b><br>
Website redesign
</td>
</tr>
</table>

### [Image Lab](examples/community/image-lab/)

One image brief → multiple model-generated alternatives, one cost gate.

<table>
<tr>
<td width="50%">
<video src="https://github.com/user-attachments/assets/087fe262-d154-48a6-9a62-efdf4361c3a3" width="100%" controls></video>
<br>
<b><a href="https://maxaibuilds.github.io/woolworths-trolley-hero/">Woolworths Editorial Catalogue</a></b>
</td>
<td width="50%">
<video src="https://github.com/user-attachments/assets/f1d670f1-d122-421b-bfa8-89624cdcce33" width="100%" controls></video>
<br>
<b><a href="https://maxaibuilds.github.io/zoro-robin-storyboard/">Zoro & Robin Storyboard</a></b>
</td>
</tr>
</table>

### [Buffett 4-Pillar US Equity Screener](https://github.com/gold3bear/loomloom-buffett-screener)

Batch research → parallel analysis → evidence audit. *Research workflow demo — not investment advice.*

<table>
<tr>
<td width="33%">
<a href="https://github.com/gold3bear/loomloom-buffett-screener"><img src="https://raw.githubusercontent.com/gold3bear/loomloom-buffett-screener/main/docs/images/nvda-decision-card.png" width="100%" alt="NVDA decision card"></a>
<br>
NVDA decision card
</td>
<td width="33%">
<a href="https://github.com/gold3bear/loomloom-buffett-screener"><img src="https://raw.githubusercontent.com/gold3bear/loomloom-buffett-screener/main/docs/images/evidence-audit-log.png" width="100%" alt="Evidence audit log"></a>
<br>
Evidence audit log
</td>
<td width="33%">
<a href="https://github.com/gold3bear/loomloom-buffett-screener"><img src="https://raw.githubusercontent.com/gold3bear/loomloom-buffett-screener/main/docs/images/intc-rejection.png" width="100%" alt="INTC rejection"></a>
<br>
INTC rejection
</td>
</tr>
</table>

More community examples land as they're built — [share yours](https://github.com/orgs/cogfoundry-labs/discussions).

## Two levels of reusable capability

LoomCog packages reusable AI work at two levels:

| Level | What it is | Where it lives |
|---|---|---|
| **1. Production-line Blueprint (LoomKit)** | A production line defined in **LoomCog Studio**: its stages, models, quality checks, budget, and review points. It is packaged as a `.loomkit` file that can be imported to restore the full production-line workspace. | Authored and run in LoomCog Studio. |
| **2. SkillApp** | A compiled, packaged, deployable unit with version history, access rights, optional IP protection, and monetization rules. | Invoked through the API, MCP, or CLI; installed into AI agents and apps; embedded in websites. |

A LoomKit is for **building and running a production line** in Studio; a SkillApp is for **deploying and distributing** the compiled result. Users of a SkillApp receive results, not your prompts or source.

## What's in this repository

LoomCog follows an open-core model: the CLI, the IR spec, and the examples are open source; compilation and the execution platform are hosted.

| Component | Where it lives |
|---|---|
| **LoomCog CLI** — author, validate, preview, compile, run, publish, and manage workflows | This repo · Apache-2.0 |
| **AI Work IR spec** — the open intermediate representation: Workflow IR today, Prompt IR planned | This repo · [IR spec](docs/ir-spec/en/README.md) |
| **Guides** — build a SkillApp (level 2), deploy it to the execution platform, use SkillApps | This repo · [docs](#documentation) |
| **Examples and community skills** | This repo · [examples/community](examples/community/) |
| **SkillCompiler** — compiles and optimizes workflows into execution graphs | Hosted by CogFoundry, called through the CLI |
| **Execution platform** — managed runtime, quality gates, metering, and settlement | Hosted by CogFoundry · enterprise license available |

The IR spec is open so that SkillApps stay portable and readable — agents, editors, and CI tools can inspect, generate, and version them. Compilation and execution run on CogFoundry's hosted services.

## Quick start

**Option 1 — let your AI assistant install it (recommended).** Open Claude Code, Codex, Cline, or OpenClaw and paste:

```text
Install LoomCog from:
https://github.com/cogfoundry-labs/LoomCog

Configure LoomCog:
Server:  https://loomloom.cogfoundry.ai/loom/v1
API Key: YOUR_API_KEY

After installation, run `loomcog doctor` to verify the setup.
```

Get your API key at [console.cogfoundry.ai/api-keys](https://console.cogfoundry.ai/api-keys). New accounts include starter credits.

**Option 2 — install it yourself** via npm (`npm install -g @cogfoundry/loomcog`) or the installation script — see the [installation guide](docs/quick-start/installation.md).

Once installed:

```sh
# Verify your setup
loomcog doctor

# Show available commands
loomcog --help

# Show help for a specific command, e.g. the market command
loomcog market --help
```

Then [create your first template](docs/guides/create-your-first-template.md) and [build your first SkillApp](docs/guides/build-your-first-skillapp.md).

## Core concept: ManagedCall

A model call is not an ordinary function call. It costs money, its output varies from run to run, and "returned successfully" does not mean "acceptable."

LoomCog treats each model or tool call as a **ManagedCall** — a governed unit with typed inputs and outputs, a cost budget, and a quality policy — and compiles the workflow into an explicit execution graph before anything runs. That makes it possible to:

- **run independent steps in parallel, safely** — dependencies are known up front;
- **check quality as part of the pipeline** — validation steps are compiled in, not bolted on;
- **recover locally** — re-run one failed row or step instead of the whole batch;
- **reuse intermediate results** — similar tasks share work, so larger batches cost less per item;
- **meter and settle every run** — cost and acceptance are recorded per call, per row;
- **reuse at two levels** — package a production line as a LoomKit in Studio, or ship the compiled workflow as a SkillApp that others can run without seeing inside.

## How LoomCog works

LoomCog treats AI work the way a traditional compiler treats source code: analyze it, optimize it, lower it to an intermediate representation, and produce something that runs.

During compilation, LoomCog analyzes the steps of your workflow, optimizes the workflow structure and model utilization, and produces reusable AI Work IR and an execution graph that runs on the CogFoundry execution platform.

<div align="center">
<strong>The same compiler pipeline — now for AI systems</strong>

<br />

<img src="assets/images/diagrams/ai-work-vs-software.svg"
     alt="The same compiler pipeline — now for AI systems"
     width="750" />

</div>

<div align="center">
<br />
<img src="assets/images/diagrams/ai-work-compiler-pipeline.svg"
     alt="The LoomCog AI workflow compilation pipeline"
     width="750" />
</div>

### CLI — your developer toolkit

The LoomCog CLI is the developer interface for defining, compiling, running, and managing AI workflows. It works alongside the AI agents and tools you already use — Claude Code, Codex, Cline, OpenClaw — and integrates with MCP-compatible environments.

Use the CLI to:

- define AI work as reusable AI Work IR — inputs, steps, models, checks, and outputs;
- validate and preview workflows locally, with live previews and saved-version links;
- compile and run workflows, debug failures, and test changes;
- package, version, publish, and distribute workflows as SkillApps.

Compilation and execution run on CogFoundry's hosted services; the CLI handles authoring, validation, previews, and publishing.

### AI Work IR — the intermediate representation

AI Work IR has two layers:

- **Workflow IR** describes how the work runs: steps, dependencies, models, checks, and budgets. This is what the current [IR spec](docs/ir-spec/en/README.md) defines.
- **Prompt IR** *(planned)* describes what each model call is asked to produce, in structured form rather than free text. In video, Prompt IR is a structured visual description of the content to be generated. Natural-language requests are first turned into Prompt IR; the compiler then compiles Prompt IR into each model's own prompt dialect. You describe the content once, and the same description can target different models.

Like the IR produced by a software compiler, Workflow IR is the inspected, optimized form of your workflow. It models step dependencies explicitly, so the runtime can run independent steps together and never start a step before its inputs are ready.

```mermaid
flowchart LR
    A[Step A] --> B[Step B]
    A --> C[Step C]
    A --> D[Step D]

    B --> E[Step E<br/>Requires B, C, and D]
    C --> E
    D --> E
```

<div align="center">

Discover safe parallel execution opportunities — and execute them safely.

</div>

As defined in the [IR spec](docs/ir-spec/en/README.md), Workflow IR describes:

- typed inputs and outputs
- workflow steps, dependencies, and execution flow
- sequential, parallel, and conditional execution semantics
- model and tool assignments, priorities, and policies
- memory scope and reusable context
- caching and intermediate-result strategies
- validation rules and quality policies
- retry, recovery, and failure-handling policies
- execution budgets and constraints
- final artifacts and output requirements

### Production-line Blueprint (LoomKit) — reusable level 1

In **LoomCog Studio**, a production line is defined as a Blueprint and packaged as a `.loomkit` file. Importing a LoomKit restores the full production-line workspace. You set a project budget cap, hand the project agent your local material folders, and add review points where the line pauses for your confirmation. Studio also connects to Feishu Bitable to pull materials and write results back.

> Sharing LoomKits and sealing them for sale are planned and not yet available.

### SkillApp — reusable level 2, a deployable AI workflow

Just as a Docker image packages an application, a SkillApp packages a compiled workflow into a complete, deployable unit. A SkillApp can be invoked through the API, MCP, or the CLI; installed into supported AI agents and applications; embedded into websites and online systems; or composed with other SkillApps.

Beyond the workflow itself, a SkillApp carries what it needs to run in production:

- version history
- access rights
- optional IP protection for selected parts of the workflow — buyers receive results, not your prompts or source
- monetization rules, including creator attribution and revenue settlement

### SkillCompiler — hosted compiler

SkillCompiler is CogFoundry's hosted compiler. When you compile from the CLI, your workflow is sent to SkillCompiler, which turns it into reusable AI Work IR and an optimized execution graph that can be packaged as a SkillApp. It compiles to the open [IR spec](docs/ir-spec/en/README.md), so what it produces stays portable and inspectable. Once Prompt IR is available, the compiler also compiles Prompt IR into the prompt dialect of each target model.

### Execution platform — production runtime

The CogFoundry execution platform runs SkillApps as stateful, observable, multi-step jobs with maximum safe parallelism, following the execution semantics and policies defined in the AI Work IR.

Built-in runtime capabilities:

- dependency-aware parallel execution
- strategy-based model and tool routing
- memory and context management
- caching and intermediate-result reuse
- validation and quality gates
- retries, recovery, and failure handling
- artifact management
- execution metering and settlement
- SkillApp licensing and revenue settlement

Organizations that need dedicated or on-premise deployment can license the execution platform from CogFoundry.

## Your data

- **Not used for training.** CogFoundry does not use your inputs, outputs, workflow definitions, SkillApp source, or quality rules to train or fine-tune models. If that ever changes for an opt-in feature, it will require your prior written authorization.
- **Yours to take with you.** Results, workflows, and rules can be exported at any time.

See the [Privacy Policy](https://cogfoundry.ai) for details.

## Status

- 🚧 LoomCog is in **beta**. The core concepts, architecture, and initial implementations are available and working; some features are under active development.
- ℹ️ Design details may evolve with community feedback and real-world usage. Breaking changes are documented in the [changelog](CHANGELOG.md).

## Documentation

**Get started**
- [How to install](docs/quick-start/installation.md)
- [Developer docs](https://docs.cogfoundry.ai/documentation/overview/quickstart)

**Build**
- [Create your first template (AI Work IR)](docs/guides/create-your-first-template.md)
- [Build your first SkillApp](docs/guides/build-your-first-skillapp.md)
- [LoomCog workflows](docs/guides/workflows.md)

**Deploy and use**
- [Publish and manage your SkillApp](docs/guides/build-your-first-skillapp.md#publish-and-manage-your-skillapp)
- [Use a published SkillApp](docs/guides/build-your-first-skillapp.md#use-a-published-skillapp)
- [Workflow viewing — live previews and saved-version links](docs/guides/workflow-preview.md)
  `template-spec create` and `create-version` return a `viewUrl` when available. If link lookup fails, the save still succeeds, and `view-link` retrieves the link later without saving again.

**Reference**
- [CLI reference](docs/reference/cli.md)
- [AI Work IR spec](docs/ir-spec/en/README.md)
- [Changelog](CHANGELOG.md)

**Design proposals (RFCs)**
- [RFC-0001: Intent-first CLI](docs/rfc/0001-intent-first-cli.md)
- [RFC-0002: CLI command model](docs/rfc/0002-cli-command-model.md)
- [RFC-0003: Model catalog strategy](docs/rfc/0003-model-catalog-strategy.md)

## Contributing

Contributions are welcome — browse [open issues](https://github.com/cogfoundry-labs/LoomCog/issues) or submit a pull request.

- Collaborators are invited based on contributions.
- Maintainers can push branches in the `LoomCog` repository and merge pull requests into `main`.
- Help with triaging issues, reviewing pull requests, and managing projects is greatly appreciated.
- See [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md).

## License

The LoomCog CLI, the AI Work IR specification, and the examples in this repository are licensed under [Apache-2.0](LICENSE). SkillCompiler and the execution platform are hosted services operated by CogFoundry and are not part of this repository.

---

<div align="center">
Built by <a href="https://cogfoundry.ai">CogFoundry</a> · <a href="https://github.com/cogfoundry-labs">GitHub</a> · China: <a href="https://www.shengsuanyun.com">胜算云</a>
</div>
