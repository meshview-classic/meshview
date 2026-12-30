"""A text filter with a zero byte finds nothing. PostgreSQL refuses such a text."""

import time

import pytest
from aiohttp.test_utils import TestClient, TestServer

from meshview import mqtt_database, web
from meshview.models import Node, Packet, PacketSeen


def found(answer):
    """How many things an answer of any of these endpoints holds."""
    if "total_packets" in answer:
        return answer["total_packets"] + answer["total_seen"]
    return answer.get("total", 0) + len(answer.get("nodes", answer.get("data")))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "name", "value"),
    [
        ("/api/nodes", "role", "ROUTER"),
        ("/api/nodes", "channel", "LongFast"),
        ("/api/nodes", "hw_model", "TBEAM"),
        ("/api/stats", "channel", "longfast"),
        ("/api/stats/count", "channel", "longfast"),
        ("/api/stats/top", "channel", "LongFast"),
    ],
)
async def test_zero_byte_finds_nothing(real_database, path, name, value):
    now = int(time.time() * 1_000_000)
    async with mqtt_database.async_session() as session:
        session.add(
            Node(
                id="!00000005",
                node_id=5,
                role="ROUTER",
                channel="LongFast",
                hw_model="TBEAM",
                last_seen_us=now,
            )
        )
        session.add(Packet(id=1, portnum=1, from_node_id=5, channel="LongFast", import_time_us=now))
        await session.flush()
        session.add(PacketSeen(packet_id=1, node_id=5, rx_time=1, topic="x", import_time_us=now))
        await session.commit()

    async with TestClient(TestServer(web.create_app())) as client:
        for asked, some in [(value, True), (f"{value}\0", False), ("\0", False)]:
            response = await client.get(path, params={name: asked})
            assert response.status == 200, asked
            assert bool(found(await response.json())) is some, asked
