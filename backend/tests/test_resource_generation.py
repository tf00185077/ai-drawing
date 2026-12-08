"""Resource IDs across registered MCP, real routes/SQLite/queue/compiler/recording.
Only HTTP transport and ComfyUI execution/output bytes are synthetic.
"""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
import httpx
from PIL import Image
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api import generate, gallery
from app.core import queue, workflow, resources
from app.db.database import Base, get_db
from app.db.models import DownloadedResource, GeneratedArtifact
from app.schemas.resources import ResourceMetadata
from app.services import civitai_provider, civitai_resource_acquire, civitai_safe_download, resource_records


@pytest.fixture
def rig(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path/'fixture.db'}", connect_args={'check_same_thread': False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    roots = [tmp_path/'checkpoints', tmp_path/'loras']
    for root in roots: root.mkdir()
    output=tmp_path/'gallery'; output.mkdir()
    settings=SimpleNamespace(comfyui_checkpoints_dir=str(roots[0]), comfyui_loras_dir=str(roots[1]),
        gallery_dir=str(output),controlnet_default_pose_image='',lora_sdxl=False)
    key_file=tmp_path/'synthetic-key'; key_file.write_text('held-auth')
    settings.civitai_api_key_file=str(key_file)
    monkeypatch.setattr(civitai_provider,'get_settings',lambda:settings)
    assert civitai_provider.resolve_credentials()=='Bearer held-auth'
    monkeypatch.setattr(generate,'get_settings',lambda:settings)
    monkeypatch.setattr(queue,'get_settings',lambda:settings)
    monkeypatch.setattr(gallery,'get_settings',lambda:settings)
    monkeypatch.setattr(queue,'SessionLocal',factory)
    app=FastAPI(); app.include_router(generate.router); app.include_router(gallery.router)
    def db_dep():
        with factory() as db: yield db
    app.dependency_overrides[get_db]=db_dep
    client=TestClient(app)
    writes=[]
    @event.listens_for(engine,'before_cursor_execute')
    def sql(_conn,_cursor,statement,_params,_ctx,_many):
        if statement.lstrip().upper().startswith(('INSERT','UPDATE','DELETE')): writes.append(statement)
    monkeypatch.setenv('MCP_TEST_PYTHON',os.environ.get('MCP_TEST_PYTHON') or str(Path(__file__).resolve().parents[2]/'mcp-server/.venv/bin/python'))
    queue._reset_for_test()
    def add(role,root,filename):
        path=root/filename; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(b'fixture model')
        snap=ResourceMetadata(origin='civitai_provider',base_model='Illustrious',trigger_words=['DO NOT APPEND'],
            recommended_parameters={'steps':{'value':99,'source_field':'steps'}},
            source_evidence={'internal':'held-note','url':'https://download.invalid/?signature=held-signature','authorization':'held-auth'})
        with factory() as db:
            row=DownloadedResource(resource_name='public name',resource_type=role,source_url='https://source.invalid/',
                resolved_download_url='https://download.invalid/?signature=held-signature',local_path=str(path),status='installed',sha256=('a' if role=='checkpoint' else 'b')*64,
                file_size=13,metadata_json=snap.model_dump_json(),notes='held-note')
            db.add(row); db.commit(); return row.id
    checkpoint=add('checkpoint',roots[0],'selected.safetensors')
    lora=add('lora',roots[1],'AI-Drawing/run/selected.safetensors')
    writes.clear()
    effects={key:0 for key in ('queue','provider','download','acquire','resource_write','comfyui','model_read','inventory')}
    def forbidden(key):
        def invoke(*args,**kwargs):
            effects[key]+=1
            raise AssertionError('forbidden effect: '+key)
        return invoke
    monkeypatch.setattr(civitai_provider.ProviderOperation,'get_json',forbidden('provider'))
    monkeypatch.setattr(civitai_provider.ProviderDownloadTransport,'get',forbidden('download'))
    monkeypatch.setattr(civitai_safe_download,'safe_download',forbidden('download'))
    monkeypatch.setattr(civitai_resource_acquire,'start_acquisition',forbidden('acquire'))
    monkeypatch.setattr(resource_records,'publish_metadata',forbidden('resource_write'))
    monkeypatch.setattr(queue,'get_generation_client',forbidden('comfyui'))
    monkeypatch.setattr(queue,'default_checkpoint',forbidden('inventory'))
    monkeypatch.setattr(resources,'lora_catalog',forbidden('inventory'))
    monkeypatch.setattr(generate,'list_checkpoints',forbidden('inventory'))
    monkeypatch.setattr(generate,'list_loras',forbidden('inventory'))
    original_iterdir=Path.iterdir
    def targeted_only(path):
        if any(path.absolute().is_relative_to(root.absolute()) for root in roots):
            return forbidden('inventory')()
        return original_iterdir(path)
    monkeypatch.setattr(Path,'iterdir',targeted_only)
    original_submit=generate.submit
    def counted_submit(params):
        effects['queue']+=1
        return original_submit(params)
    monkeypatch.setattr(generate,'submit',counted_submit)
    readable_models=set()
    original_open=Path.open
    def bounded_open(path, *args, **kwargs):
        mode = args[0] if args else kwargs.get('mode', 'r')
        if (path not in readable_models and path.suffix in ('.safetensors', '.ckpt', '.pth')
                and not any(flag in mode for flag in 'wax+')):
            return forbidden('model_read')()
        return original_open(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',bounded_open)
    yield SimpleNamespace(client=client,factory=factory,engine=engine,roots=roots,settings=settings,
        checkpoint=checkpoint,lora=lora,writes=writes,effects=effects,tmp=tmp_path,output=output,
        readable_models=readable_models)
    queue._reset_for_test(); engine.dispose()


async def call(rig,name,args):
    root=Path(__file__).resolve().parents[2]
    interpreter=os.environ.get('MCP_TEST_PYTHON') or str(root/'mcp-server/.venv/bin/python')
    child=root/'backend/tests/fixtures/resource_generation_mcp.py'
    env={k:os.environ[k] for k in ('PATH','TMPDIR','AI_DRAWING_TEST_ROOT','AI_DRAWING_TEST_CONFIGURED','PYTEST_DISABLE_PLUGIN_AUTOLOAD','PYTHONDONTWRITEBYTECODE') if k in os.environ}
    with subprocess.Popen([interpreter,'-I','-S','-B',str(root/'tools/offline_pytest.py'),'--script',str(child)],
                          env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) as process:
        process.stdin.write(json.dumps([name,args])+'\n'); process.stdin.flush()
        while True:
            line=process.stdout.readline()
            assert line,process.stderr.read()
            message=json.loads(line)
            if 'result' in message:
                result=message['result']; break
            request=message['request']
            response=rig.client.request(request['method'],request['path'],content=request['body'],headers={'content-type':'application/json'})
            process.stdin.write(json.dumps({'status':response.status_code,'body':response.json()})+'\n'); process.stdin.flush()
        assert process.wait(timeout=20)==0,process.stderr.read()
    return result


def selection(rig,with_lora=False):
    return {'checkpoint_id':rig.checkpoint,'loras':[{'resource_id':rig.lora,'strength_model':0.6,'strength_clip':0.4}] if with_lora else []}


class Execution:
    def __init__(self): self.graphs=[]
    def submit_prompt(self,graph): self.graphs.append(deepcopy(graph)); return 'synthetic-prompt'
    def get_queue(self): return {'queue_running':[],'queue_pending':[]}
    def get_history(self,prompt_id):
        return {prompt_id:{'status':{'status_str':'success'},'outputs':{'9':{'images':[{'filename':'fixture.png','subfolder':'','type':'output'}]}}}}
    def fetch_image(self,*args,**kwargs):
        stream=BytesIO(); Image.new('RGB',(2,2),'red').save(stream,format='PNG'); return stream.getvalue()


@pytest.mark.parametrize('with_lora',[False,True])
async def test_registered_ids_compile_exact_loaders_and_record_detached_binding(rig,monkeypatch,caplog,with_lora):
    request={'prompt':'explicit cup','negative_prompt':'blur','seed':123,'steps':13,'cfg':5.5,
        'resource_selection':selection(rig,with_lora)}
    result=await call(rig,'generate',request)
    assert result['ok'],result
    data=result['data']; binding=deepcopy(data['resource_binding']); job=data['job_id']
    assert binding=={'schema_version':1,'template':'default_lora' if with_lora else 'default','model_family':'sdxl',
        'checkpoint':{'resource_id':rig.checkpoint,'locator':'selected.safetensors','sha256':'a'*64,'sha256_verified':None},
        'loras':[{'resource_id':rig.lora,'locator':'AI-Drawing/run/selected.safetensors','sha256':'b'*64,
                  'sha256_verified':None,'strength_model':0.6,'strength_clip':0.4}] if with_lora else [],
        'application':{'apply_trigger_words':True,'apply_recommended_parameters':True,
            'trigger_words':[{'word':'DO NOT APPEND','resource_id':rig.checkpoint}], 'parameters':[],
            'skipped':[{'parameter':'steps','resource_id':resource_id,'reason':'caller_override'}
                       for resource_id in ([rig.checkpoint,rig.lora] if with_lora else [rig.checkpoint])]}}
    data['resource_binding']['checkpoint']['locator']='response-mutation'
    pending=queue.get_job_status(job); assert pending['resource_binding']==binding
    pending['resource_binding']['checkpoint']['locator']='status-mutation'
    # Canonical rows may change after admission, without reselecting/relabeling.
    with rig.factory() as db:
        row=db.get(DownloadedResource,rig.checkpoint); row.local_path='missing'; row.sha256='c'*64; db.commit()
    monkeypatch.setattr(queue,'load_template',lambda *args:pytest.fail('admitted graph must not reload'))
    execution=Execution(); queue._process_pending(execution)
    running=rig.client.get(f'/api/generate/job/{job}').json(); assert running['resource_binding']==binding
    assert (await call(rig,'job_status',{'job_id':job}))['data']['resource_binding']==binding
    graph=execution.graphs[0]
    assert graph['4']['inputs']['ckpt_name']=='selected.safetensors'
    loaders=[n for n in graph.values() if n['class_type'].startswith('LoraLoader')]
    assert len(loaders)==int(with_lora)
    if with_lora:
        assert loaders[0]['inputs']['lora_name']=='AI-Drawing/run/selected.safetensors'
        assert (loaders[0]['inputs']['strength_model'],loaders[0]['inputs']['strength_clip'])==(.6,.4)
    assert graph['6']['inputs']['text']=='DO NOT APPEND, explicit cup'
    assert graph['3']['inputs']['steps']==13 and graph['3']['inputs']['cfg']==5.5 and graph['3']['inputs']['seed']==123
    queue._check_running_complete(execution)
    status=rig.client.get(f'/api/generate/job/{job}').json()
    assert status['status']=='completed' and status['resource_binding']==binding
    assert (await call(rig,'job_status',{'job_id':job}))['data']['resource_binding']==binding
    artifact=status['artifacts'][0]
    detail=await call(rig,'gallery_get',{'artifact_id':artifact['id']})
    assert detail['ok'],detail
    assert json.loads(detail['data']['workflow_metadata']['metadata_json'])['resource_binding']==binding
    with rig.factory() as db:
        stored=json.loads(db.get(GeneratedArtifact,artifact['id']).metadata_json)
        assert stored['resource_binding']==binding
    public=json.dumps([data,running,status,detail,stored])+caplog.text
    assert all(held not in public for held in ('held-note','held-signature','held-auth'))

def trained_lora(rig, *, measured=True):
    with rig.factory() as db:
        row = db.get(DownloadedResource, rig.lora)
        path = Path(row.local_path)
        model_hash = sha256(b'fixture model').hexdigest()
        row.provider = resource_records.LOCAL_TRAINING_PROVIDER
        row.resource_name = 'Portrait Study'
        row.source_url = 'local-training:fixture-train'
        row.sha256 = model_hash
        row.file_size = path.stat().st_size
        verification = resource_records.measured_evidence(path, row.file_size, model_hash) if measured else None
        row.metadata_json = ResourceMetadata(
            origin='local_training', base_model='Illustrious', training_job_id='fixture-train',
            trigger_words=['hnkblue'], verification=verification,
        ).model_dump_json()
        db.commit()
    rig.settings.comfyui_base_url = 'http://127.0.0.1:8188'
    rig.readable_models.add(path)
    rig.writes.clear()
    return path, model_hash


@pytest.mark.parametrize('damage', ['missing_evidence', 'changed_bytes'])
def test_local_training_requires_current_verified_bytes(rig, damage):
    path, _ = trained_lora(rig, measured=damage != 'missing_evidence')
    if damage == 'changed_bytes':
        original = path.stat()
        path.write_bytes(b'changed model')
        os.utime(path, ns=(original.st_atime_ns, original.st_mtime_ns))
        with rig.factory() as db:
            record = resource_records.project_resource(db.get(DownloadedResource, rig.lora))
            assert record.sha256_verified is True, 'exercise changed bytes with unchanged stat evidence'

    response = rig.client.post('/api/generate/', json={'prompt': 'portrait', 'resource_selection': selection(rig, True)})

    assert response.status_code == 409, response.text
    error = response.json()['detail']
    assert error['code'] == 'resource_unavailable' and 'training' in error['hint']
    assert error['details'] == {'reason': 'training_publication_unverified'}
    assert not queue._pending and not rig.writes and not any(rig.effects.values())
    with rig.factory() as db:
        assert db.get(DownloadedResource, rig.lora).local_path == str(path)


def test_local_training_records_native_loader_and_trigger_in_gallery(rig):
    _, model_hash = trained_lora(rig)
    response = rig.client.post('/api/generate/', json={'prompt': 'portrait', 'resource_selection': selection(rig, True)})
    assert response.status_code == 201, response.text
    job_id = response.json()['job_id']
    execution = Execution()
    queue._process_pending(execution)
    queue._check_running_complete(execution)
    status = rig.client.get(f'/api/generate/job/{job_id}').json()
    assert status['status'] == 'completed'
    artifact_id = status['artifacts'][0]['id']
    artifact = rig.client.get(f'/api/gallery/artifacts/{artifact_id}').json()
    workflow = json.loads(artifact['workflow_json'])
    binding = json.loads(artifact['metadata_json'])['resource_binding']
    locator = os.sep.join(('AI-Drawing', 'run', 'selected.safetensors'))
    assert workflow['10']['inputs']['lora_name'] == locator
    assert workflow['10']['inputs']['strength_model'] == 0.6
    assert workflow['6']['inputs']['text'] == 'DO NOT APPEND, hnkblue, portrait'
    assert binding['loras'] == [{
        'resource_id': rig.lora, 'locator': locator, 'sha256': model_hash, 'sha256_verified': True,
        'strength_model': 0.6, 'strength_clip': 0.4,
    }]
    assert {'word': 'hnkblue', 'resource_id': rig.lora} in binding['application']['trigger_words']



BAD_SHAPES=[{}, {'checkpoint_id':True,'loras':[]},{'checkpoint_id':'1','loras':[]},
    {'checkpoint_id':1}, {'checkpoint_id':1,'loras':None}, {'checkpoint_id':1,'loras':[{'resource_id':2,'extra':'held-auth'}]},
    {'checkpoint_id':1,'loras':[{'resource_id':2,'strength_model':'1'}]},
    {'checkpoint_id':1,'loras':[{'resource_id':2,'strength_model':True}]},
    {'checkpoint_id':1,'loras':[{'resource_id':2,'strength_clip':3}]},
    {'checkpoint_id':1,'loras':[],'binding':'held-auth'}]


@pytest.mark.parametrize('bad',BAD_SHAPES)
def test_backend_closed_shapes_safe_pre_admission(rig,bad):
    response=rig.client.post('/api/generate/',json={'prompt':'cup','resource_selection':bad})
    assert response.status_code==422,response.text
    assert response.json()['detail']['code']=='invalid_resource_selection'
    assert response.json()['detail']['hint'] and 'held-auth' not in response.text
    assert not queue._pending and not rig.writes and not any(rig.effects.values())


@pytest.mark.parametrize('extra',[{'checkpoint':''},{'lora':''},{'loras':[]},{'lora_strength':0},
    {'diffusion_model':''},{'text_encoder':''},{'vae':''},{'character':''},{'style':''},
    {'execution_target':'worker'},{'batch_size':2},{'batch_seed_mode':'independent'},
    {'mode':'custom_workflow','workflow':'{}'}])
async def test_registered_conflicts_never_admit(rig,extra):
    result=await call(rig,'generate',{'prompt':'cup','resource_selection':selection(rig),**extra})
    assert not result['ok'],result
    assert result['error']['code'] in ('invalid_resource_selection','request_validation_failed')
    assert result['error']['hint']
    assert not queue._pending and not rig.writes and not any(rig.effects.values())


@pytest.mark.parametrize('case,code,status',[
    ('missing','resource_not_found',404),('wrong_role','resource_unavailable',409),('planned','resource_unavailable',409),
    ('missing_path','resource_unavailable',409),('outside','resource_unavailable',409),('escape','resource_unavailable',409),
    ('ambiguous','resource_unavailable',409),('family','no_matching_workflow',409),('malformed','no_matching_workflow',409),
    ('template','no_matching_workflow',409)])
async def test_resolution_errors_are_fixed_and_effect_free(rig,case,code,status):
    chosen=selection(rig)
    if case=='missing': chosen['checkpoint_id']=999
    elif case=='template': pass
    else:
        with rig.factory() as db:
            row=db.get(DownloadedResource,rig.checkpoint)
            if case=='wrong_role': row.resource_type='lora'
            if case=='planned': row.status='planned'
            if case=='missing_path': row.local_path=str(rig.roots[0]/'absent.safetensors')
            if case in ('outside','escape'):
                outside=rig.tmp/'outside.safetensors'; outside.write_bytes(b'outside')
                row.local_path=str(outside)
                if case=='escape':
                    link=rig.roots[0]/'escape.safetensors'; link.symlink_to(outside); row.local_path=str(link)
            if case=='ambiguous':
                other=rig.tmp/'other'; other.mkdir(); (other/'selected.safetensors').write_bytes(b'namesake')
                rig.settings.comfyui_checkpoints_dir+=','+str(other)
            if case=='family': row.metadata_json=ResourceMetadata(origin='civitai_provider',base_model='Flux').model_dump_json()
            if case=='malformed': row.metadata_json='{"base_model":"held-auth"}'; row.notes='{"base_model":"SDXL 1.0"}'
            db.commit()
    rig.writes.clear()
    body={'prompt':'cup','resource_selection':chosen}
    if case=='template': body['template']='default_lora'
    result=await call(rig,'generate',body)
    assert not result['ok'],result
    assert result['error']['code']==code and result['error']['hint']
    assert not queue._pending and not rig.writes and not any(rig.effects.values())
    response=rig.client.post('/api/generate/',json=body)
    assert response.status_code==status and response.json()['detail']['code']==code
    assert 'held-auth' not in response.text


async def test_registered_status_keeps_binding_on_failure(rig):
    result=await call(rig,'generate',{'prompt':'cup','resource_selection':selection(rig)})
    binding=result['data']['resource_binding']; job=result['data']['job_id']
    queued=await call(rig,'job_status',{'job_id':job})
    assert queued['data']['resource_binding']==binding
    class Failure(Execution):
        def submit_prompt(self,graph): raise RuntimeError('synthetic ComfyUI failure')
    queue._process_pending(Failure())
    failed=await call(rig,'job_status',{'job_id':job})
    assert not failed['ok'] and failed['error']['details']['resource_binding']==binding
    status=queue.get_job_status(job); status['resource_binding']['checkpoint']['locator']='mutated'
    assert queue.get_job_status(job)['resource_binding']==binding


@pytest.mark.parametrize('endpoint,extra',[('/api/generate/',{'mode':'custom_workflow'}),
    ('/api/generate/',{'character':''}),('/api/generate/',{'style':''}),
    ('/api/generate/',{'resource_binding':{'checkpoint':{'locator':'held-auth'}}}),
    ('/api/generate/custom',{'workflow':{}})])
def test_backend_rejects_ignored_new_mode_fields(rig,endpoint,extra):
    response=rig.client.post(endpoint,json={'prompt':'cup','resource_selection':selection(rig),**extra})
    assert response.status_code==422 and response.json()['detail']['code']=='invalid_resource_selection'
    assert 'held-auth' not in response.text
    assert not queue._pending and not rig.writes and not any(rig.effects.values())


@pytest.mark.parametrize('fault',['missing_manifest','malformed_manifest','deprecated','wrong_family','wrong_io',
    'missing_graph','model_only','extra_loader','unwired_model','unwired_clip','missing_strength','invalid_graph'])
async def test_manifest_and_actual_loader_wiring_fail_before_admission(rig,monkeypatch,fault):
    folder=rig.tmp/'workflows'; folder.mkdir()
    for suffix in ('.json','.meta.json'):
        (folder/('default_lora'+suffix)).write_bytes((workflow.WORKFLOWS_DIR/('default_lora'+suffix)).read_bytes())
    manifest=folder/'default_lora.meta.json'; graph=folder/'default_lora.json'
    if fault=='missing_manifest': manifest.unlink()
    elif fault=='malformed_manifest': manifest.write_text('{bad held-auth')
    elif fault in ('deprecated','wrong_family','wrong_io'):
        raw=json.loads(manifest.read_text())
        raw.update({'deprecated':True} if fault=='deprecated' else {'model_family':'anima'} if fault=='wrong_family' else {'io':['image']})
        manifest.write_text(json.dumps(raw))
    elif fault=='missing_graph': graph.unlink()
    else:
        raw=json.loads(graph.read_text())
        if fault=='model_only': raw['10']['class_type']='LoraLoaderModelOnly'
        if fault=='extra_loader': raw['11']=deepcopy(raw['10'])
        if fault=='unwired_model': raw['3']['inputs']['model']=['4',0]
        if fault=='unwired_clip': raw['6']['inputs']['clip']=['4',1]
        if fault=='missing_strength': del raw['10']['inputs']['strength_clip']
        if fault=='invalid_graph': raw=[]
        graph.write_text(json.dumps(raw))
    monkeypatch.setattr(workflow,'WORKFLOWS_DIR',folder)
    result=await call(rig,'generate',{'prompt':'cup','resource_selection':selection(rig,True)})
    assert not result['ok'] and result['error']['code']=='no_matching_workflow',result
    assert not queue._pending and not rig.writes and not any(rig.effects.values())


async def test_unsupported_family_returns_supported_workflows_before_admission(rig, monkeypatch):
    # Catch dropping the supported list, or admitting an unmapped/template-less family.
    folder = rig.tmp / 'supported-workflows'; folder.mkdir()
    for name in ('default', 'default_lora'):
        for suffix in ('.json', '.meta.json'):
            (folder / (name + suffix)).write_bytes((workflow.WORKFLOWS_DIR / (name + suffix)).read_bytes())
    monkeypatch.setattr(workflow, 'WORKFLOWS_DIR', folder)
    monkeypatch.setitem(resource_records.WORKFLOW_FAMILIES, 'sd 1.5', 'sd15')
    for base in ('Flux', 'SD 1.5'):
        with rig.factory() as db:
            db.get(DownloadedResource, rig.checkpoint).metadata_json = ResourceMetadata(
                origin='civitai_provider', base_model=base).model_dump_json()
            db.commit()
        rig.writes.clear()
        result = await call(rig, 'generate', {'prompt': 'cup', 'resource_selection': selection(rig)})
        assert not result['ok'] and result['error']['code'] == 'no_matching_workflow', result
        assert result['error']['details']['supported_families'] == ['sdxl']
        assert not queue._pending and not rig.writes and not any(rig.effects.values())


def test_queue_admission_detaches_selection_binding_and_graph(rig):
    response=rig.client.post('/api/generate/',json={'prompt':'cup','resource_selection':selection(rig,True)})
    assert response.status_code==201
    admitted=queue._pending.pop().params
    expected=deepcopy(admitted['resource_binding'])
    job=queue.submit(admitted)
    admitted['resource_binding']['checkpoint']['locator']='mutated'
    admitted['resource_selection']['loras'].clear()
    admitted['loras'][0]['name']='mutated'
    admitted['resolved_resource_workflow']['4']['inputs']['ckpt_name']='mutated'
    assert queue.get_job_status(job)['resource_binding']==expected
    assert queue._pending[0].params['resource_selection']['loras']
    execution=Execution(); queue._process_pending(execution)
    assert execution.graphs[0]['4']['inputs']['ckpt_name']=='selected.safetensors'
    assert execution.graphs[0]['10']['inputs']['lora_name']=='AI-Drawing/run/selected.safetensors'


@pytest.mark.parametrize('field,value',[('strength_model',True),('strength_clip',None),('strength_model','1'),
    ('strength_model',-1),('strength_clip',float('inf')),('strength_model',float('nan'))])
def test_strengths_reject_nonfinite_coercion_and_null(rig,field,value):
    # JSON transports cannot represent NaN/Infinity. Exercise actual schema for
    # those inputs; finite JSON cases cross the real safe-validation route.
    chosen=selection(rig,True); chosen['loras'][0][field]=value
    if isinstance(value,float) and not __import__('math').isfinite(value):
        from app.schemas.generate import GenerateRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError): GenerateRequest.model_validate({'prompt':'cup','resource_selection':chosen})
    else:
        response=rig.client.post('/api/generate/',json={'prompt':'cup','resource_selection':chosen})
        assert response.status_code==422
        assert response.json()['detail']['code']=='invalid_resource_selection'
    assert not queue._pending and not rig.writes and not any(rig.effects.values())


