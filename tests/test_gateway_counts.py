"""How many gateways received a packet, as the badge on the pages shows it."""

import pytest
import pytest_asyncio
from aiohttp.test_utils import TestClient, TestServer

from meshtastic.protobuf.mesh_pb2 import MeshPacket
from meshview import mqtt_database, web
from meshview.models import Node, Packet, PacketSeen

ALL = 0xFFFFFFFF
START = 1_800_000_000_000_000


def packet(packet_id, sender=5, *, port=1, to=ALL):
    message = MeshPacket(id=packet_id, to=to)
    message.decoded.portnum = port
    message.decoded.payload = b"hello"
    return Packet(
        id=packet_id,
        portnum=port,
        from_node_id=sender,
        to_node_id=to,
        payload=message.SerializeToString(),
        import_time_us=START + packet_id,
        channel="LongFast",
    )


def report(packet_id, gateway, rx_time=1):
    return PacketSeen(
        packet_id=packet_id, node_id=gateway, rx_time=rx_time, import_time_us=START + packet_id
    )


@pytest_asyncio.fixture
async def ask(real_database):
    """Store packets and then their reports, and return what the API answers, on both databases."""
    async with TestClient(TestServer(web.create_app())) as client:

        async def answer(packets=(), reports=(), path="/api/packets", **query):
            async with mqtt_database.async_session() as session:
                session.add_all(packets)
                await session.flush()
                session.add_all(reports)
                await session.commit()
            response = await client.get(path, params=query)
            assert response.status == 200
            return await response.json()

        yield answer


@pytest_asyncio.fixture
async def counts(ask):
    async def answer(packets=(), reports=(), **query):
        answered = await ask(packets, reports, **query)
        return {packet["id"]: packet["gateways"] for packet in answered["packets"]}

    return answer


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("reports", "expected"),
    [
        ([], 0),
        ([(5, 1)], 0),  # only the sender's own gateway
        ([(5, 1), (6, 1), (7, 1)], 2),
        ([(6, 1), (6, 2)], 1),  # one gateway twice
    ],
)
async def test_gateways_are_counted(counts, reports, expected):
    seen = [report(1, gateway, rx_time) for gateway, rx_time in reports]
    assert await counts([packet(1)], seen) == {1: expected}
    assert await counts(portnum=1) == {1: expected}
    assert await counts(packet_id=1) == {1: expected}


@pytest.mark.asyncio
async def test_each_packet_has_its_own_count(counts):
    packets = [packet(1, sender=5), packet(2, sender=6), packet(3, sender=7)]
    # Node 6 is a gateway for the first packet, and the sender of the second.
    reports = [report(1, 6), report(1, 7), report(2, 6), report(3, 5)]
    assert await counts(packets, reports) == {1: 2, 2: 0, 3: 1}


@pytest.mark.asyncio
async def test_map_reports_have_none(counts):
    assert await counts([packet(1, port=73)], [report(1, 6)]) == {1: None}
    assert await counts(packet_id=1) == {1: None}


@pytest.mark.asyncio
async def test_unknown_sender_counts_all(counts):
    assert await counts([packet(1, sender=None)], [report(1, 6), report(1, 7)]) == {1: 2}


@pytest.mark.asyncio
async def test_direct_message_counts_and_stays_hidden(ask):
    [answer] = (await ask([packet(1, to=9)], [report(1, 6)]))["packets"]
    assert (answer["gateways"], answer["payload"]) == (1, "<redacted>")


@pytest.mark.asyncio
async def test_a_full_page(counts):
    ids = range(1, 1001)
    reports = [report(i, 100 + gateway) for i in ids for gateway in range(i % 3)]
    assert await counts([packet(i) for i in ids], reports, limit=1000) == {i: i % 3 for i in ids}


@pytest.mark.asyncio
async def test_seen_names_the_gateway(ask):
    gateway = Node(id="!00000006", node_id=6, long_name="Hill Top", short_name="HILL")
    answer = await ask([gateway, packet(1)], [report(1, 6), report(1, 7)], "/api/packets_seen/1")
    names = {seen["node_id"]: (seen["long_name"], seen["short_name"]) for seen in answer["seen"]}
    assert names == {6: ("Hill Top", "HILL"), 7: (None, None)}
