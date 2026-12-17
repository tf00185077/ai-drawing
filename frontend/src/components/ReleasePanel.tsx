import { useEffect, useState } from "react";
import { releaseId, releasePath, staleEvent, type Snapshot } from "../api/release";

const names: Record<string, string> = {
  backend: "Backend", data: "資料庫", comfy: "ComfyUI", workbench: "Workbench",
  mcp: "MCP", discord: "Discord Bot", direct: "本機操作工具", patreon: "Patreon Skill 檔案",
  civitai: "Civitai Skill 檔案", automation: "自動發布", generation: "生圖與影片", series: "系列分派",
  library: "圖庫與配方編輯", training: "模型訓練", caption: "標註", history: "歷史匯入",
  resources: "下載與註冊", delivery: "Discord 傳送", publishing: "發布管理", comfy_admin: "ComfyUI 管理",
};
const stages: Record<string, string> = {
  staged: "已備妥", draining: "等待工作結束", drained: "等待切換", loaded: "等待檢查",
  checked: "檢查完成", selected: "已選定功能", opening: "開放中", open: "已開放",
  partial: "部分開放", blocked: "停止接單",
};
const findings: Record<string, string> = {
  passed: "通過", failed: "失敗", unverified: "未驗證", paused: "暫停", disabled: "停用",
};
const actions: Record<string, string> = {
  drain: "停止接單", load: "切換", check: "檢查", select: "選擇功能", recheck: "重驗",
  open: "開放", ack: "簽收結果", repair: "修復本版", rollback: "回退", cancel: "取消切換",
};
const short = (value?: string | null) => value?.slice(0, 8) || "—";
const fileChecks = new Set(["patreon", "civitai"]);

export function StaleNotice() {
  const [stale, setStale] = useState(false);
  useEffect(() => {
    const notify = () => setStale(true);
    window.addEventListener(staleEvent, notify);
    return () => window.removeEventListener(staleEvent, notify);
  }, []);
  return stale ? <div className="sticky top-0 z-50 bg-amber-100 p-3 text-center text-sm text-amber-950" role="alert">
    無法確認此分頁的正式版本，已停止送出操作。請先保存輸入內容，再重新載入。系統不會自動重送。
  </div> : null;
}

export default function ReleasePanel() {
  const [state, setState] = useState<Snapshot>();
  const [error, setError] = useState(false);
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    if (!releaseId) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const response = await fetch(releasePath, { signal: controller.signal });
        const value: Snapshot = await response.json();
        if (!response.ok || !Array.isArray(value.checks) || !Array.isArray(value.opened)
          || !Array.isArray(value.enabled)) throw new Error();
        if (!controller.signal.aborted) { setState(value); setError(false); }
      } catch {
        if (!controller.signal.aborted) setError(true);
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(load, 15000);
      }
    }
    void load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [refresh]);

  if (!releaseId) return null;
  const visible = state && !error ? state : null;
  const admitted = (visible?.admitted ?? visible?.opened ?? []).filter(key => !fileChecks.has(key));
  return <section className="mt-6 rounded-xl border border-slate-700 bg-slate-900/60 p-5" aria-label="部署版本">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="font-semibold text-white">部署版本
        <span className="ml-3 text-sm text-emerald-300" aria-live="polite">
          {visible ? stages[visible.stage] || visible.stage : error ? "暫時無法查詢" : "讀取中"}
        </span>
      </h2>
      <button className="rounded border border-slate-600 px-3 py-1 text-sm hover:border-emerald-400"
        onClick={() => setRefresh(value => value + 1)}>重新讀取</button>
    </div>
    {error && <p role="alert" className="mt-2 text-sm text-amber-300">未取得最新結果。請在 Windows 查詢部署狀態。</p>}
    {visible && <>
      <p className="my-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-300">
        <span title={visible.target ?? visible.commit}>目標　{short(visible.target ?? visible.commit)}</span>
        <span title={visible.loaded_commit}>Backend　{short(visible.loaded_commit)}</span>
        <span title={releaseId}>此分頁　{short(releaseId)}</span>
        <span title={visible.previous}>前一版　{short(visible.previous)}</span>
        <span>開放　{admitted.length} / {visible.enabled.filter(key => !fileChecks.has(key)).length}</span>
      </p>
      {visible.target && visible.target !== visible.commit &&
        <p className="mb-3 text-sm text-amber-200">候選版本{stages[visible.decision_stage ?? ""]}。下方顯示目前服務的檢查結果。</p>}
      {!!visible.choices?.length && <p className="mb-3 text-sm text-slate-300">
        可用操作　{visible.choices.map(key => actions[key] ?? key).join("、")}</p>}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-slate-400"><tr>
            {["功能", "檢查", "接單", "實際版本", "來源與時間", "原因與建議"].map(h =>
              <th key={h} className="whitespace-nowrap py-2 pr-4 font-medium">{h}</th>)}
          </tr></thead>
          <tbody>{visible.enabled.map(key => {
            const check = visible.checks.find(row => row.id === key);
            const status = check?.status ?? "unverified";
            return <tr className="border-t border-slate-800" key={key}>
              <th className="whitespace-nowrap py-2 pr-4 font-medium">{names[key] ?? key}</th>
              <td className={status === "passed" ? "text-emerald-300" : status === "failed" ? "text-rose-300" : "text-amber-200"}>
                <span className="whitespace-nowrap pr-4">{findings[status] ?? status}</span>
              </td>
              <td className="whitespace-nowrap pr-4">{fileChecks.has(key) ? "僅檢查檔案" : admitted.includes(key) ? "已開放" :
                visible.authorized?.includes(key) ? "已核可，暫停中" : "未開放"}</td>
              <td className="pr-4 font-mono" title={check?.observed ?? ""}>{short(check?.observed)}</td>
              <td className="pr-4 text-xs text-slate-400">{check?.source} {check?.checked_at
                ? new Date(check.checked_at * 1000).toLocaleString("zh-TW") : "—"}</td>
              <td className="min-w-40 py-1 text-xs text-slate-300">{[check?.reason, check?.hint].filter(Boolean).join(" · ") || "—"}</td>
            </tr>;
          })}</tbody>
        </table>
      </div>
      <p className="mt-3 text-xs text-slate-400">此處僅供查詢。在 Codex 確認部署一次後，系統會自動完成例行步驟。遇到異常時，Codex 會通知你。</p>
    </>}
  </section>;
}
