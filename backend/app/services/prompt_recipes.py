"""Safe checkout storage and frozen prompt composition for recipes."""

from __future__ import annotations

import os
import stat
import unicodedata
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from app.core.prompt_composer import render_fragments
from app.core.prompt_library_errors import PromptLibraryError
from app.core.prompt_library_models import PromptFragment
from app.core.prompt_library_store import (
    DocumentIssue,
    PromptLibraryStore,
    StoredDocument,
    is_reparse_point,
)
from app.core.prompt_templates import apply_variables, extract_variables
from app.schemas.prompt_recipes import (
    DraftComposition,
    ImageRecipe,
    PromptDraft,
    RecipeDocument,
    RecipeFile,
    validate_recipe_id,
)


_ERRORS = {
    "recipe_position_writes_held": (
        409, "The managed release is still in recipe compatibility mode.",
        "Enable position writes only after the rollback release can also read them.",
    ),
    "recipe_invalid_seed": (422, "Recipe seed is invalid.", "Provide a fixed ASCII decimal seed from 0 to 9223372036854775807, or choose random."),
    "recipe_clipboard_seed_out_of_range": (
        422, "ComfyUI cannot preserve this fixed seed in the browser.",
        "Use a fixed seed from 0 to 9007199254740991, or choose random.",
    ),
    "recipe_clipboard_workflow_unsupported": (
        409, "This workflow cannot be copied to the ComfyUI canvas.",
        "Choose a supported Workbench image recipe workflow and try again.",
    ),
    "recipe_archived": (409, "Recipe is archived.", "Restore the recipe before generating."),
    "recipe_unshared": (409, "Recipe is no longer shared.", "Open /draw again or share the recipe in the Workbench."),
    "recipe_inventory_unavailable": (503, "The local model inventory is unavailable.", "Check ComfyUI and refresh the recipe list."),
    "recipe_incomplete": (409, "Recipe has no runnable image settings.", "Choose a template, resource IDs and sampler settings in the Workbench."),
    "recipe_incompatible_template": (409, "The template does not support the recipe settings or resources.", "Choose a compatible recipe template and check its resource and LoRA controls."),
    "recipe_source_unavailable": (409, "This artifact has no supported recipe source.", "Choose an original SaveImage PNG from a completed recipe job."),
    "recipe_not_found": (404, "Recipe was not found.", "Refresh the recipe list."),
    "recipe_id_conflict": (409, "Recipe ID already exists.", "Choose another recipe ID."),
    "recipe_not_archived": (409, "Only an archived recipe can be deleted.", "Archive the recipe first, then delete it."),
    "recipe_revision_conflict": (409, "Recipe version does not match.", "Reload the recipe before retrying."),
    "recipe_kind_unsupported": (409, "This edit is unavailable for that recipe.", "Edit a draft or update the archived state."),
    "recipe_has_no_replaceable_part": (422, "Recipe has no replaceable character part.", "Mark the character fragments as replaceable in the recipe, or generate without a character."),
    "recipe_invalid": (422, "Recipe input or document is invalid.", "Check the recipe fields and use an ordinary recipe file."),
    "recipe_store_unavailable": (503, "The recipe store is unavailable.", "Check checkout permissions and retry."),
}


class RecipeError(ValueError):
    def __init__(self, code: str, *, hint: str | None = None) -> None:
        self.status, message, default_hint = _ERRORS[code]
        self.detail = {"code": code, "message": message, "hint": hint or default_hint}
        super().__init__(message)


def render_recipe_lane(fragments: Iterable[PromptFragment]) -> str:
    """Render frozen text by order, keeping input order for ties."""
    return render_fragments(sorted(fragments, key=lambda fragment: fragment.order))


def compose_draft(document: PromptDraft, variables: dict[str, str]) -> DraftComposition:
    source = document.legacy_source
    negative = render_recipe_lane(document.negative)
    if source is not None and source.legacy_template:
        template = source.positive_prompt_snapshot
        return DraftComposition(
            positive_prompt=apply_variables(template, variables),
            negative_prompt=negative,
            variables=list(extract_variables(template)),
        )
    if variables:
        raise RecipeError("recipe_invalid", hint="Use variables with a migrated variable template.")
    return DraftComposition(
        positive_prompt=render_recipe_lane(document.positive), negative_prompt=negative
    )


def _id_key(value: str) -> str:
    return unicodedata.normalize("NFC", value).casefold()


def recipe_metadata_only(current: RecipeDocument, document: RecipeDocument) -> bool:
    fields = {"archived", "shared_style"}
    return current.model_dump(exclude=fields) == document.model_dump(exclude=fields)


