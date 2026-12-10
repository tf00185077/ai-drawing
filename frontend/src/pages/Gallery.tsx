/**
 * Phase 2c: 圖片 Gallery 瀏覽器
 * 搜尋、篩選（checkpoint / LoRA / 日期）、查看完整參數
 */
import { useEffect, useState } from "react";
import ExecutionTargetSelect from "../components/ExecutionTargetSelect";
import type { ExecutionTarget } from "../types/api";
import { parseGalleryList } from "../api/gallery";
import { approveImages, withdrawApproval, PublishingApiError } from "../api/publishing";
import type { GalleryItemWithPublish, PublishState } from "../types/publishing";

// Display model keeps seed as an exact string (see api/gallery.ts).
type GalleryDisplayItem = Omit<GalleryItemWithPublish, "seed"> & { seed: string | null };

function PublishBadge({ state }: { state?: PublishState | null }) {
  if (!state?.approved) return null;
  const label = state.published ? "已發佈" : state.batch_id != null ? `批次 #${state.batch_id}` : "已核准";
  const color = state.published ? "bg-sky-600" : state.batch_id != null ? "bg-amber-600" : "bg-emerald-600";
  return <span className={`absolute top-1 right-1 px-1.5 py-0.5 rounded text-xs text-white ${color}`}>{label}</span>;
}

const API = "/api";

export default function Gallery() {
  const [items, setItems] = useState<GalleryDisplayItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<GalleryDisplayItem | null>(null);
  const [filters, setFilters] = useState({
    checkpoint: "",
    lora: "",
    from_date: "",
    to_date: "",
  });
  const [page, setPage] = useState(0);
  const [checked, setChecked] = useState<number[]>([]);
  const [reload, setReload] = useState(0);
  const [publishMsg, setPublishMsg] = useState<string | null>(null);
  const limit = 20;

  const runPublish = async (fn: () => Promise<unknown>) => {
    setPublishMsg(null);
    try {
      await fn();
      setChecked([]);
    } catch (e) {
      if (e instanceof PublishingApiError) setPublishMsg(`${e.message} ${e.hint}`.trim());
      else setPublishMsg(e instanceof Error ? e.message : "請求失敗");
    } finally {
      // Re-sync badges even on partial failure (earlier ids may have been withdrawn).
      setReload((n) => n + 1);
    }
  };
  const approve = (ids: number[]) => runPublish(() => approveImages(ids, "web"));
  const withdraw = (ids: number[]) =>
    runPublish(async () => {
      for (const id of ids) await withdrawApproval(id);
    });

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    const params = new URLSearchParams();
    params.set("limit", String(limit));
    params.set("offset", String(page * limit));
    if (filters.checkpoint) params.set("checkpoint", filters.checkpoint);
    if (filters.lora) params.set("lora", filters.lora);
    if (filters.from_date) params.set("from_date", filters.from_date);
    if (filters.to_date) params.set("to_date", filters.to_date);
    fetch(`${API}/gallery/?${params}`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.text();
      })
      .then((text) => {
        const data = parseGalleryList(text);
        if (!cancelled) {
          setItems(data.items);
          setTotal(data.total);
        }
      })
      .catch((e) => {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : "載入失敗");
          setItems([]);
          setTotal(0);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [page, reload, filters.checkpoint, filters.lora, filters.from_date, filters.to_date]);

  const handleFilterChange = (key: keyof typeof filters, value: string) => {
    setFilters((f) => ({ ...f, [key]: value }));
    setPage(0);
  };

  const imageUrl = (item: GalleryDisplayItem) =>
    item.image_url || `/gallery/${encodeURIComponent(item.image_path)}`;

  const totalPages = Math.ceil(total / limit) || 1;

  return (
    <div>
      <h1 className="text-2xl font-bold text-white">圖庫</h1>
      <p className="text-slate-400 mt-1">瀏覽、篩選生成圖片與參數</p>

      <div className="mt-6 flex flex-wrap gap-3">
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
          placeholder="從日期"
          value={filters.from_date}
          onChange={(e) => handleFilterChange("from_date", e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-800 border border-slate-600 text-white w-40"
        />
        <input
          type="date"
          placeholder="至日期"
          value={filters.to_date}
          onChange={(e) => handleFilterChange("to_date", e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-800 border border-slate-600 text-white w-40"
        />
        <button
          onClick={() => setFilters({ checkpoint: "", lora: "", from_date: "", to_date: "" })}
          className="px-3 py-2 rounded-lg border border-slate-600 text-slate-400 hover:text-white hover:border-slate-500"
        >
          清除篩選
        </button>
      </div>

      {loading && <p className="mt-4 text-slate-500">載入中...</p>}
      {error && <p className="mt-4 text-amber-500">{error}</p>}

      {!loading && !error && (
        <>
          <p className="mt-4 text-slate-400">共 {total} 張</p>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-sm">
            <span className="text-slate-400">已選 {checked.length} 張</span>
            <button
              disabled={checked.length === 0}
              onClick={() => approve(checked)}
              className="px-3 py-1 rounded bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white"
            >
              核准選取
            </button>
            <button
              disabled={checked.length === 0}
              onClick={() => withdraw(checked)}
              className="px-3 py-1 rounded border border-slate-600 hover:bg-slate-800 disabled:opacity-50"
            >
              撤回選取
            </button>
            {publishMsg && <span className="text-amber-500">{publishMsg}</span>}
          </div>
          <div className="mt-4 grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
            {items.map((item) => (
              <div key={item.id} className="relative">
                <input
                  type="checkbox"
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
                  </div>
                  <div className="p-2 truncate text-sm text-slate-400">
                    {item.prompt?.slice(0, 40) || `#${item.id}`}...
                  </div>
                </button>
                {item.publish_state?.published ? null : item.publish_state?.approved ? (
                  <button
                    onClick={() => withdraw([item.id])}
                    className="mt-1 w-full px-2 py-1 rounded border border-slate-600 text-xs hover:bg-slate-800"
                  >
                    撤回核准
                  </button>
                ) : (
                  <button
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
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                disabled={page === 0}
                className="px-3 py-1 rounded border border-slate-600 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                上一頁
              </button>
              <span className="py-1 text-slate-400">
                {page + 1} / {totalPages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                disabled={page >= totalPages - 1}
                className="px-3 py-1 rounded border border-slate-600 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                下一頁
              </button>
            </div>
          )}

          {items.length === 0 && (
            <div className="mt-8 text-center text-slate-500 py-12 border border-dashed border-slate-700 rounded-lg">
              尚無圖片。生圖完成後會自動記錄至此。
            </div>
          )}
        </>
      )}

      {selected && (
        <DetailModal item={selected} onClose={() => setSelected(null)} imageUrl={imageUrl(selected)} />
      )}
    </div>
  );
}

function DetailModal({
  item,
  onClose,
  imageUrl,
}: {
  item: GalleryDisplayItem;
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
