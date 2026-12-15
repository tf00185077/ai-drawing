import { useEffect, useState } from "react";
import { SaveRecipeForm } from "../GenerationPanel";
import type { RecipeSaveResult } from "../useGenerationJob";
import { card, EntryPrompt, EntryTitle, link, Notice, primary, PromptText, SamplingDetails, secondary } from "./controls";
import { errorText, series, type Run, type RunItem, type RunSummary } from "./seriesApi";

const labels = {
  pending: "尚未送出", queued: "排隊中", running: "生成中", paused: "已暫停",
  completed: "已完成", partial: "有未完成項目", failed: "失敗", needs_review: "待確認",
};

function SaveStyle({ artifactId, onRefresh }: { artifactId: number; onRefresh: () => void }) {
  const [result, setResult] = useState<RecipeSaveResult>({ status: "idle" });
  async function save(id: string, title: string, shared: boolean) {
    setResult({ status: "saving" });
    try {
      await series.saveStyle({ id, title, source_artifact_id: artifactId, shared_style: shared });
      setResult({ status: "saved", id });
      onRefresh();
    } catch (cause) {
      setResult({ status: "failed", error: errorText(cause) });
    }
  }
  return (
    <details className="mt-3">
      <summary className={link + " cursor-pointer"}>另存為風格</summary>
      <p className="mt-2 text-xs text-slate-400">日後換角色會保留本張已有的組合提示詞。新系列可再加入其他組合。</p>
      <SaveRecipeForm result={result} onSave={save} />
    </details>
  );
}

function Result({ item, perGroup = 1, busy, onRetry, onRefresh }: {
  item: RunItem;
  perGroup?: number;
  busy: boolean;
  onRetry: () => void;
  onRefresh: () => void;
}) {
  const unresolved = item.status === "needs_review" || item.status === "failed";
  return (
    <article className={card}>
      <div className="flex flex-wrap items-start gap-3">
        <span className="rounded-md bg-violet-500/15 px-2 py-1 font-mono text-violet-200">{String(item.position + 1).padStart(2, "0")}</span>
        <div className="min-w-0 flex-1"><EntryTitle item={item.entry} /></div>
        <span className={unresolved ? "text-amber-200" : item.status === "completed" ? "text-emerald-300" : "text-slate-300"}>{labels[item.status]}</span>
      </div>
      <p className="mt-2 break-all text-xs text-slate-400">
        {perGroup > 1 && <>第 {Math.floor(item.position / perGroup) + 1} 組 · 第 {item.position % perGroup + 1} / {perGroup} 張 · </>}
        種子 {item.seed}{item.job_id && " · 工作 " + item.job_id}
      </p>
      {item.error && <p className="mt-2 break-words text-amber-200">{item.error}</p>}
      {item.status === "failed" && <button className={secondary + " mt-2"} disabled={busy} onClick={onRetry}>重試第 {item.position + 1} 張</button>}
      {item.original_url && (
        <a href={item.original_url} target="_blank" rel="noreferrer" className={link + " mt-3 inline-block"}>
          查看 Gallery 原圖 ↗{item.artifact_id && "　#" + item.artifact_id}
        </a>
      )}
      {item.original_url && item.artifact_id != null && <SaveStyle artifactId={item.artifact_id} onRefresh={onRefresh} />}
      <details className="mt-3">
        <summary className="cursor-pointer text-xs text-slate-400">查看當時的提示詞</summary>
        <EntryPrompt item={item.entry} />
      </details>
    </article>
  );
}

