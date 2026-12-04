"""Shared Civitai acquisition fixture for the kept download and resource tests.

Only external HTTP and thread scheduling are substituted."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import httpx
import pytest
from app.config import get_settings
from app.db import database
from app.db.database import get_db
from app.db.models import DownloadedResource
from app.main import app
from app.services import civitai_resource_acquire as acquire


@pytest.fixture
def boundary(client,tmp_path,monkeypatch):
    key=tmp_path/'synthetic-key'; key.write_text('resource-fixture-key')
    monkeypatch.setenv('CIVITAI_API_KEY_FILE',str(key))
    monkeypatch.setenv('COMFYUI_LORAS_DIR',str(tmp_path/'loras'));get_settings.cache_clear()
    def db_dependency():
        with database.SessionLocal() as db: yield db
    app.dependency_overrides[get_db]=db_dependency
    monkeypatch.setattr(acquire,'SessionLocal',database.SessionLocal)
    pending=[]
    class Thread:
        def __init__(self,*,target,**kw): self.target=target
        def start(self): pending.append(self.target)
    monkeypatch.setattr(acquire,'threading',SimpleNamespace(Thread=Thread))
    body=b'selected model bytes'; sha=hashlib.sha256(body).hexdigest()
    file=dict(id=32,name='selected.safetensors',sizeKB=len(body)/1024,hashes={'SHA256':sha},
              downloadUrl='https://civitai.com/api/download/models/21?X-Amz-Signature=SIGNED',
              virusScanResult='Success',primary=True,availability=True,license={'name':'personal'},usage={'personal':True},
              metadata={'format':'SafeTensor'})
    version=dict(id=21,modelId=10,name='chosen',baseModel='Illustrious',trainedWords=[' chosen ','chosen','second'],
                 meta={'steps':27,'cfgScale':6.25},files=[dict(file,id=31,name='first.safetensors',primary=False),file])
    model=dict(id=10,type='LORA',modelVersions=[dict(version,id=20,trainedWords=['WRONG'],files=[]),version],
               allowNoCredit=True,allowCommercialUse=['None'],allowDerivatives=False,allowDifferentLicense=False)
    seen=[]; failure=[False]; original=httpx.AsyncClient
    def wire(request):
        seen.append((request.url.path,request.headers.get('authorization')))
        if '/model-versions/' in request.url.path: return httpx.Response(200,json=version)
        if '/api/v1/models/' in request.url.path: return httpx.Response(200,json=model)
        if failure[0]: return httpx.Response(403)
        return httpx.Response(200,content=body)
    monkeypatch.setattr(httpx,'AsyncClient',lambda **kw:original(transport=httpx.MockTransport(wire),**kw))
    yield SimpleNamespace(client=client,pending=pending,version=version,model=model,file=file,body=body,sha=sha,seen=seen,failure=failure,tmp=tmp_path)
    app.dependency_overrides.clear();get_settings.cache_clear()


def acquire_http(b):
    return b.client.post('/api/civitai/resources/acquire',json={'locator':'https://civitai.com/models/10?modelVersionId=21'})



def descriptor(b):
    from app.services.civitai_resource_install import inspect_civitai_resource, select_civitai_resource
    return select_civitai_resource(inspect_civitai_resource(b.model),{'civitai_file_id':32})['selected']


def seed(b, *, final=False):
    selected = descriptor(b)
    target = b.tmp/'loras'/selected['name']
    if final:
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(b.body)
    with database.SessionLocal() as db:
        row = DownloadedResource(provider='civitai', resource_type='lora',
            resource_name=selected['name'], status='planned',
            source_url=selected['download_url_identity'], model_id='10', version_id='21',
            civitai_file_id='32', sha256=b.sha, file_size=len(b.body),
            local_path=str(target), storage_root='loras', notes=' exact historical notes ')
        db.add(row); db.commit()
        return row.id, target
