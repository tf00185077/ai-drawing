import type {
  GenerationFormsResponse,
  RecipeComposition,
  RecipeDocument,
  RecipeResource,
  RecipeResourcePage,
  RecipeSummary,
  VersionedRecipe,
  FastApiValidationError,
  CommaAtomicMigrationStatus,
  PromptArchiveRequest,
  PromptCategoryWriteRequest,
  PromptComposeRequest,
  PromptComposeResponse,
  PromptEntryWriteRequest,
  PromptMoveEntryRequest,
  PromptLibraryCatalogResponse,
  PromptLibraryWriteResponse,
  PromptLiteralConversionAcknowledgeResponse,
  PromptPolarity,
  PromptRestoreRequest,
  PromptVersionedCategory,
  PromptVersionedCombination,
} from "../../types/api";

const API_ROOT = "/api/prompt-library";
const jsonHeaders = { "Content-Type": "application/json" };

const segment = (value: string): string => encodeURIComponent(value);

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

const isValidationError = (value: unknown): value is FastApiValidationError =>
  isRecord(value) && Array.isArray(value.loc) && typeof value.msg === "string";

export function promptLibraryErrorMessage(data: unknown, status: number): string {
  if (isRecord(data)) {
    const { detail } = data;
    if (isRecord(detail) && typeof detail.message === "string") {
      const hint = typeof detail.hint === "string" ? detail.hint.trim() : "";
      return hint ? `${detail.message}（${hint}）` : detail.message;
    }
    if (Array.isArray(detail)) {
      const messages = detail.filter(isValidationError).map((error) => {
        const path = error.loc[0] === "body" ? error.loc.slice(1) : error.loc;
        const label = path.map(String).join(".");
        return label ? `${label}：${error.msg}` : error.msg;
      });
      if (messages.length > 0) return messages.join("；");
    }
  }
  return `Prompt Library 請求失敗（HTTP ${status}），請稍後重試`;
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(promptLibraryErrorMessage(data, response.status));
  return data as T;
}

const jsonWrite = (method: "PUT" | "POST", body: unknown): RequestInit => ({
  method,
  headers: jsonHeaders,
  body: JSON.stringify(body),
});

const categoryWriteBody = (input: PromptCategoryWriteRequest): PromptCategoryWriteRequest => ({
  name_zh: input.name_zh,
  description_zh: input.description_zh,
  aliases: input.aliases,
  keywords: input.keywords,
  order: input.order,
  expected_revision: input.expected_revision,
  ...(input.expected_etag !== undefined ? { expected_etag: input.expected_etag } : {}),
});

export function getPromptCatalog(): Promise<PromptLibraryCatalogResponse> {
  return requestJson<PromptLibraryCatalogResponse>(`${API_ROOT}/catalog`);
}

export function getPromptLibraryMigrationStatus(): Promise<CommaAtomicMigrationStatus> {
  return requestJson<CommaAtomicMigrationStatus>(`${API_ROOT}/migration-status`);
}

export function getPromptCategory(
  polarity: PromptPolarity,
  categoryId: string,
): Promise<PromptVersionedCategory> {
  return requestJson<PromptVersionedCategory>(
    `${API_ROOT}/categories/${segment(polarity)}/${segment(categoryId)}`,
  );
}

export function putPromptCategory(
  polarity: PromptPolarity,
  categoryId: string,
  input: PromptCategoryWriteRequest,
): Promise<PromptLibraryWriteResponse> {
  const body: PromptCategoryWriteRequest = {
    ...categoryWriteBody(input),
    ...(input.parent_id !== undefined ? { parent_id: input.parent_id } : {}),
  };
  return requestJson<PromptLibraryWriteResponse>(
    `${API_ROOT}/categories/${segment(polarity)}/${segment(categoryId)}`,
    jsonWrite("PUT", body),
  );
}

