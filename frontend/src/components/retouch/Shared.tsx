import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import * as api from "../../api/retouch";
import type { Control, Job, Preset, Profile, RetouchState, RunAction, Settings } from "../../api/retouch";

export const btn = "rounded-lg border border-slate-600 px-2.5 py-1.5 text-sm text-slate-200 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40";
export const primary = "rounded-lg bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-40";
export const field = "min-w-0 max-w-full rounded-md border border-slate-600 bg-slate-950 px-2 py-1.5 text-sm text-white";
export const hint = "text-xs leading-relaxed text-slate-400";
export const warning = "text-sm text-amber-300 break-words";
export const row = "flex flex-wrap items-center gap-2";
export const box = "space-y-3 rounded-xl border border-slate-700 bg-slate-900 px-3 py-3 text-sm text-slate-200";

export function localTime(value: string) {
  const timestamp = new Date(/(?:Z|[+-]\d\d:\d\d)$/i.test(value) ? value : value + "Z");
  return timestamp.toLocaleString("zh-TW", {
    year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  });
}

export function RetouchDialog({ title, children, close, full }: {
  title: string; children: ReactNode; close: () => void; full?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const element = ref.current!;
    if (element.showModal) element.showModal();
    else element.open = true;
    return () => element.close?.();
  }, []);
  return (
    <dialog ref={ref} aria-label={title} onCancel={(event) => { event.preventDefault(); close(); }}
      className={"m-auto overflow-y-auto border border-slate-700 bg-slate-950 text-sm text-slate-200 shadow-2xl backdrop:bg-black/80 " +
        (full ? "h-[100dvh] max-h-[100dvh] w-screen max-w-full" : "max-h-[92dvh] w-[96vw] max-w-5xl rounded-2xl")}>
      <header className="sticky top-0 z-30 flex items-center justify-between gap-2 border-b border-slate-800 bg-slate-950 px-4 py-2">
        <h2 className="text-base font-semibold text-white">{title}</h2>
        <button className={btn} aria-label="關閉修圖" onClick={close}>關閉</button>
      </header>
      {children}
    </dialog>
  );
}

export function useRetouch(imageId?: number) {
  const [data, setData] = useState<{ state: RetouchState; profile: Profile }>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    setError("");
    Promise.all([api.getState(imageId), api.getControls()]).then(([state, profile]) => {
      if (active) setData({ state, profile });
    }).catch((e) => { if (active) setError(api.errorMessage(e)); });
    return () => { active = false; };
  }, [imageId, revision]);
  function reload() {
    setData(undefined);
    setRevision((n) => n + 1);
  }
  const waiting = error ? <p className={"p-4 " + warning} role="alert">{error} <button className={btn} onClick={reload}>重試</button></p>
    : <p className="p-4" role="status">讀取修圖設定…</p>;
  return { data, reload, waiting };
}

export const presetKey = (preset?: Preset) => preset ? preset.id + ":" + preset.revision : "";
export function PresetSelect({ presets, value, onChange, placeholder, disabled }: {
  presets: Preset[]; value: string; onChange: (preset: Preset) => void; placeholder?: string; disabled?: boolean;
}) {
  return (
    <select className={field + " flex-1"} value={value} disabled={disabled} aria-label="修圖預設"
      onChange={(e) => onChange(presets.find((p) => presetKey(p) === e.target.value)!)}>
      {(!value || placeholder) && <option value="" disabled>{placeholder || "選擇預設"}</option>}
      {presets.map((p) => <option key={presetKey(p)} value={presetKey(p)}>
        {p.name} · v{p.revision}{p.builtin ? "（內建）" : ""}
      </option>)}
    </select>
  );
}

export function neutral(control: Control, profile: Profile) {
  return control.key === "ai" ? 0 : profile.defaults[control.key];
}

export function canSelectSubject(capabilities: RetouchState["capabilities"], settings: Settings) {
  return capabilities.segment || !!(settings.mask_as_subject && settings.mask_id);
}

export function missingTools(profile: Profile, capabilities: RetouchState["capabilities"], settings: Settings) {
  const segment = canSelectSubject(capabilities, settings);
  const missing = profile.controls.filter((c) => c.requires && !(c.requires === "segment" ? segment : capabilities[c.requires]) &&
    settings[c.key] != null && settings[c.key] !== neutral(c, profile)).map((c) => c.label);
  if (settings.background_id && !segment) missing.push("替換背景");
  if (settings.lut_id && !capabilities.lut) missing.push("LUT");
  if (capabilities[String(settings.format)] === false) missing.push(String(settings.format).toUpperCase());
  return missing;
}

