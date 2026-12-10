"""An image page acquires each listed resource; only missing files download."""
import httpx
import pytest

from app.config import get_settings
from app.db import database
from app.db.models import DownloadedResource, DownloadJob
from tests.civitai_support import boundary


def test_image_page_acquires_listed_resources_and_isolates_failures(boundary, monkeypatch):
    b = boundary
    listed = {'result': {'data': {'json': {'meta': {'prompt': 'x'}, 'resources': [
        {'modelVersionId': 21, 'modelId': 10, 'modelName': 'Listed LoRA', 'modelType': 'LORA', 'baseModel': 'Illustrious'},
        {'modelVersionId': 21, 'modelId': 10, 'modelName': 'Listed LoRA', 'modelType': 'LORA', 'baseModel': 'Illustrious'},
        {'modelVersionId': 99, 'modelId': 98, 'modelName': 'Removed', 'modelType': 'Checkpoint', 'baseModel': 'Illustrious'},
    ]}}}}
    seen = []

    def wire(request):
        seen.append((request.url.host, request.url.path))
        if request.url.path == '/api/trpc/image.getGenerationData':
            return httpx.Response(200, json=listed)
        if request.url.path.endswith('/model-versions/99'):
            return httpx.Response(404)
        if '/model-versions/' in request.url.path: return httpx.Response(200, json=b.version)
        if '/api/v1/models/' in request.url.path: return httpx.Response(200, json=b.model)
        return httpx.Response(200, content=b.body)
    original = httpx._client.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(wire), **kw))

    def acquire():
        response = b.client.post('/api/civitai/resources/acquire',
                                 json={'locator': 'https://civitai.red/images/555'})
        assert response.status_code == 202
        return response.json()

    first = acquire()
    assert first['source_kind'] == 'image' and first['source_url'] == 'https://civitai.com/images/555'
    assert [item['model_version_id'] for item in first['items']] == [21, 99]
    lora, missing = first['items']
    assert lora['ok'] is True and lora['status'] == 'downloading' and lora['job_id'].startswith('dl_')
    assert missing['ok'] is False and missing['error']['code'] == 'not_found'
    assert all(host == 'civitai.com' for host, _ in seen)
    assert first['generation_data_status'] == 'published' and first['generation_data']['prompt'] == 'x'

    assert len(b.pending) == 1
    b.pending.pop()()
    again = acquire()
    assert again['items'][0]['status'] == 'already_installed' and not b.pending
    assert again['summary'] == {'already_installed': 1, 'failed': 1}


def test_image_page_without_published_meta_reports_not_published(boundary, monkeypatch):
    b = boundary
    listed = {'result': {'data': {'json': {'meta': None, 'resources': [
        {'modelVersionId': 21, 'modelId': 10, 'modelName': 'Listed LoRA', 'modelType': 'LORA', 'baseModel': 'Illustrious'}]}}}}

    def wire(request):
        if request.url.path == '/api/trpc/image.getGenerationData':
            return httpx.Response(200, json=listed)
        if '/model-versions/' in request.url.path: return httpx.Response(200, json=b.version)
        if '/api/v1/models/' in request.url.path: return httpx.Response(200, json=b.model)
        return httpx.Response(200, content=b.body)
    original = httpx._client.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(wire), **kw))
    body = b.client.post('/api/civitai/resources/acquire', json={'locator': 'https://civitai.com/images/556'}).json()
    assert body['generation_data'] is None and body['generation_data_status'] == 'not_published'
    assert body['items'][0]['base_model'] == 'Illustrious'


def _mixed_family_wire(b, base_model_99):
    listed = {'result': {'data': {'json': {'meta': {'prompt': 'x'}, 'resources': [
        {'modelVersionId': 21, 'modelId': 10, 'modelName': 'Listed LoRA', 'modelType': 'LORA', 'baseModel': 'Illustrious'},
        {'modelVersionId': 99, 'modelId': 98, 'modelName': 'New Checkpoint', 'modelType': 'Checkpoint', 'baseModel': base_model_99},
    ]}}}}

    def wire(request):
        if request.url.path == '/api/trpc/image.getGenerationData':
            return httpx.Response(200, json=listed)
        if '/model-versions/' in request.url.path:
            return httpx.Response(200, json={**b.version, 'baseModel': base_model_99 if request.url.path.endswith('/99') else 'Illustrious'})
        if '/api/v1/models/' in request.url.path: return httpx.Response(200, json=b.model)
        return httpx.Response(200, content=b.body)
    return wire