class RecipeStore:
    def __init__(self, root: Path, lock_timeout: float = 5.0) -> None:
        self.root = Path(root).absolute()
        self.lock_timeout = lock_timeout

    def _assert_root(self) -> None:
        for part in (*reversed(self.root.parents), self.root):
            try:
                status = part.lstat()
            except FileNotFoundError:
                continue
            if is_reparse_point(part, status) or not stat.S_ISDIR(status.st_mode):
                raise RecipeError("recipe_invalid")

    @contextmanager
    def _storage(self) -> Generator[PromptLibraryStore, None, None]:
        try:
            self._assert_root()
            yield PromptLibraryStore(self.root, lock_timeout=self.lock_timeout)
        except DocumentIssue as issue:
            if issue.code == "not_found":
                raise RecipeError("recipe_not_found") from None
            if issue.code in {"io_error", "unstable_snapshot"}:
                raise RecipeError("recipe_store_unavailable") from None
            raise RecipeError("recipe_invalid") from None
        except PromptLibraryError as issue:
            if issue.code == "lock_timeout":
                raise RecipeError("recipe_store_unavailable") from None
            raise RecipeError("recipe_invalid") from None
        except OSError:
            raise RecipeError("recipe_store_unavailable") from None

    @contextmanager
    def _locked(self, store: PromptLibraryStore) -> Generator[None, None, None]:
        self.root.mkdir(parents=True, exist_ok=True)
        self._assert_root()
        lock = self.root / ".lock"
        try:
            status = lock.lstat()
        except FileNotFoundError:
            pass
        else:
            if (
                is_reparse_point(lock, status)
                or not stat.S_ISREG(status.st_mode)
                or status.st_nlink != 1
            ):
                raise RecipeError("recipe_invalid")
        with store.locked():
            self._assert_root()
            yield

    def _files(self) -> dict[str, Path]:
        paths: dict[str, Path] = {}
        try:
            for path in self.root.iterdir():
                if path.suffix.casefold() == ".json":
                    key = _id_key(path.stem)
                    if key in paths:
                        raise RecipeError("recipe_invalid")
                    paths[key] = path
        except FileNotFoundError:
            return {}
        return paths

    @staticmethod
    def _read(store: PromptLibraryStore, path: Path) -> StoredDocument[RecipeDocument]:
        try:
            status = path.lstat()
        except FileNotFoundError:
            raise RecipeError("recipe_not_found") from None
        if is_reparse_point(path, status) or not stat.S_ISREG(status.st_mode):
            raise RecipeError("recipe_invalid")
        stored = store.read_document(path, RecipeFile)
        document = stored.model.root
        if path.name != f"{document.id}.json":
            raise RecipeError("recipe_invalid")
        return replace(stored, model=document)

    @staticmethod
    def _key(recipe_id: str) -> str:
        try:
            return _id_key(validate_recipe_id(recipe_id))
        except ValueError:
            raise RecipeError("recipe_invalid") from None

    def _find(self, store: PromptLibraryStore, recipe_id: str) -> StoredDocument[RecipeDocument]:
        path = self._files().get(self._key(recipe_id))
        if path is None:
            raise RecipeError("recipe_not_found")
        return self._read(store, path)

    def list(self) -> list[RecipeDocument]:
        with self._storage() as store:
            return [self._read(store, path).model for _, path in sorted(self._files().items())]

    def read(self, recipe_id: str) -> StoredDocument[RecipeDocument]:
        with self._storage() as store:
            return self._find(store, recipe_id)

    @contextmanager
    def locked_read(self, recipe_id: str) -> Generator[StoredDocument[RecipeDocument], None, None]:
        """Allow an admission transaction to recheck a version under the editor's lock."""
        with self._storage() as store, self._locked(store):
            yield self._find(store, recipe_id)

    def create(
        self, document: RecipeDocument, *, preserve_revision: bool = False
    ) -> StoredDocument[RecipeDocument]:
        with self._storage() as store, self._locked(store):
            if self._key(document.id) in self._files():
                raise RecipeError("recipe_id_conflict")
            if not preserve_revision:
                document = document.model_copy(update={"revision": 1})
            return self._write(store, self.root / f"{document.id}.json", _with_rendered_prompts(document))

    def update(
        self, recipe_id: str, document: RecipeDocument, expected_revision: int, etag: str,
        *, prepared_image: bool = False,
    ) -> StoredDocument[RecipeDocument]:
        with self._storage() as store, self._locked(store):
            current = self._find(store, recipe_id)
            if current.etag != etag or current.model.revision != expected_revision:
                raise RecipeError("recipe_revision_conflict")
            if document.id != current.model.id:
                raise RecipeError("recipe_invalid")
            ready = (
                prepared_image
                and isinstance(document, ImageRecipe)
                and isinstance(current.model, (ImageRecipe, PromptDraft))
            )
            if not ready and (
                document.kind != current.model.kind
                or (
                    not isinstance(current.model, PromptDraft)
                    and not recipe_metadata_only(current.model, document)
                )
            ):
                raise RecipeError("recipe_kind_unsupported")
            updated = document.model_copy(update={"revision": current.model.revision + 1})
            if ready or isinstance(updated, PromptDraft):
                updated = _with_rendered_prompts(updated)
            return self._write(store, current.path, updated)

    def delete_archived(self, recipe_id: str, etag: str) -> None:
        """Remove an archived recipe file, which frees its ID."""
        with self._storage() as store, self._locked(store):
            current = self._find(store, recipe_id)
            if current.etag != etag:
                raise RecipeError("recipe_revision_conflict")
            if not current.model.archived:
                raise RecipeError("recipe_not_archived")
            current.path.unlink()

    @staticmethod
    def _write(
        store: PromptLibraryStore, path: Path, document: RecipeDocument
    ) -> StoredDocument[RecipeDocument]:
        if (isinstance(document, ImageRecipe) and document.replaceable_positions is not None
                and os.environ.get("AI_DRAWING_RELEASE_CONTROL_DIR")
                and os.environ.get("AI_DRAWING_RECIPE_POSITION_WRITES") != "1"):
            raise RecipeError("recipe_position_writes_held")
        store.replace_json(path, RecipeFile(document), temp_prefix=".recipe-")
        return RecipeStore._read(store, path)


def _with_rendered_prompts(document: RecipeDocument) -> RecipeDocument:
    return document.model_copy(update={
        "positive_prompt": render_recipe_lane(document.positive),
        "negative_prompt": render_recipe_lane(document.negative),
    })
