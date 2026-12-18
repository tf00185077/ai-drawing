import type { ApprovalScope } from "./publishing";

export type Setting = number | string | boolean;
export type Settings = Record<string, Setting>;

export interface Control {
  key: string;
  label: string;
  group: string;
  type: "range" | "select" | "toggle" | "color";
  min?: number;
  max?: number;
  step?: number;
  options?: { value: number | string; label: string }[];
  requires?: string;
}
export interface Profile {
  controls: Control[];
  defaults: Settings;
}
export interface Preset {
  id: string;
  name: string;
  revision: number;
  settings: Settings;
  builtin: boolean;
}
export interface Job {
  id: string;
  run_id: string;
  image_id: number | null;
  status: string;
  settings: Settings;
  preview: boolean;
  url: string | null;
  width: number | null;
  height: number | null;
  error: string | null;
  created_at: string;
  pinned: boolean;
  source: string;
  source_hash: string;
}
export type Run = { run_id?: string; jobs: Job[] };
export type Edit = { settings: Settings; source: string; expected_hash?: string };
export type Crop = { x: number; y: number; width: number; height: number };
export type Draft = Edit & { revision: number };
export type AssetKind = "mask" | "reference" | "background" | "lut";
export type Asset = { id: string; url: string };

export interface RetouchState {
  presets: Preset[];
  capabilities: Record<string, boolean>;
  jobs: Job[];
  draft: Draft | null;
  pinned_id: string | null;
  pin_token?: string;
  source_hash?: string;
  working_hash?: string | null;
  approved: boolean;
  source_url: string | null;
  working_url: string | null;
}

export interface Policy {
  enabled: boolean;
  preset_id: string | null;
  preset_revision: number | null;
  revision: number;
  inherit: boolean;
  include_ready: boolean;
}
export interface FolderItem {
  key: string;
  batch_id: number | null;
  batch_status: string | null;
  name: string;
  delivery_name: string;
  image_id: number | null;
  status: "ready" | "pending" | "failed" | "blocked" | "skipped" | "off";
  reason: string | null;
  pinned: boolean;
  use_working: boolean;
  modified: boolean;
  url: string | null;
  bytes: number | null;
  preset_id: string | null;
  preset_revision: number | null;
}
export interface Inventory {
  policy: Policy;
  summary: {
    total: number; ready: number; pending: number; failed: number; blocked: number; skipped: number;
    estimated_bytes: number; rerender: number; ready_batches: number; excluded: number;
  };
  items: FolderItem[];
  excluded: string[];
}
export type FileAction = "use_working" | "retouch" | "retry" | "reset";
export type RunAction = "pause" | "resume" | "cancel" | "retry";
export class RetouchError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  const init: RequestInit = { method: "GET", cache: "no-store" };
  if (body !== undefined) {
    init.method = "POST";
    if (body instanceof Blob) init.body = body;
    else {
      init.headers = { "Content-Type": "application/json" };
      init.body = JSON.stringify(body);
    }
  }
  const res = await fetch("/api/retouch" + path, init);
  const data = await res.json().catch(() => null);
  if (!res.ok || data == null) {
    const error = data?.error || data?.detail;
    const message = typeof error === "string" ? error : Array.isArray(error)
      ? error.map((entry) => entry.msg).join(" · ")
      : [error?.code, error?.message, error?.hint].filter(Boolean).join(" · ");
    throw new RetouchError(message || "修圖服務無法回應（HTTP " + res.status + "）", res.status);
  }
  return data;
}

export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "無法連線到修圖服務，請重新整理。";
}

const id = encodeURIComponent;
export const getState = (imageId?: number) =>
  request<RetouchState>("/state" + (imageId == null ? "" : "?image_id=" + imageId));
export const getControls = () => request<Profile>("/controls");
export const saveDraft = (imageId: number, draft: Draft) => request<Draft>("/drafts/" + imageId, draft);
export const savePreset = (body: Pick<Preset, "name" | "settings"> & Partial<Pick<Preset, "id" | "revision">>) =>
  request<Preset>("/presets", body);
export const uploadAsset = (kind: AssetKind, bytes: Blob) => request<Asset>("/assets?kind=" + kind, bytes);
export const generateMask = (imageId: number, { source, expected_hash }: Edit) =>
  request<Asset>("/images/" + imageId + "/mask", { source, expected_hash });
export const maskUrl = (token: string) => "/api/retouch/assets/" + id(token) + "?kind=mask";
export const pin = (imageId: number, job_id: string | null, pin_token?: string) =>
  request<{ pinned_id: string | null; pin_token?: string }>("/images/" + imageId + "/pin", { job_id, pin_token });
export type SelectedImage = { image_id: number; expected_hash: string; pin_token: string };
export const getSelection = (image_ids: number[], source: string) =>
  request<SelectedImage[]>("/selection", { image_ids, source });
export type RunRequest = Edit & {
  image_ids: number[];
  selection?: SelectedImage[];
  preview: boolean;
  pin: boolean;
  request_id: string;
  crop?: Crop;
  extra_edges?: number[];
  expected_scope?: ApprovalScope;
  preset_id?: string;
  preset_revision?: number;
};
export const startRun = (body: RunRequest) => request<Run>("/runs", body);
export const getRun = (runId: string) => request<Run>("/runs/" + id(runId));
export const controlRun = (runId: string, action: RunAction) =>
  request<Run>("/runs/" + id(runId) + "/" + action, {});
export const inventory = (batchId?: number, policy?: Policy, preview = false) =>
  request<Inventory>("/folders" + (preview ? "/preview" : "") + (batchId == null ? "" : "?batch_id=" + batchId), policy);
export const folderAction = (key: string, action: FileAction) => request<{ ok: boolean }>("/folders/action", { key, action });