export function putPromptEntry(
  polarity: PromptPolarity,
  categoryId: string,
  entryId: string,
  input: PromptEntryWriteRequest,
): Promise<PromptLibraryWriteResponse> {
  const body: PromptEntryWriteRequest = {
    ...categoryWriteBody(input),
    prompt: input.prompt,
  };
  return requestJson<PromptLibraryWriteResponse>(
    `${API_ROOT}/categories/${segment(polarity)}/${segment(categoryId)}/entries/${segment(entryId)}`,
    jsonWrite("PUT", body),
  );
}

export function moveEntry(
  polarity: PromptPolarity,
  fromCategoryId: string,
  entryId: string,
  input: PromptMoveEntryRequest,
): Promise<PromptLibraryWriteResponse> {
  const body = {
    ...categoryWriteBody(input),
    prompt: input.prompt,
    to_category_id: input.to_category_id,
  };
  return requestJson<PromptLibraryWriteResponse>(
    `${API_ROOT}/categories/${segment(polarity)}/${segment(fromCategoryId)}/entries/${segment(entryId)}/move`,
    jsonWrite("POST", body),
  );
}

export function archivePromptResource(
  input: PromptArchiveRequest,
): Promise<PromptLibraryWriteResponse> {
  const body: PromptArchiveRequest = {
    resource_type: input.resource_type,
    resource_id: input.resource_id,
    expected_revision: input.expected_revision,
    ...(input.expected_etag !== undefined ? { expected_etag: input.expected_etag } : {}),
    ...(input.polarity !== undefined ? { polarity: input.polarity } : {}),
    ...(input.category_id !== undefined ? { category_id: input.category_id } : {}),
  };
  return requestJson<PromptLibraryWriteResponse>(
    `${API_ROOT}/archive`,
    jsonWrite("POST", body),
  );
}

export function restorePromptResource(
  input: PromptRestoreRequest,
): Promise<PromptLibraryWriteResponse> {
  const body: PromptRestoreRequest = {
    resource_type: input.resource_type,
    resource_id: input.resource_id,
    polarity: input.polarity,
    expected_revision: input.expected_revision,
    ...(input.expected_etag !== undefined ? { expected_etag: input.expected_etag } : {}),
    ...(input.category_id !== undefined ? { category_id: input.category_id } : {}),
  };
  return requestJson<PromptLibraryWriteResponse>(
    `${API_ROOT}/restore`,
    jsonWrite("POST", body),
  );
}

export function getPromptCombination(combinationId: string): Promise<PromptVersionedCombination> {
  return requestJson<PromptVersionedCombination>(
    `${API_ROOT}/combinations/${segment(combinationId)}`,
  );
}

export function acknowledgeLiteralConversion(
  combinationId: string,
  documentContextToken: string,
): Promise<PromptLiteralConversionAcknowledgeResponse> {
  return requestJson<PromptLiteralConversionAcknowledgeResponse>(
    `${API_ROOT}/combinations/${segment(combinationId)}/acknowledge-literal-conversion`,
    jsonWrite("POST", { document_context_token: documentContextToken }),
  );
}

export function composeAndSaveCombination(
  input: PromptComposeRequest,
): Promise<PromptComposeResponse> {
  const saveAs = input.save_as
    ? {
        id: input.save_as.id,
        name_zh: input.save_as.name_zh,
        description_zh: input.save_as.description_zh,
        aliases: input.save_as.aliases,
        keywords: input.save_as.keywords,
        order: input.save_as.order,
        expected_revision: input.save_as.expected_revision,
        ...(input.save_as.expected_etag !== undefined
          ? { expected_etag: input.save_as.expected_etag }
          : {}),
        legacy_template: input.save_as.legacy_template,
        positive: input.save_as.positive,
        negative: input.save_as.negative,
        ...(input.save_as.source_combination_id !== undefined
          ? { source_combination_id: input.save_as.source_combination_id }
          : {}),
        ...(input.save_as.document_context_token !== undefined
          ? { document_context_token: input.save_as.document_context_token }
          : {}),
        ...(input.save_as.literal_conversion_token !== undefined
          ? { literal_conversion_token: input.save_as.literal_conversion_token }
          : {}),
        ...(input.save_as.provenance_resolutions !== undefined
          ? { provenance_resolutions: input.save_as.provenance_resolutions }
          : {}),
      }
    : undefined;
  const body: PromptComposeRequest = {
    ...(input.combination_id !== undefined ? { combination_id: input.combination_id } : {}),
    positive: input.positive,
    negative: input.negative,
    ...(saveAs !== undefined ? { save_as: saveAs } : {}),
  };
  return requestJson<PromptComposeResponse>(
    `${API_ROOT}/compose`,
    jsonWrite("POST", body),
  );
}

