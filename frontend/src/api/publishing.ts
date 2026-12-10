import type {
  PublishBatch,
  PublishAttempt,
  PublishSettings,
  PublishingState,
} from "../types/publishing";

const BASE = "/api/publishing";

/** Error carrying the Backend's stable code and recovery hint. */
export class PublishingApiError extends Error {
  code: string;
  hint: string;
  constructor(code: string, message: string, hint: string) {
    super(message);
    this.code = code;
    this.hint = hint;
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const init: RequestInit = { method };
  if (body !== undefined) {
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(body);
  }
  const res = await fetch(`${BASE}${path}`, init);
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = data?.error;
    if (err) throw new PublishingApiError(err.code, err.message, err.hint);
    throw new PublishingApiError("http_error", `HTTP ${res.status}`, "");
  }
  return data as T;
}

export const getState = () => request<PublishingState>("GET", "/state");
export const getAttempts = () => request<PublishAttempt[]>("GET", "/attempts");

export const approveImages = (imageIds: number[], via = "web") =>
  request<{ image_ids: number[] }>("POST", "/approvals", { image_ids: imageIds, via });
export const withdrawApprovals = (imageIds: number[]) =>
  request<{ image_ids: number[] }>("POST", "/approvals/withdraw", { image_ids: imageIds });

export const createBatch = (name?: string, imageIds: number[] = []) =>
  request<PublishBatch>("POST", "/batches", { name: name || null, image_ids: imageIds });
export const patchBatch = (id: number, patch: { name?: string; tier_override?: string | null }) =>
  request<PublishBatch>("PATCH", `/batches/${id}`, patch);
export const addBatchImages = (id: number, imageIds: number[]) =>
  request<PublishBatch>("POST", `/batches/${id}/images`, { image_ids: imageIds });
export const setBatchImages = (id: number, imageIds: number[]) =>
  request<PublishBatch>("PUT", `/batches/${id}/images`, { image_ids: imageIds });
export const markReady = (id: number) => request<PublishBatch>("POST", `/batches/${id}/ready`);
export const markDraft = (id: number) => request<PublishBatch>("POST", `/batches/${id}/draft`);
export const retryBatch = (id: number, expectedAttemptId?: number | null) =>
  request<PublishBatch>("POST", `/batches/${id}/retry`,
    expectedAttemptId == null ? undefined : { expected_attempt_id: expectedAttemptId });
export const resolveBatch = (id: number, published: boolean, postUrl?: string, expectedAttemptId?: number | null) =>
  request<PublishBatch>("POST", `/batches/${id}/resolve`, {
    published,
    ...(published ? { post_url: postUrl } : {}),
    ...(expectedAttemptId == null ? {} : { expected_attempt_id: expectedAttemptId }),
  });
export const setQueue = (batchIds: number[]) => request<unknown>("PUT", "/queue", { batch_ids: batchIds });
export const patchSettings = (patch: Partial<PublishSettings>) =>
  request<PublishSettings>("PATCH", "/settings", patch);
