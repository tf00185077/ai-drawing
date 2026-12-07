---
name: discord-bot-config-and-ledger
description: "The Discord bot does not read .env and needs an existing provisioned ledger; never provision over one."
metadata:
  type: project
  curated_on: "2026-12-07"
---

## Context

Settings come only from the process environment or an absolute `DISCORD_CONFIG_FILE`. The delivery ledger must already be provisioned; a missing or bad ledger keeps the bot closed, with no automatic init or migration. Failed or uncertain sends leave a hold that `force_resend` cannot override.

## Why

Starting the bot the old way fails, and provisioning over an existing ledger erases delivery history.

## How to apply

Set the variables explicitly. Provision a ledger only for a fresh install. A hold needs a human decision.

## Evidence

- [Bot configuration](../../discord-bot/bot/config.py).
- [Delivery ledger](../../discord-bot/bot/delivery.py).
