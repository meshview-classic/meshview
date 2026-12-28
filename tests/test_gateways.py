"""Nodes that report packets over MQTT are marked as gateways, and made-up ones cost no memory."""

import asyncio
import types

import pytest
from sqlalchemy import delete, select, update

from meshtastic.protobuf.mesh_pb2 import User
from meshtastic.protobuf.mqtt_pb2 import ServiceEnvelope
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshview import mqtt_database, mqtt_store
from meshview.models import Node, PacketSeen

SENDER = 0xB0000001


async def report(packet_id, gateway, node=None):
    """A gateway reports a text, or the node info of `node`."""
    env = ServiceEnvelope(channel_id="LongFast", gateway_id=f"!{gateway:08x}")
    env.packet.id = packet_id
    setattr(env.packet, "from", node or SENDER)
    env.packet.to = 0xFFFFFFFF
    if node:
        env.packet.decoded.portnum = PortNum.NODEINFO_APP
        env.packet.decoded.payload = User(id=f"!{node:08x}", long_name="Hill").SerializeToString()
    else:
        env.packet.decoded.portnum = PortNum.TEXT_MESSAGE_APP
        env.packet.decoded.payload = b"hello"
    await mqtt_store.process_envelope("msh/x/2/e/LongFast/!00000001", env)


async def marked():
    async with mqtt_database.async_session() as session:
        query = select(Node.node_id).where(Node.is_mqtt_gateway.is_(True)).order_by(Node.node_id)
        return (await session.execute(query)).scalars().all()


@pytest.mark.asyncio
async def test_a_gateway_heard_before_its_node_info_is_marked(real_database):
    gateway = 0xA0000001
    await report(1, gateway)
    assert await marked() == []
    await report(2, gateway, node=gateway)
    await report(3, gateway)
    assert await marked() == [gateway]


@pytest.mark.asyncio
async def test_made_up_gateways_do_not_fill_the_memory(real_database):
    for i in range(20):
        await report(1, 0xC0000000 + i)
    assert mqtt_store.MQTT_GATEWAY_CACHE == set()


@pytest.mark.asyncio
async def test_known_gateways_are_limited_too(real_database, monkeypatch):
    monkeypatch.setattr(mqtt_store, "MAX_GATEWAYS", 3)
    gateways = [0xA0000001 + i for i in range(5)]
    for i, gateway in enumerate(gateways):
        await report(10 + i, SENDER, node=gateway)
    for gateway in gateways * 2:
        await report(1, gateway)
        assert len(mqtt_store.MQTT_GATEWAY_CACHE) <= 3
    assert await marked() == gateways


@pytest.mark.asyncio
async def test_a_restart_loads_no_more_than_the_limit(real_database, monkeypatch):
    monkeypatch.setattr(mqtt_store, "MAX_GATEWAYS", 3)
    async with mqtt_database.async_session() as session:
        for i in range(1, 6):
            session.add(Node(id=f"!{i:08x}", node_id=i, is_mqtt_gateway=True))
        await session.commit()
    await mqtt_store.load_gateway_cache()
    assert len(mqtt_store.MQTT_GATEWAY_CACHE) == 3


HOUR_US = 3600 * 1_000_000


async def age_reports(gateway, hours):
    """Move the reports of a gateway into the past."""
    async with mqtt_database.async_session() as session:
        await session.execute(
            update(PacketSeen)
            .where(PacketSeen.node_id == gateway)
            .values(import_time_us=PacketSeen.import_time_us - hours * HOUR_US)
        )
        await session.commit()


@pytest.mark.asyncio
async def test_a_gateway_without_a_report_for_a_day_is_none_until_the_next(real_database):
    quiet, busy = 0xA0000001, 0xA0000002
    await report(1, SENDER, node=quiet)
    await report(2, SENDER, node=busy)
    await report(3, quiet)
    await report(4, busy)

    await age_reports(quiet, 23)
    await mqtt_store.refresh_gateways()
    assert await marked() == [quiet, busy]

    await age_reports(quiet, 2)
    await report(5, busy, node=quiet)  # its node is still heard, by another gateway
    await mqtt_store.refresh_gateways()
    assert await marked() == [busy]

    await report(6, quiet)
    assert await marked() == [quiet, busy]


@pytest.mark.asyncio
async def test_a_gateway_that_the_cleanup_removed_is_marked_again(real_database):
    gateway = 0xA0000001
    await report(1, SENDER, node=gateway)
    await report(2, gateway)
    async with mqtt_database.async_session() as session:
        await session.execute(delete(Node).where(Node.node_id == gateway))
        await session.commit()
    await report(3, SENDER, node=gateway)
    await mqtt_store.refresh_gateways()
    await report(4, gateway)
    assert await marked() == [gateway]


@pytest.mark.asyncio
async def test_the_gateways_are_checked_every_hour_also_after_an_error(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # importing startdb opens its log file
    import startdb

    sleeps, checks = [], []

    async def sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) > 2:
            raise asyncio.CancelledError

    async def refresh():
        assert startdb.db_lock.locked()
        checks.append(len(sleeps))
        raise RuntimeError("the database is away")

    monkeypatch.setattr(startdb, "asyncio", types.SimpleNamespace(sleep=sleep))
    monkeypatch.setattr(startdb, "db_lock", asyncio.Lock())
    monkeypatch.setattr(mqtt_store, "refresh_gateways", refresh)
    with pytest.raises(asyncio.CancelledError):
        await startdb.refresh_gateways_hourly()
    assert sleeps == [3600, 3600, 3600]
    assert checks == [1, 2]
