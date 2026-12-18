import type { GalleryListResponse, GalleryStatus } from "../types/api";
import { batchLabels, type PublishState } from "../types/publishing";

const statuses: { key: GalleryStatus; label: string; color: string }[] = [
  { key: "all", label: "全部", color: "bg-slate-100 text-slate-950" },
  { key: "unapproved", label: "未核准", color: "bg-slate-600 text-white" },
  { key: "approved", label: "已核准", color: "bg-emerald-700 text-white" },
  { key: "batched", label: "已有批次", color: "bg-amber-400 text-amber-950" },
  { key: "published", label: "已發布", color: "bg-sky-700 text-white" },
];

const retouchOptions = [
  ["", "所有修圖狀態"], ["none", "尚未修圖"], ["pending", "修圖中"], ["completed", "修圖完成"],
  ["failed", "修圖待處理"], ["pinned", "已鎖定發佈版本"],
];

export const initialFilters = {
  retouch_status: "",
  checkpoint: "", lora: "", from_date: "", to_date: "", publish_status: "all" as GalleryStatus, batch_id: "",
};
export type GalleryFilters = typeof initialFilters;

// Restore the view when returning from Publishing. Checked IDs never cross navigation.
const storageKey = "gallery-view-v1";

export function restoreView() {
  const filters = { ...initialFilters };
  let page = 0;
  try {
    const params = new URLSearchParams(sessionStorage.getItem(storageKey) || "");
    for (const field of ["checkpoint", "lora", "from_date", "to_date"] as const) {
      filters[field] = params.get(field) || "";
    }
    filters.publish_status = statuses.find(({ key }) => key === params.get("publish_status"))?.key || "all";
    filters.retouch_status = retouchOptions.find(([id]) => id === params.get("retouch_status"))?.[0] || "";
    const batch = params.get("batch_id");
    if (["batched", "published"].includes(filters.publish_status) && batch && /^[1-9]\d*$/.test(batch)) {
      filters.batch_id = batch;
    }
    const saved = Number(params.get("page"));
    if (Number.isSafeInteger(saved) && saved > 0) page = saved;
  } catch { /* Storage may be disabled. */ }
  return { filters, page };
}

export function rememberView(filters: GalleryFilters, page: number) {
  try {
    sessionStorage.setItem(storageKey, new URLSearchParams({ ...filters, page: String(page) }).toString());
  } catch { /* Browsing still works without persistent storage. */ }
}

export function PublishBadge({ state }: { state?: PublishState | null }) {
  const current = state?.published ? "published" : state?.batch_id != null ? "batched" :
    state?.approved ? "approved" : "unapproved";
  const { color, label } = statuses.find(({ key }) => key === current)!;
  return (
    <span className={`absolute top-1 right-1 px-1.5 py-0.5 rounded text-xs ${color}`}>
      {current === "batched" ? <>已有<span>批次 #{state.batch_id}</span></> : label}
    </span>
  );
}

export function ImageHistory({ state }: { state?: PublishState | null }) {
  if (!state) return null;
  const historyId = state.previous_batch_id ?? (state.published ? state.batch_id : null);
  return (
    <div className="text-xs">
      {state.verification_pending && <p className="mt-1 text-amber-300">已發布，上傳清單待核對</p>}
      {state.captured_at && (
        <p className="mt-1 text-slate-400">
          {state.captured_at.slice(0, 19).replace("T", " ")} 已擷取，變更只影響工作版本。
        </p>
      )}
      {historyId != null && (
        <a href={`/publishing#history-${historyId}`} className="mt-1 inline-block text-sky-300 hover:underline">
          曾發布於 #{historyId} ↗
        </a>
      )}
    </div>
  );
}

interface Props {
  filters: GalleryFilters;
  counts?: GalleryListResponse["status_counts"];
  batches: GalleryListResponse["batches"];
  onChange: (next: GalleryFilters) => void;
}

export default function GalleryPublishFilters({ filters, counts, batches, onChange }: Props) {
  const selected = filters.batch_id;
  const selectedMissing = selected && !batches.some(({ id }) => String(id) === selected);
  return (
    <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
      <div role="group" aria-label="發布狀態" className="flex flex-wrap gap-1.5">
        {statuses.map(({ key, label, color }) => {
          const active = key === filters.publish_status;
          return (
            <button
              key={key}
              aria-pressed={active}
              onClick={() => !active && onChange({ ...filters, publish_status: key, batch_id: "" })}
              className={`flex items-center gap-2 rounded-lg border px-3 py-1.5 ${active
                ? `font-medium border-transparent ${color}` : "border-slate-700 text-slate-300 hover:bg-slate-800"}`}
            >
              {label} <span className="tabular-nums">{counts?.[key]?.toLocaleString("zh-TW") ?? "…"}</span>
            </button>
          );
        })}
      </div>
      <select aria-label="修圖狀態" value={filters.retouch_status}
        className="rounded-lg border border-slate-600 bg-slate-800 px-2 py-1.5 text-white"
        onChange={(e) => onChange({ ...filters, retouch_status: e.target.value })}>
        {retouchOptions.map(([value, label]) => <option value={value} key={value}>{label}</option>)}
      </select>
      {(filters.publish_status === "batched" || filters.publish_status === "published") && (
        <label className="flex min-w-0 items-center gap-2 text-slate-300">
          <span className="shrink-0">批次</span>
          <select
            aria-label="篩選批次"
            className="min-w-0 max-w-sm rounded-lg border border-slate-600 bg-slate-800 px-2 py-1.5 text-white"
            value={selected}
            onChange={(e) => onChange({ ...filters, batch_id: e.target.value })}
          >
            <option value="">全部批次</option>
            {selectedMissing && <option value={selected}>#{selected} · 無符合結果</option>}
            {batches.map((batch) => (
              <option key={batch.id} value={batch.id}>
                #{batch.id} {batch.name?.trim() || "未命名"} · {batch.count} 張 · {batchLabels[batch.status]}
              </option>
            ))}
          </select>
        </label>
      )}
    </div>
  );
}
