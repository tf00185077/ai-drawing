"""An image page acquires each listed resource; only missing files download."""
import httpx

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


def test_image_page_with_unsupported_family_starts_no_job(boundary, monkeypatch):
    b = boundary
    original = httpx._client.AsyncClient
    wire = _mixed_family_wire(b, 'Krea 2 Turbo')
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(wire), **kw))
    response = _post_image_page(b)
    assert response.status_code == 422
    detail = response.json()['detail']
    assert detail['code'] == 'civitai_family_unsupported'
    assert detail['details']['resources'] == [
        {'model_version_id': 99, 'model_name': 'New Checkpoint', 'model_type': 'Checkpoint', 'base_model': 'Krea 2 Turbo'}]
    assert not b.pending


def test_consent_acquires_unsupported_family(boundary, monkeypatch):
    b = boundary
    original = httpx._client.AsyncClient
    wire = _mixed_family_wire(b, 'Krea 2 Turbo')
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(wire), **kw))
    response = _post_image_page(b, allow_unsupported_family=True)
    assert response.status_code == 202
    assert all(item['ok'] for item in response.json()['items']) and b.pending


def test_single_model_with_unsupported_family_is_refused_unless_consented(boundary, monkeypatch):
    b = boundary
    version = {**b.version, 'baseModel': 'Krea 2'}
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