export function SeriesHistory({ active, initial, onRefresh }: {
  active: boolean;
  initial?: Run;
  onRefresh: () => void;
}) {
  const [selected, setSelected] = useState(initial?.id);
  const [detail, setDetail] = useState(initial);
  const [runs, setRuns] = useState<RunSummary[]>();
  const [offset, setOffset] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [listError, setListError] = useState("");
  const [pollError, setPollError] = useState("");
  const run = detail?.id === selected ? detail : undefined;

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    let timer: number;
    async function load() {
      try {
        const page = await series.runs(controller.signal, offset);
        if (controller.signal.aborted) return;
        setListError("");
        setRuns(page.items);
        if (page.items.length) setSelected(old => old ?? page.items[0].id);
      } catch (cause) {
        if (!controller.signal.aborted) setListError(errorText(cause));
      }
      if (!controller.signal.aborted) timer = window.setTimeout(load, 15000);
    }
    void load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [active, offset, refresh]);

  useEffect(() => {
    if (!active || !selected || busy) return;
    const controller = new AbortController();
    let timer: number;
    async function poll() {
      try {
        const result = await series.run(selected, controller.signal);
        if (controller.signal.aborted) return;
        setPollError("");
        setDetail(result);
        if (result.status === "completed") return;
      } catch (cause) {
        if (!controller.signal.aborted) setPollError(errorText(cause));
      }
      if (!controller.signal.aborted) timer = window.setTimeout(poll, 3000);
    }
    void poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [selected, active, busy, refresh]);

  async function change(action: "pause" | "resume" | number) {
    if (!run || busy) return;
    setBusy(true);
    setError("");
    try {
      setDetail(await series.change(run.id, action));
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }

  function page(next: number) {
    setOffset(next);
    setRuns(undefined);
    setSelected(undefined);
    setError("");
  }

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(240px,0.5fr)_minmax(0,1fr)]">
      <section className={card + " space-y-3"}>
        <div className="flex items-center justify-between">
          <h3 className="font-semibold text-white">生成紀錄</h3>
          <button className={link} onClick={() => setRefresh(n => n + 1)}>更新紀錄</button>
        </div>
        {listError && <Notice>{listError}</Notice>}
        {!runs && !listError && <p role="status">讀取中…</p>}
        {runs?.length === 0 && <p>{offset ? "已到最早的紀錄。" : "還沒有生成紀錄。"}</p>}
        <div className="max-h-96 space-y-1 overflow-y-auto lg:max-h-[65vh]">
          {runs?.map(summary => {
            const item = run?.id === summary.id ? run : summary;
            return (
              <button className={secondary + " block w-full space-y-1 text-left"} key={item.id} disabled={busy}
                aria-pressed={item.id === selected} onClick={() => { setSelected(item.id); setError(""); }}>
                <span className="block truncate">#{item.id} · {item.recipe_id}</span>
                <span className="block truncate text-xs text-slate-300">{item.subject}</span>
                <span className="block text-xs">{labels[item.status]} · {item.completed} / {item.total}</span>
              </button>
            );
          })}
        </div>
        {(offset > 0 || runs?.length === 50) && <div className="flex justify-between">
          <button className={link} disabled={!offset || busy} onClick={() => page(offset - 50)}>較新紀錄</button>
          <button className={link} disabled={runs?.length !== 50 || busy} onClick={() => page(offset + 50)}>較早紀錄</button>
        </div>}
      </section>
      <section className="min-w-0 space-y-3">
        {error && <Notice>{error}</Notice>}
        {pollError && <Notice>{pollError} 將自動更新進度。</Notice>}
        {run && <>
          <div className={card + " space-y-3"}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="break-all text-base font-semibold text-white">系列 #{run.id} · {run.recipe_id}</h3>
              <span role="status">{labels[run.status]}</span>
            </div>
            <p className="max-h-32 overflow-auto whitespace-pre-wrap break-words text-slate-300">{run.subject}</p>
            {run.images_per_group > 1 && <p>{run.total / run.images_per_group} 組 × 每組 {run.images_per_group} 張</p>}
            {run.sampling && <SamplingDetails sampling={run.sampling} />}
            <progress aria-label="系列進度" className="h-2 w-full accent-emerald-400" max={run.total} value={run.total - run.outstanding} />
            <p>完成 {run.completed} / {run.total}　剩餘 {run.outstanding}　失敗 {run.failed}　待確認 {run.needs_review}</p>
            {run.needs_review > 0 && <Notice>待確認項目不會自動重送。請核對 Gallery 與工作編號。
              <ul>{run.items.filter(item => item.status === "needs_review").map(item =>
                <li key={item.position}>第 {item.position + 1} 張 · {item.entry.id === null ? "僅風格＋角色" : "組合 #" + item.entry.id}{item.job_id && " · " + item.job_id}</li>
              )}</ul>
            </Notice>}
            {run.error && <Notice>{run.error}</Notice>}
            <details className="text-xs text-slate-400"><summary className="cursor-pointer">共用負向提示詞</summary><PromptText text={run.negative_prompt} /></details>
            {run.outstanding > 0 && <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-slate-400">所有系列一次送出一張。暫停會讓已送出的圖片繼續完成。</p>
              {run.status === "paused"
                ? <button className={primary} disabled={busy} onClick={() => void change("resume")}>繼續系列</button>
                : <button className={secondary} disabled={busy} onClick={() => void change("pause")}>暫停系列</button>}
            </div>}
          </div>
          {run.items.map(item => <Result key={run.id + "/" + item.position} item={item} perGroup={run.images_per_group} busy={busy}
            onRetry={() => void change(item.position)} onRefresh={onRefresh} />)}
        </>}
      </section>
    </div>
  );
}
