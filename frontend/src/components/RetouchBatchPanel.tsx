import { useEffect, useState } from "react";
import * as api from "../api/retouch";
import type { Job, Profile, RetouchState, RunAction, RunRequest } from "../api/retouch";
import type { ApprovalScope } from "../api/publishing";
import type { GalleryFilters } from "./GalleryPublishFilters";
import { FolderRetouch } from "./retouch/FolderRetouch";
import { EdgeOptions, PresetSelect, RetouchDialog, RunProgress, active, box, btn, field, hint, localTime, missingTools, presetKey, primary, row, useRetouch, useSubmitRun, warning } from "./retouch/Shared";

export { FolderRetouch };

interface Props {
  mode: "selection" | "automatic" | "runs";
  selected: number[];
  filters: GalleryFilters;
  expectedScope?: ApprovalScope;
  onClose: () => void;
}

/** Revalidate checked IDs across all Gallery pages. Never silently shrink a submitted run. */
async function checkSelection(ids: number[], filters: GalleryFilters) {
  const query = new URLSearchParams({ ...filters, checked_ids: ids.join(","), limit: "1" });
  for (const [key, value] of Object.entries(filters)) if (!value) query.delete(key);
  const res = await fetch("/api/gallery/?" + query, { cache: "no-store" });
  if (!res.ok) throw new Error("無法核對圖庫選取範圍，請重新整理。");
  const matching = new Set<number>((await res.json()).matching_ids);
  const changed = ids.filter((id) => !matching.has(id));
  if (changed.length) throw new Error("選取範圍已變更，請關閉並重新確認 #" + changed.join("、#"));
}

