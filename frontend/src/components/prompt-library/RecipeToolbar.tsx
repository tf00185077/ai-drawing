import { useState } from "react";
import type { RecipeComposition, RecipeComposeInput, RecipeDocument, RecipeSummary } from "../../types/api";

const INPUT = "mt-1 w-full rounded-lg border border-slate-600 bg-slate-800 p-2 text-white";
const ACTION = "rounded-lg bg-slate-700 px-3 py-2 text-sm text-white disabled:opacity-50";

interface RecipeToolbarProps {
  recipes: RecipeSummary[];
  selected: string;
  onSelect: (id: string) => void;
  current: RecipeDocument | null;
  id: string;
  onId: (id: string) => void;
  title: string;
  onTitle: (title: string) => void;
  busy: boolean;
  dirty: boolean;
  error: string;
  conflict: boolean;
  success: string;
  hasImageSettings: boolean;
  onLoad: (id: string) => void;
  onAppend: (id: string) => void;
  onRefresh: () => void;
  onNew: () => void;
  onSave: (newCopy: boolean, rebind?: boolean) => void;
  onArchive: () => void;
  onDelete: () => void;
  sharedStyle: boolean;
  onSharedStyle: (enabled: boolean) => void;
  onSaveSharing: () => void;
  composition: RecipeComposition | null;
  onCompose: (input: RecipeComposeInput) => void;
  onAppendComposition: () => void;
}

function RecipeCompositionEditor({
  recipe, busy, composition, onCompose, onAppendComposition,
}: {
  recipe: RecipeDocument;
  busy: boolean;
  composition: RecipeComposition | null;
  onCompose: (input: RecipeComposeInput) => void;
  onAppendComposition: () => void;
}) {
  const [variables, setVariables] = useState<Record<string, string>>({});
  const template = recipe.kind === "draft" && recipe.legacy_source?.legacy_template
    ? recipe.legacy_source.positive_prompt_snapshot : null;
  if (!template) return null;
  const variableNames = [...new Set([...template.matchAll(/\{([\p{L}\p{N}_]+)\}/gu)].map((match) => match[1]))];
  const positive = composition?.positive_prompt;
  const negative = composition?.negative_prompt;
  return (
    <div className="mt-4 space-y-2 border-t border-slate-700 pt-4">
      {variableNames.length > 0 && (
        <div className="grid gap-3 md:grid-cols-3">
          {variableNames.map((name) => (
            <label className="text-sm text-slate-400" key={name}>
              {name}
              <input className={INPUT} disabled={busy} value={variables[name] ?? ""} onChange={(event) => setVariables({ ...variables, [name]: event.target.value })} />
            </label>
          ))}
        </div>
      )}
      <button className={ACTION} type="button" disabled={busy} onClick={() => onCompose({ variables })}>
        組合提示詞
      </button>
      {composition && (
        <div className="space-y-2 rounded-lg bg-slate-800 p-2 text-sm text-slate-200">
          {positive && <p>Positive · {positive}</p>}
          {negative && <p>Negative · {negative}</p>}
          {(positive || negative) && <button className={ACTION} type="button" onClick={onAppendComposition}>加入組合後的提示詞</button>}
        </div>
      )}
    </div>
  );
}

