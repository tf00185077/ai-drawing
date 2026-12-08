"""Discovery through registered MCP, real HTTP adapters/routes and provider transport.

Only external HTTP is synthetic. Removing filtering, identity checking, projection,
deadline sharing or read-only isolation must break these observable assertions.
"""
import asyncio
import json
import logging
from types import SimpleNamespace
from urllib.parse import quote

import httpx
import pytest
from sqlalchemy import event

from app.config import get_settings
from app.db import database
from mcp_server.config import get_mcp_settings
from mcp_server.server import mcp


def version(identity=21, **changes):
    return dict(id=identity, modelId=10, name='Release', baseModel='Illustrious',
        nsfwLevel=3, availability='Public', status='Published',
        trainedWords=['creator token=public text', 'draw'], meta={'steps': 27, 'cfgScale': 6.25},
        stats={'downloadCount': 12, 'thumbsUpCount': 9}, files=[dict(id=31,
            name='model.safetensors', sizeKB=1.5, hashes={'SHA256': 'A'*64}, primary=True,
            metadata={'format': 'SafeTensor'},
            downloadUrl='https://civitai.com/api/download/models/21?sig=RECEIVED_LOCATOR')],
        **changes)


@pytest.fixture
def discovery(client, monkeypatch, tmp_path):
    v = version()
    model = dict(id=10, name='Choice', type='Checkpoint', nsfw=False, nsfwLevel=31,
        stats={'downloadCount': 100, 'rating': 4.5, 'ratingCount': 2}, modelVersions=[v],
        allowNoCredit=True, allowCommercialUse=['Image'], allowDerivatives=False,
        allowDifferentLicense=False)
    b = SimpleNamespace(client=client, version=v, model=model, seen=[], sql=[],
        page={'items': [model], 'metadata': {'nextCursor': 'opaque|2',
            'nextPage': 'https://untrusted.invalid/not-a-metadata-endpoint'}}, handler=None)
    key = tmp_path/'key'; key.write_text('synthetic-held+/=key')
    monkeypatch.setenv('CIVITAI_API_KEY_FILE', str(key))
    monkeypatch.setenv('MCP_BACKEND_API_URL', 'http://backend.invalid')
    get_settings.cache_clear(); get_mcp_settings.cache_clear()
    original_sync, original_async = httpx.Client, httpx.AsyncClient
    class BackendClient(original_sync):
        def __init__(self, **kw): super().__init__(transport=client._transport, **kw)
    def handle(request):
        b.seen.append(request)
        assert request.method == 'GET'
        assert request.url.host in {'civitai.com', 'www.civitai.com', 'b2.civitai.com'}
        assert '/api/download/' not in request.url.path
        if b.handler is not None: return b.handler(request)
        payload = (b.page if request.url.path == '/api/v1/models' else
            b.version if '/model-versions/' in request.url.path else b.model)
        return httpx.Response(200, json=payload)
    class ProviderClient(original_async):
        def __init__(self, **kw): super().__init__(transport=httpx.MockTransport(handle), **kw)
    monkeypatch.setattr(httpx, 'Client', BackendClient)
    monkeypatch.setattr(httpx, 'AsyncClient', ProviderClient)
    def statement(conn, cursor, text, *args): b.sql.append(text)
    event.listen(database.engine, 'before_cursor_execute', statement)
    before = set(tmp_path.rglob('*'))
    yield b
    # These calls must never reach database reads/writes, model bodies or files.
    assert b.sql == []
    assert set(tmp_path.rglob('*')) == before
    event.remove(database.engine, 'before_cursor_execute', statement)
    get_settings.cache_clear(); get_mcp_settings.cache_clear()


def call(name, **arguments):
    blocks, value = asyncio.run(mcp.call_tool(name, arguments))
    assert json.loads(blocks[0].text) == value
    return value


def data(value):
    assert value['ok'], value
    return value['data']


