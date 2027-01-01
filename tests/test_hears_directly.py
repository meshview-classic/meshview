"""Which nodes a gateway received without a relay, as its page lists them."""

import json

import pytest
import pytest_asyncio
from aiohttp.test_utils import TestClient, TestServer

from meshtastic.protobuf.mesh_pb2 import MeshPacket
from meshview import mqtt_database, store, web
from meshview.models import Node, Packet, PacketSeen

GATEWAY = 5
ALL = 0xFFFFFFFF
START = 1_800_000_000_000_000
FIELDS = {"node_id", "long_name", "short_name", "rx_snr", "rx_rssi", "preset", "import_time_us"}


def packet(packet_id, sender, *, to=ALL, text=b"hello"):
    message = MeshPacket(id=packet_id, to=to)
    message.decoded.portnum = 1
    message.decoded.payload = text
    return Packet(
        id=packet_id,
        portnum=1,
        from_node_id=sender,
        to_node_id=to,
        payload=message.SerializeToString(),
        import_time_us=START + packet_id,
    )


def report(packet_id, snr=5.0, rssi=-90, *, gateway=GATEWAY, start=3, limit=3, **fields):
    fields = {"rx_time": 1, "preset": "LongFast", "import_time_us": START + packet_id, **fields}
    return PacketSeen(
        packet_id=packet_id,
        node_id=gateway,
        hop_start=start,
        hop_limit=limit,
        rx_snr=snr,
        rx_rssi=rssi,
        **fields,
    )


@pytest_asyncio.fixture
async def hears(real_database):
    """Store packets and then their reports, and return what the API answers, on both databases."""
    async with TestClient(TestServer(web.create_app())) as client:

        async def answer(packets=(), reports=(), node_id=GATEWAY, status=200):
            async with mqtt_database.async_session() as session:
                session.add_all(packets)
                await session.flush()
                session.add_all(reports)
                await session.commit()
            response = await client.get(f"/api/node/{node_id}/hears_directly")
            assert response.status == status
            return await response.json()

        yield answer


def listed(answer, *fields):
    return [tuple(row[field] for field in fields) for row in answer["nodes"]]


@pytest.mark.asyncio
async def test_newest_report_of_each_node(hears):
    answer = await hears(
        [packet(1, 6), packet(2, 7), packet(3, 6), packet(4, 8)],
        [report(1, 9), report(2, 2.5, -71), report(3, -3, preset=None), report(4, gateway=9)],
    )
    assert answer["total"] == 2
    assert all(set(row) == FIELDS for row in answer["nodes"])
    assert listed(answer, "node_id", "rx_snr", "rx_rssi", "preset", "import_time_us") == [
        (6, -3, -90, None, START + 3),
        (7, 2.5, -71, "LongFast", START + 2),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("start", "limit", "snr", "rssi", "sender", "counts"),
    [
        (3, 3, 5, -90, 6, True),
        (3, 2, 5, -90, 6, False),  # relayed
        (0, 0, 5, -90, 6, False),  # the radio did not say how many hops it allowed
        (None, None, 5, -90, 6, False),
        (3, 3, 0, 0, 6, False),  # not measured by a radio
        (3, 3, 0, -90, 6, True),
        (3, 3, None, None, 6, True),
        (3, 3, 5, -90, GATEWAY, False),  # its own packet
        (3, 3, 5, -90, None, False),
    ],
)
async def test_only_direct_reports_count(hears, start, limit, snr, rssi, sender, counts):
    answer = await hears([packet(1, sender)], [report(1, snr, rssi, start=start, limit=limit)])
    assert answer["total"] == int(counts)
    assert listed(answer, "node_id", "rx_snr") == ([(sender, snr)] if counts else [])


@pytest.mark.asyncio
async def test_reports_without_a_time_are_ignored(hears):
    answer = await hears(
        [packet(1, 6), packet(2, 7), packet(3, 8)],
        [report(1, import_time_us=None), report(2, import_time_us=0), report(3)],
    )
    assert (answer["total"], listed(answer, "node_id")) == (1, [(8,)])


@pytest.mark.asyncio
async def test_limits(hears, monkeypatch):
    monkeypatch.setattr(store, "MAX_DIRECT_NODES", 2)
    answer = await hears([packet(i, 10 + i) for i in range(1, 5)], [report(i) for i in range(1, 5)])
    assert (answer["total"], listed(answer, "node_id")) == (4, [(14,), (13,)])
    # The newest reports are read first.
    monkeypatch.setattr(store, "MAX_DIRECT_REPORTS", 3)
    assert (await hears())["total"] == 3


@pytest.mark.asyncio
async def test_names(hears):
    nodes = [
        Node(id="!00000006", node_id=6, long_name="<b>Hill</b>", short_name="HILL"),
        Node(id="!00000007", node_id=7),
    ]
    answer = await hears(
        [*nodes, packet(3, 6), packet(2, 7), packet(1, 8)], [report(i) for i in (1, 2, 3)]
    )
    assert listed(answer, "node_id", "long_name", "short_name") == [
        (6, "<b>Hill</b>", "HILL"),
        (7, None, None),
        (8, None, None),
    ]


@pytest.mark.asyncio
async def test_direct_message_leaves_no_trace(hears):
    private = packet(987654321, 6, to=123456789, text=b"for you only")
    answer = await hears([private], [report(987654321)])
    assert answer["total"] == 1
    text = json.dumps(answer).replace(str(START + 987654321), "")
    for secret in ("987654321", "123456789", "for you only"):
        assert secret not in text


@pytest.mark.asyncio
async def test_unusual_numbers(hears):
    for node_id in ("abc", 2**63):
        assert "error" in await hears(node_id=node_id, status=400)
    for node_id in (ALL, -1):
        assert await hears(node_id=node_id) == {"total": 0, "nodes": []}
