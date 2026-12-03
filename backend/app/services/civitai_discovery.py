"""Read-only public metadata, under one existing provider operation per intent."""
import math
import re
from urllib.parse import urlencode, urlsplit

from app.schemas.civitai_discovery import (DiscoveryMetrics, VersionSafety, VersionSummary,
    SearchItem, SearchResult, DiscoveryFile, InspectResult, SearchQuery, InspectQuery)
from app.schemas.resources import LicenseSnapshot, PublicDiagnostic
from app.services.civitai_provider import ProviderOperation, CivitaiProviderError
from app.services.civitai_download_policy import selected_size
from app.services.civitai_acquisition import redact_secrets
from app.services.resource_records import (provider_snapshot, safe_evidence, workflow_family, SHA256)
from app.services.resource_public_metadata import (public_name, public_license, LICENSE_FIELDS)


ERRORS = {
    'civitai_invalid_selector': ('Invalid Civitai discovery selector', 'Use the documented text/type/base selectors or a positive explicit version_id.'),
    'civitai_not_found': ('Civitai metadata was not found', 'Search again or check the exact version ID.'),
    'civitai_restricted': ('Civitai selection is restricted', 'Choose an accessible version; explicit include_nsfw permits mature metadata only, never provider restrictions.'),
    'civitai_safety_unknown': ('Selected version safety is unknown', 'Choose a rated safe version or explicitly set include_nsfw=true to inspect unknown metadata.'),
    'civitai_rate_limited': ('Civitai metadata is rate limited', 'Wait before retrying this read; no download has started.'),
    'civitai_unavailable': ('Civitai metadata is unavailable', 'Check provider availability and retry this read later.'),
    'civitai_malformed_response': ('Civitai metadata response is malformed', 'Retry this read later or choose another version; no download has started.'),
    'civitai_timeout': ('Civitai metadata deadline reached', 'Retry this read later; no download has started.'),
}


def error(code):
    return CivitaiProviderError(code, *ERRORS[code])


class DiscoveryOperation(ProviderOperation):
    """Retain the shared transport, narrowing every redirect to metadata GETs."""
    def _check_url(self, url):
        origin = super()._check_url(url)
        parsed = urlsplit(url)
        if (parsed.hostname not in {'civitai.com', 'www.civitai.com'}
                or not re.fullmatch(r'/api/v1/(?:models(?:/[1-9][0-9]*)?|model-versions/[1-9][0-9]*)', parsed.path)):
            raise CivitaiProviderError('civitai_redirect_blocked', 'Civitai metadata redirect is blocked',
                'Use public model metadata routes only.')
        return origin


def positive(value):
    return value if type(value) is int and value > 0 else None


def mask(value):
    return value if type(value) is int and 0 <= value <= 63 else None


def name(value):
    return public_name(safe_evidence(value)) if isinstance(value, str) else None


def clean(operation, value):
    # The operation holds a credential snapshot, even if the key file rotates
    # during the request. Preserve opaque non-URL text; no credential recognizer.
    authorization = operation.authorization or ''
    secrets = tuple(v for v in (authorization, authorization.split(' ', 1)[-1]) if v)
    return safe_evidence(redact_secrets(value, secrets=secrets, redact_query=False))


def license_snapshot(model):
    snapshot = public_license(LicenseSnapshot(values={k:model[k] for k in LICENSE_FIELDS if k in model}), [])
    # The accepted enum contains five permissions; expose each at most once.
    snapshot.values = {k:list(dict.fromkeys(v)) if isinstance(v, list) else v for k,v in snapshot.values.items()}
    return snapshot


def metrics(raw, scope):
    raw = raw if isinstance(raw, dict) else {}
    count = lambda v: v if type(v) is int and v >= 0 else None
    rating = raw.get('rating')
    if type(rating) not in {int, float} or not 0 <= rating <= 5 or not math.isfinite(rating):
        rating = None
    return DiscoveryMetrics(scope=scope, download_count=count(raw.get('downloadCount')),
        rating=rating, rating_count=count(raw.get('ratingCount')))


def restricted(record):
    # Missing public fields are unknown, but explicit provider restrictions win.
    return (record.get('mode') not in (None, '')
        or record.get('status') not in (None, 'Published')
        or record.get('availability') not in (None, 'Public')
        or bool((mask(record.get('nsfwLevel')) or 0) & 32))


