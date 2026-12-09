"""Long-lived facade for the safe file-backed Prompt Library store."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.config import get_settings
from app.core.prompt_composer import PromptComposer
from app.core.prompt_library_models import Polarity, ResourceType
from app.core.prompt_library_migration_control import CommaAtomicMigrationControl
from app.core.prompt_library_tree import validate_category_tree
from app.core.prompt_search import PromptSearchIndex
from app.core.prompt_library_store import PromptLibraryStore, StoredDocument
from app.core.prompt_library_writes import PromptLibraryWriter
from app.schemas.prompt_library import (
    ArchiveRequest,
    CatalogResponse,
    CategoryWriteRequest,
    CategorySummary,
    ComposeRequest,
    ComposeResponse,
    EntryWriteRequest,
    MoveEntryRequest,
    RestoreRequest,
    SearchResponse,
    VersionedCategory,
    WriteResponse,
)
from app.schemas.prompt_library_migration import CommaAtomicMigrationStatus


class PromptLibraryProvider(Protocol):
    def migration_status(self) -> CommaAtomicMigrationStatus: ...

    def catalog(self) -> CatalogResponse: ...

    def get_category(self, polarity: Polarity, category_id: str) -> VersionedCategory: ...

    def compose(self, request: ComposeRequest) -> ComposeResponse: ...

    def search(
        self,
        query: str,
        *,
        polarity: Polarity | None = None,
        resource_types: list[ResourceType] | None = None,
        category_id: str | None = None,
        include_archived: bool = False,
        threshold: int = 45,
        limit: int = 50,
    ) -> SearchResponse: ...

    def save_category(
        self, polarity: Polarity, category_id: str, request: CategoryWriteRequest
    ) -> WriteResponse: ...

    def save_entry(
        self,
        polarity: Polarity,
        category_id: str,
        entry_id: str,
        request: EntryWriteRequest,
    ) -> WriteResponse: ...

    def move_entry(
        self, polarity: Polarity, from_category_id: str, entry_id: str,
        request: MoveEntryRequest,
    ) -> WriteResponse: ...

    def archive(self, request: ArchiveRequest) -> WriteResponse: ...

    def restore(self, request: RestoreRequest) -> WriteResponse: ...

class FilePromptLibraryProvider:
    def __init__(self, root: Path, lock_timeout: float = 5.0) -> None:
        self._migration = CommaAtomicMigrationControl(root)
        self._migration.bootstrap()
        self.store = PromptLibraryStore(root, lock_timeout=lock_timeout)
        self.root = self.store.root
        # Kept as an observable provider attribute while the store owns the
        # single RLock-protected snapshot/cache transaction.
        self._cache = self.store._cache
        self._composer = PromptComposer(self.store)
        self._search = PromptSearchIndex(self.store)
        self._writer = PromptLibraryWriter(self.store)

    def migration_status(self) -> CommaAtomicMigrationStatus:
        return self._migration.status()

    def _guard(self) -> None:
        self._migration.guard_ordinary_operation()

    def catalog(self) -> CatalogResponse:
        self._guard()
        manifest = self.store.read_manifest()
        categories, category_diagnostics = self.store.scan_categories()
        category_summaries = sorted(
            (self._category_summary(document) for document in categories),
            key=lambda item: (item.order, item.id),
        )
        category_summaries, tree_diagnostics = validate_category_tree(category_summaries)
        return CatalogResponse(
            manifest=manifest,
            categories=category_summaries,
            diagnostics=category_diagnostics + tree_diagnostics,
        )

    def get_category(self, polarity: Polarity, category_id: str) -> VersionedCategory:
        self._guard()
        document = self.store.read_category(polarity, category_id)
        return VersionedCategory(category=document.model, etag=document.etag)

    def compose(self, request: ComposeRequest) -> ComposeResponse:
        self._guard()
        return self._composer.compose(request)

    def search(
        self,
        query: str,
        *,
        polarity: Polarity | None = None,
        resource_types: list[ResourceType] | None = None,
        category_id: str | None = None,
        include_archived: bool = False,
        threshold: int = 45,
        limit: int = 50,
    ) -> SearchResponse:
        self._guard()
        return self._search.search(
            query,
            polarity=polarity,
            resource_types=resource_types,
            category_id=category_id,
            include_archived=include_archived,
            threshold=threshold,
            limit=limit,
        )

    def save_category(
        self, polarity: Polarity, category_id: str, request: CategoryWriteRequest
    ) -> WriteResponse:
        self._guard()
        return self._writer.save_category(polarity, category_id, request)

    def save_entry(
        self,
        polarity: Polarity,
        category_id: str,
        entry_id: str,
        request: EntryWriteRequest,
    ) -> WriteResponse:
        self._guard()
        return self._writer.save_entry(polarity, category_id, entry_id, request)

    def move_entry(
        self, polarity: Polarity, from_category_id: str, entry_id: str,
        request: MoveEntryRequest,
    ) -> WriteResponse:
        self._guard()
        return self._writer.move_entry(polarity, from_category_id, entry_id, request)

    def archive(self, request: ArchiveRequest) -> WriteResponse:
        self._guard()
        return self._writer.archive(request)

    def restore(self, request: RestoreRequest) -> WriteResponse:
        self._guard()
        return self._writer.restore(request)

    @staticmethod
    def _category_summary(document: StoredDocument) -> CategorySummary:
        category = document.model
        return CategorySummary(
            id=category.id,
            polarity=category.polarity,
            name_zh=category.name_zh,
            description_zh=category.description_zh,
            aliases=category.aliases,
            keywords=category.keywords,
            order=category.order,
            revision=category.revision,
            archived=category.archived,
            entry_count=len(category.entries),
            etag=document.etag,
            parent_id=category.parent_id,
        )

@lru_cache(maxsize=8)
def _provider_for(root: str, lock_timeout: float) -> FilePromptLibraryProvider:
    return FilePromptLibraryProvider(Path(root), lock_timeout=lock_timeout)


def get_default_prompt_library_provider() -> FilePromptLibraryProvider:
    settings = get_settings()
    return _provider_for(settings.prompt_library_dir, settings.prompt_library_lock_timeout)
