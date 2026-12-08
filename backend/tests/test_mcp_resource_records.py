"""Registered MCP reads/reuse through real Backend routes, projection and SQLite.

Breaks caught: wrong selectors/page/row, invented verification, read side effects,
secret exposure, and acquire redownloading or duplicating an installed resource.
Only HTTP transport and background thread scheduling are substituted.
"""
import asyncio
import builtins
import hashlib
import io
import json
import logging
import os
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import httpx
import pytest
from sqlalchemy import event

from app.config import get_settings
from app.db import database
from app.db.models import DownloadedResource, DownloadJob
from app.services import civitai_resource_acquire as acquire
from app.services.resource_records import measured_evidence, provider_snapshot, publish_metadata
from mcp_server.config import get_mcp_settings
from mcp_server.server import mcp


def call(name='resource_records', **arguments):
    blocks, value = asyncio.run(mcp.call_tool(name, arguments))
    assert json.loads(blocks[0].text) == value
    return value


def data(value):
    assert value['ok'] is True, value
    return value['data']


@pytest.fixture
def catalog(client, tmp_path, monkeypatch):
    key = 'synthetic-held+/=key'
    keyfile = tmp_path / 'key'
    keyfile.write_text(key)
    monkeypatch.setenv('CIVITAI_API_KEY_FILE', str(keyfile))
    monkeypatch.setenv('COMFYUI_LORAS_DIR', str(tmp_path / 'loras'))
    monkeypatch.setenv('MCP_BACKEND_API_URL', 'http://backend.invalid')
    get_settings.cache_clear()
    get_mcp_settings.cache_clear()
    model_dir = tmp_path / 'loras'
    model_dir.mkdir()
    path = model_dir / 'selected.safetensors'
    body = b'selected model bytes'
    path.write_bytes(body)
    sha = hashlib.sha256(body).hexdigest()
    signed = 'https://civitai.com/api/download/models/21?X-Amz-Signature=RECEIVED_SIGNED'
    file = dict(id=32, name=path.name, sizeKB=len(body)/1024, hashes={'SHA256': sha},
        downloadUrl=signed, virusScanResult='Success', primary=True, availability=True,
        metadata={'format': 'SafeTensor'})
    version = dict(id=21, modelId=10, name='chosen', baseModel='Illustrious',
        trainedWords=['draw', 'creator token=public text'], meta={'steps': 27, 'cfgScale': 6.25}, files=[file])
    model = dict(id=10, type='LORA', modelVersions=[version], allowNoCredit=True,
        allowCommercialUse=['Image'], allowDerivatives=False, allowDifferentLicense=False)
    ids = []
    with database.SessionLocal() as db:
        for index, base in enumerate(['Illustrious', 'Pony', 'Pony', None, 'SD 1.5', 'NoobAI']):
            local = path if index == 0 else tmp_path / ('stale.safetensors' if index == 1 else 'missing.safetensors')
            if index == 1:
                local.write_bytes(body)
            row = DownloadedResource(resource_name=path.name if index == 0 else 'row-' + str(index),
                resource_type='checkpoint' if index in (2, 4) else 'lora',
                provider=None if index == 5 else 'civitai',
                model_id='10' if index == 0 else None, version_id='21' if index == 0 else None,
                civitai_file_id='32' if index == 0 else None, source_url=signed,
                local_path=str(local) if index < 3 else None, storage_root='loras',
                sha256=sha if index < 3 else None, file_size=len(body) if index < 3 else None,
                status='installed' if index < 3 else 'planned',
                notes=json.dumps({'base_model': base, 'private': 'INTERNAL_NOTES', 'proof': signed}))
            if index == 3:
                row.metadata_json = '{malformed'
            elif index != 5:
                snapshot = provider_snapshot({**version, 'baseModel': base}, model, file)
                publish_metadata(row, snapshot, measured=measured_evidence(local, len(body), sha) if index < 2 else None)
            db.add(row)
            db.flush()
            ids.append(row.id)
        for index in range(25):
            db.add(DownloadedResource(resource_name='extra-' + str(index), resource_type='embedding',
                provider='other', source_url='', status='planned'))
        db.commit()
    (tmp_path / 'stale.safetensors').write_bytes(b'changed size invalidates retained evidence')
    b = SimpleNamespace(client=client, path=path, body=body, sha=sha, ids=ids, key=key,
        signed=signed, file=file, version=version, model=model, requests=[], provider=[],
        bodies=[], pending=[], allow_provider=False, handler=None)
    original_sync, original_async = httpx.Client, httpx.AsyncClient

    def backend(request):
        b.requests.append(request)
        if b.handler is not None:
            return b.handler(request)
        return client._transport.handle_request(request)

    def asynchronous(request):
        if request.url.host == 'backend.invalid':
            response = backend(request)
            response.read()
            return httpx.Response(response.status_code, headers=response.headers, content=response.content)
        b.provider.append(request)
        assert b.allow_provider, 'resource read contacted the provider'
        assert request.method == 'GET'
        assert request.url.host == 'civitai.com'
        if request.url.path == '/api/v1/model-versions/21':
            return httpx.Response(200, json=b.version)
        if request.url.path == '/api/v1/models/10':
            return httpx.Response(200, json=b.model)
        b.bodies.append(request)
        pytest.fail('reuse opened a provider model body')

    monkeypatch.setattr(httpx, 'Client', lambda **kw: original_sync(transport=httpx.MockTransport(backend), **kw))
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original_async(transport=httpx.MockTransport(asynchronous), **kw))
    monkeypatch.setattr(acquire, 'SessionLocal', database.SessionLocal)
    class Thread:
        def __init__(self, *, target, **kwargs): self.target = target
        def start(self): b.pending.append(self.target)
    monkeypatch.setattr(acquire, 'threading', SimpleNamespace(Thread=Thread))
    yield b
    get_settings.cache_clear()
    get_mcp_settings.cache_clear()


