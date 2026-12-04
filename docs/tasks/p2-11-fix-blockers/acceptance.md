# p2-11 Producer acceptance

2026-12-04 · [Producer AID-264](http://127.0.0.1:3100/AID/issues/AID-264).

**Accepted** against the two current [Done-when items](task.md), following
independent [QA PASS](review.md) at `b2041ca73ec27667897ab518c363e57e41358d0a`
on [AID-265](http://127.0.0.1:3100/AID/issues/AID-265).

- [x] Every baseline manual-fix row has retained zero-fix MCP rerun evidence:
  the redirect fix produced verified download/resource `84`; the direct-start
  seven-call flow produced Gallery `4465`, artifact `3880`. The review maps
  all eight rows to these records; no existing-file adoption counts as a download.
- [x] One retained red/green regression per actual fix; historical comparison
  establishes no new failures for the fixes under the owner's current rule.

Producer read the actual QA verdict and checked the review-only commit,
unchanged historical FAIL, and unchanged product/regression paths from
`127bc724` to current HEAD (Git diffs exit 0). The accepted product fixes are
`96a81cea` and `127bc724`, already included in owner-published test-cut main
`718b1c73`; this acceptance and QA documentation add no product change.

No tests or runtime flow were rerun for this acceptance. The old full suites
still failed; today's reduced-suite result is unmeasured. Historical rejections
and fix counts remain recorded. This accepts p2-11, releases p2-12, and grants
neither Phase 2 exit nor CTY's aesthetic judgment.
