# Decisions · Civitai, resources and secrets

Settled decisions. Current rules and code pointers: [Civitai](../civitai.md).

- Civitai API key lives in `/Users/tf00185088/Desktop/civitai.txt`, read through private `CIVITAI_API_KEY_FILE`; the value is never committed, logged or returned · owner 2026-11-26 ([request](../requests/2026-11-26-phase-2-start-and-key-file.md))
- The key travels only as `Authorization` to canonical `civitai.com`; no cookies are stored or replayed, and the final outgoing request is what gets checked · a cookie jar once replayed a credential to the CDN · Producer, delegated
- `downloaded_resources` is the only model registry; its ID is the resource ID; the local identity ledger and source aliases are replaced, not kept beside it · one record, no drift · owner 2026-11-26
- Public resource metadata is a typed allowlist; free text is never scanned for credential-looking content · scanning produced nine rejections without a real leak · owner 2026-11-27 ([request](../requests/2026-11-27-verification-reassessment.md))
- Secrets in scope are the values the system holds: the key, signed download URLs and query strings, auth headers/cookies · owner 2026-11-27
- Downloads: `.safetensors` only, size and hash verified before a no-overwrite publish, 40 GiB per-file limit (raised from 8 GiB on 2026-12-10 for large Krea 2 / Flux-class checkpoints) and 20 GiB free-space floor (configurable) · bounded, safe stock downloads · Producer, delegated; limit raised by the owner
- Total disk budget/reservations are deferred out of Phase 2 · finish the flow first · owner 2026-12-03
- Download jobs are durable in the Backend database; after a restart unfinished jobs fail as interrupted and are never resumed or replayed automatically · truthful state over hidden retries · Producer, delegated
- A resource is not a download attempt or a reservation; identity is never invented from an alias, filename or missing provider field · owner 2026-11-26