def _post_image_page(b, **extra):
    return b.client.post('/api/civitai/resources/acquire',
                         json={'locator': 'https://civitai.com/images/777', **extra})


@pytest.mark.parametrize('lora_preinstalled', [False, True])
def test_krea_image_acquires_split_base_and_reuses_both_resource_ids(boundary, monkeypatch, lora_preinstalled):
    b = boundary
    checkpoint_root = b.tmp / 'checkpoints'
    diffusion_root = b.tmp / 'diffusion_models'
    monkeypatch.setenv('COMFYUI_CHECKPOINTS_DIR', str(checkpoint_root))
    monkeypatch.setenv('COMFYUI_DIFFUSION_MODELS_DIR', str(diffusion_root))
    get_settings.cache_clear()

    turbo = {**b.file, 'id': 33, 'name': 'krea2_turbo_fp8_scaled.safetensors', 'primary': False,
             'downloadUrl': 'https://civitai.com/api/download/models/3064297'}
    pickle_file = {**turbo, 'id': 34, 'name': 'krea2_turbo.ckpt', 'primary': True}
    cinevivid = {**b.file, 'name': 'CineVivid.safetensors',
                 'downloadUrl': 'https://civitai.com/api/download/models/3482189'}
    # First create the historical checkpoint-root install and its durable key.
    turbo_version = {**b.version, 'id': 3064297, 'modelId': 98,
                     'baseModel': 'Krea 2 Turbo Preview', 'files': [pickle_file, turbo]}
    lora_version = {**b.version, 'id': 3482189, 'baseModel': 'Krea 2', 'files': [cinevivid]}
    listed = {'result': {'data': {'json': {'resources': [
        {'modelVersionId': 3064297, 'modelId': 98, 'modelName': 'Krea 2 Turbo',
         'modelType': 'Checkpoint', 'baseModel': 'Krea 2 Turbo'},
        {'modelVersionId': 3482189, 'modelId': 10, 'modelName': 'CineVivid',
         'modelType': 'LORA', 'baseModel': 'Krea 2'},
    ]}}}}
    models = {
        '/api/v1/model-versions/3064297': turbo_version,
        '/api/v1/model-versions/3482189': lora_version,
        '/api/v1/models/98': {**b.model, 'id': 98, 'type': 'Checkpoint', 'modelVersions': [turbo_version]},
        '/api/v1/models/10': {**b.model, 'modelVersions': [lora_version]},
        '/api/trpc/image.getGenerationData': listed,
    }

    def wire(request):
        path = request.url.path
        if path in models:
            return httpx.Response(200, json=models[path])
        if path in {'/api/download/models/3064297', '/api/download/models/3482189'}:
            return httpx.Response(200, content=b.body)
        return httpx.Response(404)

    original = httpx._client.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(wire), **kw))
    legacy_request = {'locator': turbo['downloadUrl'], 'idempotency_key': 'legacy-checkpoint',
                      'allow_unsupported_family': True}
    legacy = b.client.post('/api/civitai/resources/acquire', json=legacy_request)
    assert legacy.status_code == 202, legacy.json()
    legacy_id, = legacy.json()['resource_ids']
    b.pending.pop()()
    legacy_path = checkpoint_root / turbo['name']
    assert legacy_path.read_bytes() == b.body

    if lora_preinstalled:
        lora_version['baseModel'] = 'Krea 2 Preview'
        earlier_lora = b.client.post('/api/civitai/resources/acquire', json={
            'locator': cinevivid['downloadUrl'], 'allow_unsupported_family': True,
        })
        assert earlier_lora.status_code == 202, earlier_lora.json()
        b.pending.pop()()
        lora_version['baseModel'] = 'Krea 2'

    turbo_version['baseModel'] = 'Krea 2 Turbo'
    first = _post_image_page(b, idempotency_key='krea2-image')
    assert first.status_code == 202, first.json()
    diffusion, lora = first.json()['items']
    assert diffusion['status'] == 'downloading', diffusion
    if lora_preinstalled:
        assert lora['status'] == 'already_installed' and lora['resource_ids'] == earlier_lora.json()['resource_ids']
    else:
        assert lora['status'] == 'downloading', lora
    assert [item['resource']['model_family'] for item in (diffusion, lora)] == ['krea2', 'krea2']
    assert (diffusion['resource']['resource_type'], diffusion['resource']['storage_root']) == ('diffusion_model', 'diffusion_models')
    assert (lora['resource']['resource_type'], lora['resource']['storage_root']) == ('lora', 'loras')
    diffusion_path = diffusion_root / turbo['name']
    lora_path = b.tmp / 'loras' / cinevivid['name']
    assert [item['resource']['local_path'] for item in (diffusion, lora)] == [str(diffusion_path), str(lora_path)]
    assert legacy_id not in diffusion['resource_ids']
    assert len(b.pending) == (1 if lora_preinstalled else 2)
    while b.pending:
        b.pending.pop()()
    assert diffusion_path.read_bytes() == lora_path.read_bytes() == b.body

    for options in ({}, {'idempotency_key': 'krea2-image'}):
        replay = _post_image_page(b, **options)
        assert replay.status_code == 202, replay.json()
        assert replay.json()['summary'] == {'already_installed': 2}
        assert [item['resource_ids'] for item in replay.json()['items']] == [diffusion['resource_ids'], lora['resource_ids']]
        assert not b.pending

    conflict = b.client.post('/api/civitai/resources/acquire', json=legacy_request)
    assert conflict.status_code == 409
    assert conflict.json()['detail']['code'] == 'download_idempotency_conflict'
    with database.SessionLocal() as db:
        row = db.get(DownloadedResource, legacy_id)
        assert (row.resource_type, row.storage_root, row.local_path) == ('checkpoint', 'checkpoints', str(legacy_path))
    assert legacy_path.read_bytes() == b.body


