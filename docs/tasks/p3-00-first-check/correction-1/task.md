# Correct the Anima inventory evidence

## Task

Correct R1 in the First check preparation notes using the existing evidence.
This is a notes-only correction brief, not a product implementation specification.

## Purpose

The Phase 3 Mac preparation must describe existing resource/hash coverage
accurately before Producer can use it to dispatch the real Windows First check.
Independent QA rejected only D3; this task corrects that finding.

## Outcome

Producer can distinguish existing registry rows/hashes, current file verification
and workflow dependency bindings without creating duplicate resource records.

## Scope

Included: correct the inventory summary, table and Anima dependency notes in
`../manifest.md`; deliver concise `manifest.md` in this correction directory.
Correct another engineering-note reference only if it repeats R1's false claim.

Excluded: product/test changes, DB or registry writes, stamp/binding repairs,
new registration, model rehash sweeps, service restarts, generation, transfer,
Windows probing, suites and publication. Preserve the original FAIL review.
No worktrees; preserve canonical main, concurrent edits, private configuration,
models/data/outputs/Gallery, runtime lock and retained stash.

Open questions: Windows availability and the resource-ID/worker admission
conflict remain Producer/CTY matters; neither is resolved by this correction.

Read first: AGENTS, operating policy, relevant target/resource memory,
[preflight](../preflight.md), [Producer disposition](../disposition.md), original
candidate `f2202743df9c3b63125519eabe39dde1a73d7765`, and independent QA review
`8a0e638cf9bccf155b2f80883963c33dcafe8dfd`.
Executed source: `0f18fde49cccaf218a3ea9aa1a7652e797f4d35f`.
Original [ZIP](/api/attachments/127bec13-2a29-476f-ab36-e8c0861ea75e/content)
SHA-256: `4da365db22ecb3504afb0fc0dcb31aa9762a94cf8a25e4559d8ec5489efa5171`.

## Done when

- [ ] D3 names existing encoder **29** and VAE **9/65/72/78**, whose persisted
  SHA-256 values match the original physical observations. Current verification
  stamp limits, LoRA 80's limit and missing workflow dependency bindings are
  distinguished from absent rows or hashes. Check: manual receipt comparison.
  Evidence: corrected summary/table/dependency notes and original receipt fields.
- [ ] Correction provenance pins the exact candidate, original source/evidence
  and R1-only change. D1/D2/D4/D5, missing generation/original/Windows evidence
  and counts remain explicit. Check: manual exact-commit diff. Evidence:
  `manifest.md` here and the delivered candidate SHA.
- [ ] Changes are confined to the necessary engineering notes; original review,
  product/tests/private/data are unchanged and nothing is pushed. Check: manual
  Git scope/whitespace and upload byte checks. Evidence: exact diff and uploaded
  documents. No new tests or suites for this correction.

## Delivery

- Coding [AID-303](/AID/issues/AID-303): explicit documentation-path commit,
  required Paperclip coauthor, exact SHA and inspected uploads on its own card.
- Independent checklist [QA AID-304](/AID/issues/AID-304) depends on AID-303;
  retain the original FAIL and write `review.md` here. Mark review done for either
  verdict; Producer accepts separately on [AID-302](/AID/issues/AID-302).
- Entering counts: 1 QA rejection / 0 delivered repair attempts / 0 failed blocker
  fixes. This is evidence-correction attempt 1, pending. Phase 2 history remains
  unchanged. No preparation, Windows or Phase 3 acceptance is inferred.
