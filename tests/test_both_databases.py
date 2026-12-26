"""Writing to the database works the same on SQLite and on PostgreSQL."""

import asyncio
import json
import time
import types

import pytest
from sqlalchemy import func, inspect, select

from meshtastic.protobuf.mesh_pb2 import Position, RouteDiscovery, User
from meshtastic.protobuf.mqtt_pb2 import MapReport, ServiceEnvelope
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshview import mqtt_database, mqtt_store
from meshview.models import DailySnapshot, Node, Packet, PacketSeen, Traceroute

TOPIC = "msh/x/2/e/LongFast/!a0000001"
DAY_US = 24 * 3600 * 1_000_000


def envelope(packet_id, sender, portnum, payload):
    env = ServiceEnvelope(channel_id="LongFast", gateway_id="!a0000001")
    env.packet.id = packet_id
    setattr(env.packet, "from", sender)
    env.packet.to = 0xFFFFFFFF
    env.packet.rx_time = 1_700_000_000
    env.packet.decoded.portnum = portnum
    env.packet.decoded.payload = payload
    return env


async def count(model):
    async with mqtt_database.async_session() as session:
        return (await session.execute(select(func.count()).select_from(model))).scalar_one()


async def node(node_id):
    async with mqtt_database.async_session() as session:
        return (await session.execute(select(Node).where(Node.node_id == node_id))).scalar_one()


@pytest.mark.asyncio
async def test_storing_and_snapshot(real_database):
    envelopes = [
        envelope(1, 0xA0000002, PortNum.TEXT_MESSAGE_APP, b"hello"),
        envelope(
            2,
            0xA0000005,
            PortNum.NODEINFO_APP,
            User(id="!a0000005", long_name="Hill Top", short_name="HILL").SerializeToString(),
        ),
        envelope(
            3,
            0xA0000003,
            PortNum.POSITION_APP,
            Position(latitude_i=377_000_000, longitude_i=-1_224_000_000).SerializeToString(),
        ),
        envelope(
            4,
            0xA0000004,
            PortNum.TRACEROUTE_APP,
            RouteDiscovery(route=[0xA0000002]).SerializeToString(),
        ),
        envelope(
            5,
            0xA0000006,
            PortNum.MAP_REPORT_APP,
            MapReport(long_name="Map Node", short_name="MAP").SerializeToString(),
        ),
    ]
    for env in envelopes:
        await mqtt_store.process_envelope(TOPIC, env)
        await mqtt_store.process_envelope(TOPIC, env)

    assert await count(Packet) == 5
    assert await count(PacketSeen) == 5
    # Traceroutes have no uniqueness rule, so the second copy is stored as well.
    assert await count(Traceroute) == 2
    assert (await node(0xA0000005)).long_name == "Hill Top"
    # A failed map report is only printed, so look for what it should have written.
    assert (await node(0xA0000006)).long_name == "Map Node"
    assert (await node(0xA0000003)).last_lat == 377_000_000

    await mqtt_store.capture_daily_snapshot()
    await mqtt_store.capture_daily_snapshot()

    assert await count(DailySnapshot) == 1


@pytest.mark.asyncio
async def test_traceroutes_are_indexed_by_packet(real_database):
    # Without it PostgreSQL reads every traceroute once for each packet the cleanup deletes.
    async with mqtt_database.engine.connect() as connection:
        indexes = await connection.run_sync(lambda c: inspect(c).get_indexes("traceroute"))

    assert ["packet_id"] in [index["column_names"] for index in indexes]


@pytest.mark.asyncio
async def test_cleanup(real_database, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # importing startdb opens its log file
    import startdb

    monkeypatch.setattr(startdb, "cleanup_status_file", str(tmp_path / "status.json"))
    sleeps = []

    async def sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) > 1:
            raise asyncio.CancelledError

    monkeypatch.setattr(startdb, "asyncio", types.SimpleNamespace(sleep=sleep))

    now_us = int(time.time() * 1_000_000)
    old = now_us - 20 * DAY_US
    new = now_us - 3600 * 1_000_000
    # packet id: (age of the packet, age of its reception and traceroute)
    ages = {1: (old, old), 2: (old, new), 3: (new, old), 4: (new, new)}
    async with mqtt_database.async_session() as session:
        for packet_id, (packet_time, _) in ages.items():
            session.add(Packet(id=packet_id, import_time_us=packet_time))
        await session.flush()  # PostgreSQL needs the packets before what points to them
        for packet_id, (_, seen_time) in ages.items():
            session.add(
                PacketSeen(packet_id=packet_id, node_id=1, rx_time=0, import_time_us=seen_time)
            )
            session.add(Traceroute(packet_id=packet_id, import_time_us=seen_time))
        session.add(Node(id="!00000001", node_id=1, last_seen_us=old))
        session.add(Node(id="!00000002", node_id=2, last_seen_us=new))
        await session.commit()

    with pytest.raises(asyncio.CancelledError):
        await startdb.daily_cleanup_at(days_to_keep=14, vacuum_db=False)

    async def left(column):
        async with mqtt_database.async_session() as session:
            return list((await session.execute(select(column).order_by(column))).scalars())

    status = json.loads((tmp_path / "status.json").read_text())
    assert status["status"] == "ok", status["error"]
    assert status["rows_deleted"] == {"packet": 2, "packet_seen": 3, "traceroute": 3, "node": 1}
    assert await left(Packet.id) == [3, 4]
    assert await left(PacketSeen.packet_id) == [4]
    assert await left(Traceroute.packet_id) == [4]
    assert await left(Node.node_id) == [2]
