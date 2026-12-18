"""Durable operation outcomes through registered callers and real SQLite.

Only external HTTP and thread scheduling use the established synthetic fixture.
Removing durable admission, replay or DB-only reads breaks public assertions.
"""
import json
import pytest
from app.db import database
from app.db.models import DownloadedResource
from tests.civitai_support import boundary


def submit(b, key=None):
    body = {'locator': 'https://civitai.com/models/10?modelVersionId=21'}
    if key is not None:
        body['idempotency_key'] = key
    return b.client.post('/api/civitai/resources/acquire', json=body)


def job(b, identity):
    response = b.client.get('/api/civitai/download-jobs/' + identity)
    assert response.status_code == 200, response.text
    return response.json()


def test_unusable_publication_destination_fails_before_provider_body(boundary, monkeypatch):
    import httpx
    import os

    b = boundary
    reads = []
    destination = b.tmp / 'loras'
    destination.mkdir()
    foreign = destination / 'keep.txt'
    foreign.write_bytes(b'keep')

    class Body(httpx.AsyncByteStream):
        async def __aiter__(self):
            reads.append('iterator')
            yield b.body

    def wire(request):
        if '/model-versions/' in request.url.path:
            return httpx.Response(200, json=b.version)
        if '/api/v1/models/' in request.url.path:
            return httpx.Response(200, json=b.model)
        reads.append('GET')
        return httpx.Response(200, stream=Body())

    client_type = httpx._client.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient',
                        lambda **kw: client_type(transport=httpx.MockTransport(wire), **kw))
    link = os.link

    def deny_destination_link(source, target, **kwargs):
        if os.path.dirname(target) == str(destination):
            raise PermissionError('test destination rejects hard links')
        return link(source, target, **kwargs)

    monkeypatch.setattr(os, 'link', deny_destination_link)
    response = submit(b)
    assert response.status_code == 202, response.text
    b.pending.pop()()
    state = job(b, response.json()['job_id'])
    component = state['components'][0]
    assert state['status'] == component['status'] == 'failed'
    assert component['downloaded_bytes'] == 0
    assert reads == []
    assert state['error']['code'] == component['error']['code'] == 'civitai_download_failed'
    assert 'write permission' in component['error']['hint']
    assert 'hard links' in component['error']['hint']
    assert list(destination.iterdir()) == [foreign]
    assert foreign.read_bytes() == b'keep'
    with database.SessionLocal() as db:
        assert db.query(DownloadedResource).filter_by(status='installed').count() == 0


def test_registered_admission_commits_job_and_owner_before_launch(boundary):
    b = boundary
    response = submit(b, 'admission-1')
    assert response.status_code == 202, response.text
    value = response.json()
    assert value.get('job_id', '').startswith('dl_'), value
    persisted = job(b, value['job_id'])
    assert persisted['job_domain'] == 'download'
    assert persisted['status'] == 'queued'
    assert value['resource_ids'] == persisted['resource_ids'] == [value['resource']['acquisition_id']]
    assert persisted['components'][0]['downloaded_bytes'] == 0
    assert persisted['updated_at']
    assert len(b.pending) == 1
    assert not [p for p, _ in b.seen if '/api/download/' in p]


@pytest.mark.parametrize('failed', [False, True])
def test_same_key_replays_terminal_history_and_new_key_is_new_operation(boundary, failed):
    b = boundary
    first = submit(b, 'same-key').json()
    assert first.get('job_id'), first
    b.failure[0] = failed
    b.pending.pop()()
    before = job(b, first['job_id'])
    assert before['status'] == ('failed' if failed else 'completed')
    calls = len(b.seen)
    replay = submit(b, 'same-key').json()
    assert replay['job_id'] == first['job_id'] and not b.pending
    assert job(b, first['job_id']) == before
    assert not [p for p, _ in b.seen[calls:] if '/api/download/' in p]
    if failed:
        b.failure[0] = False
        retry = submit(b, 'new-key').json()
        assert retry['job_id'] != first['job_id']
        assert retry['resource']['acquisition_id'] == first['resource']['acquisition_id']
        b.pending.pop()()
        assert job(b, retry['job_id'])['status'] == 'completed'
        assert job(b, first['job_id']) == before