def test_krea_acquisition_refuses_an_untracked_legacy_checkpoint_download(boundary, monkeypatch):
    b = boundary
    b.model['type'] = 'Checkpoint'
    b.version['baseModel'] = 'Krea 2 Turbo'
    monkeypatch.setenv('COMFYUI_DIFFUSION_MODELS_DIR', str(b.tmp / 'diffusion_models'))
    get_settings.cache_clear()
    with database.SessionLocal() as db:
        legacy = DownloadedResource(
            provider='civitai', resource_type='checkpoint', resource_name='old-name.safetensors',
            source_url=b.file['downloadUrl'], local_path=str(b.tmp / 'checkpoints' / 'old-name.safetensors'),
            storage_root='checkpoints', model_id='10', version_id='21', civitai_file_id='32',
            file_size=len(b.body), sha256=b.sha, status='downloading',
        )
        db.add(legacy)
        db.commit()
        legacy_id = legacy.id

    response = b.client.post('/api/civitai/resources/acquire', json={'locator': 'https://civitai.com/api/download/models/21'})
    assert response.status_code == 409, response.json()
    detail = response.json()['detail']
    assert detail['code'] == 'download_legacy_untracked' and detail['resource_id'] == legacy_id
    assert not b.pending
    with database.SessionLocal() as db:
        assert db.query(DownloadJob).count() == 0
        assert db.query(DownloadedResource).one().status == 'downloading'


def test_image_page_with_unsupported_family_starts_no_job(boundary, monkeypatch):
    b = boundary
    original = httpx._client.AsyncClient
    wire = _mixed_family_wire(b, 'Unsupported Test Family')
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(wire), **kw))
    response = _post_image_page(b)
    assert response.status_code == 422
    detail = response.json()['detail']
    assert detail['code'] == 'civitai_family_unsupported'
    assert detail['details']['resources'] == [
        {'model_version_id': 99, 'model_name': 'New Checkpoint', 'model_type': 'Checkpoint', 'base_model': 'Unsupported Test Family'}]
    assert not b.pending


def test_consent_acquires_unsupported_family(boundary, monkeypatch):
    b = boundary
    original = httpx._client.AsyncClient
    wire = _mixed_family_wire(b, 'Unsupported Test Family')
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(wire), **kw))
    response = _post_image_page(b, allow_unsupported_family=True)
    assert response.status_code == 202
    assert all(item['ok'] for item in response.json()['items']) and b.pending


def test_single_model_with_unsupported_family_is_refused_unless_consented(boundary, monkeypatch):
    b = boundary
    version = {**b.version, 'baseModel': 'Unsupported Test Family'}
    original = httpx._client.AsyncClient

    def wire(request):
        if '/model-versions/' in request.url.path: return httpx.Response(200, json=version)
        if '/api/v1/models/' in request.url.path: return httpx.Response(200, json=b.model)
        return httpx.Response(200, content=b.body)
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(wire), **kw))
    locator = {'locator': 'https://civitai.com/api/download/models/21'}
    refused = b.client.post('/api/civitai/resources/acquire', json=locator)
    assert refused.status_code == 422 and refused.json()['detail']['code'] == 'civitai_family_unsupported'
    assert not b.pending
    accepted = b.client.post('/api/civitai/resources/acquire', json={**locator, 'allow_unsupported_family': True})
    assert accepted.status_code == 202 and b.pending