def test_search_registered_selectors_cursor_metrics_and_aggregate_safety(discovery):
    b = discovery
    page = data(call('civitai_search', query='  ink  ', resource_type='checkpoint',
        base_model='Illustrious', limit=2))
    assert page['next_cursor'] == 'opaque|2'
    item = page['items'][0]
    assert item['model_id'] == 10 and item['nsfw_level'] == 31
    assert item['metrics'] == {'scope': 'model', 'download_count': 100, 'rating': 4.5, 'rating_count': 2}
    v = item['versions'][0]
    assert v['version_id'] == 21 and v['safety']['state'] == 'safe'
    assert v['base_model'] == 'Illustrious' and v['model_family'] == 'sdxl'
    assert v['file_size_bytes'] == 1536
    assert v['metrics'] == {'scope': 'version', 'download_count': 12, 'rating': None, 'rating_count': None}
    assert item['license']['values']['allowCommercialUse'] == ['Image']
    assert dict(b.seen[0].url.params) == {'query': 'ink', 'types': 'Checkpoint',
        'baseModels': 'Illustrious', 'limit': '2', 'nsfw': 'false'}
    data(call('civitai_search', query='ink', resource_type='lora', cursor=page['next_cursor']))
    assert dict(b.seen[1].url.params)['cursor'] == 'opaque|2'
    assert dict(b.seen[1].url.params)['types'] == 'LORA'
    assert len(b.seen) == 2


def test_trimmed_text_bounds_apply_before_length_validation(discovery):
    data(call('civitai_search', query=' '+('q'*200)+' ', base_model=' Illustrious '))
    assert discovery.seen[-1].url.params['query'] == 'q'*200
    assert discovery.seen[-1].url.params['baseModels'] == 'Illustrious'


@pytest.mark.parametrize('mask,state,default_count', [(1,'safe',1),(2,'safe',1),(3,'safe',1),
    (4,'mature',0),(31,'mature',0),(None,'unknown',1),(0,'unknown',1),
    ('3','unknown',1),(True,'unknown',1),(64,'unknown',1),(32,'restricted',0)])
def test_search_version_safety_and_explicit_opt_in(discovery, mask, state, default_count):
    discovery.version['nsfwLevel'] = mask
    values = data(call('civitai_search'))['items']
    assert len(values) == default_count
    if values:
        assert values[0]['versions'][0]['safety']['state'] == state
        assert values[0]['versions'][0]['safety']['inspect_required'] == (state == 'unknown')
    opted = data(call('civitai_search', include_nsfw=True))['items']
    assert len(opted) == (0 if state == 'restricted' else 1)
    assert discovery.seen[-1].url.params['nsfw'] == 'true'


@pytest.mark.parametrize('restriction', ['parent_mature','parent_mode','embedded_mode','unpublished','private','blocked'])
def test_inspect_restrictions_not_bypassed_by_opt_in(discovery, restriction):
    b = discovery
    if restriction == 'parent_mature': b.model['nsfw'] = True
    elif restriction == 'parent_mode': b.model['mode'] = 'TakenDown'
    elif restriction == 'embedded_mode': b.version['model'] = {'mode': 'Archived'}
    elif restriction == 'unpublished': b.version['status'] = 'Draft'
    elif restriction == 'private': b.version['availability'] = 'Private'
    else: b.version['nsfwLevel'] = 32
    for opt_in in (False, True):
        result = call('civitai_inspect', version_id=21, include_nsfw=opt_in)
        if restriction == 'parent_mature' and opt_in:
            assert data(result)['safety']['state'] == 'mature'
        else:
            assert result['ok'] is False and result['error']['code'] == 'civitai_restricted'


@pytest.mark.parametrize('mask', [None, 0, '3', True, -1, 64])
def test_inspect_unknown_safety_requires_explicit_opt_in(discovery, mask):
    discovery.version['nsfwLevel'] = mask
    result = call('civitai_inspect', version_id=21)
    assert not result['ok'] and result['error']['code'] == 'civitai_safety_unknown'
    assert data(call('civitai_inspect', version_id=21, include_nsfw=True))['safety']['state'] == 'unknown'


def test_inspect_exact_identity_shared_metadata_and_retained_acquire_resolution(discovery):
    b = discovery
    value = data(call('civitai_inspect', version_id=21))
    assert value['source_url'] == 'https://civitai.com/models/10?modelVersionId=21'
    assert value['version_id'] == 21 and value['model_id'] == 10
    assert value['trigger_words'] == ['creator token=public text', 'draw']
    assert value['recommended_parameters'] == {'steps': {'value': 27, 'source_field': 'version.meta.steps'},
        'cfg': {'value': 6.25, 'source_field': 'version.meta.cfgScale'}}
    assert value['files'][0] == {'file_id': 31, 'name': 'model.safetensors', 'format': 'SafeTensor',
        'size_bytes': 1536, 'sha256': 'a'*64, 'primary': True,
        'recommended_parameters': value['recommended_parameters']}
    assert value['availability'] == 'Public' and value['workflow_support'] == 'supported'
    from app.services.civitai_resource_acquire import resolve_version_metadata
    resolved = resolve_version_metadata(value['source_url'])
    assert resolved['version']['id'] == 21 and resolved['model']['id'] == 10
    assert [r.url.path for r in b.seen] == ['/api/v1/model-versions/21', '/api/v1/models/10']*2


