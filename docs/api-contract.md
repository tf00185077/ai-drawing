# Generation API contract

The running Backend's `/openapi.json` is the machine-readable API schema.
This topic describes the resource-ID extension to ordinary image generation;
[resource records](resource-records.md#generate-from-registered-ids) specifies exact
selection, loader resolution, errors and provenance. See [MCP](mcp.md) for its adapter.

`POST /api/generate/` accepts a positive prompt and optional closed
`resource_selection` with required strict positive `checkpoint_id`, required
explicit zero/one `loras` list and optional strict booleans `apply_trigger_words`
and `apply_recommended_parameters`, both default true. Each LoRA has a strict
positive `resource_id` and finite strengths 0–2; omitted model strength is 1 and
omitted CLIP strength follows model strength. This mode requires local,
single-image, shared-seed `default` / `default_lora` template generation.

```json
{"prompt":"a cup", "seed":123, "width":768,
 "resource_selection":{"checkpoint_id":1,"loras":[],
                       "apply_trigger_words":false}}
```

Here triggers stay disabled and the prompt stays byte-for-byte. Recommendations
remain enabled for omitted supported fields; explicit width wins. Null optional
sampling parameters supply no override. `use_workflow_defaults=true` suppresses
resource sampling defaults and still requires the existing valid seed mode.
Unknown/invalid selection fields, coercions/null controls, mixed raw selectors,
aliases and caller `application`/`resource_binding` fail before admission.

Success is HTTP 201 with `job_id`, `status: "queued"`, message and nullable
revision context/resource binding. New resource bindings include a Backend-derived
nullable additive `application` with resolved flags, ordered applied trigger words,
up to six normalized sampling defaults and fixed per-resource skips. Its
[exact public schema](resource-records.md#exact-application-snapshot) is also in
the typed `ResourceBinding` response schema. Existing prompt/sampling/workflow
recording holds actual graph values; application records resource defaults only.

`GET /api/generate/job/{job_id}` preserves the detached binding while queued,
running, failed and after canonical image recording. `GET /api/gallery/artifacts/{id}`
returns it in `metadata_json.resource_binding` from persisted artifact metadata.
Old absent/null application remains readable. No restart durability is added.

Backend resource errors are fixed private `{code, message, hint}` under `detail`:
422 `invalid_resource_selection`, 404 `resource_not_found`, 409
`resource_unavailable` / `no_matching_workflow`. Registered MCP schema rejection
retains its distinct `request_validation_failed` before HTTP. Revision-parent,
queue-full, legacy/custom generation, multipart 422 and cancellation contracts
retain their existing behavior. These source contracts do not imply deployment
or real generation.
