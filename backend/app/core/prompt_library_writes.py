"""Concurrency-safe category and entry writes for the Prompt Library."""

from __future__ import annotations

from app.core.prompt_library_errors import PromptLibraryError
from app.core.prompt_library_models import (
    Polarity,
    PromptCategory,
    PromptEntry,
)
from app.core.prompt_library_store import PromptLibraryStore
from app.schemas.prompt_library import (
    ArchiveRequest,
    CategoryWriteRequest,
    EntryWriteRequest,
    MoveEntryRequest,
    RestoreRequest,
    VersionedCategory,
    WriteResponse,
)


def assert_precondition(
    *,
    exists: bool,
    actual_revision: int | None,
    actual_etag: str | None,
    expected_revision: int,
    expected_etag: str | None,
) -> None:
    if not exists:
        if expected_revision != 0 or expected_etag is not None:
            raise PromptLibraryError.revision_conflict(expected_revision, None)
        return
    if expected_revision != actual_revision:
        raise PromptLibraryError.revision_conflict(expected_revision, actual_revision)
    if expected_etag is None or expected_etag != actual_etag:
        raise PromptLibraryError.external_change(expected_etag, actual_etag)


class PromptLibraryWriter:
    def __init__(self, store: PromptLibraryStore) -> None:
        self.store = store

    def _validate_parent(self, polarity: Polarity, category_id: str, parent_id: str) -> None:
        if parent_id == category_id:
            raise PromptLibraryError(
                code="invalid_parent_self",
                message="A category cannot be its own parent.",
                hint="Choose a different parent category or leave it empty for a root.",
                status_code=422,
                details={"category_id": category_id},
            )
        categories, _ = self.store.scan_categories()
        by_id = {
            doc.model.id: doc.model
            for doc in categories
            if doc.model.polarity == polarity
        }
        if parent_id not in by_id:
            raise PromptLibraryError(
                code="parent_not_found",
                message="The parent category does not exist in this polarity.",
                hint="Create the parent first, or pick an existing same-polarity category.",
                status_code=422,
                details={"category_id": category_id, "parent_id": parent_id},
            )
        # walk up from parent; reaching category_id means a cycle
        seen: set[str] = set()
        cursor: str | None = parent_id
        while cursor is not None:
            if cursor == category_id:
                raise PromptLibraryError(
                    code="parent_cycle",
                    message="Setting this parent would create a category cycle.",
                    hint="Pick a parent that is not a descendant of this category.",
                    status_code=422,
                    details={"category_id": category_id, "parent_id": parent_id},
                )
            if cursor in seen:
                break
            seen.add(cursor)
            cursor = by_id[cursor].parent_id if cursor in by_id else None

    def save_category(
        self, polarity: Polarity, category_id: str, request: CategoryWriteRequest
    ) -> WriteResponse:
        path = self.store.category_path(polarity, category_id)
        with self.store.locked():
            current = self.store.read_category(polarity, category_id) if path.exists() else None
            assert_precondition(
                exists=current is not None,
                actual_revision=current.model.revision if current else None,
                actual_etag=current.etag if current else None,
                expected_revision=request.expected_revision,
                expected_etag=request.expected_etag,
            )
            if request.parent_id is not None:
                self._validate_parent(polarity, category_id, request.parent_id)
            category = PromptCategory(
                id=category_id,
                polarity=polarity,
                name_zh=request.name_zh,
                description_zh=request.description_zh,
                aliases=request.aliases,
                keywords=request.keywords,
                order=request.order,
                revision=1 if current is None else current.model.revision + 1,
                archived=False if current is None else current.model.archived,
                entries=[] if current is None else current.model.entries,
                parent_id=request.parent_id,
            )
            etag = self.store.replace_json(path, category)
        return WriteResponse(category=VersionedCategory(category=category, etag=etag))

    def save_entry(
        self,
        polarity: Polarity,
        category_id: str,
        entry_id: str,
        request: EntryWriteRequest,
    ) -> WriteResponse:
        if not request.prompt.strip():
            raise PromptLibraryError.blank_fragment(
                polarity=polarity, positions=[1]
            )
        if "," in request.prompt:
            raise PromptLibraryError.comma_not_atomic(field="prompt")
        with self.store.locked():
            current = self.store.read_category(polarity, category_id)
            assert_precondition(
                exists=True,
                actual_revision=current.model.revision,
                actual_etag=current.etag,
                expected_revision=request.expected_revision,
                expected_etag=request.expected_etag,
            )
            previous = next(
                (item for item in current.model.entries if item.id == entry_id), None
            )
            entry = PromptEntry(
                id=entry_id,
                name_zh=request.name_zh,
                description_zh=request.description_zh,
                prompt=request.prompt,
                aliases=request.aliases,
                keywords=request.keywords,
                order=request.order,
                revision=1 if previous is None else previous.revision + 1,
                archived=False if previous is None else previous.archived,
            )
            entries = [item for item in current.model.entries if item.id != entry_id]
            entries.append(entry)
            entries.sort(key=lambda item: (item.order, item.id))
            category = current.model.model_copy(
                deep=True,
                update={"entries": entries, "revision": current.model.revision + 1},
            )
            etag = self.store.replace_json(current.path, category)
        return WriteResponse(
            category=VersionedCategory(category=category, etag=etag),
            entry=entry,
            entry_revision=entry.revision,
        )

    def move_entry(
        self,
        polarity: Polarity,
        from_category_id: str,
        entry_id: str,
        request: MoveEntryRequest,
    ) -> WriteResponse:
        if request.to_category_id == from_category_id:
            return self.save_entry(polarity, from_category_id, entry_id, request)
        if not request.prompt.strip():
            raise PromptLibraryError.blank_fragment(polarity=polarity, positions=[1])
        if "," in request.prompt:
            raise PromptLibraryError.comma_not_atomic(field="prompt")
        with self.store.locked():
            source = self.store.read_category(polarity, from_category_id)
            assert_precondition(
                exists=True,
                actual_revision=source.model.revision,
                actual_etag=source.etag,
                expected_revision=request.expected_revision,
                expected_etag=request.expected_etag,
            )
            source_entry = next(
                (item for item in source.model.entries if item.id == entry_id), None
            )
            if source_entry is None:
                raise PromptLibraryError(
                    code="entry_not_found",
                    message="The entry to move does not exist in the source category.",
                    hint="Reload the category and try again.",
                    status_code=404,
                    details={"category_id": from_category_id, "entry_id": entry_id},
                )
            dest_path = self.store.category_path(polarity, request.to_category_id)
            if not dest_path.exists():
                raise PromptLibraryError(
                    code="target_category_not_found",
                    message="The target category does not exist.",
                    hint="Pick an existing same-polarity category.",
                    status_code=404,
                    details={"to_category_id": request.to_category_id},
                )
            dest = self.store.read_category(polarity, request.to_category_id)
            if any(item.id == entry_id for item in dest.model.entries):
                raise PromptLibraryError(
                    code="entry_id_conflict",
                    message="The target category already has an entry with this id.",
                    hint="Rename the entry id or pick another category.",
                    status_code=422,
                    details={"entry_id": entry_id, "to_category_id": request.to_category_id},
                )
            moved = PromptEntry(
                id=entry_id,
                name_zh=request.name_zh,
                description_zh=request.description_zh,
                prompt=request.prompt,
                aliases=request.aliases,
                keywords=request.keywords,
                order=request.order,
                revision=1,
                archived=source_entry.archived,
            )
            source_entries = [item for item in source.model.entries if item.id != entry_id]
            source_category = source.model.model_copy(
                deep=True,
                update={"entries": source_entries, "revision": source.model.revision + 1},
            )
            self.store.replace_json(source.path, source_category)
            dest_entries = [*dest.model.entries, moved]
            dest_entries.sort(key=lambda item: (item.order, item.id))
            dest_category = dest.model.model_copy(
                deep=True,
                update={"entries": dest_entries, "revision": dest.model.revision + 1},
            )
            dest_etag = self.store.replace_json(dest.path, dest_category)
        return WriteResponse(
            category=VersionedCategory(category=dest_category, etag=dest_etag),
            entry=moved,
            entry_revision=moved.revision,
        )

    def archive(self, request: ArchiveRequest) -> WriteResponse:
        if request.polarity is None:
            raise PromptLibraryError.invalid_locator(request.resource_id)
        if request.resource_type == "entry":
            if request.category_id is None:
                raise PromptLibraryError.invalid_locator(request.resource_id)
            return self._archive_entry(request)
        return self._archive_category(request)

    def restore(self, request: RestoreRequest) -> WriteResponse:
        if request.resource_type == "entry":
            return self._restore_entry(request)
        return self._restore_category(request)

    def _archive_entry(self, request: ArchiveRequest) -> WriteResponse:
        assert request.polarity is not None and request.category_id is not None
        with self.store.locked():
            current = self.store.read_category(request.polarity, request.category_id)
            assert_precondition(
                exists=True,
                actual_revision=current.model.revision,
                actual_etag=current.etag,
                expected_revision=request.expected_revision,
                expected_etag=request.expected_etag,
            )
            entry = next(
                (item for item in current.model.entries if item.id == request.resource_id),
                None,
            )
            if entry is None:
                raise PromptLibraryError.not_found("entry", request.resource_id)
            archived = entry.model_copy(
                deep=True,
                update={"archived": True, "revision": entry.revision + 1},
            )
            entries = [archived if item.id == archived.id else item for item in current.model.entries]
            category = current.model.model_copy(
                deep=True,
                update={"entries": entries, "revision": current.model.revision + 1},
            )
            etag = self.store.replace_json(current.path, category)
        return WriteResponse(
            category=VersionedCategory(category=category, etag=etag),
            entry=archived,
            entry_revision=archived.revision,
        )

    def _archive_category(self, request: ArchiveRequest) -> WriteResponse:
        assert request.polarity is not None
        with self.store.locked():
            current = self.store.read_category(request.polarity, request.resource_id)
            assert_precondition(
                exists=True,
                actual_revision=current.model.revision,
                actual_etag=current.etag,
                expected_revision=request.expected_revision,
                expected_etag=request.expected_etag,
            )
            category = current.model.model_copy(
                deep=True,
                update={"archived": True, "revision": current.model.revision + 1},
            )
            etag = self.store.replace_json(current.path, category)
        return WriteResponse(category=VersionedCategory(category=category, etag=etag))

    def _restore_entry(self, request: RestoreRequest) -> WriteResponse:
        assert request.category_id is not None
        with self.store.locked():
            current = self.store.read_category(request.polarity, request.category_id)
            assert_precondition(
                exists=True,
                actual_revision=current.model.revision,
                actual_etag=current.etag,
                expected_revision=request.expected_revision,
                expected_etag=request.expected_etag,
            )
            entry = next(
                (item for item in current.model.entries if item.id == request.resource_id),
                None,
            )
            if entry is None:
                raise PromptLibraryError.not_found("entry", request.resource_id)
            if current.model.archived:
                raise PromptLibraryError.archived_parent(
                    request.polarity, request.category_id, request.resource_id
                )
            if not entry.archived:
                raise PromptLibraryError.already_active("entry", request.resource_id)
            restored = entry.model_copy(
                deep=True,
                update={"archived": False, "revision": entry.revision + 1},
            )
            entries = [
                restored if item.id == restored.id else item
                for item in current.model.entries
            ]
            category = current.model.model_copy(
                deep=True,
                update={"entries": entries, "revision": current.model.revision + 1},
            )
            etag = self.store.replace_json(current.path, category)
        return WriteResponse(
            category=VersionedCategory(category=category, etag=etag),
            entry=restored,
            entry_revision=restored.revision,
        )

    def _restore_category(self, request: RestoreRequest) -> WriteResponse:
        with self.store.locked():
            current = self.store.read_category(request.polarity, request.resource_id)
            assert_precondition(
                exists=True,
                actual_revision=current.model.revision,
                actual_etag=current.etag,
                expected_revision=request.expected_revision,
                expected_etag=request.expected_etag,
            )
            if not current.model.archived:
                raise PromptLibraryError.already_active("category", request.resource_id)
            category = current.model.model_copy(
                deep=True,
                update={"archived": False, "revision": current.model.revision + 1},
            )
            etag = self.store.replace_json(current.path, category)
        return WriteResponse(category=VersionedCategory(category=category, etag=etag))