def safety(version, model):
    level = mask(version.get('nsfwLevel'))
    embedded = version.get('model') if isinstance(version.get('model'), dict) else {}
    if restricted(version) or restricted(model) or restricted(embedded): state = 'restricted'
    elif model.get('nsfw') is True or embedded.get('nsfw') is True or (level is not None and level & 28): state = 'mature'
    elif level in (1, 2, 3): state = 'safe'
    else: state = 'unknown'
    return VersionSafety(state=state, nsfw_level=level, inspect_required=state == 'unknown')


def fetch(operation, path, params=None):
    url = 'https://civitai.com/api/v1/'+path
    if params: url += '?'+urlencode(params)
    try:
        status, payload = operation.get_json(url)
    except RecursionError:
        raise error('civitai_malformed_response') from None
    except CivitaiProviderError as exc:
        if exc.code == 'civitai_timeout': raise error('civitai_timeout') from None
        if exc.code in {'civitai_network_error', 'civitai_redirect_blocked'}:
            raise error('civitai_unavailable') from None
        raise
    codes = {404: 'civitai_not_found', 401: 'civitai_restricted', 403: 'civitai_restricted', 429: 'civitai_rate_limited'}
    if not 200 <= status < 300: raise error(codes.get(status, 'civitai_unavailable'))
    if not isinstance(payload, dict): raise error('civitai_malformed_response')
    return payload


def files(version):
    raw = version.get('files')
    if not isinstance(raw, list): return [], False
    return [v for v in raw[:20] if isinstance(v, dict)], len(raw) > 20


def summary(version, model):
    if not positive(version.get('id')): raise error('civitai_malformed_response')
    candidates, _ = files(version)
    # This is a size hint for a primary/first public file, never an acquire policy.
    first = next((v for v in candidates if v.get('primary') is True), candidates[0] if candidates else {})
    base = name(version.get('baseModel'))
    family = workflow_family(base)
    return VersionSummary(version_id=version['id'], name=name(version.get('name')),
        base_model=base, model_family=family, workflow_support='supported' if family else 'unsupported',
        metrics=metrics(version.get('stats'), 'version'), file_size_bytes=selected_size(first), safety=safety(version, model))


def search(query: SearchQuery):
    params = {'limit': query.limit, 'nsfw': str(query.include_nsfw).lower()}
    for source, target in [('query','query'), ('base_model','baseModels'), ('cursor','cursor')]:
        value = getattr(query, source)
        if value is not None: params[target] = value
    if query.resource_type: params['types'] = {'checkpoint':'Checkpoint', 'lora':'LORA'}[query.resource_type]
    with DiscoveryOperation('metadata') as operation:
        page = fetch(operation, 'models', params)
        raw = page.get('items'); metadata = page.get('metadata', {})
        if not isinstance(raw, list) or not isinstance(metadata, dict): raise error('civitai_malformed_response')
        cursor = metadata.get('nextCursor')
        if cursor is not None and (not isinstance(cursor, str) or len(cursor) > 512): raise error('civitai_malformed_response')
        # Opaque cursors still cannot be an actual held key or a signed locator.
        if cursor is not None and clean(operation, cursor) != cursor:
            raise error('civitai_malformed_response')
        items = []
        for model in raw[:query.limit]:
            if not isinstance(model, dict) or not positive(model.get('id')): raise error('civitai_malformed_response')
            model = clean(operation, model)
            if restricted(model) or (model.get('nsfw') is True and not query.include_nsfw): continue
            versions = model.get('modelVersions')
            if not isinstance(versions, list): raise error('civitai_malformed_response')
            summaries = []
            for version in versions[:10]:
                if not isinstance(version, dict): raise error('civitai_malformed_response')
                v = summary(version, model)
                if v.safety.state == 'restricted' or (v.safety.state == 'mature' and not query.include_nsfw): continue
                summaries.append(v)
            if not summaries: continue
            license = license_snapshot(model)
            items.append(SearchItem(model_id=model['id'], name=name(model.get('name')), resource_type=name(model.get('type')),
                nsfw=model.get('nsfw') if type(model.get('nsfw')) is bool else None, nsfw_level=mask(model.get('nsfwLevel')),
                metrics=metrics(model.get('stats'), 'model'), license=license, versions=summaries, versions_truncated=len(versions)>10))
        operation.remaining()
        return SearchResult(items=items, next_cursor=cursor, items_truncated=len(raw)>query.limit)


