import { useEffect, useMemo, useRef, useState } from "react";
import type { GenerationForm, RecipeResource, RecipeSampling, RecipeSummary } from "../../../types/api";
import { card, EntryPrompt, EntryTitle, link, Notice, primary, PromptText, SamplingDetails, secondary } from "./controls";
import { RunOptions, runOptionError } from "./RunOptions";
import { SeriesPresets } from "./SeriesPresets";
import { initialSettings, makeSelection, presetSettings, SeriesSettings, type Kind, type Settings } from "./SeriesSettings";
import {
  errorText, series, SeriesError, seriesImageLimit, type Catalog, type Entry, type EntryFields, type Preset, type Preview, type Run, type StartRequest,
} from "./seriesApi";

export interface StyleProps {
  recipes: RecipeSummary[];
  resources: RecipeResource[];
  forms: GenerationForm[];
  dirty: boolean;
  draftVersion: number;
  onRefresh: () => void;
}

function StyleDetails({ view, resources }: { view: Preview; resources: RecipeResource[] }) {
  const { sampling, resource_selection } = view;
  function resource(id: number) {
    const name = resources.find(item => item.resource_id === id)?.resource_name;
    return name ? name + " (#" + id + ")" : "#" + id;
  }
  return (
    <div className="space-y-1 break-words border-t border-slate-700 pt-3 text-xs leading-relaxed text-slate-400">
      <p className="text-sm font-medium text-white">{view.recipe_id} · v{view.revision} · {view.template}</p>
      <p>模型　{resource(resource_selection.checkpoint_id)}</p>
      <p>LoRA　{resource_selection.loras.map(lora => resource(lora.resource_id) + " × " + lora.strength_model
        + (lora.strength_clip == null ? "" : " / CLIP " + lora.strength_clip)).join("、") || "無"}</p>
      <SamplingDetails sampling={sampling} />
      <details className="pt-1"><summary className="cursor-pointer">共用負向提示詞</summary><PromptText text={view.negative_prompt} /></details>
    </div>
  );
}

const pendingKey = "workbench.series.pending.v1";

function readPending(): StartRequest | undefined {
  try {
    const data = JSON.parse(sessionStorage.getItem(pendingKey) || "null");
    if (data?.request_key && Array.isArray(data.preview?.items)) return data;
  } catch {
    // Storage may be blocked. In-session retries still use the in-memory request.
  }
}

function newKey() {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  return Array.from(bytes, (n, index) =>
    ([4, 6, 8, 10].includes(index) ? "-" : "") + n.toString(16).padStart(2, "0")).join("");
}

type Locks = Record<number, number>;
const noLocks: Locks = {};
const randomSeed = { seed_policy: "random" } as const;

function positions(view: Preview): Locks {
  return Object.fromEntries(view.items.map((item, index) => [index, item.id]));
}

