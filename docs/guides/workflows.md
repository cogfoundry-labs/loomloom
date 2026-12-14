# LoomCog workflows

This guide covers the main end-to-end workflows supported by LoomCog, from using official templates, creating and running private templates, and publishing them as SkillApps — all through CLI commands.

If you have more than one Server profile, select the platform for the workflow before continuing:

```bash
loomcog server list
loomcog server use <name-or-server>
loomcog template list
```

The commands below use the selected Server. Official template availability can differ between platforms, so use the returned template list as the source of truth.

Use a new `<client-request-id>` for every newly confirmed execution. Reuse an ID only when retrying the identical confirmed request after an ambiguous failure.

## 1. Batch copywriting with an official template

Rewrite a spreadsheet of product descriptions with `text-v1`:

```bash
loomcog template download text-v1 --output-file ./copy.xlsx
# ...fill in the columns provided by the downloaded workbook...
loomcog template validate-file text-v1 ./copy.xlsx
loomcog template precheck-file text-v1 ./copy.xlsx
# Confirm before submitting.
loomcog template submit-file text-v1 ./copy.xlsx --client-request-id <client-request-id>
loomcog run watch <run-id>
loomcog run result-workbook <run-id> --output-file ./copy.result.xlsx
```

Field definitions for `text-v1` are in [Official templates](../reference/official-templates.md#text-template-text-v1).

## 2. Batch image generation with an official template

Generate a batch of social images from a workbook of prompts (the canonical example):

```bash
loomcog template download text-image-v1 --output-file ./task.xlsx
loomcog template validate-file text-image-v1 ./task.xlsx
loomcog template precheck-file text-image-v1 ./task.xlsx
# Confirm before submitting.
loomcog template submit-file text-image-v1 ./task.xlsx --client-request-id <client-request-id>
loomcog run watch <run-id>
loomcog run result-workbook <run-id> --output-file ./task.result.xlsx
loomcog artifact download <run-id> --output-dir ./downloads
```

## 3. Author and run your own private template

Build a custom multi-step workflow with TemplateSpec, then run it via workbook:

```bash
loomcog template-spec models text-generate
loomcog template-spec check ./my-template.spec.json
# Confirm before creating a new private template.
loomcog template-spec create ./my-template.spec.json --version-note "initial version"
loomcog template-spec download-workbook <template-id> <version-id> --output-file ./input.xlsx
# ...fill in the workbook...
loomcog template-spec validate-workbook <template-id> <version-id> ./input.xlsx
loomcog template-spec precheck-workbook <template-id> <version-id> ./input.xlsx
# Confirm before submitting.
loomcog template-spec submit-workbook <template-id> <version-id> ./input.xlsx --client-request-id <client-request-id>
```

Full authoring guide, including the row-data (JSONL) alternative to workbooks, is in [Understand your private template](../reference/private-template.md).

## 4. Publish a private template as a paid SkillApp

Once a private template version has at least one successful run, publish it to the Market:

```bash
# Confirm before submitting this listing review request.
loomcog listing publish <template-id> \
  --template-version-id <version-id> \
  --display-name "My SkillApp" \
  --task-fixed-fee 0.1
loomcog creator review list
```

## 5. Buy and run a SkillApp from the Market

```bash
loomcog market list --keyword "tweet"
loomcog market show <listing-id>
loomcog market quote <listing-id> --input-file ./request.json
# Review the quote and confirm before running.
loomcog market run <listing-id> --input-file ./request.json --confirm --client-request-id <client-request-id>
loomcog usage get <run-transaction-id>
```

For the complete creator and user workflow, including publishing, purchasing, and running SkillApps, see [Build your first SkillApp](../guides/build-your-first-skillapp.md).
