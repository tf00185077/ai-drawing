import type {
  GenerationForm, RecipeFieldName, RecipeImageInputs, RecipeLora, RecipeResource, RecipeSampling,
} from "../../types/api";

export type RecipeGenerationEditor = {
  template: string;
  checkpoint_id: number | null;
  loras: { resource_id: number | null; strength_model: string; strength_clip: string }[];
  sampling: Partial<Record<RecipeFieldName, string>> & { seed_policy: RecipeSampling["seed_policy"] };
};

export const RECIPE_FIELD_LABELS: Record<RecipeFieldName, string> = {
  seed: "固定 Seed",
  sampler_name: "取樣器",
  scheduler: "排程器",
  steps: "步數",
  cfg: "CFG",
  denoise: "去噪",
  width: "寬度",
  height: "高度",
};

export const RECIPE_NUMBER_RANGES = {
  steps: [1, 150],
  cfg: [1, 30],
  denoise: [0, 1],
  width: [256, 2048],
  height: [256, 2048],
} as const;

export function emptyRecipeGenerationEditor(): RecipeGenerationEditor {
  return { template: "", checkpoint_id: null, loras: [], sampling: { seed_policy: "random" } };
}

export function generationEditorFromRecipe(recipe: RecipeImageInputs): RecipeGenerationEditor {
  return {
    template: recipe.template,
    checkpoint_id: recipe.resource_selection.checkpoint_id,
    loras: recipe.resource_selection.loras.map((lora) => ({
      resource_id: lora.resource_id,
      strength_model: String(lora.strength_model),
      strength_clip: String(lora.strength_clip ?? lora.strength_model),
    })),
    sampling: {
      seed_policy: recipe.sampling.seed_policy,
      seed: recipe.sampling.seed ?? undefined,
      sampler_name: recipe.sampling.sampler_name,
      scheduler: recipe.sampling.scheduler,
      steps: String(recipe.sampling.steps),
      cfg: String(recipe.sampling.cfg),
      denoise: String(recipe.sampling.denoise),
      width: String(recipe.sampling.width),
      height: String(recipe.sampling.height),
    },
  };
}

export function resourcesFor(form: GenerationForm, resources: RecipeResource[], role: "base" | "lora"): RecipeResource[] {
  const fixedComponents = form.recipe?.fixed_components;
  const baseType = fixedComponents?.text_encoder && fixedComponents.vae ? "diffusion_model" : "checkpoint";
  const type = role === "lora" ? "lora" : baseType;
  return resources.filter((entry) => entry.resource_type === type && entry.model_family === form.model_family
    && (entry.status === "installed" || entry.status === "available")
    && entry.path_available === true && !!entry.sha256);
}

export function samplingValue(editor: RecipeGenerationEditor, form: GenerationForm, name: RecipeFieldName): string {
  const fallback = form.recipe?.fields.find((field) => field.name === name)?.default;
  return editor.sampling[name] ?? (fallback == null ? "" : String(fallback));
}

function parsedNumber(value: string, min: number, max: number, integer = false): number | null {
  const number = Number(value);
  return value.trim() && Number.isFinite(number) && number >= min && number <= max
    && (!integer || Number.isInteger(number)) ? number : null;
}

export function recipeInputsFromEditor(
  editor: RecipeGenerationEditor,
  forms: GenerationForm[],
  resources: RecipeResource[],
): { inputs: Omit<RecipeImageInputs, "positive" | "negative"> | null; error: string | null } {
  const invalid = (error: string) => ({ inputs: null, error });
  const form = forms.find((item) => item.id === editor.template);
  if (!form?.recipe) return invalid("請選擇支援配方的 Workflow。");
  const { min_loras: min, max_loras: max, lora_strength_fields: strengths, fields } = form.recipe;
  const checkpoint = resourcesFor(form, resources, "base").find((entry) => entry.resource_id === editor.checkpoint_id);
  if (!checkpoint) return invalid("請選擇與 Workflow 相容且可用的基礎模型。");
  if (editor.loras.length < min || (max !== null && editor.loras.length > max)) {
    return invalid(max === 0 ? "此 Workflow 需要空的 LoRA 清單。" : "請調整 LoRA 數量，使其符合此 Workflow 的要求。");
  }

  const selectableLoras = new Set(resourcesFor(form, resources, "lora").map((entry) => entry.resource_id));
  const loras: RecipeLora[] = [];
  for (const entry of editor.loras) {
    if (entry.resource_id === null || !selectableLoras.has(entry.resource_id)) {
      return invalid("請選擇與 Workflow 相容且可用的 LoRA。");
    }
    const model = parsedNumber(entry.strength_model, 0, 2);
    const needsClip = strengths.includes("strength_clip");
    const clip = needsClip ? parsedNumber(entry.strength_clip, 0, 2) : null;
    if (model === null || (needsClip && clip === null)) return invalid("LoRA 強度須介於 0 和 2。");
    loras.push({ resource_id: entry.resource_id, strength_model: model, ...(needsClip ? { strength_clip: clip } : {}) });
  }

  const seedPolicy = editor.sampling.seed_policy;
  const seed = seedPolicy === "fixed" ? samplingValue(editor, form, "seed") : null;
  if (seed !== null) {
    const magnitude = seed.replace(/^0+/, "") || "0";
    const maxSeed = "9223372036854775807";
    if (!/^[0-9]+$/.test(seed) || magnitude.length > maxSeed.length
        || (magnitude.length === maxSeed.length && magnitude > maxSeed)) {
      return invalid("固定 Seed 必須是 0 至 9223372036854775807 的十進位整數。");
    }
  }

  for (const name of ["sampler_name", "scheduler"] as const) {
    const field = fields.find((entry) => entry.name === name);
    const selected = samplingValue(editor, form, name);
    if (!selected || !field || !field.options?.includes(selected)) {
      return invalid("請選擇此 Workflow 支援的" + RECIPE_FIELD_LABELS[name] + "。");
    }
  }
  const numbers = new Map<keyof typeof RECIPE_NUMBER_RANGES, number>();
  for (const name of Object.keys(RECIPE_NUMBER_RANGES) as (keyof typeof RECIPE_NUMBER_RANGES)[]) {
    const [minValue, maxValue] = RECIPE_NUMBER_RANGES[name];
    const field = fields.find((entry) => entry.name === name);
    const parsed = parsedNumber(
      samplingValue(editor, form, name),
      field?.minimum ?? minValue,
      field?.maximum ?? maxValue,
      name !== "cfg" && name !== "denoise",
    );
    if (parsed === null) return invalid("請修正" + RECIPE_FIELD_LABELS[name] + "。");
    numbers.set(name, parsed);
  }

  return {
    error: null,
    inputs: {
      template: form.id,
      resource_selection: {
        checkpoint_id: checkpoint.resource_id,
        loras,
        apply_trigger_words: false,
        apply_recommended_parameters: false,
      },
      sampling: {
        seed_policy: seedPolicy,
        seed,
        sampler_name: samplingValue(editor, form, "sampler_name"),
        scheduler: samplingValue(editor, form, "scheduler"),
        steps: numbers.get("steps")!,
        cfg: numbers.get("cfg")!,
        denoise: numbers.get("denoise")!,
        width: numbers.get("width")!,
        height: numbers.get("height")!,
      },
    },
  };
}