def test_conflicting_key_and_active_replay_do_not_mutate_or_launch(boundary):
    b = boundary
    first = submit(b, 'binding').json()
    assert first.get('job_id'), first
    before = job(b, first['job_id'])
    assert submit(b).json()['job_id'] == first['job_id']
    b.file['hashes']['SHA256'] = 'f' * 64
    response = submit(b, 'binding')
    assert response.status_code == 409, response.text
    assert response.json()['detail']['code'] == 'download_idempotency_conflict'
    assert 'binding' not in response.text
    assert job(b, first['job_id']) == before and len(b.pending) == 1


@pytest.mark.parametrize('key', ['', 'a b', 'é', 'x' * 129, True])
def test_invalid_key_refuses_before_provider_or_admission(boundary, key):
    b = boundary
    response = submit(b, key)
    assert response.status_code == 422
    assert not b.seen and not b.pending


def test_status_uses_stored_measurements_without_model_stat(boundary, monkeypatch):
    b = boundary
    first = submit(b).json()
    assert first.get('job_id'), first
    b.pending.pop()()
    before = job(b, first['job_id'])
    from pathlib import Path
    original = Path.stat
    def stat(path, *args, **kwargs):
        assert not str(path).endswith(('.safetensors', '.part')), str(path)
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'stat', stat)
    assert job(b, first['job_id']) == before
    assert before['components'][0]['downloaded_bytes'] == len(b.body)
    assert before['components'][0]['status'] == 'completed'
    assert 'SIGNED' not in json.dumps(before)


def test_repeated_completed_callback_cannot_change_history_or_submit(boundary):
    b = boundary
    first = submit(b).json()
    callback = b.pending.pop()
    callback()
    before = job(b, first['job_id'])
    calls = len(b.seen)
    callback()
    assert job(b, first['job_id']) == before
    assert len(b.seen) == calls


def test_invalid_key_is_not_echoed_in_validation_diagnostics(boundary):
    raw = 'invalid key private diagnostic value'
    response = submit(boundary, raw)
    assert response.status_code == 422
    assert raw not in response.text


@pytest.mark.parametrize('key', [None, 'simultaneous'])
def test_independent_connections_claim_once_without_process_admission_lock(boundary, monkeypatch, key):
    from concurrent.futures import ThreadPoolExecutor
    from contextlib import nullcontext
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.services import civitai_resource_acquire as acquire
    b = boundary
    engine = create_engine('sqlite:///' + str(b.tmp / 'independent.db'), connect_args={'check_same_thread': False})
    database.Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False)
    monkeypatch.setattr(database, 'SessionLocal', factory)
    monkeypatch.setattr(acquire, 'SessionLocal', factory)
    monkeypatch.setattr(acquire, 'bounded_resource_admission', lambda operation: nullcontext())
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(lambda _: submit(b, key), range(2)))
        assert all(r.status_code == 202 for r in responses), [r.text for r in responses]
        identities = {r.json()['job_id'] for r in responses}
        assert len(identities) == 1 and len(b.pending) == 1
        from app.db.models import DownloadJob, DownloadClaim, DownloadedResource
        with factory() as db:
            assert db.query(DownloadJob).count() == db.query(DownloadedResource).count() == 1
            assert db.query(DownloadClaim).count() == 2
        b.pending.pop()()
        assert job(b, identities.pop())['status'] == 'completed'
        assert len([p for p, _ in b.seen if '/api/download/' in p]) == 1
    finally:
        engine.dispose()