@pytest.mark.parametrize('case',['missing_selected_namesake','directory','broken_link','escaping_parent','lora_ambiguous',
    'lora_family','lora_wrong_role','lora_missing'])
async def test_exact_selected_path_and_lora_authority(rig,case):
    chosen=selection(rig,True)
    with rig.factory() as db:
        checkpoint=db.get(DownloadedResource,rig.checkpoint); lora=db.get(DownloadedResource,rig.lora)
        if case=='missing_selected_namesake':
            other=rig.tmp/'other'; other.mkdir(); (other/'selected.safetensors').write_bytes(b'namesake')
            rig.settings.comfyui_checkpoints_dir+=','+str(other)
            Path(checkpoint.local_path).unlink()
        if case=='directory': checkpoint.local_path=str(rig.roots[0])
        if case=='broken_link':
            link=rig.roots[0]/'broken.safetensors'; link.symlink_to(rig.tmp/'absent'); checkpoint.local_path=str(link)
        if case=='escaping_parent':
            outside=rig.tmp/'outside'; outside.mkdir(); (outside/'escape.safetensors').write_bytes(b'outside')
            (rig.roots[0]/'linked').symlink_to(outside,target_is_directory=True)
            checkpoint.local_path=str(rig.roots[0]/'linked/escape.safetensors')
        if case=='lora_ambiguous':
            other=rig.tmp/'other'; path=other/'AI-Drawing/run/selected.safetensors'; path.parent.mkdir(parents=True); path.write_bytes(b'namesake')
            rig.settings.comfyui_loras_dir+=','+str(other)
        if case=='lora_family': lora.metadata_json=ResourceMetadata(origin='civitai_provider',base_model='SD 1.5').model_dump_json()
        if case=='lora_wrong_role': chosen['loras'][0]['resource_id']=rig.checkpoint
        if case=='lora_missing': chosen['loras'][0]['resource_id']=999
        db.commit()
    rig.writes.clear()
    result=await call(rig,'generate',{'prompt':'cup','resource_selection':chosen})
    code='resource_not_found' if case=='lora_missing' else 'no_matching_workflow' if case=='lora_family' else 'resource_unavailable'
    assert not result['ok'] and result['error']['code']==code,result
    assert not queue._pending and not rig.writes and not any(rig.effects.values())


