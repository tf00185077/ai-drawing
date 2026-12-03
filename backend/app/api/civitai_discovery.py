"""Public metadata GETs have no database, queue or filesystem dependency."""
from typing import Annotated
from fastapi import APIRouter, HTTPException, Request, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import ValidationError

from app.schemas.civitai_discovery import SearchQuery, InspectQuery, SearchResult, InspectResult
from app.services import civitai_discovery as discovery
from app.services.civitai_provider import CivitaiProviderError

class DiscoveryRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()
        async def handler(request):
            try:
                return await original(request)
            except RequestValidationError:
                return JSONResponse(status_code=422, content={'detail': discovery.error('civitai_invalid_selector').to_dict()})
        return handler


router = APIRouter(prefix='/api/civitai', tags=['civitai-discovery'], route_class=DiscoveryRoute)


def read(request, query, action):
    try:
        # Reject duplicates rather than silently accepting the final selector.
        if len(request.query_params) != len(request.query_params.multi_items()):
            raise discovery.error('civitai_invalid_selector')
        return action(query)
    except ValidationError:
        exc = discovery.error('civitai_malformed_response')
        raise HTTPException(status_code=503, detail=exc.to_dict()) from None
    except CivitaiProviderError as exc:
        status = {'civitai_not_found':404, 'civitai_restricted':403, 'civitai_safety_unknown':403,
            'civitai_rate_limited':429, 'civitai_timeout':504, 'civitai_invalid_selector':422}.get(exc.code, 503)
        raise HTTPException(status_code=status, detail=exc.to_dict()) from None


@router.get('/search', response_model=SearchResult)
def search(request: Request, query: Annotated[SearchQuery, Query()]):
    return read(request, query, discovery.search)


@router.get('/inspect', response_model=InspectResult)
def inspect(request: Request, query: Annotated[InspectQuery, Query()]):
    return read(request, query, discovery.inspect)
