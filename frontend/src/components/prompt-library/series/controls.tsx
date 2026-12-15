import type { ReactNode } from "react";
import type { RecipeSampling } from "../../../types/api";
import { columns, type Entry, type Label, type PreviewItem } from "./seriesApi";

export const card = "min-w-0 rounded-xl border border-slate-700 bg-slate-900 p-4 sm:p-5";
export const field = "mt-1 w-full min-w-0 rounded-lg border border-slate-600 bg-slate-800 p-2 text-white focus:border-violet-400 focus:outline-none focus:ring-1 focus:ring-violet-400";
const button = "rounded-lg px-3 py-2 font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50";
export const primary = button + " bg-violet-600 text-white enabled:hover:bg-violet-500";
export const secondary = button + " bg-slate-800 text-slate-200 enabled:hover:bg-slate-700 aria-pressed:bg-violet-900 aria-pressed:text-violet-100";
export const link = "font-medium text-violet-300 hover:text-violet-200 disabled:opacity-50";
export const labelKeys: Label[] = ["a", "b", "c", "d"];

export function Notice({ children }: { children: ReactNode }) {
  return <div role="alert" className="break-words rounded-lg border border-amber-500/30 bg-amber-400/5 p-3 text-amber-200">{children}</div>;
}

export function Choices<T extends string>({ values, selected, onSelect, label }: {
  values: Partial<Record<T, string>>;
  selected: T;
  onSelect: (value: T) => void;
  label: string;
}) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-1 rounded-lg bg-slate-950/70 p-1">
      {(Object.keys(values) as T[]).map(value => (
        <button type="button" key={value} aria-pressed={value === selected} className="flex-1 whitespace-nowrap rounded-md px-2 py-1.5 text-slate-400 hover:text-white aria-pressed:bg-slate-700 aria-pressed:text-white"
          onClick={() => onSelect(value)}>{values[value]}</button>
      ))}
    </div>
  );
}

export function LabelSelect({ column, options, value, onChange, placeholder = "不限" }: {
  column: Label;
  options: string[];
  value?: string;
  onChange: (value: string) => void;
  placeholder?: string;
}) {
  return (
    <label className="block min-w-0">
      {columns[column]}（{column.toUpperCase()}）
      <select className={field} value={value ?? ""} onChange={event => onChange(event.target.value)}>
        <option value="">{placeholder}</option>
        {value && !options.includes(value) && <option value={value}>{value}（未列出）</option>}
        {options.map(item => <option key={item} value={item}>{item}</option>)}
      </select>
    </label>
  );
}

export function entrySource(item: Entry | PreviewItem) {
  return "#" + item.id + " · v" + item.revision + " · " + (item.source_row ? "全部組合 E" + item.source_row : "本機新增");
}

export function EntryTitle({ item }: { item: Entry | PreviewItem }) {
  if (item.id === null) return <p className="font-semibold text-white">僅風格＋角色</p>;
  return (
    <div className="min-w-0 space-y-1 break-words">
      <p className="font-semibold text-white">{item.a || "動作未填"} <span className="text-slate-500">／</span> {item.c || "服裝未填"}</p>
      <p className="text-xs text-slate-400">裸露程度 {item.b || "—"} · 內衣 {item.d || "—"} · {entrySource(item)}</p>
    </div>
  );
}

export function SamplingDetails({ sampling }: { sampling: RecipeSampling }) {
  return (
    <div className="space-y-1 break-words text-xs leading-relaxed text-slate-400">
      <p>{sampling.width} × {sampling.height}　·　{sampling.seed_policy === "fixed" ? "固定種子 " + sampling.seed : "每張隨機種子"}</p>
      <p>{sampling.sampler_name} / {sampling.scheduler} · {sampling.steps} 步 · CFG {sampling.cfg} · 降噪 {sampling.denoise}</p>
    </div>
  );
}

export function PromptText({ text }: { text: string }) {
  return <p className="mt-1 whitespace-pre-wrap break-words rounded-lg bg-slate-950/70 p-3 font-mono text-xs leading-relaxed text-slate-200">{text || "（空白）"}</p>;
}

export function EntryPrompt({ item }: { item: PreviewItem }) {
  return (
    <div className="mt-3 text-xs text-slate-400">
      {item.id !== null && <details className="mb-2"><summary className="cursor-pointer">組合原文（E）</summary><PromptText text={item.e} /></details>}
      最終正向提示詞
      <PromptText text={item.positive_prompt} />
    </div>
  );
}
