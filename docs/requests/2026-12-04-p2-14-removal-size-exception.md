# p2-14 removal-size exception

2026-12-04 · CTY, relayed through Hermes from the mapped AI Drawing channel.

> 可以不受300行約束。

Source: [answered native question](http://127.0.0.1:3100/AID/issues/AID-264#interaction-f1fc8d75-c3cd-41c1-9793-7295daee6032),
human-resolved by `local-board`, choosing `bulk_deletion_exception`.
Hermes relayed CTY's answer; it did not make the decision.

Meaning of the selected option: for [p2-14](../tasks/p2-14-remove-unused-civitai/task.md)
only, pure deletions are exempt from the approximate 300-line cap and their full
count is reported separately. Added or rewritten non-test glue code remains
limited to about 300 lines. The one-working-day limit, approved removal scope,
three Done-when items, independent QA, no-new-failures comparison, real MCP
zero-manual-fix rerun and preservation of all database tables and runtime data
remain in force. This does not change limits for other tasks or add product scope.

The [concrete inventory and options](http://127.0.0.1:3100/AID/issues/AID-264#document-p2-14-size-decision)
were prepared before the decision. Producer proceeds with the existing
Coding → independent QA → Producer acceptance workflow without another start vote.