/** After a lost response, an identical request must recover the original receipt. */
export function useSubmitRun() {
  const unconfirmed = useRef(new Map<string, string>());
  return async (values: Omit<api.RunRequest, "request_id">) => {
    const key = JSON.stringify(values);
    const request_id = unconfirmed.current.get(key) || crypto.randomUUID();
    unconfirmed.current.set(key, request_id);
    const result = await api.startRun({ ...values, request_id });
    unconfirmed.current.delete(key);
    return result;
  };
}

export function EdgeOptions({ settings, edges, onChange }: {
  settings: Settings; edges: number[]; onChange: (edges: number[]) => void;
}) {
  return (
    <div className={row + " text-xs text-slate-300"}>
      <span>另存長邊</span>
      {[2048, 4096, 8192].map((size) => {
        const duplicate = (!settings.size_mode || settings.size_mode === "long") && settings.long_edge === size;
        return (
          <label key={size} className={"inline-flex items-center gap-1 " + (duplicate ? "opacity-50" : "")}>
            <input type="checkbox" disabled={duplicate} className="accent-emerald-400"
              checked={!duplicate && edges.includes(size)} onChange={(e) =>
                onChange(e.target.checked ? [...edges, size] : edges.filter((v) => v !== size))} />
            {size / 1024}K
          </label>
        );
      })}
      <span className="text-slate-400">僅供匯出</span>
    </div>
  );
}

export function fullVersion(job: Job) {
  return !job.preview && job.status === "completed" && !!job.url;
}
export const active = (job: Job) => ["queued", "running", "sending", "submitted", "recording", "uncertain"].includes(job.status);
const labels: Record<string, string> = {
  queued: "排隊中", running: "處理中", sending: "傳送中", submitted: "已送出", recording: "寫入中", completed: "已完成",
  failed: "失敗", paused: "已暫停", canceled: "已取消", superseded: "已有新試算", uncertain: "結果待核對",
};

export function JobLink({ job }: { job: Job }) {
  if (!job.url || job.status !== "completed") return null;
  return job.preview ? <a href={job.url} target="_blank" rel="noreferrer" className="text-sky-300 underline">預覽</a>
    : <a href={job.url} className="text-emerald-300 underline"
        download={"gallery-" + job.image_id + "-" + job.id + "." + (job.settings.format === "jpeg" ? "jpg" : job.settings.format)}>
        匯出
      </a>;
}

export function RunProgress({ jobs, onAction, pending = false }: {
  jobs: Job[]; onAction?: (action: RunAction) => void; pending?: boolean;
}) {
  if (!jobs.length) return null;
  const count = (status: string) => jobs.filter((job) => job.status === status).length;
  const actions: [RunAction, string, number][] = [
    ["pause", "暫停", count("queued")], ["resume", "繼續", count("paused")],
    ["cancel", "取消待處理項目", count("queued") + count("paused")], ["retry", "只重試失敗項目", count("failed")],
  ];
  return (
    <section className={box}>
      <div className={row}>
        <strong aria-live="polite">完成 {count("completed")} / {jobs.length}</strong>
        <progress className="h-2 min-w-24 flex-1 accent-emerald-500" max={jobs.length} value={count("completed")} />
        {onAction && actions.filter(([, , n]) => n > 0).map(([action, label]) =>
          <button key={action} className={btn} disabled={pending} onClick={() => onAction(action)}>{label}</button>)}
      </div>
      <ul className="max-h-64 space-y-1 overflow-y-auto">
        {jobs.map((job) => (
          <li key={job.id} className={row + " text-xs"}>
            <span>#{job.image_id}</span>
            <span className={job.error ? "text-amber-300" : "text-slate-300"}>{labels[job.status] || job.status}</span>
            {job.width && <span>{job.width} × {job.height}</span>}
            {job.pinned && <span className="text-emerald-300">已鎖定</span>}
            {job.error && <span className="break-all text-amber-300">{job.error}</span>}
            <JobLink job={job} />
          </li>
        ))}
      </ul>
    </section>
  );
}
