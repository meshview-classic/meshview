"""When a node was last heard: any packet of it counts, as in the Meshtastic apps."""

import time

import pytest
from sqlalchemy import func, select

from meshtastic.protobuf.mqtt_pb2 import ServiceEnvelope
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshtastic.protobuf.telemetry_pb2 import Telemetry
from meshview import mqtt_database, mqtt_store
from meshview.models import Node, Packet

SENDER, GATEWAY, OTHER = 0xA0000002, 0xA0000001, 0xA0000003
# The cleanup deletes nodes that are this old.
OLD = int(time.time() * 1_000_000) - 20 * 24 * 3600 * 1_000_000
TELEMETRY = Telemetry(time=1).SerializeToString()


def report(packet_id, portnum=PortNum.TELEMETRY_APP, payload=TELEMETRY, *, to=0xFFFFFFFF, **more):
    env = ServiceEnvelope(channel_id="LongFast", gateway_id=more.get("gateway", "!a0000001"))
    env.packet.id = packet_id
    setattr(env.packet, "from", more.get("sender", SENDER))
    env.packet.to = to
    env.packet.rx_time = 1_700_000_000
    if portnum is None:
        env.packet.encrypted = b"nobody can read this"
    else:
        env.packet.decoded.portnum = portnum
        env.packet.decoded.payload = payload
    return env


async def store(*reports):
    for env in reports:
        await mqtt_store.process_envelope("msh/x/2/e/LongFast/!a0000001", env)


@pytest.fixture
def nodes(real_database):
    async def add(**columns):
        async with mqtt_database.async_session() as session:
            for node_id in (SENDER, GATEWAY, OTHER):
                times = {"first_seen_us": OLD, "last_seen_us": OLD, **columns}
                session.add(Node(id=f"!{node_id:08x}", node_id=node_id, long_name="x", **times))
            await session.commit()

    return add


async def heard(node_id):
    async with mqtt_database.async_session() as session:
        node = (await session.execute(select(Node).where(Node.node_id == node_id))).scalar_one()
        return node.first_seen_us, node.last_seen_us


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "env",
    [
        report(1),
        report(1, PortNum.TEXT_MESSAGE_APP, b"hello"),
        report(1, PortNum.TEXT_MESSAGE_APP, b"hello", to=OTHER),
        report(1, PortNum.TRACEROUTE_APP, b""),
        report(1, PortNum.TELEMETRY_APP, b"\xff"),
        report(1, None),
        report(1, gateway="not a gateway"),
    ],
    ids=["telemetry", "text", "direct", "traceroute", "damaged", "encrypted", "no gateway"],
)
async def test_any_packet_counts(nodes, env):
    await nodes()
    start = int(time.time() * 1_000_000)
    await store(env)
    first, last = await heard(SENDER)
    assert first == OLD
    assert start <= last <= int(time.time() * 1_000_000)
    # Neither the gateway nor the receiver has sent anything.
    assert await heard(GATEWAY) == (OLD, OLD)
    assert await heard(OTHER) == (OLD, OLD)


@pytest.mark.asyncio
async def test_another_report_of_the_same_packet_counts(nodes):
    await nodes()
    await store(report(1))
    _, before = await heard(SENDER)
    await store(report(1, gateway="!a0000003"))
    assert (await heard(SENDER))[1] > before


@pytest.mark.asyncio
async def test_an_unknown_first_time_stays_unknown(nodes):
    # A node of an old database was there before. Today would be wrong.
    await nodes(first_seen_us=None, last_seen_us=None)
    await store(report(1))
    first, last = await heard(SENDER)
    assert first is None and last is not None


@pytest.mark.asyncio
async def test_an_unknown_sender_gets_no_node(nodes):
    await store(report(1), report(2, None), report(3, sender=0))
    async with mqtt_database.async_session() as session:
        assert await session.scalar(select(func.count()).select_from(Node)) == 0
        assert await session.scalar(select(func.count()).select_from(Packet)) == 3
