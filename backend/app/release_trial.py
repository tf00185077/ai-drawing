"""Read carried-forward documents and the copied SQLite queues using this release."""

from sqlalchemy import select

from app.api import publishing
from app.api.prompt_recipes import get_recipe_store
from app.api.series import SelectedEntry
from app.api.series_discord import DiscordInput
from app.core import workflow, workflow_manifest
from app.db import database
from app.db.models import PublishAttempt, PublishBatch, PublishSettings, PublishUpload
from app.db.retouch import RetouchJob, RetouchState
from app.services.retouch_controls import normalize
from app.db.series import DiscordSeries, SeriesAttempt, SeriesItem, SeriesRun
from app.schemas.prompt_recipes import ImageRecipe, RecipeJobSource
from app.services import publishing as pub


def _graph(value):
    return isinstance(value, dict) and bool(value) and all(
        isinstance(node, dict) and isinstance(node.get("class_type"), str)
        and node["class_type"] and isinstance(node.get("inputs"), dict)
        for node in value.values()
    )


def readable() -> bool:
    """Run once after the trial's schema setup. Never resolve or submit a job."""
    get_recipe_store().list()
    folder = workflow.WORKFLOWS_DIR
    if any(not item.valid for item in workflow_manifest.load_manifests(folder)):
        return False
    graphs = [item for item in folder.glob("*.json") if not item.name.endswith(".meta.json")]
    if not graphs or not all(_graph(workflow.load_template(path.name)) for path in graphs):
        return False
    with database.SessionLocal() as db:
        # Use the actual stored document readers. Do not visit a handler that
        # verifies originals, initializes settings, expires a claim or writes.
        for run in db.scalars(select(SeriesRun).execution_options(yield_per=100)):
            ImageRecipe.model_validate(run.recipe)
            if not _graph(run.binding["workflow"]):
                return False
        for item in db.scalars(select(SeriesItem).execution_options(yield_per=100)):
            if item.status not in {"pending", "completed", "failed", "needs_review"}:
                return False
            SelectedEntry.model_validate(item.entry)
            if not 0 <= int(item.seed) < 2**64:
                return False
        for attempt in db.scalars(select(SeriesAttempt).execution_options(yield_per=100)):
            if attempt.source is not None:
                RecipeJobSource.model_validate(attempt.source)
            if attempt.workflow is not None and not _graph(attempt.workflow):
                return False
        for origin, subject in db.execute(
            select(DiscordSeries, SeriesRun.subject).join(SeriesRun).where(DiscordSeries.notified.is_(False))
        ):
            DiscordInput.model_validate(dict(origin.settings, subject=subject))

        settings = db.get(PublishSettings, 1)
        for document in db.scalars(select(RetouchState).execution_options(yield_per=100)):
            if not isinstance(document.value, dict) or document.revision < 1:
                return False
            if document.key.startswith(("draft:", "preset:", "preset-v:")):
                normalize(document.value["settings"])
        for job in db.scalars(select(RetouchJob).execution_options(yield_per=100)):
            if job.status not in {"queued", "completed", "failed", "paused", "uncertain",
                                  "superseded", "canceled", "running", "submitted", "sending", "recording"}:
                return False
            normalize(job.settings)
            if job.status == "completed" and not (job.output_hash and job.width and job.height):
                return False
        for batch in db.scalars(select(PublishBatch)):
            if not settings or batch.status not in {pub.DRAFT, pub.READY, pub.FAILED, pub.NEEDS_CHECK, pub.PUBLISHED}:
                return False
            publishing._batch_out(db, batch, settings)
        for record in db.scalars(select(PublishAttempt).execution_options(yield_per=100)):
            if record.batch_id is not None and record.finished_at is None:
                return False
            publishing._attempt_out(db, record)
        for upload in db.scalars(select(PublishUpload).execution_options(yield_per=100)):
            manifest = upload.manifest
            count = len(manifest["files"])
            if not count or any(len(manifest[key]) != count for key in ("names", "hashes", "image_ids")):
                return False
            delivery = ("source_names", "source_hashes", "selections")
            if any(key in manifest for key in delivery) and any(
                    len(manifest.get(key, [])) != count for key in delivery):
                return False
    return True
