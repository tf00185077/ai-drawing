import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord
import httpx
import pytest

from bot import main
from bot.api_client import ApiClient, BackendError
from bot.config import Config, ledger_binding
from bot.delivery import DeliveryLedger
from bot.maintenance import Admission
from bot.views import DrawModal


def interaction():
    return SimpleNamespace(
        response=SimpleNamespace(
            defer=AsyncMock(), edit_message=AsyncMock(),
            send_message=AsyncMock(), send_modal=AsyncMock(),
        ),
        edit_original_response=AsyncMock(),
        followup=SimpleNamespace(send=AsyncMock()),
    )


async def test_draw_reopens_fresh_catalog_and_loads_recipe_from_second_page(tmp_path, monkeypatch):
    recipe_id = "z" * 120
    requests = []

    def backend(request):
        requests.append(request)
        if request.url.path == "/api/recipes":
            assert request.url.params["shared_styles"] == "true"
            ids = [recipe_id, *(f"style-{number:02}" for number in range(25))]
            items = [
                {"id": item_id, "title": "Watercolor", "revision": 1,
                 "kind": "image", "archived": False, "shared_style": True}
                for item_id in ids
            ]
            return httpx.Response(200, json={"items": [] if len(requests) == 1 else items})
        if request.url.path == f"/api/recipes/{recipe_id}":
            return httpx.Response(200, json={
                "id": recipe_id, "title": "Watercolor", "revision": 2,
                "kind": "image", "archived": False, "shared_style": True,
                "positive_prompt": "ink, rider", "negative_prompt": "blur",
                "sampling": {"width": 768, "height": 1152},
            })
        return httpx.Response(404)

    api = ApiClient(
        "http://backend",
        httpx.AsyncClient(base_url="http://backend", transport=httpx.MockTransport(backend)),
    )
    monkeypatch.setattr(main, "ApiClient", lambda _url: api)
    config = Config("offline", 1, "http://backend", delivery_ledger_path=tmp_path / "ledger.json")
    DeliveryLedger.provision(config.delivery_ledger_path, binding=ledger_binding(config))
    bot, tree, _ = main.build_bot(config)
    draw = tree.get_command("draw", guild=discord.Object(id=1))
    assert draw is not None

    try:
        empty = interaction()
        await draw.callback(empty)
        assert requests[0].url.path == "/api/recipes"
        assert empty.edit_original_response.await_args.kwargs.get("view") is None

        reopened = interaction()
        await draw.callback(reopened)
        page = reopened.edit_original_response.await_args.kwargs["view"]
        picker = next(item for item in page.children if isinstance(item, discord.ui.Select))
        assert len(picker.options) == 25
        forward = [item for item in page.children if isinstance(item, discord.ui.Button)][-1]
        next_page = interaction()
        await forward.callback(next_page)
        page = next_page.response.edit_message.await_args.kwargs["view"]
        picker = next(item for item in page.children if isinstance(item, discord.ui.Select))
        assert len(picker.options) == 1
        assert len(picker.options[0].value) <= 100

        chosen = interaction()
        picker._refresh_state(chosen, {"values": [picker.options[0].value]})
        await picker.callback(chosen)
        modal = chosen.response.send_modal.await_args.args[0]
        assert requests[-1].url.path == f"/api/recipes/{recipe_id}"
        assert modal.positive_prompt.default == "ink, rider"
        assert modal.negative_prompt.default == "blur"
        assert modal.width.default == "768"
        assert modal.height.default == "1152"
        assert modal.count.default == "4"
    finally:
        bot.ledger.close()
        await api.close()


async def test_draw_modal_forwards_only_the_selected_revision_and_edited_fields():
    def backend(request):
        assert request.url.path == "/api/recipes/generate"
        assert json.loads(request.content) == {
            "recipe_id": "ink",
            "draw_overrides": {
                "expected_revision": 2,
                "positive_prompt": "ink, cat",
                "negative_prompt": "",
                "width": 768,
                "height": 1152,
                "count": 2,
            },
        }
        return httpx.Response(201, json={"job_id": "draw-job"})

    async with httpx.AsyncClient(
        base_url="http://backend", transport=httpx.MockTransport(backend)
    ) as client:
        api = ApiClient("http://backend", client)
        modal = DrawModal(
            api, "ink", 2, "ink, rider", "blur", width=1024, height=1024
        )
        modal.positive_prompt._value = "ink, cat"
        modal.negative_prompt._value = ""
        modal.width._value = "768"
        modal.height._value = "1152"
        modal.count._value = "2"
        submitted = interaction()
        await modal.on_submit(submitted)
        assert "/result id:draw-job" in submitted.followup.send.await_args.args[0]


@pytest.mark.parametrize(
    ("status", "code", "state"),
    [
        (409, "recipe_revision_conflict", "open"),
        (503, "recipe_inventory_unavailable", "open"),
        (409, "unknown_conflict", "uncertain_closed"),
    ],
)
async def test_draw_preserves_admission_semantics_for_backend_refusals(status, code, state):
    def backend(request):
        return httpx.Response(status, json={"detail": {
            "code": code, "message": "Draw could not be submitted.",
            "hint": "Reopen the style picker.",
        }})

    async with httpx.AsyncClient(
        base_url="http://backend", transport=httpx.MockTransport(backend)
    ) as client:
        api = ApiClient("http://backend", client)
        api.admission = Admission(owner="test", epoch="offline", version="test")
        with pytest.raises(BackendError) as refusal:
            await api.submit_draw(
                "ink", expected_revision=2, positive_prompt="rider", negative_prompt="",
                width=768, height=1152, count=2,
            )
        assert refusal.value.code == code
        assert refusal.value.hint == "Reopen the style picker."
        assert api.admission.status()["state"] == state
