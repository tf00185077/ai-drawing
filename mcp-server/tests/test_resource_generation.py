"""New selection schema and fixed pre-HTTP error projection at registration."""
import json
from unittest.mock import patch
import httpx
import pytest
from mcp_server.server import mcp
from mcp_server.tools import generate


async def call(args):
    blocks,payload=await mcp.call_tool('generate',args)
    assert json.loads(blocks[0].text)==payload
    return payload


@pytest.mark.parametrize('selection',[
    {'checkpoint_id':True,'loras':[]}, {'checkpoint_id':'1','loras':[]},
    {'checkpoint_id':1,'loras':[{'resource_id':2,'strength_model':True}]},
    {'checkpoint_id':1,'loras':[{'resource_id':2,'strength_clip':None}]},
    {'checkpoint_id':1,'loras':[],'held-auth':'held-signature'},
])
async def test_registered_selection_schema_is_strict_and_never_echoes_bad_values(selection):
    with patch.object(httpx,'Client',side_effect=AssertionError('no HTTP')):
        result=await call({'prompt':'cup','resource_selection':selection})
    assert result['ok'] is False
    assert result['error']['code']=='request_validation_failed'
    assert result['error']['hint']
    assert all(value not in json.dumps(result) for value in ('held-auth','held-signature'))


@pytest.mark.parametrize('code,status', [('invalid_resource_selection',422),('resource_not_found',404),
    ('resource_unavailable',409),('no_matching_workflow',409)])
def test_resource_errors_ignore_backend_transport_details(code,status):
    request=httpx.Request('POST','http://backend.invalid/api/generate/')
    response=httpx.Response(status,json={'detail':{'code':code,'message':'held-auth',
        'hint':'https://download.invalid/?signature=held-signature','details':{'note':'held-note'}}},request=request)
    error=httpx.HTTPStatusError('held-auth',request=request,response=response)
    result=json.loads(generate._generate_image_error_json(error))
    assert result['error']['code']==code and result['error']['details']['hint']
    assert all(value not in json.dumps(result) for value in ('held-auth','held-signature','held-note'))
