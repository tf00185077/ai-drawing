"""Registered validation and explicit reg_ wait must never submit or fall back."""
import json
from unittest.mock import patch

import pytest
from mcp_server.server import mcp


async def call(name,args):
    blocks,result=await mcp.call_tool(name,args)
    assert json.loads(blocks[0].text)==result
    return result


@pytest.mark.parametrize('change',[{'include_nsfw':None},{'include_nsfw':'true'},
    {'idempotency_key':None},{'idempotency_key':'bad key'},{'local_path':'relative'},
    {'resource_type':'vae'},{'local_path':['held-secret']},{'held-secret':'held-secret'}])
async def test_registration_schema_is_closed_private_and_pre_http(change):
    with patch('httpx.Client',side_effect=AssertionError('no HTTP')):
        result=await call('resource_register',{'resource_type':'checkpoint',
            'local_path':'/models/selected.safetensors','idempotency_key':'one',**change})
    assert result['ok'] is False and result['error']['code']=='request_validation_failed'
    assert result['error']['hint'] and 'held-secret' not in json.dumps(result)


@pytest.mark.parametrize('status',['completed','failed','interrupted','running'])
async def test_registration_wait_preserves_domain_and_same_job(status,monkeypatch):
    from mcp_server.tools import wait_for_job as wait
    job='reg_'+'a'*32; calls=[]
    snapshot={'job_id':job,'job_domain':'resource_registration','status':status,
        'resource_id':7 if status=='completed' else None,'stage':'hashing' if status=='running' else status,
        'hashed_bytes':3,'total_bytes':3,'created_at':'2026-12-03T00:00:00Z',
        'started_at':None,'updated_at':'2026-12-03T00:00:00Z','finished_at':None,
        'error':{'code':'resource_registration_interrupted','message':'Interrupted',
                 'hint':'Read the same job','job_id':job} if status in {'failed','interrupted'} else None}
    class Client:
        async def get_async(self,route): calls.append(route); return snapshot
    monkeypatch.setattr(wait,'get_backend_client',lambda:Client())
    result=await call('wait_for_job',{'job_id':job,'timeout_seconds':0.02})
    assert calls and set(calls)=={'resources/registration-jobs/'+job}
    state=result['data'] if result['ok'] else result['error']['details']
    assert state['job_id']==job and state['job_domain']=='resource_registration'
    assert 'downloaded_bytes' not in json.dumps(result) and not state.get('images')
    assert result['ok']==(status=='completed')
    if status=='running': assert result['error']['code']=='timeout' and job in result['error']['hint']