def inspect(query: InspectQuery):
    with DiscoveryOperation('metadata') as operation:
        version = fetch(operation, f'model-versions/{query.version_id}')
        if version.get('id') != query.version_id or not positive(version.get('id')) or not positive(version.get('modelId')):
            raise error('civitai_malformed_response')
        model = fetch(operation, f'models/{version["modelId"]}')
        if not positive(model.get('id')) or model['id'] != version['modelId']: raise error('civitai_malformed_response')
        selected_safety = safety(version, model)
        if selected_safety.state == 'restricted' or (selected_safety.state == 'mature' and not query.include_nsfw):
            raise error('civitai_restricted')
        if selected_safety.state == 'unknown' and not query.include_nsfw: raise error('civitai_safety_unknown')
        version, model = clean(operation, version), clean(operation, model)
        candidates, truncated = files(version)
        # Use the accepted parser without carrying images, descriptions or transport
        # data into its internal source evidence. No file is selected for download.
        keys = {'sampler','scheduler','steps','cfg','cfgScale','width','height','clip_skip','clipSkip'}
        def params(raw): return {k:raw[k] for k in keys if k in raw} if isinstance(raw, dict) else raw
        bounded_version = {k:version[k] for k in ('baseModel','trainedWords') if k in version}
        if isinstance(bounded_version.get('trainedWords'), list): bounded_version['trainedWords'] = bounded_version['trainedWords'][:32]
        bounded_version['meta'] = params(version.get('meta'))
        # Top-level recommendations belong to the version only. Each file exposes
        # its separately parsed recommendations; inspection selects no acquire file.
        snapshot = provider_snapshot(bounded_version, model, {})
        public_files = []
        # The version itself has no file-size field; only file parsing may report
        # a missing size when public files exist.
        errors = [d for d in snapshot.diagnostics if d.field != 'declared_size_bytes' or not candidates]
        for file in candidates:
            bounded_file = {k:file[k] for k in ('size','sizeKB') if k in file}
            bounded_file['metadata'] = params(file.get('metadata'))
            file_snapshot = provider_snapshot(bounded_version, model, bounded_file)
            errors.extend(file_snapshot.diagnostics)
            hashes = file.get('hashes')
            sha = hashes.get('SHA256') if isinstance(hashes, dict) else None
            sha = sha.strip().lower() if isinstance(sha, str) and SHA256.fullmatch(sha.strip()) else None
            if sha is None: errors.append(PublicDiagnostic(code='missing_or_invalid_sha256', field='sha256'))
            meta = file.get('metadata') if isinstance(file.get('metadata'), dict) else {}
            public_files.append(DiscoveryFile(file_id=positive(file.get('id')), name=name(file.get('name')),
                format=name(meta.get('format')), size_bytes=file_snapshot.declared_size_bytes, sha256=sha,
                primary=file.get('primary') if type(file.get('primary')) is bool else None,
                recommended_parameters=file_snapshot.recommended_parameters))
        base = name(snapshot.base_model); family = workflow_family(base)
        if family is None: errors.append(PublicDiagnostic(code='no_matching_workflow', field='model_family'))
        diagnostics = list({(v.code,v.field):v for v in errors}.values())[:64]
        operation.remaining()
        return InspectResult(model_id=model['id'], version_id=version['id'], model_name=name(model.get('name')),
            name=name(version.get('name')), resource_type=name(model.get('type')),
            source_url=f'https://civitai.com/models/{model["id"]}?modelVersionId={version["id"]}',
            base_model=base, model_family=family, workflow_support='supported' if family else 'unsupported',
            availability=version.get('availability') if version.get('availability') in {'Public','EarlyAccess','Private','Archived','Unavailable'} else 'unknown',
            nsfw=model.get('nsfw') if type(model.get('nsfw')) is bool else None, nsfw_level=mask(model.get('nsfwLevel')),
            safety=selected_safety, metrics=metrics(version.get('stats'), 'version'), files=public_files,
            files_truncated=truncated, trigger_words=snapshot.trigger_words, recommended_parameters=snapshot.recommended_parameters,
            license=license_snapshot(model), diagnostics=diagnostics)
