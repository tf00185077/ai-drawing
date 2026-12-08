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
  onNew: () => void;
  onSave: (newCopy: boolean, rebind?: boolean) => void;
  onArchive: () => void;
  profile: string | null;
  onProfile: (profile: string | null) => void;
  composition: RecipeComposition | null;
  onCompose: (input: RecipeComposeInput) => void;
  onAppendComposition: () => void;
}

function RecipeCompositionEditor({
  recipe, profile, onProfile, busy, composition, onCompose, onAppendComposition,
}: {
  recipe: RecipeDocument;
  profile: string | null;
  onProfile: (profile: string | null) => void;
  busy: boolean;
  composition: RecipeComposition | null;
  onCompose: (input: RecipeComposeInput) => void;
  onAppendComposition: () => void;
}) {
  const [variables, setVariables] = useState<Record<string, string>>({});
  const [content, setContent] = useState("");
  const [overrideText, setOverrideText] = useState("");
  const [invalidOverrides, setInvalidOverrides] = useState(false);
  const isPreset = recipe.kind === "preset";
  const template = recipe.kind === "draft" && recipe.legacy_source?.legacy_template
    ? recipe.legacy_source.positive_prompt_snapshot : null;
  const rawProfiles = isPreset ? recipe.preset.profiles : null;
  const profiles = rawProfiles && typeof rawProfiles === "object" ? Object.keys(rawProfiles) : [];
  const variableNames = template ? [...new Set([...template.matchAll(/\{([\p{L}\p{N}_]+)\}/gu)].map((match) => match[1]))] : [];
  const positive = composition?.generation?.prompt ?? composition?.positive_prompt;
  const negative = composition?.generation?.negative_prompt ?? composition?.negative_prompt;

  function compose() {
    if (!isPreset) {
      onCompose({ variables });
      return;
    }
    const input: RecipeComposeInput = { profile, content_prompt: content || " " };
    if (overrideText.trim()) {
      try {
        const decoded: unknown = JSON.parse(overrideText);
        if (!decoded || typeof decoded !== "object" || Array.isArray(decoded)) {
          setInvalidOverrides(true);
          return;
        }
        input.overrides = decoded as Record<string, unknown>;
      } catch {
        setInvalidOverrides(true);
        return;
      }
    }
    setInvalidOverrides(false);
    onCompose(input);
  }

  if (!isPreset && !template) return null;
  return (
    <div className="mt-4 space-y-2 border-t border-slate-700 pt-4">
      {isPreset && (
        <div className="grid gap-3 md:grid-cols-2">
          <label className="text-sm text-slate-400">
            預設設定檔
            <select className={INPUT} disabled={busy} value={profile ?? ""} onChange={(event) => onProfile(event.target.value || null)}>
              <option value="">基礎預設</option>
              {profiles.map((name) => <option key={name}>{name}</option>)}
            </select>
          </label>
          <label className="text-sm text-slate-400">
            圖片內容
            <input className={INPUT} disabled={busy} value={content} onChange={(event) => setContent(event.target.value)} />
          </label>
          <label className="text-sm text-slate-400 md:col-span-2">
            預設覆寫（JSON）
            <textarea
              className={INPUT}
              disabled={busy}
              value={overrideText}
              aria-invalid={invalidOverrides}
              placeholder='{"cfg":4.5}'
              onChange={(event) => { setOverrideText(event.target.value); setInvalidOverrides(false); }}
            />
          </label>
          {invalidOverrides && <p role="alert" className="text-sm text-red-300 md:col-span-2">覆寫設定必須是 JSON 物件。</p>}
        </div>
      )}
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
      <button className={ACTION} type="button" disabled={busy} onClick={compose}>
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
  const selectedRecipe = recipes.find((item) => item.id === selected);
  return (
    <section aria-label="配方管理" className="rounded-xl border border-slate-700 bg-slate-900/70 p-4">
      <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_auto_auto_auto] lg:items-end">
        <label className="text-sm text-slate-400">
          已儲存配方
          <select className={INPUT} disabled={busy} value={selected} onChange={(event) => props.onSelect(event.target.value)}>
            <option value="">請選擇配方</option>
            {recipes.map((item) => <option key={item.id} value={item.id}>{item.title}（{item.id}）{item.archived ? " · 已封存" : ""}</option>)}
          </select>
        </label>
        <button className={ACTION} type="button" disabled={busy || !selected} onClick={() => props.onLoad(selected)}>載入</button>
        <button className={ACTION} type="button" disabled={busy || !selected || selectedRecipe?.kind === "preset"} onClick={() => props.onAppend(selected)}>加入配方提示詞</button>
        <button className={ACTION} type="button" disabled={busy} onClick={props.onNew}>新配方</button>
      </div>
      {current && (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-slate-300">
          <span>{current.id} · revision {current.revision}{current.archived ? " · 已封存" : ""}{props.dirty ? " · 有未儲存變更" : ""}</span>
          <button className={ACTION} type="button" disabled={busy} onClick={() => props.onLoad(current.id)}>重新載入</button>
          <button className={ACTION} type="button" disabled={busy} onClick={props.onArchive}>{current.archived ? "還原" : "封存"}</button>
        </div>
      )}
      {current?.next_action && <p className="mt-2 text-sm text-slate-400">{current.next_action}</p>}
      <div className="mt-3 grid gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto_auto] lg:items-end">
        <label className="text-sm text-slate-400">新配方 ID<input className={INPUT} value={props.id} onChange={(event) => props.onId(event.target.value)} /></label>
        <label className="text-sm text-slate-400">編輯中配方名稱<input className={INPUT} value={props.title} onChange={(event) => props.onTitle(event.target.value)} /></label>
        <button className={ACTION} type="button" disabled={busy || !current || current.kind === "preset" || current.archived || !props.title.trim()} onClick={() => props.onSave(false)}>更新配方</button>
        <button className={ACTION} type="button" disabled={busy || !props.id.trim() || !props.title.trim()} onClick={() => props.onSave(true)}>{props.hasImageSettings ? "儲存新生圖配方" : "儲存新草稿"}</button>
      </div>
      {current?.kind === "image" && !current.archived && props.hasImageSettings && (
        <button className={ACTION + " mt-2"} type="button" disabled={busy} onClick={() => props.onSave(false, true)}>儲存並重新綁定資源</button>
      )}
      {props.error && <p role="alert" className="mt-2 text-sm text-red-300">{props.error}</p>}
      {props.conflict && <p className="mt-2 text-sm text-amber-200">本機編輯仍保留。可先另存，或重新載入最新版本。</p>}
      {props.success && <p role="status" className="mt-2 text-sm text-emerald-300">{props.success}</p>}
      {current && (
        <RecipeCompositionEditor
          key={current.id} recipe={current} profile={props.profile} onProfile={props.onProfile}
          busy={busy} composition={props.composition} onCompose={props.onCompose} onAppendComposition={props.onAppendComposition}
        />
      )}
    </section>
  );
}
