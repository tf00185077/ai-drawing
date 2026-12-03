"""Registered MCP -> HTTP client -> real Backend routes -> isolated SQLite.

Only provider HTTP and download thread scheduling are synthetic. No status
payload or Backend client method is mocked, and no socket/service is needed.
"""
import asyncio
import json
import time
from pathlib import Path

import httpx
import pytest

from app.db import database
from app.main import app
from app.services import download_jobs
from mcp_server.config import get_mcp_settings
from mcp_server.server import mcp
from tests.test_resource_record_writers import boundary


@pytest.fixture
def bridge(boundary, monkeypatch):
    b = boundary
    monkeypatch.setenv('MCP_BACKEND_API_URL', 'http://backend.invalid')
    get_mcp_settings.cache_clear()
    sync = httpx.Client
    class BackendClient(sync):
        def __init__(self, **kw): super().__init__(transport=b.client._transport, **kw)
    monkeypatch.setattr(httpx, 'Client', BackendClient)
    provider_client = httpx.AsyncClient()
    asgi = httpx.ASGITransport(app=app)
    paths = []
    async def route(request):
        if request.url.host == 'backend.invalid':
            paths.append(request.url.path)
            return await asgi.handle_async_request(request)
        return await provider_client._transport.handle_async_request(request)
    original = httpx._client.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(route), **kw))
    yield b, paths
    asyncio.run(provider_client.aclose())
    get_mcp_settings.cache_clear()


def call(name, **arguments):
    blocks, value = asyncio.run(mcp.call_tool(name, arguments))
    assert json.loads(blocks[0].text) == value
    return value


def acquire(key=None):
    args = {'source': 'https://civitai.com/models/10?modelVersionId=21'}
    if key is not None: args['idempotency_key'] = key
    return call('civitai_resource_acquire', **args)


def test_registered_mcp_admission_replay_conflict_and_one_body(bridge):
    b, paths = bridge
    first = acquire('mcp-key')
    assert first['ok'], first
    value = first['data']
    assert value['resource_ids'] == [value['resource']['acquisition_id']]
    assert value['job_id'].startswith('dl_')
    assert acquire('mcp-key')['data']['job_id'] == value['job_id']
    assert acquire()['data']['job_id'] == value['job_id']
    assert len(b.pending) == 1
    b.file['hashes']['SHA256'] = 'a' * 64
    conflict = acquire('mcp-key')
    assert conflict['ok'] is False and conflict['error']['code'] == 'download_idempotency_conflict'
    b.pending.pop()()
    assert len([p for p, _ in b.seen if '/api/download/' in p]) == 1


@pytest.mark.parametrize('outcome', ['completed', 'failed', 'interrupted', 'timeout'])
def test_registered_wait_reads_backend_database_without_model_or_gallery_reads(bridge, monkeypatch, outcome):
    b, paths = bridge
    first = acquire()['data']
    identity = first['job_id']
    if outcome in {'completed', 'failed'}:
        b.failure[0] = outcome == 'failed'
        b.pending.pop()()
    elif outcome == 'interrupted':
        # Startup reconciliation's persisted result; real process restart is
        # checked separately by test_download_process_lifecycle.
        with database.SessionLocal() as db, download_jobs.transaction(db):
            download_jobs.reconcile(db, 'new-test-boot')
    original_stat, original_open = Path.stat, Path.open
    def checked(original):
        def read(path, *args, **kw):
            assert not str(path).endswith(('.safetensors', '.part')), path
            return original(path, *args, **kw)
        return read
    monkeypatch.setattr(Path, 'stat', checked(original_stat))
    monkeypatch.setattr(Path, 'open', checked(original_open))
    before = len(b.seen)
    started = time.monotonic()
    result = call('wait_for_job', job_id=identity, timeout_seconds=0.1 if outcome == 'timeout' else 1)
    elapsed = time.monotonic() - started
    assert elapsed < 2
    assert paths and set(paths) == {'/api/civitai/download-jobs/' + identity}
    assert len(b.seen) == before
    state = result['data'] if result['ok'] else result['error']['details']
    assert state['resource_ids'] == first['resource_ids'] and state['job_id'] == identity
    assert state['job_domain'] == 'download'
    assert state['artifacts'] == state['images'] == []
    assert not any(k in json.dumps(state) for k in ('image_url', 'artifact_url', 'SIGNED', 'resource-fixture-key'))
    if outcome == 'completed':
        assert result['ok'] and state['status'] == 'completed'
        assert state['components'][0]['result']['sha256'] == b.sha
        assert state['components'][0]['result']['byte_size'] == len(b.body)
    else:
        assert result['ok'] is False
        expected = {'failed': 'unauthorized', 'interrupted': 'download_interrupted', 'timeout': 'timeout'}[outcome]
        assert result['error']['code'] == expected
        assert state['status'] == ('queued' if outcome == 'timeout' else 'failed')
        assert identity in result['error']['hint'] or outcome == 'failed'
