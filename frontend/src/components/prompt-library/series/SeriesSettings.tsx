import { useEffect, useMemo, useState, type ReactNode } from "react";
import type { RecipeSummary } from "../../../types/api";
import { card, Choices, field, LabelSelect, link, Notice, secondary } from "./controls";
import {
  columns, errorText, series, seriesImageLimit, type AxisMode, type Catalog, type Filters,
  type Pairing, type PairStats, type Preset, type Selection,
} from "./seriesApi";

const catalogKinds = { sample: "自動抽選", chosen: "逐筆手選", range: "Excel 列號" };
const kinds = { plain: "僅風格＋角色", ...catalogKinds };
const modes = { open: "不限", fixed: "固定", vary: "變化" };
const pairings = { cross: "交叉組合", distinct: "各自不重複" };
const preferencesKey = "workbench.series.settings.v1";
export type Kind = keyof typeof kinds;

export interface Settings extends Filters {
  recipe_id: string;
  pairing: Pairing;
  count: number;
  subject: string;
  from: string;
  to: string;
}

export function initialSettings(maxImages: number): Settings {
  const defaults: Settings = {
    recipe_id: "", count: 3, action_mode: "vary", outfit_mode: "fixed", pairing: "cross",
    actions: [], outfits: [], subject: "", from: "2", to: "4",
  };
  try {
    const saved = JSON.parse(localStorage.getItem(preferencesKey) || "null");
    if (!saved || typeof saved.recipe_id !== "string" || !Number.isInteger(saved.count)
      || saved.count < 1 || saved.count > maxImages || !Object.keys(modes).includes(saved.action_mode)
      || !Object.keys(modes).includes(saved.outfit_mode)) return defaults;
    return { ...defaults, recipe_id: saved.recipe_id, count: saved.count, action_mode: saved.action_mode,
      outfit_mode: saved.outfit_mode, pairing: saved.pairing === "distinct" ? "distinct" : "cross" };
  } catch {
    return defaults;
  }
}

export function makeSelection(settings: Settings, kind: Kind, chosen: number[], maxImages: number, pairing?: Pairing): Selection | null | string {
  if (kind === "plain") return null;
  const { count, actions, outfits, action_mode, outfit_mode, b, d } = settings;
  const filters = { actions, outfits, action_mode, outfit_mode, b: b || undefined, d: d || undefined };
  if (kind === "sample") return { ...filters, count, ...(pairing && { pairing }) };
  if (kind === "chosen") {
    if (!chosen.length) return "請從組合清單手選至少一筆。";
    if (chosen.length > maxImages) return `每個系列最多可選 ${maxImages} 筆。`;
    return { ...filters, entry_ids: chosen, count: chosen.length };
  }
  const start = Number(settings.from);
  const end = Number(settings.to);
  if (!Number.isInteger(start) || !Number.isInteger(end) || start < 2 || end < start) return "請從第 2 列起指定連續列，結束列不可小於起始列。";
  if (end > 100001) return "列號超出匯入範圍，最大列號為 100001。";
  if (end - start >= maxImages) return `每個系列最多可選 ${maxImages} 列，請縮短範圍。`;
  return { ...filters, row_start: start, row_end: end, count: end - start + 1 };
}

export function presetSettings({ recipe_id, selection }: Preset, subject: string) {
  const chosen = selection?.entry_ids ?? [];
  const kind: Kind = !selection ? "plain" : chosen.length ? "chosen" : selection.row_start != null ? "range" : "sample";
  const settings: Settings = {
    recipe_id, subject, count: selection?.count ?? 1,
    action_mode: selection?.action_mode ?? "vary", outfit_mode: selection?.outfit_mode ?? "fixed",
    // Existing dual-variation presets made every action and every outfit unique.
    pairing: kind === "sample" && selection.action_mode === "vary" && selection.outfit_mode === "vary"
      ? selection.pairing ?? "distinct" : "cross",
    actions: selection?.actions ?? [], outfits: selection?.outfits ?? [],
    b: selection?.b ?? undefined, d: selection?.d ?? undefined,
    from: String(selection?.row_start ?? 2), to: String(selection?.row_end ?? 4),
  };
  return { kind, chosen, settings };
}

