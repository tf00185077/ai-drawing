/**
 * Phase 2c: 圖片 Gallery 瀏覽器
 * 搜尋、篩選（checkpoint / LoRA / 日期）、查看完整參數
 */
import { useEffect, useState } from "react";
import ExecutionTargetSelect from "../components/ExecutionTargetSelect";
import GalleryApprovalDialog from "../components/GalleryApprovalDialog";
import RetouchEditor from "../components/RetouchEditor";
import RetouchBatchPanel from "../components/RetouchBatchPanel";
import { btn } from "../components/retouch/Shared";
import GalleryPublishFilters, {
  ImageHistory, PublishBadge, initialFilters, rememberView, restoreView, type GalleryFilters,
} from "../components/GalleryPublishFilters";
import type { ExecutionTarget, GalleryListResponse } from "../types/api";
import { parseGalleryList } from "../api/gallery";
import type { GalleryDisplayItem } from "../api/gallery";
import { approveImages, withdrawApprovals, PublishingApiError, type ApprovalScope, type ApprovalResult } from "../api/publishing";

const API = "/api";
const limit = 20;
const retouchLabel = { none: "", pending: "修圖中", completed: "修圖完成", failed: "修圖待處理" };

function approvalWarnings({ captured_batches, folder_error }: ApprovalResult) {
  const messages = Object.entries(captured_batches ?? {}).map(([id, time]) =>
    `批次 #${id} 已於 ${time.slice(0, 19).replace("T", " ")} 擷取，變更只影響工作版本。`);
  if (folder_error) messages.push(`資料夾同步未完成（${folder_error}），請到發佈頁重試本機同步。`);
  return messages.join(" ");
}