def test_admission_commit_failure_cannot_launch_an_unrecorded_body(boundary, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    from app.db.models import DownloadJob, DownloadedResource
    b = boundary
    cls = database.SessionLocal.class_
    original = cls.commit
    def reject(db):
        if any(isinstance(row, DownloadJob) and row.status == 'queued' for row in db.identity_map.values()):
            raise SQLAlchemyError('synthetic admission commit failure')
        return original(db)
    monkeypatch.setattr(cls, 'commit', reject)
    response = submit(b)
    assert response.status_code == 503, response.text
    assert response.json()['detail']['code'] == 'download_persistence_unavailable'
    assert not b.pending and not [p for p, _ in b.seen if '/api/download/' in p]
    with database.SessionLocal() as db:
        assert db.query(DownloadJob).count() == db.query(DownloadedResource).count() == 0


def test_package_failure_retains_successful_component_without_whole_success(boundary, monkeypatch):
    import httpx
    from app.config import get_settings
    b = boundary
    b.model['type'] = 'Checkpoint'
    b.version['baseModel'] = 'Anima'
    monkeypatch.setenv('COMFYUI_DIFFUSION_MODELS_DIR', str(b.tmp / 'diffusion'))
    get_settings.cache_clear()
    b.version['files'][0]['downloadUrl'] = 'https://civitai.com/api/download/models/20'
    # The fixture has already replaced the client constructor. Capture the
    # actual class from the request module for a separate external HTTP fixture.
    original = httpx._client.AsyncClient
    bodies = []
    def wire(request):
        if '/model-versions/' in request.url.path: return httpx.Response(200, json=b.version)
        if '/api/v1/models/' in request.url.path: return httpx.Response(200, json=b.model)
        bodies.append(request.url.path)
        return httpx.Response(403 if request.url.path.endswith('/21') else 200, content=b.body)
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(wire), **kw))
    response = submit(b)
    assert response.status_code == 202, response.text
    identity = response.json()['job_id']
    b.pending.pop()()
    value = job(b, identity)
    assert value['status'] == 'failed'
    assert [c['status'] for c in value['components']] == ['completed', 'failed']
    assert value['components'][0]['result']['sha256'] == b.sha
    assert (b.tmp / 'diffusion' / 'first.safetensors').read_bytes() == b.body
    assert len(bodies) == 2


def test_stale_previous_attempt_cannot_change_new_owner(boundary):
    b = boundary
    first = submit(b, 'old').json()
    old_callback = b.pending.pop()
    b.failure[0] = True
    old_callback()
    terminal = job(b, first['job_id'])
    b.failure[0] = False
    second = submit(b, 'new').json()
    pending = job(b, second['job_id'])
    calls = len(b.seen)
    old_callback()
    assert job(b, second['job_id']) == pending
    assert job(b, first['job_id']) == terminal
    assert len(b.seen) == calls
    b.pending.pop()()
    assert job(b, second['job_id'])['status'] == 'completed'


def test_initial_lifecycle_database_contention_consumes_callers_deadline(boundary, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.services import civitai_provider as provider
    from app.services import civitai_resource_acquire as acquire
    import time
    b = boundary
    engine = create_engine('sqlite:///' + str(b.tmp / 'locked.db'), connect_args={'check_same_thread': False})
    database.Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False)
    monkeypatch.setattr(database, 'SessionLocal', factory)
    monkeypatch.setattr(acquire, 'SessionLocal', factory)
    original = provider.ProviderOperation.__init__
    def shortened(self, kind, **kw):
        original(self, kind, **kw)
        if kind == 'download': self.deadline = time.monotonic() + 0.02
    monkeypatch.setattr(provider.ProviderOperation, '__init__', shortened)
    try:
        with engine.connect() as held:
            held.exec_driver_sql('BEGIN EXCLUSIVE')
            response = submit(b)
            assert response.status_code == 422, response.text
            assert response.json()['detail']['code'] == 'civitai_timeout'
            assert not b.pending
            held.rollback()
    finally:
        engine.dispose()