def test_unknown_metadata_is_not_inferred_from_images_or_fractional_bytes(discovery):
    v = discovery.version
    v.update(baseModel='Flux.1 D', meta=None, trainedWords=None, images=[{'meta': {'steps': 42}}])
    v['files'][0].update(sizeKB=1.001, hashes={'SHA256': 'invalid'})
    value = data(call('civitai_inspect', version_id=21))
    assert value['model_family'] is None and value['workflow_support'] == 'unsupported'
    assert value['recommended_parameters'] == {} and value['trigger_words'] == []
    assert value['files'][0]['size_bytes'] is None and value['files'][0]['sha256'] is None
    assert {'code': 'no_matching_workflow', 'field': 'model_family'} in value['diagnostics']
    assert {'code': 'invalid_declared_size', 'field': 'declared_size_bytes'} in value['diagnostics']


def test_file_recommendations_do_not_choose_a_file_or_override_version_metadata(discovery):
    first = discovery.version['files'][0]
    first['metadata'].update(sampler='euler', steps=30)
    discovery.version['files'].append(dict(first, id=32, metadata={'sampler': 'dpmpp_2m'}))
    value = data(call('civitai_inspect', version_id=21))
    assert value['recommended_parameters']['steps']['value'] == 27
    assert 'sampler' not in value['recommended_parameters']
    assert 'steps' not in value['files'][0]['recommended_parameters']  # explicit conflict
    assert value['files'][0]['recommended_parameters']['sampler']['value'] == 'euler'
    assert value['files'][1]['recommended_parameters']['sampler']['value'] == 'dpmpp_2m'


def test_backend_openapi_exposes_discovery_selectors(discovery):
    schema = discovery.client.get('/openapi.json').json()
    params = schema['paths']['/api/civitai/search']['get']['parameters']
    assert {p['name'] for p in params} == {'query','resource_type','base_model','limit','cursor','include_nsfw'}
    assert schema['paths']['/api/civitai/inspect']['get']['parameters'][0]['name'] == 'version_id'


@pytest.mark.parametrize('change', ['version_id','model_id','parent_id'])
def test_inspect_rejects_mismatched_provider_identity(discovery, change):
    if change == 'version_id': discovery.version['id'] = 22
    elif change == 'model_id': discovery.version['modelId'] = False
    else: discovery.model['id'] = 11
    result = call('civitai_inspect', version_id=21)
    assert not result['ok'] and result['error']['code'] == 'civitai_malformed_response'


@pytest.mark.parametrize('arguments', [dict(query='  '),dict(query='a'*201),dict(base_model=''),
    dict(limit=0),dict(limit=101),dict(limit=True),dict(resource_type='vae'),dict(cursor='c'*513),
    dict(include_nsfw='yes')])
def test_invalid_selectors_stop_before_provider(discovery, arguments):
    result = call('civitai_search', **arguments)
    assert not result['ok']
    assert result['error']['code'] in {'request_validation_failed', 'civitai_invalid_selector'}
    assert not discovery.seen


@pytest.mark.parametrize('path', ['/search?limit=0','/search?query=%20','/search?cursor='+('x'*513),
    '/search?resource_type=vae','/search?include_nsfw=yes','/inspect?version_id=0','/inspect?version_id=true',
    '/search?limit=1&limit=2','/search?url=https://untrusted.invalid'])
def test_direct_route_invalid_selectors_have_fixed_errors(discovery, path):
    response = discovery.client.get('/api/civitai'+path)
    assert response.status_code == 422
    assert response.json()['detail']['code'] == 'civitai_invalid_selector'
    assert not discovery.seen


@pytest.mark.parametrize('status,code', [(400,'civitai_unavailable'),(401,'civitai_restricted'),
    (403,'civitai_restricted'),(404,'civitai_not_found'),(429,'civitai_rate_limited'),(503,'civitai_unavailable')])
def test_provider_status_errors_are_stable_and_do_not_echo_bodies(discovery, status, code):
    discovery.handler = lambda request: httpx.Response(status, text='synthetic-held+/=key upstream body')
    result = call('civitai_inspect', version_id=21)
    assert not result['ok'] and result['error']['code'] == code
    assert result['error']['hint'] and 'upstream body' not in json.dumps(result)