def test_registered_list_detail_projection_and_page_parity(catalog):
    b = catalog
    default = data(call())
    assert default == b.client.get('/api/resources').json()
    assert (default['total'], default['limit'], default['offset']) == (31, 25, 0)
    assert [r['resource_id'] for r in default['items']] == list(range(1, 26))
    assert dict(b.requests[0].url.params) == {'limit': '25', 'offset': '0'}
    page = data(call(limit=100, offset=1))
    assert page == b.client.get('/api/resources', params={'limit': 100, 'offset': 1}).json()
    assert len(page['items']) == 30 and page['total'] == 31
    assert data(call(offset=1000)) == {'items': [], 'total': 31, 'limit': 25, 'offset': 1000}
    rows = [data(call(resource_id=rid)) for rid in b.ids]
    for rid, row in zip(b.ids, rows):
        assert row == b.client.get('/api/resources/' + str(rid)).json()
    installed, stale, missing, malformed, unsupported, legacy = rows
    assert installed['source_url'] == 'https://civitai.com/models/10?modelVersionId=21'
    assert installed['sha256_verified'] is True and installed['measured_size_bytes'] == len(b.body)
    assert installed['model_family'] == 'sdxl' and installed['trigger_words'] == ['draw', 'creator token=public text']
    assert installed['recommended_parameters']['steps'] == {'value': 27, 'source_field': 'version.meta.steps'}
    assert installed['license']['values']['allowCommercialUse'] == ['Image']
    assert stale['installed'] is True and stale['path_available'] is True and stale['sha256_verified'] is None
    assert missing['installed'] is True and missing['path_available'] is False and missing['sha256_verified'] is None
    assert malformed['base_model'] is None and malformed['metadata_origin'] is None
    assert unsupported['base_model'] == 'SD 1.5' and unsupported['model_family'] is None
    assert legacy['metadata_origin'] == 'legacy_notes' and legacy['model_family'] == 'sdxl'
    assert legacy['source_url'] is None and legacy['model_id'] is None and legacy['path_available'] is None
    assert all(r.method == 'GET' and r.url.path.startswith('/api/resources') for r in b.requests)
    assert all(not r.url.query for r in b.requests if r.url.path != '/api/resources')


@pytest.mark.parametrize('selectors,positions', [
    ({'resource_type': ' lora '}, [0, 1, 3, 5]), ({'provider': ' civitai '}, [0, 1, 2, 3, 4]),
    ({'base_model': ' Pony '}, [1, 2]), ({'base_model': 'pony'}, []),
    ({'model_family': ' sdxl '}, [0, 1, 2, 5]), ({'status': ' installed '}, [0, 1, 2]),
    ({'provider': 'Civitai'}, []), ({'provider': 'missing'}, []),
    ({'base_model': 'Pony', 'resource_type': 'lora', 'status': 'installed'}, [1]),
])
def test_registered_exact_filters_count_before_paging(catalog, selectors, positions):
    b = catalog
    expected = [b.ids[p] for p in positions]
    value = data(call(**selectors, limit=1, offset=1))
    assert value == b.client.get('/api/resources', params={**selectors, 'limit': 1, 'offset': 1}).json()
    assert value['total'] == len(expected)
    assert [r['resource_id'] for r in value['items']] == expected[1:2]
    assert dict(b.requests[-1].url.params) == {**{k: v.strip() for k, v in selectors.items()}, 'limit': '1', 'offset': '1'}