@pytest.mark.parametrize('strengths,expected',[({},(1.,1.)),({'strength_model':.7},(.7,.7)),({'strength_model':0,'strength_clip':2},(0.,2.))])
async def test_strength_defaults_retained_verification_and_explicit_overrides(rig,strengths,expected):
    from app.schemas.resources import MeasuredEvidence
    with rig.factory() as db:
        row=db.get(DownloadedResource,rig.checkpoint); stat=Path(row.local_path).stat()
        meta=ResourceMetadata.model_validate_json(row.metadata_json)
        meta.verification=MeasuredEvidence(sha256='a'*64,size_bytes=stat.st_size,mtime_ns=stat.st_mtime_ns,inode=stat.st_ino)
        row.file_size=stat.st_size; row.metadata_json=meta.model_dump_json(); db.commit()
    result=await call(rig,'generate',{'prompt':'cup','negative_prompt':'explicit negative','template':'default_lora',
        'resource_selection':{'checkpoint_id':rig.checkpoint,'loras':[{'resource_id':rig.lora,**strengths}]},
        'use_workflow_defaults':True,'seed_mode':'fixed','seed':567,'width':768,'height':512,'steps':8,'cfg':4,
        'sampler_name':'euler','scheduler':'karras','denoise':.9})
    assert result['ok'],result
    assert result['data']['resource_binding']['checkpoint']['sha256_verified'] is True
    execution=Execution(); queue._process_pending(execution); graph=execution.graphs[0]
    assert (graph['10']['inputs']['strength_model'],graph['10']['inputs']['strength_clip'])==expected
    assert graph['3']['inputs']=={'cfg':4.,'denoise':.9,'latent_image':['5',0],'model':['10',0],
        'negative':['7',0],'positive':['6',0],'sampler_name':'euler','scheduler':'karras','seed':567,'steps':8}
    assert graph['5']['inputs']=={'batch_size':1,'height':512,'width':768}
    assert graph['7']['inputs']['text']=='explicit negative'
    assert rig.effects['model_read']==rig.effects['inventory']==0


