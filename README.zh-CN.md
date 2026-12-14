# LoomCog

<p align="center">
    <img src="assets/images/banners/cover-loomloom-dark.svg" alt="LoomCog">
</p>

<div align="center">

<b>从抽卡到量产。</b><br>
AI 工作流编译器与运行时。<br>
把提示词、技能和 Agent 工作流编译成带版本的流水线 ——<br>
并行运行、逐条检查结果、只重跑失败的部分。

[![Status: Beta](https://img.shields.io/badge/status-Beta-orange.svg)](#状态)
[![CI](https://github.com/cogfoundry-labs/LoomCog/actions/workflows/ci.yml/badge.svg)](https://github.com/cogfoundry-labs/LoomCog/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/cogfoundry-labs/LoomCog)](https://github.com/cogfoundry-labs/LoomCog/releases)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://www.apache.org/licenses/LICENSE-2.0)
[![Last commit](https://img.shields.io/github/last-commit/cogfoundry-labs/LoomCog)](https://github.com/cogfoundry-labs/LoomCog/commits/main)
[![Open issues](https://img.shields.io/github/issues/cogfoundry-labs/LoomCog)](https://github.com/cogfoundry-labs/LoomCog/issues)
[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/cogfoundry-labs/LoomCog)

[官网](https://cogfoundry.ai) · [文档](https://docs.cogfoundry.ai/documentation/overview/quickstart) · [示例](#实战示例) · [讨论区](https://github.com/orgs/cogfoundry-labs/discussions)

[English](README.md) | 简体中文

</div>

---

> **更名通知：** `loomloom` 现已更名为 **LoomCog**，CLI 命令更新为 `loomcog`。已安装的旧版 `loomloom` 仍可继续使用；切换新版请先卸载旧版再安装 `loomcog`。

用 AI 生成一个结果很容易，交付一万个都能通过验收的结果却很难。

代码 Agent 每次运行都要重新写代码；工作流搭建工具要你手工画图。**LoomCog 编译的是受治理的模型调用**：每一次模型或工具调用都成为一个受管理的单元，带有类型化的输入、成本预算和质量检查；整个工作流在任何步骤运行*之前*，就被编译成一张明确的执行图。这使得批量 AI 工作可检查、可恢复，而且跑得越多越便宜。

| | 实测结果 |
|---|---|
| **快 10 倍以上** | 在更广的模型供给上并发调度，基于电商图集生产实测 |
| **每 100 条问题数 20 → 4** | 相同模型、相同输入，与通用 Agent 并排对比 —— 质检已编译进流水线，失败自动重跑 |
| **算力成本最多降低 80%** | 智能路由、提示词缓存和中间结果复用；为组件级基准测试，实际节省取决于工作负载和历史数据 |

<sub>内部基准测试，2026 年。方法论可按需提供。</sub>

## 目录

- [为什么是 LoomCog](#为什么是-loomcog)
- [与其他方案的对比](#与其他方案的对比)
- [最新动态](#最新动态)
- [实战示例](#实战示例)
- [两级可复用能力](#两级可复用能力)
- [本仓库包含什么](#本仓库包含什么)
- [快速开始](#快速开始)
- [核心概念：ManagedCall](#核心概念managedcall)
- [LoomCog 如何工作](#loomcog-如何工作)
- [你的数据](#你的数据)
- [状态](#状态)
- [文档](#文档)
- [参与贡献](#参与贡献)

## 为什么是 LoomCog

基础模型正在吸收单次任务内部的越来越多工作：推理、结构化输出、工具循环，乃至音视频合成，都在收敛为更少、更强的模型调用。LoomCog 不与此竞争。它要解决的问题在模型之外，围绕的是*批量*：

1. **规模化后缺陷会漏出去。** 每步 95% 的准确率下，1,000 条未经把关的批量仍会交付约 50 条不合格品（简单算术，仅作说明）。
2. **模型不擅长评判自己的产出。** 模型给自己的输出打分往往偏向自己，生产验收需要确定性规则和跨模型的独立检查。
3. **最后一公里靠提示词保证不了。** 包装文字、Logo 与商品漂移、平台对重复内容的限制，以及各地区不同的 AI 内容溯源与标识规则，都需要明确的检查和记录。
4. **模型供给一直在变。** API 下线、端点关停、价格调整；写死单一厂商的流水线会因此中断。

LoomCog 是位于模型与 Agent 之下的执行与治理层。推理和生成交给 Claude Code、Codex 或前沿模型；批量交付、独立检查和运行记录交给 LoomCog。

## 与其他方案的对比

| | 聊天 / MaaS | 通用 Agent（Claude Code、Codex） | 工作流搭建工具（n8n、Dify） | **LoomCog** |
|---|---|---|---|---|
| **执行方式** | 单轮提示词 | 运行时临场规划，每次不同 | 手工连节点 | **一次编译，逐行运行** |
| **质量保障** | 人工肉眼检查 | Agent 自己给自己打分 | 每条流程自写脚本 | **检查编译进流水线** |
| **失败恢复** | 手动重新提问 | 整条链重来 | 基础节点重试 | **只重跑失败的行或步骤** |
| **模型耦合** | 单一厂商 | 绑定 Agent 的提示词与 SDK | 逐节点绑定 API | **跨模型路由，切换模型无需重写工作流** |

## 最新动态

- 🔍 **工作流检查** —— [本地文件实时预览与已保存版本的 Web 链接](docs/guides/workflow-preview.md)。本地预览默认使用胜算云托管生产查看器，无需配置云端 Server 或 API Key；也可通过 `--viewer-url` 显式指定查看器地址覆盖。
- 🖼️ [**image-lab**](examples/community/image-lab/) —— 社区技能：一条图像提示词 → 在最合适的多个模型上生成若干备选方案，统一经过一道成本关口 → [查看运行结果](#image-lab)
- 🎨 [**redesign-lab**](examples/community/redesign-lab/) —— 用于探索和构建网站改版的社区技能 → [查看运行结果](#redesign-lab)
- 🚀 **0.5.0** —— SkillApp 包现已支持订阅 → [发布说明](https://github.com/cogfoundry-labs/LoomCog/releases/tag/v0.5.0)
- 💬 AI 原生工具应该如何为不同工作选择合适的模型？→ [加入讨论](https://github.com/orgs/cogfoundry-labs/discussions/28)

## 实战示例

用 LoomCog 构建的真实 AI 工作。每个示例都链接到其源码。

### [Redesign Lab](examples/community/redesign-lab/)

探索 → 选择 → 构建

<table>
<tr>
<td width="50%">
<video src="https://github.com/user-attachments/assets/3c2c8fb7-68db-4e67-9514-fb93b91612b3" width="100%" controls></video>
<br>
<b><a href="https://maxaibuilds.github.io/aider-redesign/">Aider</a></b><br>
网站改版
</td>
<td width="50%">
<video src="https://github.com/user-attachments/assets/9c00a067-a4d4-414f-ab00-efb7f8714600" width="100%" controls></video>
<br>
<b><a href="https://maxaibuilds.github.io/tabbyml-redesign/">TabbyML</a></b><br>
网站改版
</td>
</tr>
</table>

### [Image Lab](examples/community/image-lab/)

一份图像需求 → 多个模型生成的备选方案，一道成本关口。

<table>
<tr>
<td width="50%">
<video src="https://github.com/user-attachments/assets/087fe262-d154-48a6-9a62-efdf4361c3a3" width="100%" controls></video>
<br>
<b><a href="https://maxaibuilds.github.io/woolworths-trolley-hero/">Woolworths 编辑风格商品图册</a></b>
</td>
<td width="50%">
<video src="https://github.com/user-attachments/assets/f1d670f1-d122-421b-bfa8-89624cdcce33" width="100%" controls></video>
<br>
<b><a href="https://maxaibuilds.github.io/zoro-robin-storyboard/">Zoro & Robin 分镜</a></b>
</td>
</tr>
</table>

### [巴菲特四支柱美股筛选器](https://github.com/gold3bear/loomloom-buffett-screener)

批量研究 → 并行分析 → 证据审计。*研究工作流演示，不构成投资建议。*

<table>
<tr>
<td width="33%">
<a href="https://github.com/gold3bear/loomloom-buffett-screener"><img src="https://raw.githubusercontent.com/gold3bear/loomloom-buffett-screener/main/docs/images/nvda-decision-card.png" width="100%" alt="NVDA 决策卡"></a>
<br>
NVDA 决策卡
</td>
<td width="33%">
<a href="https://github.com/gold3bear/loomloom-buffett-screener"><img src="https://raw.githubusercontent.com/gold3bear/loomloom-buffett-screener/main/docs/images/evidence-audit-log.png" width="100%" alt="证据审计日志"></a>
<br>
证据审计日志
</td>
<td width="33%">
<a href="https://github.com/gold3bear/loomloom-buffett-screener"><img src="https://raw.githubusercontent.com/gold3bear/loomloom-buffett-screener/main/docs/images/intc-rejection.png" width="100%" alt="INTC 否决"></a>
<br>
INTC 否决
</td>
</tr>
</table>

更多社区示例将陆续加入 —— [分享你的作品](https://github.com/orgs/cogfoundry-labs/discussions)。

## 两级可复用能力

LoomCog 把可复用的 AI 工作分成两级：

| 层级 | 是什么 | 在哪里 |
|---|---|---|
| **1. 产线蓝图（LoomKit）** | 在 **LoomCog Studio** 中定义的一条产线：阶段、模型、质量检查、预算和确认点。以 `.loomkit` 文件打包，导入即可还原完整的产线工作区。 | 在 LoomCog Studio 中编写和运行。 |
| **2. SkillApp** | 编译并打包后的可部署单元，带版本历史、访问权限、可选的 IP 保护和变现规则。 | 通过 API、MCP 或 CLI 调用；安装到 AI Agent 和应用；嵌入网站。 |

LoomKit 用于在 Studio 中**搭建并运行产线**，SkillApp 用于**部署和分发**编译后的结果。SkillApp 的使用者拿到的是结果，而不是你的提示词或源码。

## 本仓库包含什么

LoomCog 采用开放核心（open-core）模式：CLI、IR 规范和示例开源；编译和执行平台为托管服务。

| 组件 | 所在位置 |
|---|---|
| **LoomCog CLI** —— 编写、校验、预览、编译、运行、发布和管理工作流 | 本仓库 · Apache-2.0 |
| **AI Work IR 规范** —— 开放的中间表示：现为 Workflow IR，Prompt IR 规划中 | 本仓库 · [IR 规范](docs/ir-spec/zh-CN/README.md) |
| **指南** —— 构建 SkillApp（第 2 级）、部署到执行平台、使用 SkillApp | 本仓库 · [文档](#文档) |
| **示例与社区技能** | 本仓库 · [examples/community](examples/community/) |
| **SkillCompiler** —— 把工作流编译并优化为执行图 | 由 CogFoundry 托管，通过 CLI 调用 |
| **执行平台** —— 托管运行时、质量关口、计量与结算 | 由 CogFoundry 托管 · 可申请企业许可 |

IR 规范是开放的，目的是让 SkillApp 保持可移植、可阅读 —— Agent、编辑器和 CI 工具都可以检查、生成并管理其版本。编译和执行运行在 CogFoundry 的托管服务上。

## 快速开始

**方式一 —— 让你的 AI 助手帮你安装（推荐）。** 打开 Claude Code、Codex、Cline 或 OpenClaw，粘贴以下内容：

```text
Install LoomCog from:
https://github.com/cogfoundry-labs/LoomCog

Configure LoomCog:
Server:  https://loomloom.cogfoundry.ai/loom/v1
API Key: YOUR_API_KEY

After installation, run `loomcog doctor` to verify the setup.
```

在 [console.cogfoundry.ai/api-keys](https://console.cogfoundry.ai/api-keys) 获取 API Key（新账户附带体验额度）；中国站用户可将 `Server` 设为 `https://loomloom.shengsuanyun.com/loom/v1`，并在[胜算云控制台](https://console.shengsuanyun.com/user/keys)获取密钥。

**方式二 —— 通过 npm（`npm install -g @cogfoundry/loomcog`）或安装脚本自行安装**，详见[安装指南](docs/quick-start/installation.md)。

安装完成后：

```sh
# 验证安装配置
loomcog doctor

# 显示可用命令
loomcog --help

# 显示某个命令的帮助，例如 market 命令
loomcog market --help
```

然后[创建你的第一个模板](docs/guides/create-your-first-template.md)，并[构建你的第一个 SkillApp](docs/guides/build-your-first-skillapp.md)。

## 核心概念：ManagedCall

一次模型调用不是普通的函数调用。它要花钱，每次运行的输出都不一样，而且“成功返回”不等于“可以验收”。

LoomCog 把每一次模型或工具调用视为一个 **ManagedCall** —— 带类型化输入输出、成本预算和质量策略的受治理单元 —— 并在任何步骤运行之前，把工作流编译成明确的执行图。这使得：

- **安全地并行运行独立步骤** —— 依赖关系事先已知；
- **把质检作为流水线的一部分** —— 校验步骤是编译进去的，而不是事后外挂；
- **局部恢复** —— 只重跑失败的那一行或那一步，而不是整批；
- **复用中间结果** —— 相似任务共享工作成果，批量越大单条越便宜；
- **逐次计量与结算** —— 每次调用、每一行的成本与验收结果都有记录；
- **两级复用** —— 在 Studio 中把产线打包为 LoomKit，或把编译后的工作流发布成 SkillApp，让他人无需看到内部即可运行。

## LoomCog 如何工作

LoomCog 对待 AI 工作的方式，就像传统编译器对待源代码：分析、优化、降级为中间表示，然后产出可运行的东西。

编译期间，LoomCog 会分析你工作流中的各个步骤，优化工作流结构和模型使用方式，并产出可复用的 AI Work IR 以及在 CogFoundry 执行平台上运行的执行图。

<div align="center">
<strong>同样的编译器流水线 —— 现在用于 AI 系统</strong>

<br />

<img src="assets/images/diagrams/ai-work-vs-software.svg"
     alt="同样的编译器流水线 —— 现在用于 AI 系统"
     width="750" />

</div>

<div align="center">
<br />
<img src="assets/images/diagrams/ai-work-compiler-pipeline.svg"
     alt="LoomCog AI 工作流编译流水线"
     width="750" />
</div>

### CLI —— 开发者工具包

LoomCog CLI 是用于定义、编译、运行和管理 AI 工作流的开发者接口。它与你已在使用的 AI Agent 和工具协同工作 —— Claude Code、Codex、Cline、OpenClaw —— 并可集成到兼容 MCP 的环境中。

使用 CLI 可以：

- 把 AI 工作定义为可复用的 AI Work IR —— 输入、步骤、模型、检查和输出；
- 在本地校验并预览工作流，支持实时预览和已保存版本链接；
- 编译并运行工作流、调试失败、测试变更；
- 把工作流打包、版本化、发布并分发为 SkillApp。

编译和执行运行在 CogFoundry 的托管服务上；CLI 负责编写、校验、预览和发布。

### AI Work IR —— 中间表示

AI Work IR 分两层：

- **Workflow IR** 描述工作如何运行：步骤、依赖、模型、检查和预算。当前的 [IR 规范](docs/ir-spec/zh-CN/README.md)定义的就是这一层。
- **Prompt IR**（*规划中*）描述每次模型调用要产出什么，用结构化形式而不是自由文本。在视频领域，Prompt IR 是对待生成内容的视觉结构化描述。自然语言需求先被转换为 Prompt IR，再由编译器把 Prompt IR 编译成各个模型各自的提示词方言。内容只需描述一次，同一份描述即可面向不同模型。

与软件编译器产出的 IR 一样，Workflow IR 是工作流经过检查和优化后的形式。它显式描述步骤之间的依赖关系，因此运行时可以让独立步骤同时运行，并且绝不会在输入就绪之前启动某个步骤。

```mermaid
flowchart LR
    A[步骤 A] --> B[步骤 B]
    A --> C[步骤 C]
    A --> D[步骤 D]

    B --> E[步骤 E<br/>依赖 B、C、D]
    C --> E
    D --> E
```

<div align="center">

发现可安全并行的机会 —— 并安全地执行。

</div>

按 [IR 规范](docs/ir-spec/zh-CN/README.md)定义，Workflow IR 描述：

- 类型化的输入与输出
- 工作流步骤、依赖关系和执行流程
- 顺序、并行和条件执行语义
- 模型与工具的分配、优先级和策略
- 记忆范围与可复用上下文
- 缓存与中间结果策略
- 校验规则与质量策略
- 重试、恢复和失败处理策略
- 执行预算与约束
- 最终产物与输出要求

### 产线蓝图（LoomKit）—— 第 1 级可复用能力

在 **LoomCog Studio** 中，一条产线被定义为蓝图，并打包成 `.loomkit` 文件。导入 LoomKit 即可还原完整的产线工作区。你可以设置项目预算上限，用自然语言把本地素材目录交给项目 Agent，并在关键节点设置确认点，让产线暂停等待你确认。Studio 还支持从飞书多维表格拉取素材并回传成片。

> LoomKit 的导出分享与封装售卖尚在规划中，暂未开放。

### SkillApp —— 第 2 级可复用能力，可部署的 AI 工作流

就像 Docker 镜像打包应用一样，SkillApp 把编译好的工作流打包成一个完整、可部署的单元。SkillApp 可以通过 API、MCP 或 CLI 调用；安装到受支持的 AI Agent 和应用中；嵌入网站和在线系统；或与其他 SkillApp 组合使用。

除工作流本身外，SkillApp 还携带生产运行所需的内容：

- 版本历史
- 访问权限
- 可选的 IP 保护（针对工作流中选定的部分）—— 买方拿到的是结果，而不是你的提示词或源码
- 变现规则，包括创作者署名与收益结算

### SkillCompiler —— 托管编译器

SkillCompiler 是 CogFoundry 的托管编译器。当你通过 CLI 编译时，工作流会被发送到 SkillCompiler，由它转换为可复用的 AI Work IR 和优化后的执行图，并可打包为 SkillApp。它编译到开放的 [IR 规范](docs/ir-spec/zh-CN/README.md)，因此产出物保持可移植、可检查。Prompt IR 推出后，编译器还会把 Prompt IR 编译成各目标模型的提示词方言。

### 执行平台 —— 生产运行时

CogFoundry 执行平台按照 AI Work IR 中定义的执行语义和策略，以有状态、可观测的多步骤作业方式运行 SkillApp，并在安全前提下实现最大程度的并行。

内置运行时能力：

- 感知依赖关系的并行执行
- 基于策略的模型与工具路由
- 记忆与上下文管理
- 缓存与中间结果复用
- 校验与质量关口
- 重试、恢复与失败处理
- 产物管理
- 执行计量与结算
- SkillApp 授权与收益结算

需要专属部署或私有化部署的组织，可向 CogFoundry 申请执行平台许可。

## 你的数据

- **不用于训练。** CogFoundry 不会使用你的输入、输出、工作流定义、SkillApp 源码或质量规则来训练或微调模型。如果未来某项可选功能涉及此类用途，必须事先获得你的书面授权。
- **随时可带走。** 结果、工作流和规则可随时导出。

详情请见[隐私政策](https://cogfoundry.ai)。

## 状态

- 🚧 LoomCog 目前处于 **Beta** 阶段。核心概念、架构和初始实现已可用；部分功能仍在积极开发中。
- ℹ️ 设计细节可能会根据社区反馈和实际使用情况演进。破坏性变更会记录在[变更日志](CHANGELOG.md)中。

## 文档

**入门**
- [如何安装](docs/quick-start/installation.md)
- [开发者文档](https://docs.cogfoundry.ai/documentation/overview/quickstart)

**构建**
- [创建你的第一个模板（AI Work IR）](docs/guides/create-your-first-template.md)
- [构建你的第一个 SkillApp](docs/guides/build-your-first-skillapp.md)
- [LoomCog 工作流](docs/guides/workflows.md)

**部署与使用**
- [发布与管理你的 SkillApp](docs/guides/build-your-first-skillapp.md#publish-and-manage-your-skillapp)
- [使用已发布的 SkillApp](docs/guides/build-your-first-skillapp.md#use-a-published-skillapp)
- [工作流查看 —— 实时预览与已保存版本链接](docs/guides/workflow-preview.md)
  `template-spec create` 和 `create-version` 在可用时会返回 `viewUrl`。如果链接获取失败，保存仍会成功，之后可用 `view-link` 再次获取链接，无需重新保存。

**参考**
- [CLI 参考](docs/reference/cli.md)
- [AI Work IR 规范](docs/ir-spec/zh-CN/README.md)
- [变更日志](CHANGELOG.md)

**设计提案（RFC）**
- [RFC-0001：意图优先的 CLI](docs/rfc/0001-intent-first-cli.md)
- [RFC-0002：CLI 命令模型](docs/rfc/0002-cli-command-model.md)
- [RFC-0003：模型目录策略](docs/rfc/0003-model-catalog-strategy.md)

## 参与贡献

欢迎贡献 —— 浏览[待处理的 issue](https://github.com/cogfoundry-labs/LoomCog/issues) 或提交 Pull Request。

- 根据贡献情况邀请协作者。
- 维护者可以在 `LoomCog` 仓库中推送分支，并将 Pull Request 合并到 `main`。
- 非常欢迎协助 issue 分流、PR 审查和项目管理。
- 请参阅 [CONTRIBUTING.md](CONTRIBUTING.md)、[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) 和 [SECURITY.md](SECURITY.md)。

## 许可证

本仓库中的 LoomCog CLI、AI Work IR 规范和示例均采用 [Apache-2.0](LICENSE) 许可。SkillCompiler 和执行平台是由 CogFoundry 运营的托管服务，不属于本仓库。

---

<div align="center">
由 <a href="https://cogfoundry.ai">CogFoundry</a> 构建 · <a href="https://github.com/cogfoundry-labs">GitHub</a> · 中国站：<a href="https://www.shengsuanyun.com">胜算云</a>
</div>
