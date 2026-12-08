# Phase 6 review input

## Owner request, verbatim

> 開始安排phase 6的實作計劃書，在做之前，跟我說你對phase 6的理解，應該做成什麼樣，要有什麼效果，不要什麼效果，為了什麼而做的改變

> 好，撰寫計劃書，然後交給claude code審核

> 還是用git 紀錄json好了

## Confirmed scope

Canonical recipes use JSON files tracked in Git. This replaces the earlier
SQLite choice made during the first review.

- One reusable text-to-image recipe for the Workbench and the agent. Keep
  prompt composition, workflow, model/LoRA choices and sampler settings together.
  Show supported template fields, progress, errors and thumbnails, with access
  to the Gallery original. Save a successful result as a recipe. The agent uses
  `generate_from_recipe` by ID and the existing job/result path.
- Preserve saved combinations and presets, including ordered fragment weights,
  compose behavior and saved-workflow replay. Retire duplicate paths after
  migration. Keep UI changes scoped to the Workbench generation flow.
- The [Phase 6 roadmap entry](../docs/roadmap/ROADMAP.md#phase-6--prompt-combination-dashboard)
  defines the First check and exit, subject to the
  [Phase 5 exit](../docs/roadmap/PHASE-5.md#exit-and-demo) and the
  [permanent Windows owner direction](../docs/requests/2026-12-08-windows-primary.md).

## Owner decisions after review round 6 (2026-12-09)

Answers to the three questions in [round 6](../docs/roadmap/reviews/PHASE-6.r6.md#questions-for-the-user).
Owner words verbatim, each after the question it answers.

1. After migration, keep the old preset and combination write tools and endpoints
   for compatibility, or retire them and keep only the preset list and compose
   that Discord uses?
   > 退役舊的寫入工具和端點：退役。
2. Should migrated prompt-only drafts also use frozen snapshots, so editing a
   source entry no longer changes a saved draft?
   > 舊的 prompt-only 草稿改用 snapshot：改。
3. Accept "stop the Backend → one-time conversion → human review of the git diff →
   commit, with `git revert` as rollback" as the only migration method, without
   staging or a re-runnable apply?
   > 停機、一次性轉換、人工審 git diff 再 commit：接受。

## Project rules

- `AGENTS.md`
- `docs/roadmap/ROADMAP.md#phase-rules`
- `docs/roadmap/ROADMAP.md#phase-6--prompt-combination-dashboard`
- `docs/CURRENT.md`
- `docs/OPERATING-POLICY.md`