export function SeriesBuilder({ catalog, changed, recipes, resources, forms, dirty, draftVersion, onRefresh,
  kind, setKind, chosen, onChoose, onBrowse, onStarted }: StyleProps & {
  catalog: Catalog;
  changed?: Entry;
  kind: Kind;
  setKind: (value: Kind) => void;
  chosen: number[];
  onChoose: (ids: number[]) => void;
  onBrowse: (initial?: EntryFields) => void;
  onStarted: (run: Run) => void;
}) {
  const maxImages = seriesImageLimit(catalog);
  const [settings, setSettings] = useState(() => initialSettings(maxImages));
  const [overrides, setOverrides] = useState<Partial<RecipeSampling>>(randomSeed);
  const [imagesPerGroup, setImagesPerGroup] = useState(1);
  const variants = catalog.supports_variants;
  const perGroup = variants ? imagesPerGroup : 1;
  const [confirmed, setConfirmed] = useState("");
  const [pending, setPending] = useState(readPending);
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  const [startError, setStartError] = useState("");
  const styles = recipes.filter(item => item.kind === "image" && !item.archived);
  const style = styles.find(item => item.id === settings.recipe_id);
  const manual = kind === "chosen" ? chosen : undefined;
  const pairing = catalog.supports_cross_pairs && kind === "sample"
    && settings.action_mode === "vary" && settings.outfit_mode === "vary" ? settings.pairing : undefined;
  const selection = useMemo(() => makeSelection(settings, kind, manual ?? [], maxImages, pairing),
    [settings, kind, manual, maxImages, pairing, style?.revision]);
  const [locked, setLocked] = useState<{ selection: typeof selection; ids: Locks }>();
  const locks = locked?.selection === selection ? locked.ids : noLocks;
  const [draw, setDraw] = useState<{ selection?: typeof selection; repeat?: Settings; ids: Locks }>();
  const groups = typeof selection === "string" ? 0 : selection?.count ?? 1;
  const total = groups * perGroup;
  const target = useMemo(() => ({ selection, draw, settings, perGroup, overrides, variants }),
    [selection, draw, settings, perGroup, overrides, variants, style?.revision]);
  const [preview, setPreview] = useState<{ target: typeof target; view: Preview }>();
  const [failure, setFailure] = useState<{ target: typeof target; error: string }>();
  const lastStyle = variants && preview?.view.recipe_id === settings.recipe_id ? preview.view : undefined;
  const selectionIssue = !style ? "請選擇已儲存的圖片配方。"
    : typeof selection === "string" ? selection
    : total > maxImages ? `本次共 ${total} 張，超過上限 ${maxImages} 張。請減少組合數或每組張數。`
    : "";
  const blocked = selectionIssue || (!settings.subject.trim() ? "請輸入這一系列的角色提示詞。"
    : variants ? runOptionError(overrides, forms, lastStyle?.template) : "");
  const view = !blocked && preview?.target === target ? preview.view : undefined;
  const error = !blocked && failure?.target === target ? failure.error : undefined;
  const complete = view && !view.issues.length && view.items.length === groups;
  const choice = view && JSON.stringify([view.recipe_id, view.revision, view.etag, draftVersion]);

  function resample(ids = locks) {
    setLocked({ selection, ids });
    setDraw({ selection, ids });
  }

  function change(patch: Partial<Settings>) {
    setStartError("");
    if (patch.recipe_id !== undefined) setOverrides(randomSeed);
    setSettings(previous => ({ ...previous, ...patch }));
  }

  function applyPreset(preset: Preset) {
    const next = presetSettings(preset, settings.subject);
    setSettings(next.settings);
    setKind(next.kind);
    onChoose(next.chosen);
    setImagesPerGroup(preset.images_per_group);
    setOverrides(randomSeed);
    setLocked(undefined);
    setDraw(undefined);
    setConfirmed("");
    setStartError("");
  }

  function repeatGroup(id: number) {
    const repeat = { ...settings, count: 1 };
    setStartError("");
    setSettings(repeat);
    setImagesPerGroup(total);
    setDraw({ repeat, ids: { 0: id } });
  }

  useEffect(() => {
    if (!changed || !selection || typeof selection === "string") return;
    if (!complete || view.items.some(item => item.id === changed.id)) resample();
    else if (kind === "sample") {
      // Recount after an unrelated edit, keeping the displayed order for this
      // request only. The next resample still uses just the user's locks.
      setDraw({ selection, ids: positions(view) });
    }
  }, [changed]);

  useEffect(() => {
    if (blocked || view || typeof selection === "string") return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      // Reuse the exact groups when only the image count or sampling changes.
      // A deliberate redraw still respects only the user's explicit locks.
      const keep = kind === "sample" && preview?.target.selection === selection
        && preview.target.draw === draw && !preview.view.issues.length && preview.view.items.length === groups;
      const sameDraw = draw?.selection === selection || (kind === "sample" && draw?.repeat === settings);
      const ids = keep ? positions(preview.view) : sameDraw ? draw.ids : noLocks;
      const input = {
        recipe_id: settings.recipe_id,
        subject: settings.subject,
        selection: selection ? { ...selection, locked: ids } : null,
        ...(variants && { images_per_group: perGroup, overrides }),
      };
      try {
        const result = await series.preview(input, controller.signal);
        if (!controller.signal.aborted) setPreview({ target, view: result });
      } catch (cause) {
        if (!controller.signal.aborted) setFailure({ target, error: errorText(cause) });
      }
    }, 300);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [blocked, target, preview]);

  function remember(request?: StartRequest) {
    setPending(request);
    try {
      if (request) sessionStorage.setItem(pendingKey, JSON.stringify(request));
      else sessionStorage.removeItem(pendingKey);
    } catch {
      // The component keeps the same frozen preview and request key until resolved.
    }
  }

  async function start(request: StartRequest) {
    if (submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setStartError("");
    remember(request);
    try {
      const run = await series.start(request);
      remember();
      setOverrides(randomSeed);
      setImagesPerGroup(1);
      onStarted(run);
    } catch (cause) {
      if (cause instanceof SeriesError && cause.status >= 400 && cause.status < 500 && cause.status !== 408) {
        remember();
        if (cause.code === "series_preview_stale") {
          resample();
          onRefresh();
        }
      }
      setStartError(errorText(cause));
    } finally {
      setBusy(false);
      submitting.current = false;
    }
  }

  function addEntry() {
    const { actions, outfits, b, d } = settings;
    onBrowse({ a: actions.length === 1 ? actions[0] : "", b: b ?? "", c: outfits.length === 1 ? outfits[0] : "", d: d ?? "", e: "" });
  }

  return (
    <div className="grid items-start gap-5 xl:grid-cols-[minmax(400px,0.8fr)_minmax(0,1.2fr)]">
      <fieldset className="min-w-0 space-y-3" disabled={busy}>
        {catalog.supports_presets && <SeriesPresets style={style} selection={selection}
          perGroup={perGroup} issue={selectionIssue} onApply={applyPreset} />}
        <SeriesSettings {...{ settings, change, kind, setKind, chosen, onChoose, catalog, onRefresh, groups, perGroup, pairing }}
          recipes={styles} onBrowse={() => onBrowse()} onPerGroup={setImagesPerGroup}>
          {lastStyle?.original_sampling && <RunOptions key={lastStyle.recipe_id} value={overrides}
            onChange={setOverrides} defaults={lastStyle.original_sampling} forms={forms} template={lastStyle.template} />}
        </SeriesSettings>
      </fieldset>
      <section className="min-w-0 space-y-3" aria-label="系列預覽">
        {startError && <Notice>{startError}</Notice>}
        {pending && !busy && <Notice>
          <p>上次送出尚未收到確認。請查看生成紀錄，或用同一識別碼重試。</p>
          <p className="my-2">{pending.preview.recipe_id} · {pending.preview.items.length * (pending.preview.images_per_group ?? 1)} 張 · {pending.preview.subject}</p>
          <div className="flex flex-wrap gap-2">
            <button className={primary} onClick={() => void start(pending)}>重試上次送出</button>
            <button className={secondary} onClick={() => { remember(); setStartError(""); }}>已核對，清除重試</button>
          </div>
        </Notice>}
        <div className={card + " space-y-4"}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-semibold text-white">系列預覽</h3>
            <span className="text-xs text-slate-400">僅預覽文字，按下生成才會送出</span>
          </div>
          {blocked && <p className="py-6 text-center text-slate-400">{blocked}</p>}
          {!blocked && !view && !error && <p role="status" className="animate-pulse py-6 text-center text-slate-400">正在組合提示詞…</p>}
          {error && <Notice>{error} <button className={link} onClick={() => resample()}>重試預覽</button></Notice>}
          {view && <>
            <div aria-live="polite" className="flex flex-wrap items-center justify-between gap-2">
              {view.selection ? <span>符合 {view.matching.toLocaleString()} {pairing === "cross" ? "組配對" : "筆"}</span> : <span>不加入新組合</span>}
              <strong className={complete ? "text-emerald-300" : "text-amber-200"}>
                {complete ? groups + " 組 × 每組 " + perGroup + " 張，共 " + total + " 張" : "已選 " + view.items.length + " / " + groups + " 組"}
              </strong>
            </div>
            {!complete && <Notice>
              {view.issues.map(issue => <p key={issue}>{issue}</p>)}
              {kind === "sample" && view.items.length > 0 && view.items.length < groups && <>
                {variants && view.items.length === 1 && view.items[0].id !== null && (
                  <button className={secondary + " mt-2 mr-3"} onClick={() => repeatGroup(view.items[0].id)}>
                    改用這 1 組預覽 {total} 張
                  </button>
                )}
                <button className={link + " mt-2"} onClick={() => change({ count: view.items.length })}>減為 {view.items.length} 組後重抽</button>
              </>}
              {view.selection && !view.matching && <button className={link + " mt-2"} onClick={addEntry}>新增組合</button>}
            </Notice>}
            {perGroup > 1 && view.sampling.seed_policy === "fixed" && <Notice>同組使用相同提示詞與固定 Seed，圖片可能相同。需要不同結果時請選「每張隨機 Seed」。</Notice>}
            <StyleDetails view={view} resources={resources} />
            <p className="text-xs leading-relaxed text-slate-400">
              {view.selection && "每組的提示詞會接在角色之後。"}風格中原有的組合會保留。
            </p>
            {dirty && <label className="flex items-start gap-2 rounded-lg bg-amber-500/10 p-3 text-amber-200">
              <input type="checkbox" className="mt-1 accent-violet-500" checked={confirmed === choice} onChange={event => setConfirmed(event.target.checked ? choice : "")} />
              保留未儲存的草稿，本系列使用已儲存的 {view.recipe_id} v{view.revision}
            </label>}
            <div className="flex flex-wrap items-center gap-2">
              <button className={secondary} disabled={busy} onClick={() => resample()}>{kind === "sample" ? "重新抽選" : "更新預覽"}</button>
              {!!Object.keys(locks).length && <button className={link} disabled={busy} onClick={() => resample({})}>解除全部鎖定並重抽</button>}
              <button className={primary + " ml-auto"} disabled={!complete || !!pending || busy || (dirty && confirmed !== choice)}
                onClick={() => void start({ request_key: newKey(), preview: view })}>{busy ? "正在送出…" : "生成 " + total + " 張"}</button>
            </div>
          </>}
        </div>
        {view?.items.map((item, index) => (
          <article key={item.id ?? "plain"} className={card}>
            <div className="flex items-start gap-3">
              <span className="rounded-md bg-violet-500/15 px-2 py-1 font-mono text-violet-200">{String(index + 1).padStart(2, "0")}</span>
              <EntryTitle item={item} />
              {kind === "sample" && item.id !== null && <button className={secondary + " ml-auto shrink-0"} disabled={!complete || busy} aria-pressed={Object.values(locks).includes(item.id)}
                onClick={() => {
                  const ids = { ...locks };
                  if (ids[index]) delete ids[index];
                  else ids[index] = item.id;
                  setLocked({ selection, ids });
                }}>{Object.values(locks).includes(item.id) ? "已鎖定" : "鎖定"}</button>}
            </div>
            <EntryPrompt item={item} />
          </article>
        ))}
      </section>
    </div>
  );
}
