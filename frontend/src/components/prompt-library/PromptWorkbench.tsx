import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { GenerationForm, GenerationFormsResponse, RecipeComposition, RecipeComposeInput, RecipeDocument, RecipeResource, RecipeSummary, VersionedRecipe, PromptFragment, PromptPolarity } from "../../types/api";
import { appendFragment, appendFragmentsDeduped, appendLiteralText, blankSegmentMessage, blankSegmentPreflight, buildLiteralLabelIndex, deserializeFragments, emptyComposition, materializeRawText, moveFragment, refreshEntrySnapshot, removeFragment, resolveLiteralDisplayLabel, serializeFragments, setFragmentText, setFragmentWeight, sortFragmentsByRecommendation, type CompositionState, type WorkbenchFragment } from "./compositionState";
import GenerationPanel from "./GenerationPanel";
import SeriesPanel from "./series/SeriesPanel";
import RecipeToolbar from "./RecipeToolbar";
import { emptyRecipeGenerationEditor, generationEditorFromRecipe, recipeInputsFromEditor } from "./recipeGenerationForm";
import PromptEntryBrowser, { promptEntryContent, promptEntryLabel, type BrowserCategory, type BrowserEntry } from "./PromptEntryBrowser";
import PromptOverview from "./PromptOverview";
import { getPromptCatalog, getPromptCategory, getPromptLibraryMigrationStatus, putPromptEntry, composeRecipe, createRecipe, getGenerationForms, getRecipe, getRecipeResources, listRecipes, RecipeRequestError, updateRecipe, deleteArchivedRecipe } from "./promptLibraryApi";
import { slugifyEntryId } from "./entrySlug";

function serializeRecipeFragments(state: CompositionState): PromptFragment[] {
  return serializeFragments(state).map((atom) => ({
    ...atom, ref: atom.ref ?? null, source_revision: atom.source_revision ?? null,
  }));
}

const categoryKey = (polarity: PromptPolarity, categoryId: string) => `${polarity}/${categoryId}`;
const entryKey = (polarity: PromptPolarity, categoryId: string, entryId: string) => `${polarity}/${categoryId}/${entryId}`;

function referencedCategories(positive: readonly PromptFragment[], negative: readonly PromptFragment[]) {
  const refs = new Map<string, { polarity: PromptPolarity; categoryId: string }>();
  for (const fragments of [positive, negative]) {
    for (const fragment of fragments) {
      if (fragment.kind === "entry" && fragment.ref) {
        const { polarity, category_id: categoryId } = fragment.ref;
        refs.set(categoryKey(polarity, categoryId), { polarity, categoryId });
      }
    }
  }
  return [...refs.values()];
}

async function resolveEntryNames(
  positive: readonly PromptFragment[],
  negative: readonly PromptFragment[],
  retained: ReadonlyMap<string, string> = new Map(),
): Promise<{ labels: Map<string, string>; warnings: string[] }> {
  const labels = new Map(retained);
  const fragments = [...positive, ...negative];
  const refs = referencedCategories(positive, negative).filter(({ polarity, categoryId }) => {
    return fragments.some((item) => item.ref?.polarity === polarity && item.ref.category_id === categoryId
      && !labels.has(entryKey(item.ref.polarity, categoryId, item.ref.entry_id)));
  });
  const results = await Promise.allSettled(refs.map(({ polarity, categoryId }) => getPromptCategory(polarity, categoryId)));
  const warnings: string[] = [];
  results.forEach((result, index) => {
    const ref = refs[index];
    if (result.status === "rejected") {
      warnings.push(`${ref.polarity}/${ref.categoryId} 名稱查詢失敗；已使用詞條 ID。`);
      return;
    }
    for (const entry of result.value.category.entries) {
      const name = entry.name_zh.trim() || entry.prompt.trim() || entry.id;
      labels.set(entryKey(ref.polarity, ref.categoryId, entry.id), name);
    }
  });
  return { labels, warnings };
}

function deserializeWithReferenceLabels(
  fragments: readonly PromptFragment[],
  destinationPolarity: PromptPolarity,
  idFactory: () => string,
  labels: ReadonlyMap<string, string>,
  literalLabel: (snapshotRaw: string) => string,
): CompositionState {
  const state = deserializeFragments(fragments, destinationPolarity, idFactory, labels, literalLabel);
  return {
    ...state,
    fragments: state.fragments.map((fragment) => fragment.source ? {
      ...fragment,
      displayName: labels.get(entryKey(fragment.source.polarity, fragment.source.categoryId, fragment.source.entryId))
        ?? fragment.source.entryId,
    } : fragment),
  };
}