export default function RecipeToolbar(props: RecipeToolbarProps) {
  const { current, recipes, selected, busy } = props;
  const [sharedOnly, setSharedOnly] = useState(false);
  const visibleRecipes = sharedOnly ? recipes.filter((item) => item.kind === "image" && item.shared_style) : recipes;
  const selectedId = visibleRecipes.some((item) => item.id === selected) ? selected : "";
  const styleReadiness = recipes.find((item) => item.id === (selectedId || current?.id))?.style_readiness;
  const authoringImage = props.hasImageSettings || props.sharedStyle;
  return (
    <section aria-label="配方管理" className="rounded-xl border border-slate-700 bg-slate-900/70 p-4">
      <div className="mb-2 flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-sm text-slate-300">
          <input type="checkbox" checked={sharedOnly} onChange={(event) => setSharedOnly(event.target.checked)} />
          僅顯示共用風格
        </label>
        <button className={ACTION} type="button" disabled={busy} onClick={props.onRefresh}>重新整理配方清單</button>
      </div>
      <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_auto_auto_auto] lg:items-end">
        <label className="text-sm text-slate-400">
          已儲存配方
          <select className={INPUT} disabled={busy} value={selectedId} onChange={(event) => props.onSelect(event.target.value)}>
            <option value="">請選擇配方</option>
            {visibleRecipes.map((item) => <option key={item.id} value={item.id}>{item.title}（{item.id}）{item.archived ? " · 已封存" : ""}</option>)}
          </select>
        </label>
        <button className={ACTION} type="button" disabled={busy || !selectedId} onClick={() => props.onLoad(selectedId)}>載入</button>
        <button className={ACTION} type="button" disabled={busy || !selectedId} onClick={() => props.onAppend(selectedId)}>加入配方提示詞</button>
        <button className={ACTION} type="button" disabled={busy} onClick={props.onNew}>新配方</button>
      </div>
      {current && (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-slate-300">
          <span>{current.id} · revision {current.revision}{current.archived ? " · 已封存" : ""}{props.dirty ? " · 有未儲存變更" : ""}</span>
          <button className={ACTION} type="button" disabled={busy} onClick={() => props.onLoad(current.id)}>重新載入</button>
          <button className={ACTION} type="button" disabled={busy} onClick={props.onArchive}>{current.archived ? "還原" : "封存"}</button>
          {current.archived && <button className="rounded-lg bg-red-800 px-3 py-2 text-sm text-white disabled:opacity-50" type="button" disabled={busy} onClick={props.onDelete}>永久刪除</button>}
        </div>
      )}
      {current?.next_action && <p className="mt-2 text-sm text-slate-400">{current.next_action}</p>}
      {styleReadiness && !styleReadiness.ready && (
        <p className="mt-2 text-sm text-amber-200">{[styleReadiness.code, styleReadiness.hint].filter(Boolean).join(" · ")}</p>
      )}
      <div className="mt-3 grid gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto_auto] lg:items-end">
        <label className="text-sm text-slate-400">新配方 ID<input className={INPUT} value={props.id} onChange={(event) => props.onId(event.target.value)} /></label>
        <label className="text-sm text-slate-400">編輯中配方名稱<input className={INPUT} value={props.title} onChange={(event) => props.onTitle(event.target.value)} /></label>
        <button className={ACTION} type="button" disabled={busy || !current || current.archived || !props.title.trim()} onClick={() => props.onSave(false)}>更新配方</button>
        <button className={ACTION} type="button" disabled={busy || !props.id.trim() || !props.title.trim()} onClick={() => props.onSave(true)}>{props.sharedStyle ? "另存為新風格預設" : authoringImage ? "儲存新生圖配方" : "儲存新草稿"}</button>
      </div>
      {(current?.kind === "image" || authoringImage) && (
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm text-slate-300">
          <div>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={props.sharedStyle} disabled={busy} onChange={(event) => props.onSharedStyle(event.target.checked)} />
              分享至 Discord /draw
            </label>
            <p className="mt-1 text-slate-400">伺服器中可執行 /draw 的成員皆可使用。</p>
          </div>
          {current?.kind === "image" && props.sharedStyle !== !!current.shared_style && (
            <button className={ACTION} type="button" disabled={busy} onClick={props.onSaveSharing}>儲存分享設定</button>
          )}
        </div>
      )}
      {current?.kind === "image" && !current.archived && props.hasImageSettings && (
        <button className={ACTION + " mt-2"} type="button" disabled={busy} onClick={() => props.onSave(false, true)}>儲存並重新綁定資源</button>
      )}
      {props.error && <p role="alert" className="mt-2 text-sm text-red-300">{props.error}</p>}
      {props.conflict && <p className="mt-2 text-sm text-amber-200">本機編輯仍保留。可先另存，或重新載入最新版本。</p>}
      {props.success && <p role="status" className="mt-2 text-sm text-emerald-300">{props.success}</p>}
      {current && (
        <RecipeCompositionEditor
          key={current.id} recipe={current}
          busy={busy} composition={props.composition} onCompose={props.onCompose} onAppendComposition={props.onAppendComposition}
        />
      )}
    </section>
  );
}