def test_registered_lora_name_matches_before_paging(catalog):
    name = 'Portrait Study'
    with database.SessionLocal() as db:
        for resource_name, provider, resource_type in [
            (f'{name} v2', 'local_training', 'lora'),
            (name.lower(), 'local_training', 'lora'),
            (name, 'civitai', 'lora'),
            (name, 'local_training', 'checkpoint'),
            (name, 'local_training', 'lora'),
            (name, 'local_training', 'lora'),
        ]:
            resource = DownloadedResource(
                resource_name=resource_name, provider=provider, resource_type=resource_type,
                source_url='', status='installed',
            )
            db.add(resource)
        db.flush()
        expected_id = resource.id
        db.commit()

    page = data(call(
        resource_name=name, provider='local_training', resource_type='lora', limit=1, offset=1,
    ))

    assert page['total'] == 2
    assert [item['resource_id'] for item in page['items']] == [expected_id]


def test_registered_hash_and_maximum_text_forwarding(catalog):
    b = catalog
    value = data(call(sha256=' ' + b.sha.upper() + ' '))
    assert [r['resource_id'] for r in value['items']] == b.ids[:3]
    assert b.requests[-1].url.params['sha256'] == b.sha.upper()
    assert data(call(provider=' ' + 'x'*200 + ' '))['total'] == 0
    assert b.requests[-1].url.params['provider'] == 'x'*200


@pytest.mark.parametrize('arguments', [
    *[{'resource_id': v} for v in (0, -1, True, 1.0, '1', 'bad')],
    *[{'limit': v} for v in (0, 101, True, 1.0, '2')],
    *[{'offset': v} for v in (-1, True, 1.0, '0')],
    *[{field: v} for field in ('resource_type', 'provider', 'base_model', 'status') for v in ('', '  ', 'x'*201, 1)],
    *[{'sha256': v} for v in ('a'*63, 'g'*64, 1)],
    *[{'model_family': v} for v in ('SDXL', 'pony', '', 1)],
    *[{'resource_id': 1, field: v} for field, v in (
        ('limit', 25), ('offset', 0), ('provider', 'civitai'), ('resource_type', 'lora'),
        ('resource_name', 'Portrait Study'), ('base_model', 'Pony'), ('model_family', 'sdxl'),
        ('status', 'installed'), ('sha256', 'a'*64))],
    {'unknown': 'value'},
])
def test_registered_invalid_selectors_fail_before_http(catalog, arguments):
    result = call(**arguments)
    assert result['ok'] is False
    assert result['error']['code'] == 'request_validation_failed' and result['error']['hint']
    assert catalog.requests == [] and catalog.provider == []


def test_missing_id_and_backend_failures_are_errors(catalog):
    b = catalog
    missing = call(resource_id=99999)
    assert missing['error']['code'] == 'resource_not_found' and missing['error']['hint']
    assert missing['error']['details']['status_code'] == 404
    for status, detail, code in [
        (422, {'code': 'invalid_resource_query', 'message': 'Invalid selectors', 'hint': 'Use documented selectors.'}, 'invalid_resource_query'),
        (503, {'code': 'resource_store_unavailable', 'message': 'Store unavailable', 'hint': 'Retry the read.'}, 'resource_store_unavailable'),
        (500, b.key + b.signed, 'backend_http_error'),
    ]:
        b.handler = lambda req: httpx.Response(status, json={'detail': detail})
        result = call()
        assert result['ok'] is False and 'data' not in result
        assert result['error']['code'] == code and result['error']['hint']
        assert result['error']['details']['status_code'] == status
        assert b.key not in json.dumps(result) and b.signed not in json.dumps(result)
    def unavailable(request):
        raise httpx.ConnectError('private connection diagnostic ' + b.key, request=request)
    b.handler = unavailable
    result = call()
    assert result['error']['code'] == 'backend_unavailable' and result['error']['hint']
    assert b.key not in json.dumps(result)