function Axis({ column, mode, selected, options, onChange }: {
  column: "a" | "c";
  mode: AxisMode;
  selected: string[];
  options: string[];
  onChange: (mode: AxisMode, values: string[]) => void;
}) {
  const title = columns[column] + "（" + column.toUpperCase() + "）";
  return (
    <div className="min-w-0 space-y-2">
      <h4 className="font-medium text-white">{title}</h4>
      <Choices label={title} values={modes} selected={mode} onSelect={next => {
        if (next !== mode) onChange(next, next === "open" || selected.length > 1 ? [] : selected);
      }} />
      {mode === "fixed" && (
        <select aria-label={"固定" + columns[column]} className={field} value={selected[0] ?? ""}
          onChange={event => onChange(mode, event.target.value ? [event.target.value] : [])}>
          <option value="">自動選一種</option>
          {selected[0] && !options.includes(selected[0]) && <option value={selected[0]}>{selected[0]}（未列出）</option>}
          {options.map(value => <option key={value}>{value}</option>)}
        </select>
      )}
      {mode === "vary" && <details className="rounded-lg bg-slate-800 p-2">
        <summary className="cursor-pointer">{selected.length ? "已選 " + selected.length + " 種" : "全部可選"}</summary>
        <button className={link + " py-1"} disabled={!selected.length} onClick={() => onChange(mode, [])}>清空限制</button>
        {selected.length >= 512 && <p className="text-sm text-amber-300">最多勾選 512 種，清空限制可使用全部。</p>}
        <div className="max-h-44 space-y-1 overflow-y-auto">
          {[...new Set([...options, ...selected])].map(value => (
            <label key={value} className="flex gap-2 break-all rounded p-1 hover:bg-slate-700">
              <input className="accent-violet-500" type="checkbox" checked={selected.includes(value)}
                disabled={selected.length >= 512 && !selected.includes(value)}
                onChange={event => onChange(mode, event.target.checked ? [...selected, value] : selected.filter(item => item !== value))} />
              {value}
            </label>
          ))}
        </div>
      </details>}
    </div>
  );
}

function CountSelect({ label, count, max, onChange }: {
  label: string; count: number; max: number; onChange: (count: number) => void;
}) {
  return (
    <label className="block min-w-0 font-medium text-white">{label}
      <select className={field} value={count} onChange={event => onChange(Number(event.target.value))}>
        {Array.from({ length: max }, (_, index) => <option key={index} value={index + 1}>{index + 1}</option>)}
      </select>
    </label>
  );
}

function CrossPairs({ settings, catalog, perGroup, onCount }: {
  settings: Settings;
  catalog: Catalog;
  perGroup: number;
  onCount: (count: number) => void;
}) {
  const { actions, outfits, b, d } = settings;
  const [retry, setRetry] = useState(0);
  // Availability depends on the catalog and filters, not the prompt, locks, or requested count.
  const query = useMemo<Selection>(() => ({
    count: 1, action_mode: "vary", outfit_mode: "vary", pairing: "cross", actions, outfits, b: b || undefined, d: d || undefined,
  }), [catalog, actions, outfits, b, d, retry]);
  const [result, setResult] = useState<{ query: Selection; stats?: PairStats; error?: string }>();
  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
        const stats = await series.pairs(query, controller.signal);
        if (!controller.signal.aborted) setResult({ query, stats });
      } catch (cause) {
        if (!controller.signal.aborted) setResult({ query, error: errorText(cause) });
      }
    }, 250);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [query]);

  if (result?.query !== query) return <p role="status" className="text-slate-400">正在計算可用配對…</p>;
  if (result.error) return <Notice>{result.error} <button className={link} onClick={() => setRetry(n => n + 1)}>重新計算</button></Notice>;
  const { available, possible } = result.stats;
  const capacity = Math.floor(seriesImageLimit(catalog) / perGroup);
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <strong aria-live="polite" className="text-violet-200">可用配對 {available.toLocaleString()} / {possible.toLocaleString()} 組</strong>
        <button className={secondary} disabled={!available} onClick={() => onCount(Math.min(available, capacity))}>
          {available > capacity ? `選取 ${capacity} 組` : "全部選取"}
        </button>
      </div>
      {available < possible && <p className="text-xs text-amber-200">有 {(possible - available).toLocaleString()} 組配對沒有符合條件的資料。</p>}
      {available > capacity && <p className="text-xs text-amber-200">每組 {perGroup} 張，本次最多可選 {capacity} 組。</p>}
      <p className="text-xs leading-relaxed text-slate-400">同一動作可配不同服裝。每種配對只選一次，從符合條件的組合中隨機抽一筆。</p>
    </div>
  );
}