export default function Gallery() {
  const [items, setItems] = useState<GalleryDisplayItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<GalleryDisplayItem | null>(null);
  const [{ filters, page }, setView] = useState(restoreView);
  const [counts, setCounts] = useState<GalleryListResponse["status_counts"]>();
  const [batches, setBatches] = useState<GalleryListResponse["batches"]>([]);
  const [foldersEnabled, setFoldersEnabled] = useState(false);
  const [checked, setChecked] = useState<number[]>([]);
  const [approvalOpen, setApprovalOpen] = useState(false);
  const [panel, setPanel] = useState<"selection" | "automatic" | "runs">();
  const [editing, setEditing] = useState(false);
  const [publishPending, setPublishPending] = useState(false);
  const [reload, setReload] = useState(0);
  const [publishMsg, setPublishMsg] = useState<string | null>(null);
  const [approvalResult, setApprovalResult] = useState<string | null>(null);

  const runPublish = async (fn: () => Promise<ApprovalResult>) => {
    setPublishPending(true);
    setPublishMsg(null);
    setApprovalResult(null);
    try {
      const result = await fn();
      setPublishMsg(approvalWarnings(result));
      setChecked((ids) => ids.filter((id) => !result.image_ids.includes(id)));
    } catch (e) {
      if (e instanceof PublishingApiError) setPublishMsg(`${e.message} ${e.hint}`.trim());
      else setPublishMsg(e instanceof Error ? e.message : "請求失敗");
    } finally {
      setPublishPending(false);
      // A concurrent change can cause a conflict. Refresh badges from the Backend.
      setReload((n) => n + 1);
    }
  };
  const expectedScope: ApprovalScope | undefined = filters.publish_status === "all" ? undefined : {
    publish_status: filters.publish_status,
    ...(filters.batch_id && { batch_id: Number(filters.batch_id) }),
  };
  const approve = (ids: number[]) => runPublish(() => approveImages(ids, "web", undefined, expectedScope));
  const withdraw = (ids: number[]) => runPublish(() => withdrawApprovals(ids, expectedScope));

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    rememberView(filters, page);
    const params = new URLSearchParams();
    params.set("limit", String(limit));
    params.set("offset", String(page * limit));
    // Snapshot the selection on navigation or refresh. Toggling a checkbox alone is local.
    const submitted = new Set(checked);
    if (submitted.size) params.set("checked_ids", checked.join(","));
    for (const [key, value] of Object.entries(filters)) {
      if (value) params.set(key, value);
    }
    fetch(`${API}/gallery/?${params}`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.text();
      })
      .then((text) => {
        const data = parseGalleryList(text);
        if (!cancelled) {
          if (submitted.size && data.matching_ids != null) {
            const matching = new Set(data.matching_ids);
            setChecked((ids) => ids.filter((id) => !submitted.has(id) || matching.has(id)));
          }
          const lastPage = Math.max(0, Math.ceil(data.total / limit) - 1);
          if (page > lastPage) {
            cancelled = true;
            setView({ filters, page: lastPage });
            return;
          }
          setItems(data.items);
          setTotal(data.total);
          setCounts(data.status_counts);
          setBatches(data.batches ?? []);
          setFoldersEnabled(!!data.folders_enabled);
        }
      })
      .catch((e) => {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : "載入失敗");
          setItems([]);
          setTotal(0);
          setCounts(undefined);
          setBatches([]);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [page, reload, filters]);

  const changeFilters = (next: GalleryFilters) => {
    if (checked.length && !window.confirm(`切換篩選會清除已選的 ${checked.length} 張圖片。確定繼續？`)) return;
    setChecked([]);
    setPublishMsg(null);
    setApprovalResult(null);
    if (next.publish_status !== filters.publish_status) setBatches([]);
    setView({ filters: next, page: 0 });
  };
  const handleFilterChange = (key: "checkpoint" | "lora" | "from_date" | "to_date", value: string) =>
    changeFilters({ ...filters, [key]: value });

  const imageUrl = (item: GalleryDisplayItem) =>
    item.image_url || `/gallery/${encodeURIComponent(item.image_path)}`;

  const totalPages = Math.ceil(total / limit) || 1;

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="mr-2 text-2xl font-bold text-white">圖庫</h1>
        <button className={btn} disabled={publishPending} onClick={() => setPanel("runs")}>修圖進度</button>
        <button className={btn} disabled={!foldersEnabled || publishPending}
          title={foldersEnabled ? "未分批及所有未發佈資料夾" : "請先啟用工作資料夾"}
          onClick={() => setPanel("automatic")}>自動修圖</button>
      </div>
      <p className="text-slate-400 mt-1">這裡顯示圖庫原圖。到<a className="mx-1 text-emerald-400 hover:underline" href="/publishing">發佈頁</a>查看修圖與上傳紀錄。</p>

      <fieldset className="mt-6 flex flex-wrap gap-3" disabled={publishPending || approvalOpen}>
        <input
          type="text"
          placeholder="篩選 Checkpoint"
          value={filters.checkpoint}
          onChange={(e) => handleFilterChange("checkpoint", e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-800 border border-slate-600 text-white placeholder-slate-500 w-40"
        />
        <input
          type="text"
          placeholder="篩選 LoRA"
          value={filters.lora}
          onChange={(e) => handleFilterChange("lora", e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-800 border border-slate-600 text-white placeholder-slate-500 w-40"
        />
        <input
          type="date"
          aria-label="生成日期起"
          placeholder="從日期"
          value={filters.from_date}
          onChange={(e) => handleFilterChange("from_date", e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-800 border border-slate-600 text-white w-40"
        />
        <input
          type="date"
          aria-label="生成日期迄"
          placeholder="至日期"
          value={filters.to_date}
          onChange={(e) => handleFilterChange("to_date", e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-800 border border-slate-600 text-white w-40"
        />
        <button
          onClick={() => changeFilters({ ...initialFilters })}
          className="px-3 py-2 rounded-lg border border-slate-600 text-slate-400 hover:text-white hover:border-slate-500"
        >
          清除篩選
        </button>
        <button
          disabled={loading}
          onClick={() => setReload((n) => n + 1)}
          className="px-3 py-2 rounded-lg border border-slate-600 text-slate-300 hover:bg-slate-800 disabled:opacity-50"
        >
          重新整理
        </button>
        <div className="basis-full min-w-0">
          <GalleryPublishFilters filters={filters} counts={counts} batches={batches} onChange={changeFilters} />
        </div>
      </fieldset>

      {loading && <p className="mt-4 text-slate-500">載入中...</p>}
      {error && <p className="mt-4 text-amber-500">{error}</p>}

      {!loading && !error && (
        <>
          <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
            <span className="text-slate-400">共 {total} 張</span>
            <span className="text-slate-400">已選 {checked.length} 張</span>
            <span className="text-slate-400">第 {page + 1} / {totalPages} 頁</span>
            {checked.length > 0 && (
              <button
                disabled={publishPending}
                className="text-slate-300 hover:underline"
                onClick={() => setChecked([])}
              >清除選取</button>
            )}
            <button
              disabled={publishPending || checked.length === 0}
              onClick={() => {
                setPublishMsg(null);
                setApprovalResult(null);
                setApprovalOpen(true);
              }}
              className="px-3 py-1 rounded bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white"
            >
              核准選取
            </button>
            <button
              disabled={publishPending || checked.length === 0}
              onClick={() => withdraw(checked)}
              className="px-3 py-1 rounded border border-slate-600 hover:bg-slate-800 disabled:opacity-50"
            >
              撤回選取
            </button>
            <button disabled={publishPending || !checked.length} className={btn} onClick={() => setPanel("selection")}>修圖選取</button>
            {publishMsg && <span role="alert" className="text-amber-400">{publishMsg}</span>}
            {approvalResult && (
              <span role="status" className="break-all text-emerald-400">
                {approvalResult} <a className="ml-1 underline" href="/publishing">查看發佈頁</a>
              </span>
            )}
          </div>
          <div className="mt-4 grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
            {items.map((item) => (
              <div key={item.id} className="relative">
                <input
                  type="checkbox"
                  disabled={publishPending}
                  aria-label={`選取 #${item.id}`}
                  checked={checked.includes(item.id)}
                  onChange={(e) =>
                    setChecked((c) => (e.target.checked ? [...c, item.id] : c.filter((x) => x !== item.id)))
                  }
                  className="absolute top-1 left-1 z-10 h-4 w-4"
                />
                <button
                  onClick={() => setSelected(item)}
                  className="block w-full text-left rounded-lg overflow-hidden border border-slate-700 bg-slate-900/50 hover:border-emerald-500/50 transition-colors"
                >
                  <div className="aspect-square bg-slate-800 relative">
                    <img
                      src={imageUrl(item)}
                      alt=""
                      className="w-full h-full object-cover"
                      onError={(e) => {
                        (e.target as HTMLImageElement).src =
                          "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='100' height='100'%3E%3Crect fill='%23334155' width='100' height='100'/%3E%3Ctext fill='%2394a3b8' x='50%25' y='50%25' dominant-baseline='middle' text-anchor='middle' font-size='12'%3E無預覽%3C/text%3E%3C/svg%3E";
                      }}
                    />
                    <PublishBadge state={item.publish_state} />
                    {item.retouch && (item.retouch.pinned || item.retouch.status !== "none") &&
                      <span className="absolute bottom-1 left-1 rounded bg-slate-950/90 px-1.5 py-1 text-xs text-sky-200">
                        {retouchLabel[item.retouch.status]}{item.retouch.pinned && " · 已鎖定"}
                      </span>}
                  </div>
                  <div className="p-2 truncate text-sm text-slate-400">
                    {item.prompt?.slice(0, 40) || `#${item.id}`}...
                  </div>
                </button>
                <ImageHistory state={item.publish_state} />
                {item.publish_state?.published && !foldersEnabled ? null : item.publish_state?.approved ? (
                  <button
                    disabled={publishPending}
                    onClick={() => withdraw([item.id])}
                    className="mt-1 w-full px-2 py-1 rounded border border-slate-600 text-xs hover:bg-slate-800"
                  >
                    撤回核准
                  </button>
                ) : (
                  <button
                    disabled={publishPending}
                    onClick={() => approve([item.id])}
                    className="mt-1 w-full px-2 py-1 rounded border border-emerald-600 text-emerald-400 text-xs hover:bg-slate-800"
                  >
                    核准發佈
                  </button>
                )}
              </div>
            ))}
          </div>

          {totalPages > 1 && (
            <div className="mt-6 flex gap-2">
              <button
                onClick={() => setView({ filters, page: page - 1 })}
                disabled={page === 0 || publishPending}
                className="px-3 py-1 rounded border border-slate-600 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                上一頁
              </button>
              <span className="py-1 text-slate-400">
                {page + 1} / {totalPages}
              </span>
              <button
                onClick={() => setView({ filters, page: page + 1 })}
                disabled={page >= totalPages - 1 || publishPending}
                className="px-3 py-1 rounded border border-slate-600 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                下一頁
              </button>
            </div>
          )}

          {items.length === 0 && (
            <div className="mt-8 text-center text-slate-500 py-12 border border-dashed border-slate-700 rounded-lg">
              {filters.batch_id ? (
                <>
                  此批次目前沒有符合篩選條件的原圖。
                  <button className="ml-2 text-emerald-400 hover:underline" onClick={() => changeFilters({ ...filters, batch_id: "" })}>
                    顯示全部批次
                  </button>
                </>
              ) : "目前沒有符合篩選條件的圖片。"}
            </div>
          )}
        </>
      )}

      {approvalOpen && (
        <GalleryApprovalDialog
          imageIds={checked}
          expectedScope={expectedScope}
          checkingSelection={loading || !!error}
          onCancel={() => setApprovalOpen(false)}
          onRefresh={() => setReload((n) => n + 1)}
          onApproved={(result) => {
            const { batch } = result;
            setPublishMsg(approvalWarnings(result));
            setApprovalResult(batch
              ? `已核准 ${checked.length} 張，草稿批次 #${batch.id}「${batch.name || "未命名"}」`
              : `已核准 ${checked.length} 張`);
            setChecked([]);
            setApprovalOpen(false);
          }}
        />
      )}
      {panel && <RetouchBatchPanel mode={panel} selected={checked} filters={filters} expectedScope={expectedScope}
        onClose={() => { setPanel(undefined); setReload((n) => n + 1); }} />}
      {selected && editing && (
        <RetouchEditor imageId={selected.id} approved={!!selected.publish_state?.approved}
          onClose={() => { setEditing(false); setSelected(null); setReload((n) => n + 1); }} />
      )}
      {selected && !editing && (
        <DetailModal item={selected} onRetouch={() => setEditing(true)} onClose={() => setSelected(null)} imageUrl={imageUrl(selected)} />
      )}
    </div>
  );
}

function DetailModal({
  item,
  onRetouch,
  onClose,
  imageUrl,
}: {
  item: GalleryDisplayItem;
  onRetouch: () => void;
  onClose: () => void;
  imageUrl: string;
}) {
  const [rerunStatus, setRerunStatus] = useState<"idle" | "loading" | "ok" | "err">("idle");
  const [rerunMsg, setRerunMsg] = useState("");
  const [executionTarget, setExecutionTarget] = useState<ExecutionTarget>("local");

  const handleRerun = async () => {
    setRerunStatus("loading");
    setRerunMsg("");
    try {
      const res = await fetch(`${API}/gallery/${item.id}/rerun`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ execution_target: executionTarget }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        setRerunStatus("ok");
        setRerunMsg(`已加入佇列，job_id: ${data.job_id || ""}`);
      } else {
        setRerunStatus("err");
        setRerunMsg(data.detail || `HTTP ${res.status}`);
      }
    } catch (e) {
      setRerunStatus("err");
      setRerunMsg(e instanceof Error ? e.message : "請求失敗");
    }
  };

  const handleExport = async (format: "json" | "csv") => {
    const res = await fetch(`${API}/gallery/${item.id}/export?format=${format}`);
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `gallery_${item.id}.${format}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70"
      onClick={onClose}
    >
      <div
        className="max-w-2xl w-full mx-4 max-h-[90vh] overflow-auto rounded-lg bg-slate-900 border border-slate-700 p-4"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 items-start gap-4">
          <img
            src={imageUrl}
            alt=""
            className="max-w-full max-h-80 rounded object-contain bg-slate-800"
          />
          <div className="flex-1 min-w-0">
            <h3 className="font-semibold text-white">#{item.id}</h3>
            <dl className="mt-3 space-y-1 text-sm">
              <ParamRow label="Checkpoint" value={item.checkpoint} />
              <ParamRow label="LoRA" value={item.lora} />
              <ParamRow label="Seed" value={item.seed} />
              <ParamRow label="Steps" value={item.steps?.toString()} />
              <ParamRow label="CFG" value={item.cfg?.toString()} />
              <ParamRow label="建立時間" value={item.created_at?.slice(0, 19).replace("T", " ")} />
            </dl>
          </div>
        </div>
        <div className="mt-4 space-y-2">
          <div>
            <span className="text-slate-400 text-sm">Prompt:</span>
            <p className="text-white text-sm break-words mt-0.5">{item.prompt || "-"}</p>
          </div>
          {item.negative_prompt && (
            <div>
              <span className="text-slate-400 text-sm">Negative:</span>
              <p className="text-slate-300 text-sm break-words mt-0.5">{item.negative_prompt}</p>
            </div>
          )}
        </div>
        <ExecutionTargetSelect
          value={executionTarget}
          onChange={setExecutionTarget}
          className="mt-4 max-w-xs"
        />
        <div className="mt-4 flex flex-wrap gap-2">
          <button className="rounded-lg border border-emerald-600 px-4 py-2 text-emerald-300 hover:bg-slate-800" onClick={onRetouch}>
            修圖
          </button>
          <button
            onClick={handleRerun}
            disabled={rerunStatus === "loading"}
            className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white"
          >
            {rerunStatus === "loading" ? "處理中..." : "一鍵重現"}
          </button>
          <button
            onClick={() => handleExport("json")}
            className="px-4 py-2 rounded-lg border border-slate-600 hover:bg-slate-800"
          >
            匯出 JSON
          </button>
          <button
            onClick={() => handleExport("csv")}
            className="px-4 py-2 rounded-lg border border-slate-600 hover:bg-slate-800"
          >
            匯出 CSV
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-lg border border-slate-600 hover:bg-slate-800"
          >
            關閉
          </button>
        </div>
        {rerunMsg && (
          <p
            className={`mt-2 text-sm ${rerunStatus === "ok" ? "text-emerald-400" : "text-amber-500"}`}
          >
            {rerunMsg}
          </p>
        )}
      </div>
    </div>
  );
}

function ParamRow({ label, value }: { label: string; value?: string | null }) {
  if (value == null || value === "") return null;
  return (
    <div className="break-words">
      <dt className="text-slate-500 inline">{label}: </dt>
      <dd className="inline text-slate-200">{value}</dd>
    </div>
  );
}
