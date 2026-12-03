"""Strict default controls at actual registration; malformed input never sends HTTP."""
import json
from unittest.mock import patch

import httpx
import pytest
from mcp_server.server import mcp


@pytest.mark.parametrize('flag', ['apply_trigger_words', 'apply_recommended_parameters'])
@pytest.mark.parametrize('value', [None, 'false', '', 0, 1, [], {}])
async def test_registered_default_controls_reject_coercions_before_http(flag, value):
    with patch.object(httpx, 'Client', side_effect=AssertionError('no HTTP')):
        blocks, result = await mcp.call_tool('generate', {'prompt': 'cup',
            'resource_selection': {'checkpoint_id': 1, 'loras': [], flag: value}})
    assert json.loads(blocks[0].text) == result
    assert result['ok'] is False and result['error']['code'] == 'request_validation_failed'
    assert result['error']['hint']
