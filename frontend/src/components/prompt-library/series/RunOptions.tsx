import type { GenerationForm, RecipeSampling, WorkflowRecipeField } from "../../../types/api";
import { RECIPE_FIELD_LABELS, RECIPE_NUMBER_RANGES } from "../recipeGenerationForm";
import { Choices, field, link } from "./controls";

type Overrides = Partial<RecipeSampling>;
type NumberField = keyof typeof RECIPE_NUMBER_RANGES;
const numbers = Object.keys(RECIPE_NUMBER_RANGES) as NumberField[];
const choices = ["sampler_name", "scheduler"] as const;

function limits(name: NumberField, fields: WorkflowRecipeField[]) {
  const spec = fields.find(item => item.name === name);
  const [min, max] = RECIPE_NUMBER_RANGES[name];
  return {
    min: spec?.minimum ?? min, max: spec?.maximum ?? max,
    step: spec?.step ?? (name === "cfg" || name === "denoise" ? "any" : 1),
  };
}

export function runOptionError(value: Overrides, forms: GenerationForm[], template?: string) {
  if (value.seed_policy === "fixed") {
    const seed = value.seed ?? "";
    const digits = seed.replace(/^0+/, "") || "0";
    const max = "9223372036854775807";
    if (!/^[0-9]+$/.test(seed) || digits.length > max.length || (digits.length === max.length && digits > max)) {
      return "固定 Seed 必須是 0 至 " + max + " 的十進位整數。";
    }
  }
  const fields = forms.find(form => form.id === template)?.recipe?.fields ?? [];
  for (const name of choices) {
    const options = fields.find(item => item.name === name)?.options;
    if (value[name] != null && options && !options.includes(value[name])) {
      return "請選擇目前工作流支援的" + RECIPE_FIELD_LABELS[name] + "。";
    }
  }
  for (const name of numbers) {
    const number = value[name];
    if (number == null) continue;
    const { min, max } = limits(name, fields);
    const integer = name !== "cfg" && name !== "denoise";
    if (!Number.isFinite(number) || number < min || number > max || (integer && !Number.isInteger(number))) {
      return RECIPE_FIELD_LABELS[name] + "須介於 " + min + " 至 " + max + (integer ? "，且為整數。" : "。");
    }
  }
  return "";
}

export function RunOptions({ value, onChange, defaults, forms, template, disabled }: {
  value: Overrides;
  onChange: (value: Overrides) => void;
  defaults: RecipeSampling;
  forms: GenerationForm[];
  template: string;
  disabled?: boolean;
}) {
  const fields = forms.find(form => form.id === template)?.recipe?.fields ?? [];
  const policy = value.seed_policy ?? "random";
  const fixedSeed = value.seed ?? defaults.seed ?? String(fields.find(item => item.name === "seed")?.default ?? "0");
  const changed = [...choices, ...numbers].filter(name => value[name] !== undefined);

  function selectSeed(seed_policy: RecipeSampling["seed_policy"]) {
    const next = { ...value, seed_policy };
    if (seed_policy === "fixed") next.seed = fixedSeed;
    else delete next.seed;
    onChange(next);
  }

  function update<K extends NumberField | typeof choices[number]>(name: K, nextValue: RecipeSampling[K]) {
    const next = { ...value, [name]: nextValue };
    if (nextValue === defaults[name]) delete next[name];
    onChange(next);
  }

  return (
    <fieldset disabled={disabled} className="min-w-0 space-y-3 border-t border-slate-700 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-medium text-white">本次生成參數</h3>
        <button type="button" className={link} disabled={policy === "random" && !changed.length}
          onClick={() => onChange({ seed_policy: "random" })}>重設本次參數</button>
      </div>
      <Choices label="Seed 模式" values={{ random: "每張隨機 Seed", fixed: "固定 Seed" }}
        selected={policy} onSelect={selectSeed} />
      {policy === "fixed" && (
        <label className="block">
          Seed 值
          <input type="text" inputMode="numeric" className={field} value={fixedSeed}
            onChange={event => onChange({ ...value, seed: event.target.value })} />
        </label>
      )}
      <details>
        <summary className="cursor-pointer text-slate-200">
          取樣與尺寸{changed.length > 0 && " · 已調整 " + changed.length + " 項"}
        </summary>
        <div className="mt-3 grid grid-cols-2 gap-3">
          {choices.map(name => {
            const options = fields.find(item => item.name === name)?.options ?? [];
            const current = value[name] ?? defaults[name];
            return (
              <label key={name} className="min-w-0">
                {RECIPE_FIELD_LABELS[name]}
                <select className={field} value={current} disabled={!options.length}
                  onChange={event => update(name, event.target.value)}>
                  {!options.includes(current) && <option disabled value={current}>{current}</option>}
                  {options.map(option => <option key={option} value={option}>{option}</option>)}
                </select>
              </label>
            );
          })}
        </div>
        <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
          {numbers.map(name => {
            const current = value[name] ?? defaults[name];
            return (
              <label key={name} className="min-w-0">
                {RECIPE_FIELD_LABELS[name]}
                <input type="number" className={field} {...limits(name, fields)}
                  value={Number.isFinite(current) ? current : ""}
                  onChange={event => update(name, event.target.valueAsNumber)} />
              </label>
            );
          })}
        </div>
      </details>
      <p className="text-xs text-slate-400">調整只套用於本次系列，不會修改已儲存的配方。</p>
    </fieldset>
  );
}
