"""Responses do not help an attacker: no software versions, no raw error text."""

import json

import pytest
from aiohttp.test_utils import TestClient, TestServer

from meshview import store, web
from meshview.web_api import api

SECRET = "unable to open /srv/private/packets.db"


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/version", "/map", "/static/html-escape.js", "/no-such-page"])
async def test_headers(path):
    async with TestClient(TestServer(web.create_app())) as client:
        response = await client.get(path)

    assert "Server" not in response.headers
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def fail(*args, **kwargs):
    raise RuntimeError(SECRET)


@pytest.mark.asyncio
async def test_channels_error_is_not_quoted(monkeypatch, caplog):
    monkeypatch.setattr(store, "get_channel_presets_in_period", fail)
    async with TestClient(TestServer(web.create_app())) as client:
        body = await (await client.get("/api/channels")).text()

    assert json.loads(body)["channels"] == []
    assert json.loads(body)["presets"] == []
    assert SECRET not in body
    assert SECRET in caplog.text


@pytest.mark.asyncio
async def test_config_error_is_not_quoted(monkeypatch, caplog):
    monkeypatch.setattr(api, "CONFIG", None)
    response = await api.api_config(None)

    assert response.status == 500
    assert json.loads(response.text) == {"error": "Failed to load config"}
    assert "Error in /api/config" in caplog.text


@pytest.mark.asyncio
async def test_qr_error_is_not_quoted(monkeypatch, caplog):
    class Node:
        long_name = short_name = hw_model = role = None

    async def get_node(node_id):
        return Node()

    monkeypatch.setattr(store, "get_node", get_node)
    monkeypatch.setattr(store, "get_nodeinfo_payloads", fail)
    async with TestClient(TestServer(web.create_app())) as client:
        response = await client.get("/api/node/1/qr")
        body = await response.text()

    assert response.status == 500
    assert SECRET not in body
    assert SECRET in caplog.text
