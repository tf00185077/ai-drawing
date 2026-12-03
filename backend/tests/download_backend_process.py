"""Actual disposable Backend lifespan; external HTTP and other domains isolated."""
from test_support import activate
activate()

import hashlib
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

path, mode, receipt = sys.argv[1:4]
root = Path(path).parent
os.environ.update(DATABASE_URL='sqlite:///' + path,
                  COMFYUI_LORAS_DIR=str(root / 'models'),
                  CIVITAI_DOWNLOAD_MAX_BYTES=str(3 * 1024 * 1024),
                  CIVITAI_DOWNLOAD_FREE_SPACE_FLOOR_BYTES='1')

import httpx
from fastapi.testclient import TestClient
from app import main
from app.db import database
from app.db.models import DownloadJob, DownloadComponent
from app.services import civitai_resource_acquire as acquire, download_jobs

# Download persistence/startup is real. Unrelated generation/training/watchers
# are outside this test and must not start threads, external clients or scans.
main.start_watching = main.start_queue_worker = main.start_comfyui_watcher = lambda: None
main.lora_trainer.ensure_worker = lambda: None
main.stop_watching = main.stop_queue_worker = main.stop_comfyui_watcher = main.lora_trainer.stop_worker = lambda **kw: True

body = b'R' * (1024 * 1024) + b'final selected bytes'
versions = {}
for vid, name in [(21, 'complete'), (22, 'queued'), (23, 'running')]:
    versions[vid] = {'id': vid, 'modelId': 10, 'baseModel': 'Illustrious', 'files': [{
        'id': vid + 100, 'name': name + '.safetensors', 'size': len(body),
        'hashes': {'SHA256': hashlib.sha256(body).hexdigest()},
        'downloadUrl': 'https://civitai.com/api/download/models/' + str(vid), 'virusScanResult': 'Success'}]}

class Body(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield body[:1024 * 1024]
        yield body[1024 * 1024:]


def wire(request):
    if mode == 'backend-restart':
        (root / 'replay-attempt.txt').write_text('unexpected request')
        raise AssertionError('Backend restart must not replay any provider request')
    if '/model-versions/' in request.url.path:
        return httpx.Response(200, json=versions[int(request.url.path.rsplit('/', 1)[1])])
    if '/api/v1/models/' in request.url.path:
        return httpx.Response(200, json={'id': 10, 'type': 'LORA'})
    with (root / 'body-requests.txt').open('a') as target:
        target.write(request.url.path + '\n')
    return httpx.Response(200, stream=Body())

original_client = httpx.AsyncClient
httpx.AsyncClient = lambda **kw: original_client(transport=httpx.MockTransport(wire), **kw)
pending = []
class Thread:
    def __init__(self, *, target, **kw): self.target = target
    def start(self): pending.append(self.target)
acquire.threading = SimpleNamespace(Thread=Thread)

with TestClient(main.app) as client:
    def snapshot():
        with database.SessionLocal() as db:
            identities = [j.id for j in db.query(DownloadJob).order_by(DownloadJob.created_at)]
        values = []
        for identity in identities:
            response = client.get('/api/civitai/download-jobs/' + identity)
            assert response.status_code == 200, response.text
            values.append(response.json())
        return {'jobs': values}

    if mode == 'backend-restart':
        Path(receipt).write_text(json.dumps(snapshot()))
    else:
        for vid in (21, 22, 23):
            response = client.post('/api/civitai/resources/acquire', json={'locator': str(vid)})
            assert response.status_code == 202, response.text
            if vid == 21: pending.pop()()
        original_commit = database.SessionLocal.class_.commit
        def commit(db):
            mid_write = any(isinstance(c, DownloadComponent) and c.status == 'running'
                            and c.downloaded_bytes == 1024 * 1024 for c in db.dirty)
            original_commit(db)
            if mid_write:
                Path(receipt).write_text(json.dumps(snapshot()))
                time.sleep(30)  # parent kills this exact disposable process
        database.SessionLocal.class_.commit = commit
        pending.pop()()  # run the last admitted job; leave the other queued
        raise AssertionError('parent should kill at the committed partial')
