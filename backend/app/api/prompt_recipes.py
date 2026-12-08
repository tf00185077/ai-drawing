"""Recipe documents and frozen draft composition."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute

from app import config
from app.core.prompt_library_store import StoredDocument
from app.schemas.prompt_recipes import (
    DraftComposeRequest,
    DraftComposition,
    PromptDraft,
    RecipeDocument,
    RecipeId,
    RecipeList,
    RecipeUpdate,
)
from app.services.prompt_recipes import RecipeError, RecipeStore, compose_draft


_STRONG_ETAG = re.compile(r'"([0-9a-f]{64})"')


def recipe_http_error(error: RecipeError) -> HTTPException:
    return HTTPException(status_code=error.status, detail=error.detail)


class RecipeRoute(APIRoute):
    def get_route_handler(self) -> Callable:
        handler = super().get_route_handler()

        async def route_handler(request: Request) -> Response:
            try:
                return await handler(request)
            except RecipeError as error:
                raise recipe_http_error(error) from None
            except RequestValidationError:
                raise recipe_http_error(RecipeError("recipe_invalid")) from None

        return route_handler


router = APIRouter(prefix="/api/recipes", tags=["Recipes"], route_class=RecipeRoute)


def get_recipe_store() -> RecipeStore:
    return RecipeStore(config._PROJECT_ROOT / "prompt_library" / "recipes")


RecipeRepository = Annotated[RecipeStore, Depends(get_recipe_store)]


def _with_etag(response: Response, stored: StoredDocument[RecipeDocument]) -> RecipeDocument:
    response.headers["ETag"] = f'"{stored.etag}"'
    return stored.model


@router.get("", response_model=RecipeList)
def list_recipes(store: RecipeRepository) -> RecipeList:
    return RecipeList(items=store.list())


@router.get("/{recipe_id}", response_model=RecipeDocument)
def read_recipe(recipe_id: RecipeId, response: Response, store: RecipeRepository) -> RecipeDocument:
    return _with_etag(response, store.read(recipe_id))


@router.post("", response_model=RecipeDocument, status_code=201)
def create_recipe(document: RecipeDocument, response: Response, store: RecipeRepository) -> RecipeDocument:
    if not isinstance(document, PromptDraft):
        raise RecipeError("recipe_kind_unsupported")
    return _with_etag(response, store.create(document))


@router.put("/{recipe_id}", response_model=RecipeDocument)
def update_recipe(
    recipe_id: RecipeId,
    body: RecipeUpdate,
    response: Response,
    store: RecipeRepository,
    if_match: Annotated[list[str] | None, Header()] = None,
) -> RecipeDocument:
    match = _STRONG_ETAG.fullmatch(if_match[0]) if if_match and len(if_match) == 1 else None
    if match is None:
        raise RecipeError("recipe_revision_conflict")
    return _with_etag(response, store.update(recipe_id, body.document, body.expected_revision, match[1]))


@router.post("/{recipe_id}/compose", response_model=DraftComposition)
def compose_recipe(
    recipe_id: RecipeId, store: RecipeRepository, body: DraftComposeRequest | None = None
) -> DraftComposition:
    document = store.read(recipe_id).model
    if not isinstance(document, PromptDraft):
        raise RecipeError("recipe_kind_unsupported")
    return compose_draft(document, body.variables if body else {})