def test_empty_filtered_page_retains_cursor_without_fetching_next_page(discovery):
    discovery.model['nsfw'] = True
    value = data(call('civitai_search'))
    assert value['items'] == [] and value['next_cursor'] == 'opaque|2'
    assert len(discovery.seen) == 1 and 'total' not in value


@pytest.mark.parametrize('payload', [[], {}, {'items': None}, {'items': [], 'metadata': {'nextCursor': 'x'*513}}])
def test_malformed_search_response_has_fixed_recovery_error(discovery, payload):
    discovery.page = payload
    result = call('civitai_search')
    assert not result['ok'] and result['error']['code'] == 'civitai_malformed_response'


def test_metadata_enrichment_shares_one_deadline(discovery, monkeypatch):
    from app.services import civitai_provider
    now = [100.0]
    monkeypatch.setattr(civitai_provider.time, 'monotonic', lambda: now[0])
    def handle(request):
        now[0] += 11
        return httpx.Response(200, json=discovery.version if '/model-versions/' in request.url.path else discovery.model)
    discovery.handler = handle
    result = call('civitai_inspect', version_id=21)
    assert not result['ok'] and result['error']['code'] == 'civitai_timeout'
    assert len(discovery.seen) == 2
    assert discovery.seen[1].extensions['timeout']['read'] <= 9


@pytest.mark.parametrize('failure', ['malformed_json','deep_json','wrong_shape','network','slow_body'])
def test_reachable_transport_failures_remain_bounded(discovery, monkeypatch, failure):
    import time
    from app.services.civitai_provider import ProviderOperation
    closed = []
    class Slow(httpx.AsyncByteStream):
        async def __aiter__(self):
            while True:
                await asyncio.sleep(0.01)
                yield b' '
        async def aclose(self): closed.append(True)
    original = ProviderOperation.__init__
    def initialize(self, *args, **kw):
        original(self, *args, **kw)
        self.deadline = time.monotonic()+0.06
    if failure == 'slow_body': monkeypatch.setattr(ProviderOperation, '__init__', initialize)
    def handle(request):
        if failure == 'network': raise httpx.ConnectError('private transport body', request=request)
        if failure == 'slow_body': return httpx.Response(200, stream=Slow())
        if failure == 'deep_json': return httpx.Response(200, text='['*1200+']'*1200)
        return httpx.Response(200, text='not json') if failure == 'malformed_json' else httpx.Response(200, json=[])
    discovery.handler = handle
    start = time.monotonic()
    result = call('civitai_inspect', version_id=21)
    assert time.monotonic()-start < 1
    expected = {'network':'civitai_unavailable', 'slow_body':'civitai_timeout'}.get(failure, 'civitai_malformed_response')
    assert not result['ok'] and result['error']['code'] == expected
    assert 'private transport body' not in json.dumps(result)
    if failure == 'slow_body': assert closed


def test_operation_held_key_stays_private_after_key_file_rotation(discovery):
    b = discovery
    original_key = 'synthetic-held+/=key'
    def handle(request):
        from pathlib import Path
        Path(get_settings().civitai_api_key_file).write_text('rotated-key')
        return httpx.Response(200, json=dict(b.version, trainedWords=[original_key])
            if '/model-versions/' in request.url.path else dict(b.model, name=original_key))
    b.handler = handle
    value = data(call('civitai_inspect', version_id=21))
    assert original_key not in json.dumps(value)


def test_opaque_cursor_is_not_treated_as_creator_auth_text(discovery):
    discovery.page['metadata']['nextCursor'] = 'opaque?token=public&next=2'
    value = data(call('civitai_search'))
    assert value['next_cursor'] == 'opaque?token=public&next=2'
    data(call('civitai_search', cursor=value['next_cursor']))
    assert discovery.seen[-1].url.params['cursor'] == value['next_cursor']


@pytest.mark.parametrize('target', ['https://civitai.com/api/download/models/21?sig=RECEIVED_SIGNED',
    'https://b2.civitai.com/file.safetensors?sig=RECEIVED_SIGNED', 'https://civitai.com/api/v1/images'])
def test_discovery_redirect_never_opens_non_metadata_endpoint(discovery, target):
    discovery.handler = lambda request: httpx.Response(307, headers={'location': target})
    result = call('civitai_inspect', version_id=21, include_nsfw=True)
    assert not result['ok'] and result['error']['code'] == 'civitai_unavailable'
    assert len(discovery.seen) == 1
    assert 'RECEIVED_SIGNED' not in json.dumps(result)