@pytest.mark.parametrize('fault', [None, 'size', 'space', 'hash'])
def test_admitted_operation_terminal_measurements_through_real_downloader(boundary, monkeypatch, fault):
    import httpx
    import shutil
    from types import SimpleNamespace
    b = boundary
    streams = []
    class Body(httpx.AsyncByteStream):
        closed = False
        async def __aiter__(self):
            if fault == 'space':
                monkeypatch.setattr(shutil, 'disk_usage', lambda _: SimpleNamespace(free=0))
            yield (b.body + b'extra' if fault == 'size' else b'x' * len(b.body) if fault == 'hash' else b.body)
        async def aclose(self): self.closed = True
    original = httpx._client.AsyncClient
    def wire(request):
        if '/model-versions/' in request.url.path: return httpx.Response(200, json=b.version)
        if '/api/v1/models/' in request.url.path: return httpx.Response(200, json=b.model)
        body = Body(); streams.append(body)
        return httpx.Response(200, stream=body)
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(wire), **kw))
    response = submit(b)
    assert response.status_code == 202, response.text
    identity = response.json()['job_id']
    queued = job(b, identity)
    b.pending.pop()()
    state = job(b, identity)
    component = state['components'][0]
    assert state['status'] == component['status'] == ('completed' if fault is None else 'failed')
    assert state['started_at'] and state['finished_at'] and component['updated_at']
    if queued: assert state['updated_at'] > queued['updated_at']
    assert component['downloaded_bytes'] == (len(b.body) if fault in {None, 'hash'} else 0)
    assert state['resource_ids'] == [component['resource_id']]
    if fault is None:
        assert component['result']['sha256'] == b.sha
        assert component['result']['byte_size'] == len(b.body)
    else:
        assert state['error']['code'] == component['error']['code'] == {
            'size': 'civitai_byte_limit_exceeded', 'space': 'civitai_insufficient_space',
            'hash': 'civitai_verification_failed'}[fault]
        assert not (b.tmp / 'loras' / 'selected.safetensors').exists()
    assert len(streams) == 1 and all(s.closed for s in streams)


@pytest.mark.parametrize('identity,code,status', [
    ('dl_bad', 'download_invalid_job_id', 422),
    ('dl_' + 'f' * 32, 'download_job_not_found', 404),
])
def test_registered_status_unknown_and_malformed_ids_are_stable(boundary, identity, code, status):
    b = boundary
    response = b.client.get('/api/civitai/download-jobs/' + identity)
    assert response.status_code == status
    assert response.json()['detail']['code'] == code
    assert not b.seen and not b.pending


@pytest.mark.parametrize('existing', ['missing', 'outside', 'primary', 'secondary'])
def test_reacquire_publishes_only_to_current_model_root_and_reuses_configured_files(
        boundary, monkeypatch, existing):
    from app.config import get_settings
    from tests.civitai_support import seed

    b = boundary
    rid, _ = seed(b)
    b.model['type'] = 'Checkpoint'
    primary = b.tmp / 'publication' / 'checkpoints'
    secondary = b.tmp / 'library' / 'checkpoints'
    legacy = b.tmp / 'Volumes' / 'AI-Drawing-16T' / 'checkpoints' / b.file['name']
    monkeypatch.setenv('COMFYUI_CHECKPOINTS_DIR', f'{primary},{secondary}')
    get_settings.cache_clear()
    stored = secondary / 'renamed.safetensors' if existing == 'secondary' else legacy
    target = stored if existing == 'secondary' else primary / b.file['name']
    if existing != 'missing':
        present = legacy if existing == 'outside' else target
        present.parent.mkdir(parents=True)
        present.write_bytes(b.body)
    with database.SessionLocal() as db:
        row = db.get(DownloadedResource, rid)
        row.resource_type, row.storage_root = 'checkpoint', 'checkpoints'
        row.local_path, row.status = str(stored), 'installed'
        db.commit()

    response = submit(b)
    assert response.status_code == 202, response.text
    assert response.json()['resource']['local_path'] == str(target)
    if b.pending:
        b.pending.pop()()
    state = job(b, response.json()['job_id'])
    assert state['status'] == 'completed' and state['resource_ids'] == [rid]
    assert target.read_bytes() == b.body
    assert legacy.exists() == (existing == 'outside')
    if existing == 'outside':
        assert legacy.read_bytes() == b.body
    assert sum('/api/download/' in path for path, _ in b.seen) == int(existing in {'missing', 'outside'})
    with database.SessionLocal() as db:
        row = db.get(DownloadedResource, rid)
        assert row.local_path == str(target) and row.sha256 == b.sha