def test_legacy_validation_and_artifact_metadata_remain_readable(rig):
    from app.core import recording
    response=rig.client.post('/api/generate/',content='{',headers={'content-type':'application/json'})
    assert response.status_code==422
    with rig.factory() as db:
        recording.save('legacy.png',job_id='legacy',prompt='legacy',db=db)
        artifact=db.query(GeneratedArtifact).filter_by(job_id='legacy').one(); artifact_id=artifact.id
    status=rig.client.get('/api/generate/job/legacy').json()
    assert status['status']=='completed' and status.get('resource_binding') is None
    detail=rig.client.get(f'/api/gallery/artifacts/{artifact_id}').json()
    assert detail['metadata_json'] is None


async def test_unreadable_selected_file_fails_before_admission(rig,monkeypatch):
    import os
    original=os.access
    selected=rig.roots[0]/'selected.safetensors'
    monkeypatch.setattr(os,'access',lambda path,mode,*args,**kw: False if Path(path)==selected else original(path,mode,*args,**kw))
    result=await call(rig,'generate',{'prompt':'cup','resource_selection':selection(rig)})
    assert not result['ok'] and result['error']['code']=='resource_unavailable'
    assert not queue._pending and not rig.writes and not any(rig.effects.values())


async def test_absent_oversized_id_is_a_fixed_not_found(rig):
    result=await call(rig,'generate',{'prompt':'cup','resource_selection':{'checkpoint_id':10**100,'loras':[]}})
    assert not result['ok'] and result['error']['code']=='resource_not_found',result
    assert not queue._pending and not rig.writes and not any(rig.effects.values())