def test_allowed_metadata_redirect_drops_auth_and_cookies(discovery):
    def handle(request):
        if request.url.host == 'civitai.com' and '/model-versions/' in request.url.path:
            return httpx.Response(307, headers={'location':'https://www.civitai.com/api/v1/model-versions/21',
                'set-cookie':'received-cookie=value'})
        return httpx.Response(200, json=discovery.version if '/model-versions/' in request.url.path else discovery.model)
    discovery.handler = handle
    data(call('civitai_inspect', version_id=21))
    redirected = discovery.seen[1]
    assert redirected.url.host == 'www.civitai.com'
    assert 'authorization' not in redirected.headers and 'cookie' not in redirected.headers


def test_valid_file_metadata_does_not_claim_missing_size(discovery):
    value = data(call('civitai_inspect', version_id=21))
    assert not [d for d in value['diagnostics'] if d['code'] == 'missing_declared_size']


def test_received_locators_held_key_and_auth_headers_absent_from_output_and_logs(discovery, caplog):
    b = discovery
    key = 'synthetic-held+/=key'
    locator = "https://user:pass@b2.civitai.com/file?filename=O'Reilly&sig=RECEIVED_QUERY"
    b.model['name'] = key+' '+quote(key,safe='')+' '+locator
    b.version['trainedWords'] += [key,quote(key,safe=''),locator]
    b.version['meta']['Authorization'] = 'Bearer '+key
    caplog.set_level(logging.DEBUG, logger='httpx')
    caplog.set_level(logging.DEBUG, logger='httpcore.http11')
    original = b.version
    def handle(request):
        logging.getLogger('httpcore.http11').debug('headers %r',
            [(b'authorization',request.headers.get('authorization')), (b'set-cookie',b'RECEIVED_COOKIE')])
        return httpx.Response(200, json=original if '/model-versions/' in request.url.path else b.model,
            headers={'set-cookie': 'RECEIVED_COOKIE'})
    b.handler = handle
    result = data(call('civitai_inspect', version_id=21))
    text = json.dumps(result)+caplog.text
    for secret in (key,quote(key,safe=''),'RECEIVED_LOCATOR','RECEIVED_QUERY','RECEIVED_COOKIE','user:pass'):
        assert secret not in text
    assert result['source_url'] == 'https://civitai.com/models/10?modelVersionId=21'
    assert 'creator token=public text' in text
    assert all(r.headers.get('authorization') == 'Bearer '+key for r in b.seen)


def test_collections_are_bounded_and_truncation_is_explicit(discovery):
    b = discovery
    b.model['modelVersions'] = [dict(b.version, id=i) for i in range(1,16)]
    b.page['items'] = [dict(b.model, id=i) for i in range(1,121)]
    value = data(call('civitai_search', limit=100))
    assert len(value['items']) == 100 and value['items_truncated']
    assert len(value['items'][0]['versions']) == 10 and value['items'][0]['versions_truncated']
    b.version['files'] = [dict(b.version['files'][0], id=i) for i in range(1,26)]
    b.version['trainedWords'] = [str(i)+'x'*250 for i in range(40)]
    value = data(call('civitai_inspect', version_id=21))
    assert len(value['files']) == 20 and value['files_truncated']
    assert len(value['trigger_words']) == 32 and all(len(w)<=200 for w in value['trigger_words'])


def test_registered_discovery_is_read_only_and_keeps_existing_intents(discovery, monkeypatch):
    from app.core import queue
    from app.services import civitai_resource_acquire, download_jobs
    def forbidden(*args, **kwargs): pytest.fail('discovery reached a state/body boundary')
    monkeypatch.setattr(queue, 'submit', forbidden)
    monkeypatch.setattr(civitai_resource_acquire, 'start_acquisition', forbidden)
    monkeypatch.setattr(download_jobs, 'transaction', forbidden)
    tools = {t.name: t for t in asyncio.run(mcp.list_tools())}
    assert len(tools) == 34
    for name in ('civitai_search','civitai_inspect'):
        assert tools[name].description.startswith('Risk: read.')
    assert {'civitai_resource_acquire','resource_records','wait_for_job','generate','image_to_video'} <= set(tools)
    data(call('civitai_search'))
    data(call('civitai_inspect', version_id=21))
