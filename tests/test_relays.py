"""The byte of the node that relayed a packet, stored with each gateway's report."""

import pytest
from sqlalchemy import func, select
from test_presets import columns, migrate

from alembic import command
from meshtastic.protobuf.mqtt_pb2 import ServiceEnvelope
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshview import mqtt_database, mqtt_store
from meshview.models import PacketSeen

G1, G2, G3 = 0xA0000001, 0xA0000002, 0xA0000003


async def report(
    packet_id,
    gateway,
    sender=0xB0000001,
    hops=0,
    relay=0,
    hop_start=3,
    rx_time=1_700_000_000,
):
    gateway_id = f"!{gateway:08x}"
    env = ServiceEnvelope(channel_id="LongFast", gateway_id=gateway_id)
    env.packet.id = packet_id
    setattr(env.packet, "from", sender)
    env.packet.to = 0xFFFFFFFF
    env.packet.rx_time = rx_time
    env.packet.hop_start = hop_start
    env.packet.hop_limit = max(hop_start - hops, 0)
    env.packet.relay_node = relay
    env.packet.decoded.portnum = PortNum.TEXT_MESSAGE_APP
    env.packet.decoded.payload = b"hello"
    await mqtt_store.process_envelope(f"msh/x/2/e/LongFast/{gateway_id}", env)


async def relays(packet_id):
    """The stored byte of each of the packet's reports, by gateway."""
    async with mqtt_database.async_session() as session:
        reports = await session.execute(
            select(PacketSeen.node_id, PacketSeen.relay_node).where(
                PacketSeen.packet_id == packet_id
            )
        )
        return dict(reports.all())


@pytest.mark.asyncio
async def test_each_report_keeps_its_own_byte(real_database):
    await report(1, G1, relay=0xA4)
    await report(1, G2, relay=0x7F)
    await report(1, G3, relay=0)
    assert await relays(1) == {G1: 0xA4, G2: 0x7F, G3: 0}


@pytest.mark.asyncio
async def test_a_byte_that_no_node_sends_is_left_out(real_database):
    await report(1, G1, relay=256)
    await report(1, G2, relay=2**32 - 1)
    assert await relays(1) == {G1: None, G2: None}


async def stored_reports():
    async with mqtt_database.async_session() as session:
        return await session.scalar(select(func.count()).select_from(PacketSeen))


@pytest.mark.asyncio
async def test_the_migration_goes_down_and_up_with_rows(real_database):
    await report(1, G1, relay=0xA4)

    await migrate(command.downgrade, "9c1f4b7a2e60")
    assert "relay_node" not in await columns("packet_seen")
    assert await stored_reports() == 1

    await migrate(command.upgrade, "head")
    assert await columns("packet_seen") == set(PacketSeen.__table__.columns.keys())
    assert "relay_node" in PacketSeen.__table__.columns
    assert await stored_reports() == 1
    assert await relays(1) == {G1: None}
