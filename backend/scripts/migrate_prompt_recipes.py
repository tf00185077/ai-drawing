"""One-time offline conversion of finalized Prompt Library and style presets."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import stat
import subprocess
import sys
import tempfile

from pydantic import JsonValue, RootModel


REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.core.prompt_library_errors import PromptLibraryError  # noqa: E402
from app.core.prompt_library_migration_control import (  # noqa: E402
    MARKER_NAME,
    CommaAtomicMigrationControl,
)
from app.core.prompt_library_store import (  # noqa: E402
    DocumentIssue,
    PromptLibraryStore,
    is_reparse_point,
    sha256_bytes,
)
from app.core.style_presets import _parse_preset, is_valid_preset_id  # noqa: E402
from app.schemas.prompt_recipes import (  # noqa: E402
    LegacyCombinationSource,
    LegacyPresetSource,
    MigratedPreset,
    PromptDraft,
    RecipeFile,
)
from app.services.prompt_recipes import RecipeError, RecipeStore, render_recipe_lane  # noqa: E402
from app.services.style_preset_workflows import validate_workflow_graph  # noqa: E402


class ConversionError(ValueError):
    pass


class JsonObject(RootModel[dict[str, JsonValue]]):
    pass


def require_directory(path: Path) -> None:
    for directory in (*reversed(path.parents), path):
        status = directory.lstat()
        if is_reparse_point(directory, status) or not stat.S_ISDIR(status.st_mode):
            raise ConversionError(f"Unsafe directory in source path: {directory.name}.")


def confirm_checkout() -> None:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode or Path(result.stdout.strip()).resolve() != REPO_ROOT:
        raise ConversionError("Run the converter from the root of its Git checkout.")


def read_combinations(root: Path) -> tuple[list[PromptDraft], dict]:
    require_directory(root)
    require_directory(root / "combinations")
    if os.path.lexists(root / MARKER_NAME):
        raise ConversionError("The comma-atomic migration marker is present. Finish that migration first.")
    source = PromptLibraryStore(root)
    manifest = source.read_manifest()
    state = CommaAtomicMigrationControl(root).status()
    if (
        manifest.schema_version != 2
        or manifest.comma_atomic_version != 1
        or manifest.comma_atomic_migration_required
        or not (state.comma_atomic_ready and state.atomic_enforcement_active and state.data_validated)
    ):
        raise ConversionError("The external library has not finalized the comma-atomic migration.")
    documents, diagnostics = source.scan_combinations()
    if diagnostics:
        findings = ", ".join(f"{item.path} ({item.code})" for item in diagnostics)
        raise ConversionError(f"Invalid combination sources: {findings}.")
    if not documents:
        raise ConversionError("No combinations found in the configured library.")

    recipes = []
    hashes = {}
    for document in documents:
        combination = document.model
        recipe = PromptDraft(
            kind="draft",
            id=f"combination-{combination.id}",
            title=combination.name_zh,
            revision=combination.revision,
            archived=combination.archived,
            positive=combination.positive,
            negative=combination.negative,
            positive_prompt=render_recipe_lane(combination.positive),
            negative_prompt=render_recipe_lane(combination.negative),
            legacy_source=LegacyCombinationSource(
                kind="combination",
                id=combination.id,
                legacy_template=combination.legacy_template,
                positive_prompt_snapshot=combination.positive_prompt_snapshot,
                negative_prompt_snapshot=combination.negative_prompt_snapshot,
                description_zh=combination.description_zh,
                aliases=combination.aliases,
                keywords=combination.keywords,
                order=combination.order,
            ),
            next_action="Only the prompts were saved. Choose a workflow and bind resources and generation settings.",
        )
        recipes.append(recipe)
        hashes[combination.id] = document.etag
    return recipes, hashes


def inventory_note(agent: Path, checkout: Path, note_path: str | None) -> dict | None:
    if not note_path:
        return None
    relative = PurePosixPath(note_path)
    if (
        relative.parts[:2] != ("style_presets", "human")
        or len(relative.parts) < 3
        or ".." in relative.parts
        or PureWindowsPath(note_path).drive
        or "\\" in note_path
    ):
        raise ConversionError("A preset note path is outside style_presets/human.")
    sources = (agent.parent.parent, checkout)
    raw_notes = [
        PromptLibraryStore(root)._stable_snapshot(root.joinpath(*relative.parts))[0]
        for root in sources
    ]
    if any(not note.decode("utf-8").strip() for note in raw_notes):
        raise ConversionError(f"Empty human note: {relative.name}.")
    if normalize_eol(raw_notes[0]) != normalize_eol(raw_notes[1]):
        raise ConversionError(f"The deployed and checkout versions differ for note {relative.name}.")
    return {
        "path": relative.as_posix(),
        "source_sha256": sha256_bytes(raw_notes[0]),
        "checkout_sha256": sha256_bytes(raw_notes[1]),
    }


def normalize_eol(value: bytes) -> bytes:
    return value.replace(b"\r\n", b"\n")


def graphs_in(directory: Path) -> dict[str, Path]:
    try:
        require_directory(directory)
    except FileNotFoundError:
        return {}
    graphs = {}
    for path in sorted(directory.iterdir()):
        if path.name.endswith(".api.json"):
            key = path.name.removesuffix(".api.json")
            if key != "__base__" and not is_valid_preset_id(key):
                raise ConversionError(f"Invalid graph profile: {path.name}.")
            graphs[key] = path
    return graphs


def graph_inventory(agent: Path, checkout_agent: Path, preset_id: str, profiles: list[str]) -> dict:
    source = graphs_in(agent / "workflows" / preset_id)
    checked_in = graphs_in(checkout_agent / "workflows" / preset_id)
    if source.keys() != checked_in.keys():
        raise ConversionError(f"Deployed and checkout sidecars differ for preset {preset_id}.")
    unexpected = set(source) - {"__base__", *profiles}
    if unexpected:
        raise ConversionError(f"Graph profile is no longer declared for preset {preset_id}.")

    source_store = PromptLibraryStore(agent)
    checkout_store = PromptLibraryStore(checkout_agent)
    evidence = {}
    for profile, path in source.items():
        left = source_store._stable_snapshot(path)[0]
        right = checkout_store._stable_snapshot(checked_in[profile])[0]
        if normalize_eol(left) != normalize_eol(right):
            raise ConversionError(f"Deployed and checkout graph content differs for {preset_id}/{profile}.")
        try:
            validate_workflow_graph(json.loads(left))
        except ValueError:
            raise ConversionError(f"Invalid saved workflow for {preset_id}/{profile}.") from None
        evidence[profile] = {
            "source_sha256": sha256_bytes(left),
            "checkout_sha256": sha256_bytes(right),
        }
    return evidence


def read_presets(agent: Path) -> tuple[list[MigratedPreset], dict]:
    checkout_agent = REPO_ROOT / "style_presets" / "agent"
    for path in (agent, agent / "presets", agent / "workflows", checkout_agent / "workflows"):
        require_directory(path)
    store = PromptLibraryStore(agent)
    index = store.read_document(agent / "index.json", JsonObject).model.root.get("presets")
    if not isinstance(index, list) or any(
        not isinstance(item, dict) or not isinstance(item.get("id"), str) for item in index
    ):
        raise ConversionError("Invalid preset index.")
    indexed_ids = [item["id"] for item in index]
    if len(indexed_ids) != len(set(indexed_ids)):
        raise ConversionError("Duplicate source IDs in the preset index.")

    recipes = []
    evidence = {}
    for path in sorted((agent / "presets").iterdir()):
        if path.suffix.casefold() != ".json":
            continue
        document = store.read_document(path, JsonObject)
        raw = document.model.root
        preset = _parse_preset(raw)
        if not is_valid_preset_id(preset.id) or path.name != f"{preset.id}.json":
            raise ConversionError(f"Preset ID does not match its filename: {path.name}.")
        note = inventory_note(agent, REPO_ROOT, preset.note_path)
        sidecars = graph_inventory(agent, checkout_agent, preset.id, preset.profile_names)
        recipes.append(MigratedPreset(
            kind="preset",
            id=f"preset-{preset.id}",
            title=preset.name,
            revision=raw.get("revision", 1),
            archived=raw.get("archived", False),
            legacy_source=LegacyPresetSource(kind="preset", id=preset.id),
            preset=raw,
            next_action=(
                "Legacy settings use filenames. Bind resource IDs and confirm the workflow and its "
                "fixed components to create an image recipe."
            ),
        ))
        evidence[preset.id] = {
            "source_sha256": document.etag,
            "listed_in_legacy_index": preset.id in indexed_ids,
            "profiles": preset.profile_names,
            "graphs": sidecars,
            "note": note,
        }
    if not recipes:
        raise ConversionError("No source preset details found.")
    if set(indexed_ids) - set(evidence):
        raise ConversionError("The legacy index contains an ID with no corresponding preset detail.")
    return recipes, evidence


def plan_documents(recipes: list[PromptDraft | MigratedPreset]) -> dict[str, bytes]:
    files = {}
    normalized_ids = set()
    for recipe in recipes:
        key = RecipeStore._key(recipe.id)
        if key in normalized_ids:
            raise ConversionError(f"Duplicate normalized recipe ID: {recipe.id}.")
        normalized_ids.add(key)
        document = RecipeFile(recipe).model_dump(mode="json")
        payload = (
            json.dumps(document, ensure_ascii=False, indent=2, sort_keys=False) + "\n"
        ).encode("utf-8")
        RecipeFile.model_validate_json(payload)
        files[recipe.id] = payload
    return files


def publish_document(path: Path, data: bytes) -> None:
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=".recipe-", suffix=".tmp", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(data)
            temporary.flush()
            os.fsync(temporary.fileno())
        # Windows rename refuses existing targets and works on exFAT. On POSIX a
        # hard link gives the same atomic, no-clobber publication semantics.
        if os.name == "nt":
            temporary_path.rename(path)
        else:
            os.link(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def write_documents(store: RecipeStore, files: dict[str, bytes]) -> None:
    def require_empty_destination() -> None:
        if store._files():
            raise ConversionError("The recipe destination already contains JSON documents.")

    written = []
    with store._storage() as storage:
        require_empty_destination()
        with store._locked(storage):
            require_empty_destination()
            for recipe_id, payload in files.items():
                try:
                    publish_document(store.root / f"{recipe_id}.json", payload)
                except OSError as error:
                    ids = ", ".join(written) or "none"
                    raise ConversionError(
                        f"I/O failed while publishing {recipe_id} (errno {error.errno}). "
                        f"Earlier published IDs: {ids}. Review the checkout before retrying."
                    ) from None
                written.append(recipe_id)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert the inventoried legacy sources while the Backend and other writers are stopped."
    )
    parser.add_argument("--library-root", type=Path, required=True)
    parser.add_argument("--preset-agent-root", type=Path, required=True)
    args = parser.parse_args()

    try:
        confirm_checkout()
        drafts, combinations = read_combinations(args.library_root.expanduser().absolute())
        migrated, presets = read_presets(args.preset_agent_root.expanduser().absolute())
        files = plan_documents([*drafts, *migrated])
        destination = REPO_ROOT / "prompt_library" / "recipes"
        write_documents(RecipeStore(destination), files)
    except (ConversionError, RecipeError) as error:
        parser.exit(2, f"Conversion refused: {error}\n")
    except DocumentIssue as error:
        parser.exit(2, f"Conversion refused: invalid or unreadable source {error.path} ({error.code}).\n")
    except (PromptLibraryError, ValueError, TypeError, OSError) as error:
        parser.exit(2, f"Conversion refused: check the inventoried sources and checkout ({type(error).__name__}).\n")

    report = {
        "combinations": combinations,
        "presets": presets,
        "written": {recipe_id: sha256_bytes(data) for recipe_id, data in files.items()},
    }
    sys.stdout.buffer.write((json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
