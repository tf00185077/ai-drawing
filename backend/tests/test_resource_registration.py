import hashlib

from app.services import civitai_resource_acquire, resource_registration
from tests.civitai_support import boundary


def test_register_hashes_binary_bytes_and_publishes_selected_file(boundary, monkeypatch):
    # CRLF and Ctrl-Z would be translated or truncated by a Windows text descriptor.
    raw = b'model\r\nweights\x1a\xff\x00end'
    digest = hashlib.sha256(raw).hexdigest()
    path = boundary.tmp / 'loras' / 'selected.safetensors'
    path.parent.mkdir()
    path.write_bytes(raw)
    boundary.file.update(hashes={'SHA256': digest}, size=len(raw))
    boundary.version.update(nsfwLevel=1, files=[boundary.file])
    monkeypatch.setattr(resource_registration, 'threading', civitai_resource_acquire.threading)

    response = boundary.client.post('/api/resources/register', json={
        'local_path': str(path), 'resource_type': 'lora', 'idempotency_key': 'binary-model',
    })
    assert response.status_code == 202, response.text
    job_id = response.json()['job_id']
    run_job, = boundary.pending
    run_job()
    job = boundary.client.get(f'/api/resources/registration-jobs/{job_id}').json()
    assert job['status'] == 'completed', job
    assert job['hashed_bytes'] == job['total_bytes'] == len(raw)
    assert [route for route, _ in boundary.seen] == [
        f'/api/v1/model-versions/by-hash/{digest}', '/api/v1/models/10',
    ]
    record = boundary.client.get(f"/api/resources/{job['resource_id']}").json()
    assert record['installed'] and record['sha256_verified']
    assert record['local_path'] == str(path)
    assert record['sha256'] == digest and record['measured_size_bytes'] == len(raw)
    assert (record['resource_type'], record['civitai_file_id']) == ('lora', '32')
