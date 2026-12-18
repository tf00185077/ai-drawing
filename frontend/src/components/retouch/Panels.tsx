import { useState } from "react";
import type { AssetKind, Control, Preset, Profile, Setting, Settings } from "../../api/retouch";
import { PresetSelect, btn, canSelectSubject, field, hint, neutral, presetKey, row, warning } from "./Shared";

const sizes: Record<string, string> = { long_edge: "long", short_edge: "short", scale: "scale", width: "custom", height: "custom", fit: "custom" };
const assets: [AssetKind, string][] = [["mask", "黑白遮罩"], ["reference", "配色參考"], ["background", "替換背景"], ["lut", "色彩 LUT"]];
const tools: Record<string, string> = { ai: "AI 放大", segment: "主體分割", face: "動漫臉部", portrait: "人臉", depth: "深度", lut: "LUT" };

function visible(key: string, settings: Settings) {
  if (key === "mask_as_subject") return !!settings.mask_id;
  if (sizes[key]) return sizes[key] === (settings.size_mode || "long");
  if (key === "mask_color" || key === "mask_tolerance") return !!settings.color_mask;
  if (key === "quality") return settings.format !== "png";
  if (key === "lut_mix") return !!settings.lut_id;
  if (key === "reference_mix") return !!settings.reference_id;
  return true;
}

function Slider({ control, value, onChange }: { control: Control; value: number; onChange: (value: number) => void }) {
  const { label, min, max, step } = control;
  const [text, setText] = useState<string | null>(null);
  return <>
    <div className={row + " justify-between"}>
      <span>{label}</span>
      <input aria-label={label + "數值"} className={field + " w-24 py-0.5 text-right tabular-nums"} type="number"
        min={min} max={max} step={step} value={text ?? value}
        onChange={(e) => {
          setText(e.target.value);
          if (e.target.value && e.target.validity.valid) onChange(Number(e.target.value));
        }} onBlur={() => setText(null)} onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} />
    </div>
    <input aria-label={label} className="mt-1.5 block h-3 w-full accent-emerald-400" type="range"
      min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
  </>;
}

function Input({ control, value, onChange, capabilities }: {
  control: Control; value: Setting; onChange: (value: Setting) => void; capabilities: Record<string, boolean>;
}) {
  const { label, type, options } = control;
  if (type === "range") return <Slider control={control} value={Number(value)} onChange={onChange} />;
  return <label className={row + " justify-between"}>
    <span>{label}</span>
    {type === "select" ?
      <select className={field} value={String(value)} onChange={(e) => onChange(typeof value === "number" ? Number(e.target.value) : e.target.value)}>
        {options?.map((o) => <option key={o.value} value={o.value}
          disabled={control.key === "format" && capabilities[o.value] === false}>{o.label}</option>)}
      </select>
      : type === "color" ? <input type="color" value={String(value)} onChange={(e) => onChange(e.target.value)} />
      : <input type="checkbox" className="h-4 w-4 accent-emerald-400" checked={!!value} onChange={(e) => onChange(e.target.checked)} />}
  </label>;
}

