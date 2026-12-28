"""The byte of the node that relayed a packet, stored with each gateway's report."""

import pytest
from sqlalchemy import func, select
from test_presets import columns, get_json, migrate

from alembic import command
from meshtastic.protobuf.mqtt_pb2 import ServiceEnvelope
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshview import mqtt_database, mqtt_store, store
from meshview.models import Node, PacketSeen
from meshview.web_api import api

G1, G2, G3, G4 = 0xA0000001, 0xA0000002, 0xA0000003, 0xA0000004
SENDER = 0xB0000001
RELAY = 0xC00000A4


async def report(
    packet_id,
    gateway,
    sender=SENDER,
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
    await report(1, G4, relay=255)
    assert await relays(1) == {G1: 0xA4, G2: 0x7F, G3: 0, G4: 255}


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


async def add_nodes(*node_ids):
    async with mqtt_database.async_session() as session:
        session.add_all(Node(id=f"!{node_id:08x}", node_id=node_id) for node_id in node_ids)
        await session.commit()


async def hears(gateway, node_id, hop_start=3):
    """The gateway reports a packet of the node with 0 hops."""
    hears.packet_id += 1
    await report(hears.packet_id, gateway, sender=node_id, hop_start=hop_start)


hears.packet_id = 1000


async def seen(packet_id=1):
    """The reports of the packet as the API lists them, newest first."""
    answer = await get_json(
        api.api_packets_seen, match_info={"packet_id": str(packet_id)}, relays="1"
    )
    return answer["seen"]


async def relayed_by(packet_id=1):
    """The byte and the candidates of the only report of the packet."""
    (row,) = await seen(packet_id)
    return row["relay_node"], row["relay_candidates"]


@pytest.mark.asyncio
async def test_a_node_that_the_gateway_hears_directly(real_database):
    await add_nodes(RELAY)
    await hears(G1, RELAY)
    await report(1, G1, hops=1, relay=0xA4)
    assert await relayed_by() == (0xA4, [RELAY])


@pytest.mark.asyncio
async def test_a_node_that_hears_the_gateway_directly(real_database):
    await add_nodes(RELAY)
    await hears(RELAY, G1)
    await report(1, G1, hops=1, relay=0xA4)
    assert await relayed_by() == (0xA4, [RELAY])


@pytest.mark.asyncio
async def test_another_node_hearing_the_gateway_does_not_count(real_database):
    other = 0xC10000A4
    await add_nodes(RELAY, other)
    await hears(RELAY, G1)
    await hears(other, G2)  # it reports packets, only none of this gateway
    await report(1, G1, hops=1, relay=0xA4)
    assert await relayed_by() == (0xA4, [RELAY])


@pytest.mark.asyncio
async def test_the_gateway_hearing_another_node_does_not_count(real_database):
    other = 0xC10000A4
    await add_nodes(RELAY, other)
    await hears(G1, RELAY)
    await hears(G2, other)  # it is heard, only not by this gateway
    await report(1, G1, hops=1, relay=0xA4)
    assert await relayed_by() == (0xA4, [RELAY])


@pytest.mark.asyncio
async def test_no_direct_contact_is_no_candidate(real_database):
    one_hop, other_gateway, never = 0xC10000A4, 0xC20000A4, 0xC30000A4
    await add_nodes(one_hop, other_gateway, never)
    await report(2, G1, sender=one_hop, hops=1)
    await hears(G2, other_gateway)
    await report(1, G1, hops=1, relay=0xA4)
    assert await relayed_by() == (0xA4, [])


@pytest.mark.asyncio
async def test_without_hop_data_there_is_no_direct_contact(real_database):
    await add_nodes(RELAY)
    await hears(G1, RELAY, hop_start=0)
    await report(1, G1, hops=1, relay=0xA4)
    assert await relayed_by() == (0xA4, [])


@pytest.mark.asyncio
async def test_an_id_that_ends_in_00_is_sent_as_ff(real_database):
    await add_nodes(0xC0000000, 0xC00000FF)
    await hears(G1, 0xC0000000)
    await hears(G1, 0xC00000FF)
    await report(1, G1, hops=1, relay=0xFF)
    assert await relayed_by() == (0xFF, [0xC0000000, 0xC00000FF])


@pytest.mark.asyncio
async def test_the_sender_and_the_gateway_are_no_candidates(real_database):
    gateway, sender = 0xA10000A4, 0xB10000A4
    await add_nodes(gateway, sender)
    await hears(gateway, sender)
    await hears(gateway, gateway)
    await report(1, gateway, sender=sender, hops=1, relay=0xA4)
    assert await relayed_by() == (0xA4, [])


@pytest.mark.asyncio
async def test_at_most_ten_candidates_by_node_id(real_database):
    nodes = [0xC00000A4 + (i << 8) for i in range(12)]
    await add_nodes(*reversed(nodes))
    for node_id in reversed(nodes):
        await hears(G1, node_id)
    await report(1, G1, hops=1, relay=0xA4)
    assert await relayed_by() == (0xA4, nodes[:10])


@pytest.mark.asyncio
async def test_a_direct_or_unknown_report_has_no_candidates(real_database):
    await add_nodes(RELAY)
    await hears(G1, RELAY)
    await report(1, G1, relay=SENDER & 0xFF)
    assert await relayed_by(1) == (SENDER & 0xFF, [])
    await report(2, G1, hops=1, relay=0)
    assert await relayed_by(2) == (None, [])
    # Also not when another report of the same gateway and byte is looked up.
    await report(3, G1, relay=0xA4, rx_time=1)
    await report(3, G1, hops=1, relay=0xA4, rx_time=2)
    assert {row["rx_time"]: row["relay_candidates"] for row in await seen(3)} == {
        1: [],
        2: [RELAY],
    }


@pytest.mark.asyncio
async def test_two_reports_of_one_gateway_keep_their_own_relay(real_database):
    other = 0xC000007F
    await add_nodes(RELAY, other)
    await hears(G1, RELAY)
    await hears(G1, other)
    await report(1, G1, hops=1, relay=0xA4, rx_time=1)
    await report(1, G1, hops=2, relay=0x7F, rx_time=2)
    assert {
        row["rx_time"]: (row["relay_node"], row["relay_candidates"]) for row in await seen()
    } == {
        1: (0xA4, [RELAY]),
        2: (0x7F, [other]),
    }


@pytest.mark.asyncio
async def test_only_the_latest_reports_are_looked_up(real_database, monkeypatch):
    monkeypatch.setattr(store, "MAX_RELAY_REPORTS", 1)
    await add_nodes(RELAY)
    await hears(G1, RELAY)
    await report(1, G1, hops=1, relay=0xA4, rx_time=1)
    await report(1, G1, hops=1, relay=0xA4, rx_time=2)
    assert [
        (row["rx_time"], row["relay_node"], row["relay_candidates"]) for row in await seen()
    ] == [(2, 0xA4, [RELAY]), (1, 0xA4, [])]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "first_seen",
    [(300, 200, 100), (300, 100, None)],
    ids=["the oldest", "unknown counts as oldest"],
)
async def test_the_nodes_known_longest_are_looked_at(real_database, monkeypatch, first_seen):
    monkeypatch.setattr(store, "MAX_NODES_PER_ENDING", 2)
    nodes = [0xC00000A4, 0xC10000A4, 0xC20000A4]
    async with mqtt_database.async_session() as session:
        session.add_all(
            Node(id=f"!{node_id:08x}", node_id=node_id, first_seen_us=seen_us)
            for node_id, seen_us in zip(nodes, first_seen, strict=True)
        )
        await session.commit()
    for node_id in nodes:
        await hears(G1, node_id)
    await report(1, G1, hops=1, relay=0xA4)
    assert await relayed_by() == (0xA4, nodes[1:])


@pytest.mark.asyncio
@pytest.mark.parametrize("query", [{}, {"relays": "0"}], ids=["missing", "0"])
async def test_relays_are_looked_up_only_when_asked(real_database, monkeypatch, query):
    await add_nodes(RELAY)
    await hears(G1, RELAY)
    await report(1, G1, hops=1, relay=0xA4)
    called = []
    for name in ("get_relay_candidates", "get_packet"):

        async def lookup(*args, name=name):
            called.append(name)

        monkeypatch.setattr(store, name, lookup)

    answer = await get_json(api.api_packets_seen, match_info={"packet_id": "1"}, **query)
    (row,) = answer["seen"]
    assert row["relay_node"] == 0xA4
    assert "relay_candidates" not in row
    assert called == []