def test_resource_mode_preserves_queue_full_and_revision_parent_errors(rig,monkeypatch):
    body={'prompt':'cup','resource_selection':selection(rig)}
    parent=rig.client.post('/api/generate/',json={**body,'revision_context':{'request_ref':'r','brief_revision':'v1','parent_artifact_id':999}})
    assert parent.status_code==404 and parent.json()['detail']['error']=='revision_parent_not_found'
    assert not queue._pending and not rig.writes and not any(rig.effects.values())
    monkeypatch.setattr(queue,'MAX_PENDING',0)
    full=rig.client.post('/api/generate/',json=body)
    assert full.status_code==503 and not queue._pending and not rig.writes
    assert rig.effects['queue']==1 and all(value==0 for key,value in rig.effects.items() if key!='queue')


async def test_actual_held_key_in_selected_locator_is_refused_without_redacted_substitution(rig):
    with rig.factory() as db:
        row=db.get(DownloadedResource,rig.checkpoint)
        source=Path(row.local_path); unsafe=source.with_name('held-auth.safetensors')
        source.rename(unsafe); row.local_path=str(unsafe); db.commit()
    rig.writes.clear()
    result=await call(rig,'generate',{'prompt':'cup','resource_selection':selection(rig)})
    assert not result['ok'] and result['error']['code']=='resource_unavailable',result
    assert 'held-auth' not in json.dumps(result)
    assert not queue._pending and not rig.writes and not any(rig.effects.values())
