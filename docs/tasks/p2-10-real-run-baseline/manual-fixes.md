# Sentence 1 manual fixes

2026-12-03 · [AID-254](http://127.0.0.1:3100/AID/issues/AID-254) · source `6a5c70cea73e599780e400fb41e5dff654d8a7e8`.
Input, unchanged: **畫零之使魔的路易斯。**

Host-side operations and retries are included. MCP calls use the current checkout's
registered stdio tools; the SDK driver is private run scratch, not a product change.

| # | Step | Failure / missing capability | Manual fix and outcome |
|---|---|---|---|
| 1 | Runtime and MCP setup | The old Backend's effective source/data paths were not established. Importing its preserved source failed; the first SDK invocation consequently had no resolved path configuration and made no MCP call. | Used host process/file inspection, private configuration reads and current Settings to establish Backend `8001`, ComfyUI `8188`, the existing root `auto_draw.db`, and Gallery `/Volumes/AI-Drawing-16T/ai-drawing/gallery`; set MCP's Backend/Gallery environment explicitly. |
| 2 | Start stdio MCP | Direct execution of `scripts/run-mcp-server.sh` raised `PermissionError` on two invocations (health and discovery). | Changed only the private client command to `bash scripts/run-mcp-server.sh`; initialization/discovery and real tool calls then worked. No executable-bit or repository script change. |
| 3 | Search / source switch, attempt 1 | `civitai_search(query="Louise", resource_type="lora", limit=5)` returned HTTP 404. PID `99953` used the removed preserved checkout, with no current discovery/download-job routes. | Read live schema, Backend queue, ComfyUI queue and one Gallery record outside MCP. Both queues were empty. Sent TERM; the listener closed, but the old process retained background threads beyond the bounded stop wait, so the first relaunch attempt did not start another Backend. |
| 4 | Source switch, attempt 2 | Old PID remained after graceful shutdown. | Killed the drained PID, then launched canonical `main` with `backend/.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001`, cwd `backend`, canonical `PYTHONPATH` and private `CIVITAI_API_KEY_FILE`. New PID `96458`; HTTP health and the explicit MCP search retry succeeded. ComfyUI was not restarted. |
| 5 | Preserve runtime data | MCP cannot snapshot or compare database schema/values for a source relaunch. | Took a private SQLite backup before the stop and compared all preexisting columns/values after startup: all 16 tables preserved. Existing source added nullable `downloaded_resources.metadata_json` (all null) and six empty download/registration job tables. Kept the same DB, Gallery and model roots; no existing data was deleted. |
| 6 | Diagnose checkpoint download | Job `dl_496db3802a8f41b98c9cc66d49f6259c` failed with `civitai_redirect_blocked`, zero bytes. | After checking that exact job through MCP, read the canonical Civitai download response outside MCP. Its redirect host was `civitai-delivery-worker-prod.5ac0637cfd0766c97916cefa3764fbdf.r2.cloudflarestorage.com`, outside the product allowlist. No credential or signed URL was printed or retained in evidence. |
| 7 | Checkpoint download workaround | The selected new checkpoint could not pass the product's redirect policy. | Downloaded the same version `889818` outside MCP, keeping Authorization only on the initial canonical Civitai request, with no cookies/auth on the CDN request. Preserved the 8 GiB limit and 20 GiB free-space floor; verified published byte size and full SHA-256 before a no-overwrite publication. Result in [used.md](used.md). |
| 8 | Checkpoint acquisition retry | The original download job remained failed; its idempotency key must not be replayed as a new operation. | Explicitly called MCP acquisition again for the same version with fresh key `aid-254-sentence1-checkpoint-after-manual-download`. New job `dl_a9d7cc90da8a472eb1c9b49d39e7ffd7` completed as `adopted_existing`, reusing resource `83` after Backend verification. No second network download and no direct DB edit. |

This diagnostic baseline is not a zero-fix Phase 2 exit run. No product code,
tests or workflow files are changed. Runtime startup exercised frozen p2-09 table
creation, but its local-registration implementation was not changed.