def test_reads_do_not_write_hash_scan_acquire_or_leak_held_values(catalog, monkeypatch, tmp_path, caplog):
    b = catalog
    with database.SessionLocal() as db:
        row = db.get(DownloadedResource, b.ids[0])
        raw = json.loads(row.metadata_json)
        raw['trigger_words'] += [b.key, quote(b.key, safe=''), b.signed]
        raw['source_evidence'] = {'proof': b.signed, 'Authorization': 'Bearer ' + b.key, 'Cookie': 'HELD_COOKIE'}
        row.metadata_json = json.dumps(raw)
        row.resource_name += b.key
        db.commit()
    def state():
        with database.engine.connect() as conn:
            return {table: conn.exec_driver_sql('SELECT * FROM ' + table).fetchall()
                for table in ('downloaded_resources', 'download_jobs', 'download_components', 'download_claims')}
    before = state()
    files = {str(p): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    def readonly(conn, cursor, statement, *args):
        assert statement.lstrip().split()[0].upper() in {'SELECT', 'PRAGMA'}, statement
    event.listen(database.engine, 'before_cursor_execute', readonly)
    try:
        with monkeypatch.context() as guards:
            for module, name in ((builtins, 'open'), (io, 'open'), (os, 'open')):
                original = getattr(module, name)
                def opened(file, *args, _original=original, **kw):
                    assert isinstance(file, int) or not str(file).endswith('.safetensors'), 'read hashed model body'
                    return _original(file, *args, **kw)
                guards.setattr(module, name, opened)
            def denied(*args, **kwargs): pytest.fail('read invoked acquisition or directory scan')
            guards.setattr(os, 'scandir', denied)
            guards.setattr(acquire, 'start_acquisition', denied)
            caplog.set_level(logging.DEBUG, logger='httpx')
            results = [call(), *[call(resource_id=rid) for rid in b.ids], call(resource_id=99999), call(provider=b.key*30)]
            assert all(result['ok'] is True for result in results[:1 + len(b.ids)])
            assert results[-2]['error']['code'] == 'resource_not_found'
            assert results[-1]['error']['code'] == 'request_validation_failed'
    finally:
        event.remove(database.engine, 'before_cursor_execute', readonly)
    assert state() == before
    assert {str(p): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()} == files
    assert not b.pending and not b.provider
    assert all(r.method == 'GET' and r.url.path.startswith('/api/resources') for r in b.requests)
    output = json.dumps(results) + caplog.text
    for forbidden in (b.key, quote(b.key, safe=''), b.signed, 'RECEIVED_SIGNED', 'INTERNAL_NOTES', 'HELD_COOKIE', 'source_evidence'):
        assert forbidden not in output


def test_registered_read_acquire_wait_reuses_same_verified_resource(catalog, caplog):
    b = catalog
    caplog.set_level(logging.DEBUG, logger='httpx')
    caplog.set_level(logging.DEBUG, logger='httpcore.http11')
    found = data(call(provider='civitai', status='installed', base_model='Illustrious'))
    assert found['total'] == 1
    row = found['items'][0]
    assert row['resource_id'] == b.ids[0] and row['source_url'] == 'https://civitai.com/models/10?modelVersionId=21'
    assert not b.provider and not b.pending
    b.allow_provider = True
    admission = data(call('civitai_resource_acquire', source=row['source_url']))
    assert admission['status'] == 'already_installed' and admission['job_id'].startswith('dl_')
    assert admission['resource_ids'] == [row['resource_id']]
    waited = data(call('wait_for_job', job_id=admission['job_id'], timeout_seconds=1))
    assert waited['job_id'] == admission['job_id'] and waited['job_domain'] == 'download'
    assert waited['status'] == 'completed' and waited['resource_ids'] == [row['resource_id']]
    component = waited['components'][0]
    assert component['resource_id'] == row['resource_id'] and component['status'] == 'completed'
    assert component['result']['sha256'] == b.sha and component['result']['byte_size'] == len(b.body)
    assert component['downloaded_bytes'] == len(b.body)
    refreshed = data(call(resource_id=row['resource_id']))
    assert refreshed['sha256_verified'] is True and refreshed['measured_size_bytes'] == len(b.body)
    assert refreshed['sha256'] == b.sha and b.path.read_bytes() == b.body
    with database.SessionLocal() as db:
        assert db.query(DownloadedResource).count() == 31
        assert db.query(DownloadJob).one().id == admission['job_id']
    assert b.provider and not b.bodies and not b.pending
    output = json.dumps([found, admission, waited, refreshed]) + caplog.text
    for forbidden in (b.key, quote(b.key, safe=''), b.signed, 'RECEIVED_SIGNED', 'INTERNAL_NOTES'):
        assert forbidden not in output
    assert [(r.method, r.url.path) for r in b.requests] == [
        ('GET', '/api/resources'),
        ('POST', '/api/civitai/resources/acquire'), ('GET', '/api/civitai/download-jobs/' + admission['job_id']),
        ('GET', '/api/resources/' + str(row['resource_id']))]


def test_explicit_acquire_refuses_changed_bytes_after_read(catalog):
    b = catalog
    row = data(call(resource_id=b.ids[0]))
    assert row['sha256_verified'] is True
    b.path.write_bytes(b'x' * len(b.body))
    b.allow_provider = True
    refused = call('civitai_resource_acquire', source=row['source_url'])
    assert refused['ok'] is False and refused['error']['code'] == 'civitai_target_exists'
    with database.SessionLocal() as db:
        assert db.query(DownloadedResource).count() == 31 and db.query(DownloadJob).count() == 0
    assert b.provider and not b.bodies and not b.pending
