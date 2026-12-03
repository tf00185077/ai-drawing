"""Pipe-only HTTP transport for registered MCP -> parent-owned real Backend."""
import os
os.chdir(os.environ["AI_DRAWING_TEST_ROOT"])
import asyncio
import json
import sys
import httpx
from unittest.mock import patch
from mcp_server.server import mcp
from mcp_server.config import get_mcp_settings

original = httpx.Client
original_async = httpx.AsyncClient

def respond(request):
    print(json.dumps({'request':{'method':request.method,'path':request.url.path,
        'body':request.content.decode()}}),flush=True)
    response=json.loads(sys.stdin.readline())
    return httpx.Response(response['status'],json=response['body'],request=request)

async def main():
    name,args=json.loads(sys.stdin.readline())
    get_mcp_settings().backend_api_url='http://fixture.invalid'
    with patch.object(httpx,'Client',side_effect=lambda **kw:original(transport=httpx.MockTransport(respond),**kw)), patch.object(httpx,'AsyncClient',side_effect=lambda **kw:original_async(transport=httpx.MockTransport(respond),**kw)):
        blocks,payload=await mcp.call_tool(name,args)
    assert json.loads(blocks[0].text)==payload
    print(json.dumps({'result':payload}),flush=True)
asyncio.run(main())
