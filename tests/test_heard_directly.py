"""Which gateways received a node without a relay, as its page lists them."""

import json

import pytest
import pytest_asyncio
from aiohttp.test_utils import TestClient, TestServer

from meshtastic.protobuf.mesh_pb2 import MeshPacket
from meshview import mqtt_database, store, web
from meshview.models import Node, Packet, PacketSeen

SENDER = 5
ALL = 0xFFFFFFFF
START = 1_800_000_000_000_000
FIELDS = {
    "node_id",
    "long_name",
    "short_name",
    "rx_snr",
    "rx_rssi",
    "preset",
    "import_time_us",
}


def at(packet_id):
    return START + packet_id


def packet(packet_id, *, to=ALL, text=b"hello", time=at):
    message = MeshPacket(id=packet_id, to=to)
    message.decoded.portnum = 1
    message.decoded.payload = text
    return Packet(
        id=packet_id,
        portnum=1,
        from_node_id=SENDER,
        to_node_id=to,
        payload=message.SerializeToString(),
        import_time_us=time(packet_id),
        channel="LongFast",
    )


def report(packet_id, gateway, snr=5.0, rssi=-90, *, start=3, limit=3, late=0, preset="LongFast"):
    return PacketSeen(
        packet_id=packet_id,
        node_id=gateway,
        rx_time=1 + late,
        hop_start=start,
        hop_limit=limit,
        rx_snr=snr,
        rx_rssi=rssi,
        preset=preset,
        import_time_us=at(packet_id) + late,
    )


@pytest_asyncio.fixture
async def heard(real_database):
    """Store packets and then their reports, and return what the API answers, on both databases."""
    async with TestClient(TestServer(web.create_app())) as client:

        async def answer(packets=(), reports=(), node_id=SENDER, status=200):
            async with mqtt_database.async_session() as session:
                session.add_all(packets)
                await session.flush()
                session.add_all(reports)
                await session.commit()
            response = await client.get(f"/api/node/{node_id}/heard_directly_by")
            assert response.status == status
            return await response.json()

        yield answer


def listed(answer, *fields):
    return [tuple(row[field] for field in fields) for row in answer["gateways"]]


@pytest.mark.asyncio
async def test_newest_report_of_each_gateway(heard):
    answer = await heard(
        [packet(1), packet(2)],
        [report(1, 6, 9), report(2, 6, -3, preset=None), report(1, 7, 2.5, -71)],
    )
    assert answer["total"] == 2
    assert all(set(row) == FIELDS for row in answer["gateways"])
    assert listed(answer, "node_id", "rx_snr", "rx_rssi", "preset", "import_time_us") == [
        (6, -3, -90, None, at(2)),
        (7, 2.5, -71, "LongFast", at(1)),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("start", "limit", "snr", "rssi", "gateway", "counts"),
    [
        (3, 3, 5, -90, 6, True),
        (3, 2, 5, -90, 6, False),  # relayed
        (0, 0, 5, -90, 6, False),  # the radio did not say how many hops it allowed
        (None, None, 5, -90, 6, False),
        (3, 3, 0, 0, 6, False),  # not measured by a radio
        (3, 3, 0, -90, 6, True),
        (3, 3, None, -90, 6, True),
        (3, 3, None, None, 6, True),
        (3, 3, 5, -90, SENDER, False),  # its own gateway only sent it
    ],
)
async def test_only_direct_reports_count(heard, start, limit, snr, rssi, gateway, counts):
    answer = await heard([packet(1)], [report(1, gateway, snr, rssi, start=start, limit=limit)])
    assert answer["total"] == int(counts)
    assert listed(answer, "node_id", "rx_snr") == ([(gateway, snr)] if counts else [])


@pytest.mark.asyncio
async def test_order(heard):
    answer = await heard(
        [packet(1), packet(2)],
        [
            report(1, 6, 9),
            report(2, 7, None),
            report(2, 8, -3, late=1),
            report(2, 10, 5, late=3),
            report(2, 9, 5, late=2),
        ],
    )
    assert listed(answer, "node_id") == [(9,), (10,), (8,), (7,), (6,)]


@pytest.mark.asyncio
async def test_one_gateway_twice_in_a_packet(heard):
    answer = await heard([packet(1)], [report(1, 6, 9), report(1, 6, 1, late=1_000_000)])
    assert (answer["total"], listed(answer, "rx_snr")) == (1, [(1,)])


@pytest.mark.asyncio
async def test_packets_without_a_time_are_ignored(heard):
    packets = [packet(1, time=lambda _: None), packet(2, time=lambda _: 0), packet(3)]
    answer = await heard(packets, [report(1, 6), report(2, 7), report(3, 8)])
    assert (answer["total"], listed(answer, "node_id")) == (1, [(8,)])


@pytest.mark.asyncio
async def test_limits(heard, monkeypatch):
    monkeypatch.setattr(store, "MAX_DIRECT_PACKETS", 2)
    monkeypatch.setattr(store, "MAX_DIRECT_GATEWAYS", 2)
    packets = [packet(1), packet(2), packet(3)]
    answer = await heard(packets, [report(1, 6), report(2, 7), report(3, 8), report(3, 9, 9)])
    assert (answer["total"], listed(answer, "node_id")) == (3, [(9,), (8,)])
    # The reports of the newest packet are read first.
    monkeypatch.setattr(store, "MAX_DIRECT_REPORTS", 2)
    assert (await heard())["total"] == 2


@pytest.mark.asyncio
async def test_names(heard):
    nodes = [
        Node(id="!00000006", node_id=6, long_name="<b>Hill</b>", short_name="HILL"),
        Node(id="!00000007", node_id=7),
    ]
    answer = await heard([*nodes, packet(1)], [report(1, 6, 3), report(1, 7, 2), report(1, 8, 1)])
    assert listed(answer, "node_id", "long_name", "short_name") == [
        (6, "<b>Hill</b>", "HILL"),
        (7, None, None),
        (8, None, None),
    ]


@pytest.mark.asyncio
async def test_direct_message_leaves_no_trace(heard):
    private = packet(987654321, to=123456789, text=b"for you only")
    answer = await heard([private], [report(987654321, 6)])
    assert answer["total"] == 1
    text = json.dumps(answer).replace(str(at(987654321)), "")
    for secret in ("987654321", "123456789", "for you only"):
        assert secret not in text


@pytest.mark.asyncio
async def test_unusual_numbers(heard):
    for node_id in ("abc", 2**63):
        assert "error" in await heard(node_id=node_id, status=400)
    for node_id in (ALL, -1):
        assert await heard(node_id=node_id) == {"total": 0, "gateways": []}