function Manual({ mode, selected, filters, expectedScope, state, profile }: Props & {
  state: RetouchState; profile: Profile;
}) {
  const [preset, setPreset] = useState(() => state.presets.find((p) => p.id === "publishing") || state.presets[0]);
  const [source, setSource] = useState("original");
  const [selection, setSelection] = useState<api.SelectedImage[]>();
  const [edges, setEdges] = useState<number[]>([]);
  const [pin, setPin] = useState(false);
  const [history, setHistory] = useState(() => Array.from(new Set(state.jobs.map((j) => j.run_id))));
  const [run, setRun] = useState<string>(mode === "runs" ? history[0] : "");
  const [jobs, setJobs] = useState<Job[]>();
  const [sample, setSample] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const submitRun = useSubmitRun();
  const settings = preset?.settings || {};
  const blockers = missingTools(profile, state.capabilities, settings);
  const disabled = busy || !preset || blockers.length > 0 || !selection;

  useEffect(() => {
    setSelection(undefined);
    if (mode !== "selection" || !selected.length || selected.length > 500) return;
    let valid = true;
    setError("");
    api.getSelection(selected, source).then((items) => { if (valid) setSelection(items); })
      .catch((e) => { if (valid) setError(api.errorMessage(e)); });
    return () => { valid = false; };
  }, [mode, selected, source]);

  useEffect(() => {
    if (!run || busy || error || jobs && !jobs.some(active)) return;
    let valid = true;
    const timer = window.setTimeout(() => {
      api.getRun(run).then((result) => { if (valid) setJobs(result.jobs); })
        .catch((e) => { if (valid) setError(api.errorMessage(e)); });
    }, jobs ? 2500 : 0);
    return () => { valid = false; clearTimeout(timer); };
  }, [jobs, busy, error, run, retry]);

  function resetSample() {
    if (!sample) return;
    setJobs(undefined);
    setSample(false);
    setRun("");
  }

  async function submit(preview: boolean) {
    if (!selection) return;
    setBusy(true);
    setError("");
    try {
      await checkSelection(selected, filters);
      const values: Omit<RunRequest, "request_id"> = {
        image_ids: preview ? selected.slice(0, 1) : selected,
        selection: preview ? selection.slice(0, 1) : selection,
        source, settings, preview, pin: !preview && pin, expected_scope: expectedScope,
        preset_id: preset.id, preset_revision: preset.revision, extra_edges: preview ? [] : edges,
      };
      const result = await submitRun(values);
      setRun(result.run_id!);
      setSample(preview);
      setJobs(result.jobs);
      if (!preview) setHistory((list) => [result.run_id!, ...list]);
    } catch (e) { setError(api.errorMessage(e)); }
    finally { setBusy(false); }
  }

  async function act(action: RunAction) {
    setBusy(true);
    setError("");
    try { setJobs((await api.controlRun(run, action)).jobs); }
    catch (e) { setError(api.errorMessage(e)); }
    finally { setBusy(false); }
  }

  return <>
    {mode === "selection" && <fieldset disabled={busy} className={box + " min-w-0"}>
      <h3 className="font-semibold text-white">已選 {selected.length} 張 · 依勾選順序</h3>
      <p className="max-h-20 overflow-y-auto break-words text-xs text-slate-400">#{selected.join("、#")}</p>
      <div className={row}>
        <PresetSelect presets={state.presets} value={presetKey(preset)} onChange={(next) => { setPreset(next); setEdges([]); resetSample(); }} />
        <select className={field} aria-label="批次來源" value={source} onChange={(e) => { setSource(e.target.value); resetSample(); }}>
          <option value="original">原圖</option>
          <option value="working">工作副本（未核准則使用原圖）</option>
        </select>
      </div>
      <p className={hint}>
        主檔 · {String(settings.format || "").toUpperCase()} · {settings.size_mode === "custom" ? settings.width + " × " + settings.height :
          settings.size_mode === "short" ? "短邊 " + settings.short_edge : settings.size_mode === "scale" ? settings.scale + "×" :
          settings.long_edge ? "長邊 " + settings.long_edge : "原尺寸"} · AI 混合 {settings.ai}%
      </p>
      <EdgeOptions settings={settings} edges={edges} onChange={setEdges} />
      <label className={row}>
        <input type="checkbox" className="accent-emerald-400" checked={pin} onChange={(e) => setPin(e.target.checked)} />
        指定主檔為發佈版本
      </label>
      <p className={pin ? warning : hint}>{pin
        ? "會取代原有鎖定，等待完成才可擷取。多張時只鎖定已核准圖片。單張未核准時會沿用到下次核准。"
        : "只儲存版本。保留原有的發佈選擇和核准狀態。"}</p>
      {selected.length > 500 && <p className={warning}>每次最多 500 張。</p>}
      {!!blockers.length && <p className={warning}>請安裝必要工具或改用其他預設 · {blockers.join("、")}</p>}
      <div className={row}>
        <button className={btn} disabled={disabled} onClick={() => submit(true)}>試算首張</button>
        <button className={primary} disabled={disabled} onClick={() => submit(false)}>開始批次修圖</button>
        {busy && <span role="status">處理中…</span>}
        {!selection && !error && selected.length <= 500 && <span role="status">核對來源與發佈選擇中…</span>}
      </div>
    </fieldset>}
    {error && <p role="alert" className={warning}>{error} {run && <button className={btn} onClick={() => {
      setError(""); setJobs(undefined); setRetry((n) => n + 1);
    }}>重新查詢</button>}</p>}
    {mode === "runs" && (history.length ?
      <select value={run} className={field} disabled={busy} aria-label="近期修圖工作"
        onChange={(e) => { setRun(e.target.value); setJobs(undefined); setError(""); }}>
        {history.map((id) => {
          const job = state.jobs.find((item) => item.run_id === id)!;
          return <option key={id} value={id}>{localTime(job.created_at)} · #{job.image_id} · {id.slice(0, 8)}</option>;
        })}
      </select> : <p className={hint}>尚無手動修圖工作。</p>)}
    {run && <>
      <p className={hint}>{sample ? "首張試算 · 不列入完整版本" : "修圖工作 " + run.slice(0, 8) + " · 關閉後可從圖庫的修圖進度繼續查看"}</p>
      {jobs && <RunProgress jobs={jobs} pending={busy} onAction={act} />}
      {sample && jobs?.[0]?.url && <img className="max-h-[45vh] w-full object-contain" src={jobs[0].url} alt="首張試算" />}
    </>}
  </>;
}

function LoadManual(props: Props) {
  const { data, waiting } = useRetouch();
  return data ? <Manual {...props} {...data} /> : waiting;
}

export default function RetouchBatchPanel(props: Props) {
  const titles = { selection: "修圖選取", automatic: "自動修圖", runs: "修圖進度" };
  return <RetouchDialog title={titles[props.mode]} close={props.onClose}>
    <div className="space-y-3 p-4">
      {props.mode === "automatic" ? <FolderRetouch /> : <LoadManual {...props} />}
    </div>
  </RetouchDialog>;
}