const RECIPE_ROOT = "/api/recipes";

export class RecipeRequestError extends Error {
  constructor(message: string, readonly code: string | null = null) {
    super(message);
  }
}

async function recipeRequest<T>(url: string, init?: RequestInit): Promise<{ data: T; response: Response }> {
  const response = await fetch(url, init);
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = isRecord(data) && isRecord(data.detail) ? data.detail : null;
    const code = typeof detail?.code === "string" ? detail.code : null;
    const message = promptLibraryErrorMessage(data, response.status);
    throw new RecipeRequestError(code ? code + " · " + message : message, code);
  }
  return { data: data as T, response };
}

async function versionedRecipe(url: string, init?: RequestInit): Promise<VersionedRecipe> {
  const { data, response } = await recipeRequest<RecipeDocument>(url, init);
  const etag = response.headers.get("ETag");
  if (!etag || !/^"[^"]+"$/.test(etag)) {
    throw new RecipeRequestError("配方回應缺少有效的版本標記。請重新載入配方。");
  }
  return { document: data, etag };
}

export async function listRecipes(signal?: AbortSignal): Promise<RecipeSummary[]> {
  return (await recipeRequest<{ items: RecipeSummary[] }>(RECIPE_ROOT, { signal })).data.items;
}

export function getRecipe(id: string): Promise<VersionedRecipe> {
  return versionedRecipe(RECIPE_ROOT + "/" + segment(id));
}

export function createRecipe(document: RecipeDocument): Promise<VersionedRecipe> {
  return versionedRecipe(RECIPE_ROOT, jsonWrite("POST", document));
}

export function updateRecipe(
  current: VersionedRecipe,
  document: RecipeDocument,
  rebindResources = false,
): Promise<VersionedRecipe> {
  return versionedRecipe(RECIPE_ROOT + "/" + segment(current.document.id), {
    ...jsonWrite("PUT", {
      document,
      expected_revision: current.document.revision,
      ...(rebindResources ? { rebind_resources: true } : {}),
    }),
    headers: { ...jsonHeaders, "If-Match": current.etag },
  });
}

export async function composeRecipe(
  id: string,
  input: { variables: Record<string, string> } | { content_prompt: string; profile: string | null },
): Promise<RecipeComposition> {
  return (await recipeRequest<RecipeComposition>(RECIPE_ROOT + "/" + segment(id) + "/compose", jsonWrite("POST", input))).data;
}

export function getGenerationForms(signal?: AbortSignal): Promise<GenerationFormsResponse> {
  return requestJson("/api/workflow-catalog/generation-forms", { signal });
}

export async function getRecipeResources(signal?: AbortSignal): Promise<RecipeResource[]> {
  async function collect(status: "installed" | "available") {
    const resources: RecipeResource[] = [];
    let offset = 0;
    while (true) {
      const query = new URLSearchParams({ status, limit: "100", offset: String(offset) });
      const page = await requestJson<RecipeResourcePage>("/api/resources?" + query.toString(), { signal });
      resources.push(...page.items);
      offset += page.items.length;
      if (!page.items.length || offset >= page.total) return resources;
    }
  }
  const [installed, available] = await Promise.all([collect("installed"), collect("available")]);
  const resources = new Map(available.map((entry) => [entry.resource_id, entry]));
  for (const entry of installed) resources.set(entry.resource_id, entry);
  return [...resources.values()];
}
