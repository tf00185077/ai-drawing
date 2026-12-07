---
name: model-family-loader-compatibility
description: "Filenames and generic checkpoint loaders do not prove a model is compatible with a graph or installed."
metadata:
  type: project
  curated_on: "2026-12-07"
---

## Context

Split-model families (Anima, Qwen, Wan) need their own diffusion-model, encoder and VAE loaders; a checkpoint loader cannot run them. Ordinary generation has no model/node preflight: ComfyUI reports missing models or nodes only after submission.

## Why

Matching by filename or forcing a generic checkpoint loader produces graphs that fail in ComfyUI.

## How to apply

Read the loader inputs of the chosen graph and its `.meta.json` before matching resources. Confirm the files exist on the target host; a filename or historical path does not prove installation, version or license.

## Evidence

- [Workflow graphs and metadata](../../backend/workflows/).
- [Workflow manifest loader](../../backend/app/core/workflow_manifest.py).