@pytest.mark.parametrize('old_size', [None, 123])
def test_verified_legacy_installed_resource_records_measured_job_size(boundary, old_size):
    from tests.civitai_support import seed
    from app.db.models import DownloadedResource
    b = boundary
    rid, target = seed(b, final=True)
    with database.SessionLocal() as db:
        row = db.get(DownloadedResource, rid)
        row.status = 'installed'
        row.file_size = old_size  # explicit operation verifies old/missing measurements
        db.commit()
        notes = row.notes
    response = submit(b)
    assert response.status_code == 202, response.text
    state = job(b, response.json()['job_id'])
    assert state['status'] == 'completed'
    assert state['resource_ids'] == [rid]
    component = state['components'][0]
    assert component['selected_size'] == component['downloaded_bytes'] == len(b.body)
    assert component['result']['byte_size'] == len(b.body)
    assert component['result']['sha256'] == b.sha
    assert target.read_bytes() == b.body and not b.pending
    with database.SessionLocal() as db:
        assert db.get(DownloadedResource, rid).notes == notes


def test_installed_adoption_cannot_complete_after_verified_file_is_replaced(boundary, monkeypatch):
    from app.db.models import DownloadedResource, DownloadJob
    from app.services import civitai_resource_acquire as acquire
    from tests.civitai_support import seed
    b = boundary
    rid, target = seed(b, final=True)
    with database.SessionLocal() as db:
        row = db.get(DownloadedResource, rid)
        row.status = 'installed'
        db.commit()
        old_notes = row.notes
    verify = acquire.verified_existing
    def replace(*args, **kw):
        proof = verify(*args, **kw)
        target.rename(target.with_suffix('.retained'))
        target.write_bytes(b'foreign replacement')
        return proof
    monkeypatch.setattr(acquire, 'verified_existing', replace)
    response = submit(b)
    assert response.status_code == 422, response.text
    assert response.json()['detail']['code'] == 'civitai_file_changed'
    assert not b.pending and target.read_bytes() == b'foreign replacement'
    with database.SessionLocal() as db:
        assert db.query(DownloadJob).count() == 0
        assert db.get(DownloadedResource, rid).notes == old_notes


def test_installed_resource_with_unchanged_verified_fingerprint_skips_rehash(boundary, monkeypatch):
    import os
    from app.db.models import DownloadedResource
    from app.schemas.resources import MeasuredEvidence, ResourceMetadata
    from app.services import civitai_resource_acquire as acquire
    from tests.civitai_support import seed
    b = boundary
    rid, target = seed(b, final=True)
    stat = target.stat()
    with database.SessionLocal() as db:
        row = db.get(DownloadedResource, rid)
        row.status = 'installed'
        row.metadata_json = ResourceMetadata(origin='civitai_provider', verification=MeasuredEvidence(
            sha256=b.sha, size_bytes=stat.st_size, mtime_ns=stat.st_mtime_ns, inode=stat.st_ino)).model_dump_json()
        db.commit()
    verify, calls = acquire.verified_existing, []
    def counting(*args, **kw):
        calls.append(args[0])
        return verify(*args, **kw)
    monkeypatch.setattr(acquire, 'verified_existing', counting)
    response = submit(b)
    assert response.status_code == 202, response.text
    assert job(b, response.json()['job_id'])['status'] == 'completed'
    assert calls == [] and not b.pending
    # A changed fingerprint falls back to the full byte verification.
    os.utime(target, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
    response = submit(b)
    assert response.status_code == 202, response.text
    assert job(b, response.json()['job_id'])['status'] == 'completed'
    assert calls and not b.pending