export function SeriesSettings({ settings, change, kind, setKind, chosen, onChoose, onBrowse, catalog, recipes, onRefresh,
  groups, perGroup, pairing, onPerGroup, children }: {
  settings: Settings;
  change: (patch: Partial<Settings>) => void;
  kind: Kind;
  setKind: (kind: Kind) => void;
  chosen: number[];
  onChoose: (ids: number[]) => void;
  onBrowse: () => void;
  catalog: Catalog;
  recipes: RecipeSummary[];
  onRefresh: () => void;
  groups: number;
  perGroup: number;
  pairing?: Pairing;
  onPerGroup: (count: number) => void;
  children?: ReactNode;
}) {
  const { recipe_id, count, action_mode, outfit_mode } = settings;
  const maxImages = seriesImageLimit(catalog);
  const [savedError, setSavedError] = useState(false);
  useEffect(() => {
    try {
      localStorage.setItem(preferencesKey, JSON.stringify({ recipe_id, count, action_mode, outfit_mode, pairing: settings.pairing }));
    } catch {
      setSavedError(true);
    }
  }, [recipe_id, count, action_mode, outfit_mode, settings.pairing]);

  return (
    <section className={card + " space-y-5"}>
      <div>
        <div className="flex justify-between gap-2">
          <label htmlFor="series-style" className="font-medium text-white">已儲存風格</label>
          <button className={link} onClick={onRefresh}>更新清單</button>
        </div>
        <select id="series-style" className={field} value={recipe_id} onChange={event => change({ recipe_id: event.target.value })}>
          <option value="">選擇圖片配方</option>
          {recipe_id && !recipes.some(item => item.id === recipe_id) && <option value={recipe_id}>{recipe_id}（未列出）</option>}
          {[false, true].map(shared => (
            <optgroup key={String(shared)} label={shared ? "已分享" : "私人"}>
              {recipes.filter(item => !!item.shared_style === shared).map(item => (
                <option key={item.id} value={item.id}>{item.title} · {item.id} · v{item.revision}</option>
              ))}
            </optgroup>
          ))}
        </select>
        {!recipes.length && <p className="mt-2 text-amber-200">目前沒有可選風格，請先儲存圖片配方或更新清單。</p>}
      </div>
      <label className="block font-medium text-white">角色提示詞
        <textarea rows={3} className={field} placeholder="輸入本系列共用的角色描述"
          value={settings.subject} onChange={event => change({ subject: event.target.value })} />
      </label>
      <div className="space-y-3 border-t border-slate-700 pt-4">
        {catalog.initialized ? (
          <Choices label="選取方式" values={catalog.supports_variants ? kinds : catalogKinds} selected={kind} onSelect={setKind} />
        ) : (
          <p>目前僅使用風格與角色。需要搭配組合時，可到<button className={link} onClick={onBrowse}>組合清單匯入 Excel</button>。</p>
        )}
        {kind === "range" && <div className="grid grid-cols-2 gap-3">
          <label>起始列<input type="number" min={2} className={field} value={settings.from} onChange={event => change({ from: event.target.value })} /></label>
          <label>結束列（含）<input type="number" min={2} className={field} value={settings.to} onChange={event => change({ to: event.target.value })} /></label>
        </div>}
        {kind === "chosen" && <>
          <button className={secondary + " w-full"} onClick={onBrowse}>到組合清單手選 · {chosen.length} / {maxImages}</button>
          <div className="flex flex-wrap gap-1">
            {chosen.map(id => <button key={id} aria-label={"移除 #" + id} className={secondary}
              onClick={() => onChoose(chosen.filter(other => other !== id))}>#{id} ×</button>)}
          </div>
        </>}
        <div className="flex flex-wrap items-end gap-3">
          {kind === "sample" && <div className="min-w-24 flex-1">
            <CountSelect label="組合數" count={count} max={maxImages} onChange={count => change({ count })} />
          </div>}
          {catalog.supports_variants && <>
            {kind !== "plain" && <span className="pb-2 text-slate-400">{kind !== "sample" && groups + " 組 "}×</span>}
            <div className="min-w-24 flex-1">
              <CountSelect label={kind === "plain" ? "生成張數" : "每組張數"} count={perGroup} max={maxImages} onChange={onPerGroup} />
            </div>
          </>}
          <strong aria-live="polite" className={"pb-2 " + (groups * perGroup > maxImages ? "text-amber-200" : "text-violet-200")}>
            共 {groups * perGroup} 張
          </strong>
        </div>
        <p className="text-xs leading-relaxed text-slate-400">
          {kind === "plain" ? "使用同一份提示詞，不加入新組合。" : "每組使用一份提示詞。"}
          每個系列最多 {maxImages} 張。調整後會自動預覽，按「生成」即可送出。
        </p>
      </div>
      {kind !== "plain" && <div className="grid gap-3 sm:grid-cols-2">
        <Axis column="a" mode={action_mode} selected={settings.actions} options={catalog.labels.a} onChange={(mode, actions) => change({ action_mode: mode, actions })} />
        <Axis column="c" mode={outfit_mode} selected={settings.outfits} options={catalog.labels.c} onChange={(mode, outfits) => change({ outfit_mode: mode, outfits })} />
        <LabelSelect column="b" options={catalog.labels.b} value={settings.b} onChange={b => change({ b })} />
        <LabelSelect column="d" options={catalog.labels.d} value={settings.d} onChange={d => change({ d })} />
      </div>}
      {pairing ? <div className="space-y-2">
        <h4 className="font-medium text-white">組合方式</h4>
        <Choices label="組合方式" values={pairings} selected={pairing} onSelect={next => change({ pairing: next })} />
        {pairing === "cross"
          ? <CrossPairs settings={settings} catalog={catalog} perGroup={perGroup} onCount={count => change({ count })} />
          : <p className="text-xs leading-relaxed text-slate-400">每種動作和每種服裝都只能使用一次。</p>}
      </div> : kind !== "plain" && <p className="text-xs leading-relaxed text-slate-400">{kind !== "sample"
        ? "依指定順序取用。只套用明確選定的標籤，忽略自動抽選的固定與變化規則。"
        : action_mode === "vary" && outfit_mode === "fixed"
          ? "每組動作不同，服裝、裸露程度與內衣保持一致。"
          : "「變化」的項目每組都不同。只從現有組合抽選。"}
      </p>}
      {children}
      {savedError && <Notice>瀏覽器無法記住上次的風格與抽選設定。</Notice>}
    </section>
  );
}
