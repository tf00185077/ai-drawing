import type { RecipeFromArtifactRequest, RecipeImageInputs, RecipeSampling } from "../../../types/api";
import { promptLibraryErrorMessage } from "../promptLibraryApi";

export const columns = { a: "動作", c: "服裝", b: "裸露程度", d: "內衣" };
export type Label = keyof typeof columns;
export type EntryFields = Record<Label | "e", string>;
export type Entry = EntryFields & {
  id: number;
  revision: number;
  source_row: number | null;
  deleted: boolean;
};
export interface Catalog {
  initialized: boolean;
  supports_variants?: boolean;
  supports_presets?: boolean;
  supports_cross_pairs?: boolean;
  max_series_images?: number;
  total: number;
  labels: Record<Label, string[]>;
}

export function seriesImageLimit(catalog: Catalog) {
  // The Workbench can be updated before the running Backend.
  return catalog.max_series_images ?? 25;
}

export interface ImportSummary {
  id: string;
  rows: number;
  accepted: number;
  issues: Record<string, number[]>;
}
export type AxisMode = "open" | "fixed" | "vary";
export type Pairing = "cross" | "distinct";
export interface PairStats {
  available: number;
  possible: number;
}
export interface Filters {
  action_mode: AxisMode;
  outfit_mode: AxisMode;
  actions: string[];
  outfits: string[];
  b?: string;
  d?: string;
}
export interface Selection extends Filters {
  count: number;
  pairing?: Pairing;
  entry_ids?: number[];
  row_start?: number;
  row_end?: number;
  locked?: Record<number, number>;
}
export interface PresetInput {
  name: string;
  recipe_id: string;
  selection: Omit<Selection, "locked"> | null;
  images_per_group: number;
  discord_enabled: boolean;
}
export interface Preset extends PresetInput {
  id: number;
  revision: number;
}
export interface PreviewRequest {
  recipe_id: string;
  subject: string;
  selection: Selection | null;
  images_per_group?: number;
  overrides?: Partial<RecipeSampling>;
}
export type PreviewItem = EntryFields & {
  id: number | null;
  revision: number | null;
  source_row: number | null;
  positive_prompt: string;
};
export interface Preview extends PreviewRequest {
  revision: number;
  etag: string;
  digest: string;
  matching: number;
  issues: string[];
  items: PreviewItem[];
  negative_prompt: string;
  template: string;
  original_sampling?: RecipeSampling;
  sampling: RecipeSampling;
  resource_selection: RecipeImageInputs["resource_selection"];
}
export interface StartRequest {
  request_key: string;
  preview: Preview;
}
export interface RunSummary {
  id: number;
  recipe_id: string;
  subject: string;
  status: "queued" | "running" | "paused" | "completed" | "partial";
  total: number;
  completed: number;
  needs_review: number;
  failed: number;
  outstanding: number;
  error: string | null;
}
export interface RunItem {
  position: number;
  entry: PreviewItem;
  job_id: string | null;
  status: "pending" | "queued" | "running" | "completed" | "failed" | "needs_review";
  error: string | null;
  artifact_id: number | null;
  image_id: number | null;
  original_url: string | null;
  seed: string;
}
export interface Run extends RunSummary {
  images_per_group?: number;
  sampling?: RecipeSampling;
  items: RunItem[];
  negative_prompt: string;
}

export class SeriesError extends Error {
  constructor(message: string, readonly status: number, readonly code?: string) {
    super(message);
  }
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, { cache: "no-store", ...options });
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const code = data?.detail?.code;
    const message = promptLibraryErrorMessage(data, response.status);
    throw new SeriesError(code ? code + " · " + message : message, response.status, code);
  }
  if (!data) throw new Error("伺服器未回傳資料。");
  return data;
}

function write<T>(url: string, body?: object, method = "POST", signal?: AbortSignal) {
  return request<T>(url, {
    method,
    signal,
    ...(body && { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  });
}

const root = "/api/series";
const catalog = root + "/catalog";
const entries = catalog + "/entries";
const runs = root + "/runs";
const presets = root + "/presets";
export const series = {
  catalog: (signal: AbortSignal) => request<Catalog>(catalog, { signal }),
  pairs: (input: Selection, signal: AbortSignal) => write<PairStats>(catalog + "/pairs", input, "POST", signal),
  presets: (signal: AbortSignal) => request<{ items: Preset[] }>(presets, { signal }),
  savePreset: (fields: PresetInput, previous?: Preset) => previous
    ? write<Preset>(presets + "/" + previous.id, { ...fields, revision: previous.revision }, "PUT")
    : write<Preset>(presets, fields),
  deletePreset: (item: Preset) => write<void>(presets + "/" + item.id + "?revision=" + item.revision, undefined, "DELETE"),
  stage: (file: File, signal: AbortSignal) =>
    request<ImportSummary>(catalog + "/import", { method: "POST", body: file, signal }),
  activate: (id: string) => write(catalog + "/import/" + encodeURIComponent(id) + "/activate"),
  cancel: (id: string) => write<void>(catalog + "/import/" + encodeURIComponent(id), undefined, "DELETE"),
  entries: (params: URLSearchParams, signal: AbortSignal) =>
    request<{ items: Entry[]; total: number }>(entries + "?" + params.toString(), { signal }),
  save: (fields: EntryFields, previous?: Entry) => previous
    ? write<Entry>(entries + "/" + previous.id, { ...fields, revision: previous.revision }, "PUT")
    : write<Entry>(entries, fields),
  toggleDeleted: (entry: Entry) => {
    const path = entries + "/" + entry.id + (entry.deleted ? "/restore" : "") + "?revision=" + entry.revision;
    return write<Entry>(path, undefined, entry.deleted ? "POST" : "DELETE");
  },
  preview: (input: PreviewRequest, signal: AbortSignal) => write<Preview>(root + "/preview", input, "POST", signal),
  start: (input: StartRequest) => write<Run>(root + "/start", input),
  runs: (signal: AbortSignal, offset = 0) => request<{ items: RunSummary[] }>(offset ? runs + "?offset=" + offset : runs, { signal }),
  run: (id: number, signal: AbortSignal) => request<Run>(runs + "/" + id, { signal }),
  change: (id: number, action: "pause" | "resume" | number) => {
    const path = typeof action === "number" ? "items/" + action + "/retry" : action;
    return write<Run>(runs + "/" + id + "/" + path);
  },
  saveStyle: (body: RecipeFromArtifactRequest) => write("/api/recipes/from-artifact", body),
};

export function errorText(error: unknown) {
  return error instanceof SeriesError ? error.message : "連線失敗，請確認後端服務後重試。";
}
