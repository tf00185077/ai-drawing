"""Selected bytes -> durable registration -> existing resource authority.

Dropping hashing, atomic publication, replay binding or claim fencing breaks
these tests. Only provider HTTP and worker scheduling are synthetic.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api import resources
from app.db.database import Base, get_db
from app.db.models import DownloadedResource
from app.services import civitai_provider


@pytest.fixture
def registration(tmp_path, monkeypatch):
    from app.services import resource_registration as service
    engine = create_engine(f"sqlite:///{tmp_path/'registration.db'}", connect_args={'check_same_thread': False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    root = tmp_path/'models'; root.mkdir()
    path = root/'selected.safetensors'; path.write_bytes(b'selected complete bytes')
    key = tmp_path/'key'; key.write_text('held-registration-key')
    settings = SimpleNamespace(comfyui_checkpoints_dir=str(root), comfyui_loras_dir=str(tmp_path/'loras'),
        civitai_download_max_bytes=1024*1024, civitai_api_key_file=str(key))
    monkeypatch.setattr(service, 'get_settings', lambda: settings)
    monkeypatch.setattr(civitai_provider, 'get_settings', lambda: settings)
    tasks=[]
    class Thread:
        def __init__(self, *, target, **kw): self.target=target
        def start(self): tasks.append(self.target)
    monkeypatch.setattr(service, 'threading', SimpleNamespace(Thread=Thread))
    calls=[]
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    version={'id':12,'modelId':11,'baseModel':'Illustrious','nsfwLevel':1,'status':'Published',
        'availability':'Public','trainedWords':['PUBLIC WORD'], 'meta':{'steps':29},
        'files':[{'id':13,'name':'provider.safetensors','hashes':{'SHA256':sha},
            'size':path.stat().st_size,'metadata':{'format':'SafeTensor'},'pickleScanResult':'Success',
            'virusScanResult':'Success','downloadUrl':'https://civitai.com/api/download/models/12?token=held-signed'}]}
    model={'id':11,'type':'Checkpoint','nsfw':False,'allowNoCredit':True,'allowCommercialUse':['Image'],
           'allowDerivatives':True,'allowDifferentLicense':True}
    def send(client, request, **kw):
        async def result():
            calls.append(str(request.url))
            assert request.method=='GET'
            assert str(request.url).startswith('https://civitai.com/api/v1/')
            payload=model if request.url.path=='/api/v1/models/11' else version
            return httpx.Response(200,json=deepcopy(payload),request=request)
        return result()
    monkeypatch.setattr(httpx.AsyncClient,'send',send)
    app=FastAPI(); app.include_router(resources.router)
    def dependency():
        with factory() as db: yield db
    app.dependency_overrides[get_db]=dependency
    yield SimpleNamespace(client=TestClient(app),factory=factory,engine=engine,root=root,path=path,
        settings=settings,tasks=tasks,calls=calls,version=version,model=model,sha=sha,service=service)
    engine.dispose()


@pytest.mark.parametrize('role',['checkpoint','lora'])
async def test_registered_entry_wait_reads_and_real_resource_graph(registration,monkeypatch,role):
    from app.api import generate
    from app.core import queue
    from .test_resource_generation import call, Execution
    r=registration
    r.client.app.include_router(generate.router)
    r.settings.comfyui_loras_dir=str(r.root)
    r.settings.gallery_dir=str(r.root/'gallery')
    monkeypatch.setattr(generate,'get_settings',lambda:r.settings)
    monkeypatch.setattr(queue,'SessionLocal',r.factory)
    queue._reset_for_test()
    try:
        # Always register a checkpoint first; then the optional selected LoRA.
        first=await call(r,'resource_register',{'resource_type':'checkpoint','local_path':str(r.path),'idempotency_key':'checkpoint'})
        assert first['ok'],first
        r.tasks.pop()()
        complete=await call(r,'wait_for_job',{'job_id':first['data']['job_id'],'timeout_seconds':1})
        assert complete['ok'],complete
        checkpoint=complete['data']['resource_id']; loras=[]
        if role=='lora':
            r.path=r.root/'lora.safetensors'; r.path.write_bytes(b'LoRA bytes')
            r.model['type']='LORA'; r.model['id']=22; r.version['id']=23; r.version['modelId']=22
            # The fixture's model transport recognizes one fixed parent route.
            r.version['modelId']=11; r.model['id']=11
            r.version['files'][0].update(id=24,size=len(b'LoRA bytes'),hashes={'SHA256':hashlib.sha256(b'LoRA bytes').hexdigest()})
            admitted=await call(r,'resource_register',{'resource_type':'lora','local_path':str(r.path),'idempotency_key':'lora'})
            assert admitted['ok'],admitted
            r.tasks.pop()()
            done=await call(r,'wait_for_job',{'job_id':admitted['data']['job_id'],'timeout_seconds':1})
            assert done['ok'],done
            loras=[{'resource_id':done['data']['resource_id'],'strength_model':0.6}]
        record=await call(r,'resource_records',{'resource_id':checkpoint})
        assert record['ok'] and record['data']['sha256_verified'] is True
        result=await call(r,'generate',{'prompt':'cup','seed':17,'resource_selection':{'checkpoint_id':checkpoint,'loras':loras}})
        assert result['ok'],result
        execution=Execution(); queue._process_pending(execution)
        graph=execution.graphs[0]
        assert graph['4']['inputs']['ckpt_name']=='selected.safetensors'
        assert graph['6']['inputs']['text']=='PUBLIC WORD, cup'
        assert graph['3']['inputs']['steps']==29 and graph['3']['inputs']['seed']==17
        if role=='lora': assert graph['10']['inputs']['lora_name']=='lora.safetensors'
        with r.factory() as db:
            assert db.get(DownloadedResource,checkpoint).id==checkpoint
    finally: queue._reset_for_test()


def start(r, key='one', **overrides):
    return r.client.post('/api/resources/register',json={'resource_type':'checkpoint',
        'local_path':str(r.path),'idempotency_key':key,**overrides})


def status(r, job):
    return r.client.get('/api/resources/registration-jobs/'+job).json()


def test_hash_publication_and_db_only_replay(registration):
    r=registration; before=r.path.stat(); raw=r.path.read_bytes()
    response=start(r); assert response.status_code==202, response.text
    queued=response.json(); job=queued['job_id']
    assert queued['status']=='queued' and queued['resource_id'] is None and not r.calls
    assert len(r.tasks)==1
    with r.factory() as db: assert db.query(DownloadedResource).count()==0
    r.tasks.pop()()
    done=status(r,job)
    assert done['status']=='completed' and done['job_domain']=='resource_registration'
    assert done['hashed_bytes']==done['total_bytes']==len(raw)
    row=r.client.get('/api/resources/'+str(done['resource_id'])).json()
    assert (row['sha256'],row['sha256_verified'],row['measured_size_bytes'])==(r.sha,True,len(raw))
    assert row['trigger_words']==['PUBLIC WORD'] and row['model_family']=='sdxl'
    assert r.calls==['https://civitai.com/api/v1/model-versions/by-hash/'+r.sha,'https://civitai.com/api/v1/models/11']
    assert start(r).json()==done
    assert status(r,job)==done and not r.tasks and len(r.calls)==2
    assert r.path.read_bytes()==raw and r.path.stat().st_mtime_ns==before.st_mtime_ns
    with r.factory() as db:
        saved=db.get(DownloadedResource,done['resource_id'])
        assert saved.downloaded_at is None and saved.resolved_download_url is None
        assert 'acquisition' not in json.loads(saved.metadata_json)['source_evidence']
        assert all(v not in json.dumps([row,done,saved.metadata_json]) for v in ('held-registration-key','held-signed','downloadUrl'))


@pytest.mark.parametrize('change',[{'idempotency_key':None},{'include_nsfw':None},{'include_nsfw':'false'},
    {'resource_type':'vae'},{'local_path':'relative.safetensors'},{'local_path':['held-input']},
    {'sha256':'held-input'},{'held-input':'held-input'},{'idempotency_key':'bad key'}])
def test_strict_request_has_no_effect(registration,change):
    r=registration; result=start(r,**change)
    assert result.status_code==422 and result.json()['detail']['code']=='invalid_resource_registration'
    assert 'held-input' not in result.text and not r.tasks and not r.calls


def test_join_binds_each_key_busy_and_conflict(registration):
    r=registration; one=start(r).json(); two=start(r,'joined').json()
    assert one==two and len(r.tasks)==1
    assert start(r,'one',include_nsfw=True).status_code==409
    other=r.root/'other.safetensors'; other.write_bytes(b'other')
    busy=start(r,'different',local_path=str(other)); assert busy.status_code==409
    assert busy.json()['detail']['code']=='resource_registration_busy'
    r.tasks.pop()()
    assert start(r,'joined').json()==status(r,one['job_id']) and len(r.calls)==2


@pytest.mark.parametrize('failure',['hash','size','ambiguous','restricted','mature','type','scan','changed'])
def test_failed_lookup_never_publishes_or_changes_models(registration,failure):
    r=registration; original=r.path.read_bytes()
    if failure=='hash': r.version['files'][0]['hashes']['SHA256']='a'*64
    if failure=='size': r.version['files'][0]['size']=99
    if failure=='ambiguous': r.version['files']*=2
    if failure=='restricted': r.version['availability']='Private'
    if failure=='mature': r.model['nsfw']=True
    if failure=='type': r.model['type']='LORA'
    if failure=='scan': r.version['files'][0]['virusScanResult']='Danger'
    job=start(r).json()['job_id']
    if failure=='changed': r.path.write_bytes(b'changed')
    r.tasks.pop()()
    done=status(r,job)
    assert done['status']=='failed' and done['resource_id'] is None and done['error']['hint']
    with r.factory() as db: assert db.query(DownloadedResource).count()==0
    assert r.path.read_bytes()==(b'changed' if failure=='changed' else original)
    assert start(r,'retry').status_code==202