export function Panels({ profile, capabilities, settings, onChange, onUpload, onSegment }: {
  profile: Profile; capabilities: Record<string, boolean>; settings: Settings;
  onChange: (settings: Settings, slider?: string) => void;
  onUpload: (kind: AssetKind, file: File) => void; onSegment: () => void;
}) {
  const [search, setSearch] = useState("");
  const groups = new Set(profile.controls.map((control) => control.group));
  const segment = canSelectSubject(capabilities, settings);
  const available = (control: Control) => !control.requires || (control.requires === "segment" ? segment : capabilities[control.requires]);
  const query = search.trim().toLocaleLowerCase();
  return <>
    <details className="rounded-lg border border-slate-700 px-3 py-2">
      <summary className="cursor-pointer font-medium">遮罩與本機素材</summary>
      <div className="mt-2 space-y-2">
        <p className={hint}>黑色保護，白色套用效果。可用畫筆修正主體遮罩。參考圖、背景與 LUT 會隨預設保留。</p>
        <button className={btn} disabled={!capabilities.segment} onClick={onSegment}>自動建立主體遮罩</button>
        {assets.map(([kind, label]) => {
          const key = kind + "_id";
          const token = settings[key];
          return <div key={kind} className="space-y-1 border-t border-slate-800 pt-2">
            <div className={row}>
              <span>{label}</span>
              {token && <>
                <span className={hint}>{String(token).slice(0, 8)}</span>
                <button className="ml-auto text-amber-300" aria-label={"移除" + label} onClick={() => {
                  const next = { ...settings };
                  delete next[key];
                  if (kind === "mask" && next.mask_as_subject) next.mask_as_subject = false;
                  onChange(next);
                }}>移除</button>
              </>}
            </div>
            <input type="file" aria-label={label} className="w-full text-xs file:mr-2 file:rounded file:border-0 file:bg-slate-700 file:px-2 file:py-1 file:text-white"
              disabled={kind === "background" && !segment || kind === "lut" && !capabilities.lut}
              accept={kind === "lut" ? ".cube" : "image/png,image/jpeg,image/webp"} onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) onUpload(kind, file);
                e.target.value = "";
              }} />
          </div>;
        })}
      </div>
    </details>
    <div className="flex flex-wrap gap-1 text-xs">
      {Object.entries(capabilities).map(([key, ok]) => <span key={key}
        className={ok ? "rounded bg-slate-800 px-1.5 py-1 text-slate-300" : "rounded bg-amber-900/30 px-1.5 py-1 text-amber-300"}>
        {tools[key] || key.toUpperCase()} {ok ? "✓" : "未安裝"}
      </span>)}
    </div>
    <input type="search" className={field + " w-full"} aria-label="搜尋調整項目" placeholder="尋找調整項目…" value={search}
      onChange={(e) => setSearch(e.target.value)} />
    {Array.from(groups).map((group, index) => {
      const controls = profile.controls.filter((control) => control.group === group);
      const displayed = controls.filter((c) => visible(c.key, settings) &&
        (!query || (group + c.label + c.key).toLocaleLowerCase().includes(query)));
      if (!displayed.length) return null;
      const modified = controls.filter((c) => settings[c.key] !== profile.defaults[c.key]).length;
      return <details key={group + !!query} open={query ? true : index === 0}
        className="rounded-lg border border-slate-700 px-3 py-2">
        <summary className="cursor-pointer font-medium text-slate-100">
          {group}{modified > 0 && <span className="ml-2 text-xs text-emerald-300">已調整 {modified} 項</span>}
        </summary>
        <div className="mt-3 space-y-3">
            {displayed.map((control) => {
            const key = control.key;
            return <div key={key}>
              <fieldset disabled={!available(control)} className="min-w-0 disabled:opacity-50">
                <Input control={control} capabilities={capabilities} value={settings[key]}
                  onChange={(value) => onChange({ ...settings, [key]: value }, control.type === "range" ? key : undefined)} />
              </fieldset>
              {!available(control) && <p className={hint}>
                缺少本機{tools[control.requires!] || control.requires}工具
                {settings[key] !== neutral(control, profile) &&
                  <button className="ml-2 text-amber-300 underline" onClick={() => onChange({ ...settings, [key]: neutral(control, profile) })}>停用此效果</button>}
              </p>}
            </div>;
          })}
          <button className="text-xs text-slate-300 underline" onClick={() => {
            const next = { ...settings };
            controls.forEach(({ key }) => { next[key] = profile.defaults[key]; });
            onChange(next);
          }}>重設{group}</button>
        </div>
      </details>;
    })}
  </>;
}

export function Presets({ presets, current, choose, save, hasMask }: {
  presets: Preset[]; current?: Preset; choose: (preset: Preset) => void;
  save: (name: string, prior?: Preset) => void; hasMask: boolean;
}) {
  const [name, setName] = useState("");
  const canUpdate = current && !current.builtin && !presets.some((p) => p.id === current.id && p.revision > current.revision);
  return <div className="space-y-2">
    <div className={row}>
      <PresetSelect presets={presets} value={presetKey(current)} placeholder="從預設開始"
        onChange={(p) => { setName(p.name); choose(p); }} />
      {current && <button className={btn} onClick={() => choose(current)}>重新套用</button>}
    </div>
    <div className={row}>
      <input type="text" value={name} maxLength={80} aria-label="預設名稱" placeholder="輸入預設名稱"
        className={field + " flex-1"} onChange={(e) => setName(e.target.value)} />
      <button className={btn} disabled={!name.trim() || hasMask} onClick={() => save(name.trim())}>儲存預設</button>
      {canUpdate && <button className={btn} disabled={!name.trim() || hasMask} onClick={() => save(name.trim(), current)}>新增修訂</button>}
    </div>
    {hasMask ? <p className={warning}>此遮罩只適用於單張圖片。請移除遮罩或改用自動選區，再儲存預設。</p>
      : <p className={hint}>儲存預設會建立獨立副本。修訂不會變更已套用的批次。</p>}
  </div>;
}