export default function PromptWorkbench() {
  const [mode, setMode] = useState<"initial" | "editor" | "series">("initial");
  const [readiness, setReadiness] = useState<"checking" | "blocked" | "ready">("checking");
  const [readinessMessage, setReadinessMessage] = useState("");
  const [categories, setCategories] = useState<BrowserCategory[]>([]);
  const [forms, setForms] = useState<GenerationForm[]>([]);
  const [capabilitySource, setCapabilitySource] = useState<GenerationFormsResponse["capability_source"]>("fallback");
  const [resources, setResources] = useState<RecipeResource[]>([]);
  const [recipes, setRecipes] = useState<RecipeSummary[]>([]);
  const [loadedRecipe, setLoadedRecipe] = useState<VersionedRecipe | null>(null);
  const [selectedRecipeId, setSelectedRecipeId] = useState("");
  const [newRecipeId, setNewRecipeId] = useState("");
  const [recipeTitle, setRecipeTitle] = useState("");
  const [recipeEditor, setRecipeEditor] = useState(emptyRecipeGenerationEditor);
  const [recipeError, setRecipeError] = useState("");
  const [recipeConflict, setRecipeConflict] = useState(false);
  const [recipeSuccess, setRecipeSuccess] = useState("");
  const [sharedStyle, setSharedStyle] = useState(false);
  const [recipeComposition, setRecipeComposition] = useState<RecipeComposition | null>(null);
  const recipeListRequest = useRef(0);
  const recipeWrite = useRef<number | null>(null);
  const recipeEditVersion = useRef(0);
  const [recipeWriting, setRecipeWriting] = useState(false);
  const [activePolarity, setActivePolarity] = useState<PromptPolarity>("positive");
  const [category, setCategory] = useState<BrowserCategory | null>(null);
  const [entries, setEntries] = useState<BrowserEntry[]>([]);
  const [positive, setPositive] = useState<CompositionState>(emptyComposition);
  const [negative, setNegative] = useState<CompositionState>(emptyComposition);
  const [arrangement, setArrangement] = useState<{ positive: "auto" | "manual"; negative: "auto" | "manual" }>({
    positive: "auto",
    negative: "auto",
  });
  const [categoryMeta, setCategoryMeta] = useState<Map<string, { order: number; nameZh: string }>>(new Map());
  const [allEntries, setAllEntries] = useState<{ category: BrowserCategory; entry: BrowserEntry }[]>([]);
  const entryOrderByRef = useRef<Map<string, number>>(new Map());
  const categoryPathOrders = useRef<Map<string, number[]>>(new Map());
  const [contentDirty, setDirty] = useState(false);
  const [sourceWarnings, setSourceWarnings] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const sequence = useRef(0);
  const operationId = useRef(0);
  const sourceRequestId = useRef(0);
  const labelMap = useRef<Map<string, string>>(new Map());
  const [libraryComplete, setLibraryComplete] = useState(false);
  const literalLabels = useMemo(() => {
    const byPolarity: Record<PromptPolarity, BrowserEntry[]> = { positive: [], negative: [] };
    if (libraryComplete) {
      allEntries.forEach(({ category, entry }) => byPolarity[category.polarity].push(entry));
    }
    return {
      positive: buildLiteralLabelIndex(byPolarity.positive),
      negative: buildLiteralLabelIndex(byPolarity.negative),
    };
  }, [allEntries, libraryComplete]);
  const loadedImage = loadedRecipe?.document.kind === "image" ? loadedRecipe.document : null;
  const replaceablePositions = loadedImage?.replaceable_positions == null ? undefined
    : positive.fragments.flatMap((fragment, index) => fragment.replaceable ? [index] : []);
  const dirty = contentDirty || sharedStyle !== !!loadedImage?.shared_style;

  useEffect(() => {
    let active = true;
    getPromptLibraryMigrationStatus()
      .then(async (status) => {
        if (!active) return;
        if (
          !status.comma_atomic_ready ||
          !status.atomic_enforcement_active ||
          status.marker_present
        ) {
          setReadiness("blocked");
          setReadinessMessage(
            `Prompt Library 原子化遷移尚未完成（${status.state}）；編輯器保持停用。`,
          );
          return;
        }
        const catalog = await getPromptCatalog();
        if (!active) return;
        setCategories(catalog.categories || []);
        const meta = new Map<string, { order: number; nameZh: string }>();
        (catalog.categories || []).forEach((item) =>
          meta.set(`${item.polarity}/${item.id}`, { order: item.order, nameZh: item.name_zh }),
        );
        setCategoryMeta(meta);
        const orderByKey = new Map<string, { order: number; parentId: string | null }>();
        (catalog.categories || []).forEach((item) =>
          orderByKey.set(`${item.polarity}/${item.id}`, {
            order: item.order,
            parentId: item.parent_id ?? null,
          }),
        );
        const pathOrders = new Map<string, number[]>();
        const pathFor = (polarity: string, id: string, guard: Set<string>): number[] => {
          const key = `${polarity}/${id}`;
          const cached = pathOrders.get(key);
          if (cached) return cached;
          const node = orderByKey.get(key);
          if (!node || guard.has(key)) return [];
          guard.add(key);
          const parentPath = node.parentId ? pathFor(polarity, node.parentId, guard) : [];
          const path = [...parentPath, node.order];
          pathOrders.set(key, path);
          return path;
        };
        orderByKey.forEach((_value, key) => {
          const slash = key.indexOf("/");
          pathFor(key.slice(0, slash), key.slice(slash + 1), new Set());
        });
        categoryPathOrders.current = pathOrders;
        const categoryResults = await Promise.allSettled(
          (catalog.categories || []).map((item) =>
            getPromptCategory(item.polarity, item.id),
          ),
        );
        if (!active) return;
        const collectedEntries: { category: BrowserCategory; entry: BrowserEntry }[] = [];
        categoryResults.forEach((result) => {
          if (result.status !== "fulfilled") return;
          const cat = result.value.category;
          if (cat.archived) return;
          const browserCategory: BrowserCategory = {
            id: cat.id, polarity: cat.polarity, name_zh: cat.name_zh,
            revision: cat.revision, etag: result.value.etag, archived: cat.archived,
            parent_id: cat.parent_id ?? null, order: cat.order,
          };
          cat.entries.forEach((entry) => {
            if (!entry.archived) collectedEntries.push({ category: browserCategory, entry });
          });
        });
        setAllEntries(collectedEntries);
        const complete = categoryResults.every((result) => result.status === "fulfilled");
        setLibraryComplete(complete);
        if (complete) {
          const labels = new Map<string, string>();
          categoryResults.forEach((result) => {
            if (result.status !== "fulfilled") return;
            result.value.category.entries.forEach((entry) => {
              labels.set(
                entryKey(
                  result.value.category.polarity,
                  result.value.category.id,
                  entry.id,
                ),
                (entry.name_zh ?? "").trim() ||
                  (entry.prompt ?? "").trim() ||
                  entry.id ||
                  "自訂文字",
              );
            });
          });
          labelMap.current = labels;
          const orders = new Map<string, number>();
          categoryResults.forEach((result) => {
            if (result.status !== "fulfilled") return;
            const cat = result.value.category;
            cat.entries.forEach((entry) => orders.set(`${cat.polarity}/${cat.id}/${entry.id}`, entry.order));
          });
          entryOrderByRef.current = orders;
        }
        setReadiness("ready");
      })
      .catch((reason) => setError(reason instanceof Error ? reason.message : String(reason)));
    return () => {
      active = false;
      sourceRequestId.current += 1;
    };
  }, []);


  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const listRequest = ++recipeListRequest.current;
    Promise.all([getGenerationForms(signal), getRecipeResources(signal)])
      .then(([descriptor, available]) => {
        if (signal.aborted) return;
        setForms(descriptor.items);
        setCapabilitySource(descriptor.capability_source);
        setResources(available);
      })
      .catch((reason) => {
        if (!signal.aborted) setRecipeError(reason instanceof Error ? reason.message : String(reason));
      });
    listRecipes(signal)
      .then((items) => {
        if (!signal.aborted && recipeListRequest.current === listRequest) setRecipes(items);
      })
      .catch((reason) => {
        if (!signal.aborted && recipeListRequest.current === listRequest) {
          setRecipeError(reason instanceof Error ? reason.message : String(reason));
        }
      });
    return () => {
      controller.abort();
      recipeListRequest.current += 1;
      operationId.current += 1;
      recipeWrite.current = null;
    };
  }, []);

  useEffect(() => {
    if (!dirty) return;
    const guardUnsavedDocument = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", guardUnsavedDocument);
    return () => window.removeEventListener("beforeunload", guardUnsavedDocument);
  }, [dirty]);

  function beginOperation() {
    const id = operationId.current + 1;
    operationId.current = id;
    setBusy(true);
    setError("");
    return id;
  }

  function finishOperation(id: number) {
    if (operationId.current === id) setBusy(false);
  }

  function markDirty() {
    recipeEditVersion.current += 1;
    setRecipeSuccess("");
    operationId.current += 1;
    setBusy(false);
    setDirty(true);
  }

  function editSharing(enabled: boolean) {
    recipeEditVersion.current += 1;
    setRecipeSuccess("");
    setSharedStyle(enabled);
  }

  function nextId(prefix: string) {
    sequence.current += 1;
    return `${prefix}-${sequence.current}`;
  }

  const rankOf = useCallback(
    (fragment: WorkbenchFragment): number[] => {
      if (fragment.kind !== "entry" || !fragment.source) return [Number.POSITIVE_INFINITY];
      const catKey = `${fragment.source.polarity}/${fragment.source.categoryId}`;
      const path = categoryPathOrders.current.get(catKey);
      if (!path || path.length === 0) return [Number.POSITIVE_INFINITY];
      const entryOrder = entryOrderByRef.current.get(`${catKey}/${fragment.source.entryId}`) ?? 10;
      return [...path, entryOrder];
    },
    [],
  );

  const categoryInfoOf = useCallback(
    (fragment: WorkbenchFragment) => {
      if (fragment.kind !== "entry" || !fragment.source) return null;
      const catKey = `${fragment.source.polarity}/${fragment.source.categoryId}`;
      const meta = categoryMeta.get(catKey);
      if (!meta) return null;
      return { key: fragment.source.categoryId, displayName: meta.nameZh, order: meta.order };
    },
    [categoryMeta],
  );

  function mutate(
    setter: React.Dispatch<React.SetStateAction<CompositionState>>,
    transform: (state: CompositionState) => CompositionState,
  ) {
    setter((state) => transform(state));
    markDirty();
  }

  function canReplace() {
    if (!dirty) return true;
    return window.confirm("目前配方有未儲存變更，確定要取代嗎？");
  }

  async function openCategory(next: BrowserCategory) {
    const requestId = ++sourceRequestId.current;
    setError("");
    setCategory(next);
    setEntries([]);
    try {
      const data = await getPromptCategory(next.polarity, next.id);
      if (sourceRequestId.current !== requestId) return;
      setCategory({ ...data.category, etag: data.etag });
      setEntries(data.category.entries || []);
    } catch (reason) {
      if (sourceRequestId.current === requestId) setError(reason instanceof Error ? reason.message : String(reason));
    }
  }

  function changePolarity(polarity: PromptPolarity) {
    sourceRequestId.current += 1;
    setActivePolarity(polarity);
    setCategory(null);
    setEntries([]);
  }

  function addEntry(sourceCategory: BrowserCategory, entry: BrowserEntry) {
    const promptText = promptEntryContent(entry);
    const displayName = promptEntryLabel(entry);
    const item = {
      id: nextId(`${sourceCategory.polarity}-${sourceCategory.id}-${entry.id}`),
      kind: "entry" as const,
      displayName,
      source: {
        polarity: sourceCategory.polarity,
        categoryId: sourceCategory.id,
        entryId: entry.id,
        revision: entry.revision,
      },
      sourceSnapshotRaw: promptText,
      snapshotRaw: promptText,
      weight: "",
    };
    const setter = sourceCategory.polarity === "positive" ? setPositive : setNegative;
    mutate(setter, (state) => {
      const appended = appendFragment(state, item);
      return arrangement[sourceCategory.polarity] === "auto"
        ? sortFragmentsByRecommendation(appended, rankOf)
        : appended;
    });
  }

  async function createEntry(
    targetCategory: BrowserCategory,
    input: { name_zh: string; prompt: string },
  ): Promise<void> {
    if (input.prompt.includes(",")) {
      throw new Error("英文 prompt 不能含逗號（一個詞條是一個 tag）");
    }
    const detail = await getPromptCategory(targetCategory.polarity, targetCategory.id);
    const existingIds = detail.category.entries.map((item) => item.id);
    const id = slugifyEntryId(input.prompt, existingIds);
    const response = await putPromptEntry(targetCategory.polarity, targetCategory.id, id, {
      name_zh: input.name_zh,
      description_zh: input.name_zh,
      prompt: input.prompt,
      aliases: [],
      keywords: [],
      order: 10,
      expected_revision: detail.category.revision,
      expected_etag: detail.etag,
    });
    const savedEntry = response.entry;
    if (savedEntry) {
      setAllEntries((current) => [...current, { category: targetCategory, entry: savedEntry }]);
    }
    // 若目前正停在該分類，重載其詞條清單讓新詞條立即出現
    if (category && category.id === targetCategory.id && category.polarity === targetCategory.polarity) {
      openCategory(category);
    }
  }

  function literalLabelFor(polarity: PromptPolarity) {
    const other = polarity === "positive" ? "negative" : "positive";
    return (text: string) => resolveLiteralDisplayLabel(text, literalLabels[polarity], literalLabels[other]);
  }

  function addLiteral(text: string) {
    const append = (state: CompositionState) =>
      appendLiteralText(
        state,
        text,
        () => nextId("literal"),
        literalLabelFor(activePolarity),
      );
    const setter = activePolarity === "positive" ? setPositive : setNegative;
    mutate(setter, (state) => {
      const appended = append(state);
      return arrangement[activePolarity] === "auto"
        ? sortFragmentsByRecommendation(appended, rankOf)
        : appended;
    });
  }

  const actions = (
    polarity: PromptPolarity,
    setter: React.Dispatch<React.SetStateAction<CompositionState>>,
  ) => ({
    onTextChange: (id: string, text: string) => mutate(setter, (current) =>
      setFragmentText(
        current,
        id,
        text,
        literalLabelFor(polarity),
        () => nextId("literal"),
      )),
    onRefreshEntry: (id: string) => void refreshRecipeFragment(polarity, id),
    onWeightChange: (id: string, weight: string) => mutate(setter, (current) => setFragmentWeight(current, id, weight)),
    onMove: (id: string, direction: -1 | 1) => {
      mutate(setter, (current) => moveFragment(current, id, direction));
      setArrangement((current) => ({ ...current, [polarity]: "manual" }));
    },
    onRemove: (id: string) => mutate(setter, (current) => removeFragment(current, id)),
    onFinalTextChange: (text: string, caret: number) => {
      setter((current) => materializeRawText(
        current,
        text,
        () => nextId("literal"),
        literalLabelFor(polarity),
        caret,
      ));
      markDirty();
    },
    onReapplySort: () => {
      mutate(setter, (current) => sortFragmentsByRecommendation(current, rankOf));
      setArrangement((current) => ({ ...current, [polarity]: "auto" }));
    },
  });

  function createBlank() {
    if (recipeWrite.current !== null || !canReplace()) return;
    resetRecipe();
    operationId.current += 1;
    setBusy(false);
    setPositive(emptyComposition());
    setNegative(emptyComposition());
    setArrangement({ positive: "auto", negative: "auto" });
    setDirty(false);
    setSourceWarnings([]);
    setError("");
    labelMap.current = new Map();
  }

  function runBlankPreflight(): string | null {
    const invalid = blankSegmentPreflight(positive, negative);
    if (invalid.length === 0) return null;
    const message = blankSegmentMessage(invalid);
    const first = invalid[0];
    window.dispatchEvent(
      new CustomEvent("prompt-workbench-focus", { detail: first }),
    );
    return message;
  }

  async function refreshRecipeList(selected?: string) {
    const request = ++recipeListRequest.current;
    try {
      const items = await listRecipes();
      if (request !== recipeListRequest.current) return;
      setRecipes(items);
      if (selected) setSelectedRecipeId(selected);
    } catch (reason) {
      if (request === recipeListRequest.current) showRecipeError(reason);
    }
  }

  function showRecipeError(reason: unknown) {
    setRecipeError(reason instanceof Error ? reason.message : String(reason));
    setRecipeConflict(reason instanceof RecipeRequestError && reason.code === "recipe_revision_conflict");
  }

  function startRecipeOperation() {
    setRecipeError("");
    setRecipeConflict(false);
    setRecipeSuccess("");
    return beginOperation();
  }

  function rememberRecipe(saved: VersionedRecipe) {
    recipeListRequest.current += 1;
    const { document: value } = saved;
    setLoadedRecipe(saved);
    setSelectedRecipeId(value.id);
    setRecipes((items) => {
      const other = items.filter((item) => item.id !== value.id);
      const prior = items.find((item) => item.id === value.id && item.revision === value.revision);
      const summary: RecipeSummary = {
        schema_version: value.schema_version, kind: value.kind, id: value.id, title: value.title,
        revision: value.revision, archived: value.archived, next_action: value.next_action,
        shared_style: value.kind === "image" && !!value.shared_style,
        style_readiness: prior?.style_readiness,
      };
      return [...other, summary].sort((left, right) => left.id.localeCompare(right.id));
    });
  }

  function resetRecipe() {
    setLoadedRecipe(null);
    setRecipeEditor(emptyRecipeGenerationEditor());
    setRecipeTitle("");
    setNewRecipeId("");
    setSharedStyle(false);
    setRecipeComposition(null);
    setRecipeError("");
    setRecipeConflict(false);
    setRecipeSuccess("");
  }

  async function readRecipe(id: string, append = false) {
    if (recipeWrite.current !== null || (!append && !canReplace())) return;
    const operation = startRecipeOperation();
    try {
      const saved = await getRecipe(id);
      const value = saved.document;
      if (operationId.current !== operation) return;
      const names = await resolveEntryNames(value.positive, value.negative, labelMap.current);
      if (operationId.current !== operation) return;
      const fromRecipe = (fragments: PromptFragment[], polarity: PromptPolarity) =>
        deserializeWithReferenceLabels(fragments, polarity, () => nextId("recipe"), names.labels, literalLabelFor(polarity));
      const nextPositive = fromRecipe(value.positive, "positive");
      const nextNegative = fromRecipe(value.negative, "negative");
      labelMap.current = names.labels;
      setArrangement({ positive: "manual", negative: "manual" });
      if (append) {
        setPositive((previous) => appendFragmentsDeduped(previous, nextPositive.fragments));
        setNegative((previous) => appendFragmentsDeduped(previous, nextNegative.fragments));
        setDirty(true);
        setRecipeSuccess("已按原順序加入配方提示詞。");
        return;
      }
      if (value.kind === "image" && value.replaceable_positions) {
        // Deserialization has already put the fragments in stable render order.
        for (const index of value.replaceable_positions) nextPositive.fragments[index].replaceable = true;
      }
      setPositive(nextPositive);
      setNegative(nextNegative);
      setRecipeEditor(value.kind === "image" ? generationEditorFromRecipe(value) : emptyRecipeGenerationEditor());
      setRecipeTitle(value.title);
      setSharedStyle(value.kind === "image" && !!value.shared_style);
      setRecipeComposition(null);
      setSourceWarnings(names.warnings);
      setDirty(false);
      rememberRecipe(saved);
    } catch (reason) {
      if (operationId.current === operation) showRecipeError(reason);
    } finally {
      finishOperation(operation);
    }
  }

  async function commitRecipeDocument(
    write: () => Promise<VersionedRecipe>,
    onSaved: (saved: VersionedRecipe, hasNewerEdits: boolean) => void,
  ) {
    if (recipeWrite.current !== null) return;
    const operation = startRecipeOperation();
    const editVersion = recipeEditVersion.current;
    recipeWrite.current = operation;
    setRecipeWriting(true);
    try {
      const saved = await write();
      if (recipeWrite.current !== operation) return;
      rememberRecipe(saved);
      onSaved(saved, recipeEditVersion.current !== editVersion);
      void refreshRecipeList();
    } catch (reason) {
      if (recipeWrite.current === operation) showRecipeError(reason);
    } finally {
      if (recipeWrite.current === operation) {
        recipeWrite.current = null;
        setRecipeWriting(false);
        finishOperation(operation);
      }
    }
  }

  async function writeRecipe(newCopy: boolean, rebind = false) {
    if (recipeWrite.current !== null) return;
    const active = newCopy ? null : loadedRecipe;
    if (!newCopy && (!active || active.document.archived)) return;
    if (active?.document.kind === "image" && !rebind && !contentDirty && sharedStyle !== !!active.document.shared_style) {
      await saveSharing();
      return;
    }
    const id = active?.document.id ?? newRecipeId.trim().normalize("NFC");
    const title = recipeTitle.trim();
    if (!id || !title) return;
    const issue = runBlankPreflight();
    if (issue) {
      setRecipeError(issue);
      return;
    }
    const { inputs, error: settingsError } = recipeInputsFromEditor(recipeEditor, forms, resources);
    if (!inputs && (active?.document.kind === "image" || sharedStyle)) {
      setRecipeError(settingsError ?? "請補齊此生圖配方的設定。");
      return;
    }
    const common = {
      schema_version: 1 as const, id, title, revision: active?.document.revision ?? 1, archived: false,
      positive: serializeRecipeFragments(positive), negative: serializeRecipeFragments(negative),
    };
    const present = new Set(common.positive.map((fragment) => fragment.snapshot));
    const keptReplaceable = newCopy && loadedImage?.replaceable_snapshots
      ? loadedImage.replaceable_snapshots.filter((snapshot) => present.has(snapshot))
      : undefined;
    const next: RecipeDocument = inputs
      ? {
        ...common, ...inputs, kind: "image", shared_style: sharedStyle,
        ...(keptReplaceable?.length ? { replaceable_snapshots: keptReplaceable } : {}),
        ...(replaceablePositions && { replaceable_positions: replaceablePositions }),
      }
      : { ...common, kind: "draft" };
    const previous = active?.document.kind === "image" ? active.document.resource_selection : null;
    const selection = next.kind === "image" ? next.resource_selection : null;
    const changedIds = !!previous && !!selection && (
      previous.checkpoint_id !== selection.checkpoint_id || previous.loras.length !== selection.loras.length
      || previous.loras.some((lora, index) => lora.resource_id !== selection.loras[index]?.resource_id)
    );

    await commitRecipeDocument(
      () => active ? updateRecipe(active, next, rebind || changedIds) : createRecipe(next),
      (saved, hasNewerEdits) => {
        if (!hasNewerEdits) {
          setRecipeTitle(saved.document.title);
          setSharedStyle(saved.document.kind === "image" && !!saved.document.shared_style);
          setDirty(false);
        }
        setNewRecipeId((value) => value.trim().normalize("NFC") === saved.document.id ? "" : value);
        setRecipeSuccess("已儲存配方 " + saved.document.id);
      },
    );
  }

  async function saveSharing() {
    if (!loadedRecipe || !loadedImage || sharedStyle === !!loadedImage.shared_style) return;
    await commitRecipeDocument(
      () => updateRecipe(loadedRecipe, { ...loadedImage, shared_style: sharedStyle }),
      () => setRecipeSuccess("已更新 Discord 分享設定。"),
    );
  }

  async function archiveRecipe() {
    if (!loadedRecipe) return;
    const archived = !loadedRecipe.document.archived;
    await commitRecipeDocument(
      () => updateRecipe(loadedRecipe, { ...loadedRecipe.document, archived }),
      () => setRecipeSuccess(archived ? "已封存配方。" : "已還原配方。"),
    );
  }

  async function deleteRecipe() {
    if (!loadedRecipe || !loadedRecipe.document.archived || recipeWrite.current !== null) return;
    const id = loadedRecipe.document.id;
    if (!window.confirm(`確定要永久刪除已封存的配方 ${id}？此動作無法復原，刪除後可重新使用這個 ID。`)) return;
    const operation = startRecipeOperation();
    recipeWrite.current = operation;
    setRecipeWriting(true);
    try {
      await deleteArchivedRecipe(loadedRecipe);
      if (recipeWrite.current !== operation) return;
      resetRecipe();
      setSelectedRecipeId("");
      setRecipes((items) => items.filter((item) => item.id !== id));
      setRecipeSuccess("已刪除配方 " + id);
      void refreshRecipeList();
    } catch (reason) {
      if (recipeWrite.current === operation) showRecipeError(reason);
    } finally {
      if (recipeWrite.current === operation) {
        recipeWrite.current = null;
        setRecipeWriting(false);
        finishOperation(operation);
      }
    }
  }

  async function composeLoadedRecipe(input: RecipeComposeInput) {
    if (!loadedRecipe) return;
    const operation = startRecipeOperation();
    setRecipeComposition(null);
    try {
      const result = await composeRecipe(loadedRecipe.document.id, input);
      if (operationId.current === operation) setRecipeComposition(result);
    } catch (reason) {
      if (operationId.current === operation) showRecipeError(reason);
    } finally {
      finishOperation(operation);
    }
  }

  function appendRecipeText(text: string, polarity: PromptPolarity) {
    if (!text.trim()) return;
    const setter = polarity === "positive" ? setPositive : setNegative;
    mutate(setter, (state) => appendLiteralText(
      state, text, () => nextId("recipe-literal"),
      literalLabelFor(polarity),
    ));
    setArrangement((value) => ({ ...value, [polarity]: "manual" }));
  }


  async function refreshRecipeFragment(polarity: PromptPolarity, id: string) {
    const lane = polarity === "positive" ? positive : negative;
    const source = lane.fragments.find((fragment) => fragment.id === id)?.source;
    if (!source) return;
    const operation = startRecipeOperation();
    try {
      const latest = await getPromptCategory(source.polarity, source.categoryId);
      if (operationId.current !== operation) return;
      const entry = latest.category.entries.find((item) => item.id === source.entryId && !item.archived);
      if (!entry || latest.category.archived) {
        setRecipeError("來源詞條已封存或找不到，已保留配方的提示詞。");
        return;
      }
      const setter = polarity === "positive" ? setPositive : setNegative;
      mutate(setter, (state) => refreshEntrySnapshot(state, id, entry));
    } catch (reason) {
      if (operationId.current === operation) showRecipeError(reason);
    } finally {
      finishOperation(operation);
    }
  }

  if (readiness !== "ready") {
    return (
      <section className="rounded-xl border border-amber-500/40 bg-slate-900 p-6">
        <h1 className="text-2xl font-bold text-white">Prompt Workbench</h1>
        <p role="status" className="mt-3 text-amber-200">
          {readiness === "checking" ? "正在確認 Prompt Library 原子化狀態…" : readinessMessage}
        </p>
        {error && <p role="alert" className="mt-3 text-red-300">{error}</p>}
      </section>
    );
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Prompt Workbench</h1>
          <p className="mt-1 text-sm text-slate-400">{mode === "series"
            ? "選擇已儲存的風格，輸入角色提示詞，可再搭配本機組合。每個系列最多 25 張。"
            : "每個 ASCII 逗號都會建立一個 prompt；括號、引號與權重語法內的逗號也不例外。"}</p>
        </div>
        <div role="group" aria-label="工作台模式" className="flex rounded-xl border border-slate-700 bg-slate-900 p-1 text-sm">
          <button className="rounded-lg px-4 py-2 text-slate-400 aria-pressed:bg-violet-700 aria-pressed:text-white" aria-pressed={mode !== "series"} onClick={() => setMode(previous => previous === "initial" ? previous : "editor")}>配方編輯</button>
          <button className="rounded-lg px-4 py-2 text-slate-400 aria-pressed:bg-violet-700 aria-pressed:text-white" aria-pressed={mode === "series"} onClick={() => setMode("series")}>系列生成</button>
        </div>
      </header>
      {mode !== "initial" && <div hidden={mode !== "series"}>
        <SeriesPanel active={mode === "series"} recipes={recipes} resources={resources} forms={forms}
          dirty={dirty} draftVersion={recipeEditVersion.current} onRefresh={() => void refreshRecipeList()} />
      </div>}
      <div hidden={mode === "series"} className="space-y-6">
      <RecipeToolbar
        recipes={recipes} selected={selectedRecipeId} onSelect={setSelectedRecipeId}
        current={loadedRecipe?.document ?? null} id={newRecipeId} onId={setNewRecipeId}
        title={recipeTitle} onTitle={(title) => { setRecipeTitle(title); markDirty(); }}
        busy={busy || recipeWriting} dirty={dirty} error={recipeError} conflict={recipeConflict} success={recipeSuccess}
        hasImageSettings={!!recipeInputsFromEditor(recipeEditor, forms, resources).inputs}
        onLoad={(id) => void readRecipe(id)} onAppend={(id) => void readRecipe(id, true)}
        onRefresh={() => void refreshRecipeList()}
        onNew={createBlank} onSave={(copy, rebind) => void writeRecipe(copy, rebind)}
        onArchive={() => void archiveRecipe()}
        onDelete={() => void deleteRecipe()}
        sharedStyle={sharedStyle} onSharedStyle={editSharing} onSaveSharing={() => void saveSharing()}
        composition={recipeComposition} onCompose={(input) => void composeLoadedRecipe(input)}
        onAppendComposition={() => {
          if (!recipeComposition) return;
          appendRecipeText(recipeComposition.positive_prompt ?? "", "positive");
          appendRecipeText(recipeComposition.negative_prompt ?? "", "negative");
        }}
      />
      {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
      {sourceWarnings.length > 0 && (
        <ul className="space-y-1 text-sm text-amber-200">
          {sourceWarnings.map((warning) => <li key={warning}>{warning}</li>)}
        </ul>
      )}
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(380px,0.9fr)]">
        <PromptEntryBrowser categories={categories} activePolarity={activePolarity} onPolarityChange={changePolarity} selectedCategory={category} entries={entries} allEntries={allEntries} onOpenCategory={openCategory} onAddEntry={addEntry} onAddLiteral={addLiteral} onCreateEntry={createEntry} />
        <PromptOverview
          positive={positive}
          negative={negative}
          positiveActions={actions("positive", setPositive)}
          negativeActions={actions("negative", setNegative)}
          positiveArrangement={arrangement.positive}
          negativeArrangement={arrangement.negative}
          categoryInfoOf={categoryInfoOf}
        />
      </div>
      <GenerationPanel
        forms={forms} resources={resources} capabilitySource={capabilitySource}
        editor={recipeEditor} onEditorChange={(editor) => { setRecipeEditor(editor); markDirty(); }}
        positive={serializeRecipeFragments(positive)} negative={serializeRecipeFragments(negative)} preflight={runBlankPreflight}
        onInsertTrigger={(word) => appendRecipeText(word, "positive")}
        onRecipeSaved={(id) => void refreshRecipeList(id)}
        savedResourcePins={loadedImage?.resource_hashes}
        savedReplaceableSnapshots={loadedImage?.replaceable_snapshots}
        replaceablePositions={replaceablePositions}
        disabledReason={loadedRecipe?.document.archived ? "請先還原封存的配方。" : undefined}
      />
      </div>
    </div>
  );
}
