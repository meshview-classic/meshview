"""The latest battery and status message of a node, for the list of nodes."""

import pytest
from sqlalchemy import select
from test_presets import columns, get_json, migrate, stored_rows

from alembic import command
from meshtastic.protobuf.mesh_pb2 import MeshPacket, Position, StatusMessage, User
from meshtastic.protobuf.mqtt_pb2 import ServiceEnvelope
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshtastic.protobuf.telemetry_pb2 import DeviceMetrics, EnvironmentMetrics, Telemetry
from meshview import mqtt_database, mqtt_store, node_values
from meshview.models import Node
from meshview.web_api import api

BEFORE = "c5e8a1f3d720"
NEW = {"status", "status_us", "battery_level", "battery_us"}
EVERYONE = 0xFFFFFFFF
NOTHING = (None, None, None, None)


def mesh_packet(portnum, payload, to=EVERYONE):
    packet = MeshPacket(id=1, to=to)
    packet.decoded.portnum = portnum
    packet.decoded.payload = payload
    return packet


def device(**metrics):
    telemetry = Telemetry(device_metrics=DeviceMetrics(**metrics))
    return mesh_packet(PortNum.TELEMETRY_APP, telemetry.SerializeToString())


def environment():
    telemetry = Telemetry(environment_metrics=EnvironmentMetrics(temperature=20))
    return mesh_packet(PortNum.TELEMETRY_APP, telemetry.SerializeToString())


def status(words, to=EVERYONE):
    payload = StatusMessage(status=words).SerializeToString()
    return mesh_packet(PortNum.NODE_STATUS_APP, payload, to)


async def add_nodes(*node_ids):
    async with mqtt_database.async_session() as session:
        session.add_all(Node(id=f"!{node_id:08x}", node_id=node_id) for node_id in node_ids)
        await session.commit()


async def values():
    """Battery, its time, status and its time of each node."""
    query = select(
        Node.node_id, Node.battery_level, Node.battery_us, Node.status, Node.status_us
    ).order_by(Node.node_id)
    async with mqtt_database.async_session() as session:
        return {node_id: tuple(rest) for node_id, *rest in await session.execute(query)}


@pytest.mark.asyncio
async def test_goes_down_and_up(real_database):
    await add_nodes(1)
    await send(1, 1, device(battery_level=80))
    rows = await stored_rows()

    await migrate(command.downgrade, BEFORE)
    assert not NEW & await columns("node")
    assert await stored_rows() == rows

    await migrate(command.upgrade, "head")
    assert await columns("node") == set(Node.__table__.columns.keys())
    assert NEW <= await columns("node")
    assert await stored_rows() == rows
    assert await values() == {1: NOTHING}


def battery(level, time_us=5):
    return {"battery_level": level, "battery_us": time_us if level else None}


def words(text, time_us=5):
    return {"status": text, "status_us": time_us if text else None}


# A packet, and the columns that it changes.
CASES = [
    (device(battery_level=1), battery(1)),
    (device(battery_level=100, voltage=4.1), battery(100)),
    (device(battery_level=101), battery(101)),
    (device(battery_level=2**31 - 1), battery(2**31 - 1)),
    # Usable, but without a battery.
    (device(battery_level=0, voltage=3.9), battery(None)),
    (device(battery_level=2**31, voltage=3.9), battery(None)),
    (device(battery_level=2**32 - 1, uptime_seconds=60), battery(None)),
    (device(channel_utilization=0), battery(None)),
    (device(air_util_tx=1.5), battery(None)),
    # Nothing usable.
    (device(), {}),
    (device(battery_level=0), {}),
    (device(voltage=0), {}),
    (device(voltage=-1), {}),
    (device(voltage=float("inf")), {}),
    (device(voltage=float("nan")), {}),
    (device(uptime_seconds=2**31), {}),
    (device(channel_utilization=float("nan"), air_util_tx=float("inf")), {}),
    (environment(), {}),
    (mesh_packet(PortNum.TELEMETRY_APP, b"\xff\xff"), {}),
    (status("Solar, 5 dBi"), words("Solar, 5 dBi")),
    (status("<b>Hi</b>"), words("<b>Hi</b>")),
    (status("a\0b"), words("ab")),
    (status("я" * 300), words("я" * 200)),
    (status(""), words(None)),
    (status("\0"), words(None)),
    (status("\u200b \n"), words(None)),
    (status("\u2800\u115f\u1160\u3164\uffa0"), words(None)),
    (status("secret", to=6), {}),
    (status("", to=6), {}),
    (mesh_packet(PortNum.NODE_STATUS_APP, b"\xff\xff"), {}),
    (mesh_packet(PortNum.TEXT_MESSAGE_APP, b"hello"), {}),
    (MeshPacket(to=EVERYONE, encrypted=b"abc"), {}),
]


@pytest.mark.parametrize(("packet", "changed"), CASES)
def test_changed_values(packet, changed):
    assert node_values.changed_values(packet, 5) == changed


async def send(packet_id, sender, packet, gateway=0xA0000001):
    env = ServiceEnvelope(channel_id="LongFast", gateway_id=f"!{gateway:08x}")
    env.packet.CopyFrom(packet)
    env.packet.id = packet_id
    setattr(env.packet, "from", sender)
    await mqtt_store.process_envelope("msh/x/2/e/LongFast/!a0000001", env)


@pytest.fixture
def clock(monkeypatch):
    """Set the time in seconds with clock(seconds)."""
    now = {"seconds": 1_800_000_000}
    monkeypatch.setattr(mqtt_store.time, "time", lambda: now["seconds"])
    return lambda seconds: now.update(seconds=seconds)


@pytest.mark.asyncio
async def test_storing(real_database, clock):
    await add_nodes(1)
    clock(10)
    await send(1, 1, device(battery_level=80))
    await send(2, 1, status("old"))
    clock(20)
    await send(3, 1, device(battery_level=55))
    await send(4, 1, status("new"))
    expected = {1: (55, 20_000_000, "new", 20_000_000)}
    assert await values() == expected

    # Other gateways report the older packets late.
    clock(30)
    await send(1, 1, device(battery_level=80), gateway=0xA0000002)
    await send(2, 1, status("old"), gateway=0xA0000002)
    assert await values() == expected

    # These say nothing about battery or status.
    user = User(id="!00000001", long_name="One", short_name="1").SerializeToString()
    await send(5, 1, mesh_packet(PortNum.NODEINFO_APP, user))
    position = Position(latitude_i=377_000_000, longitude_i=-1_224_000_000).SerializeToString()
    await send(6, 1, mesh_packet(PortNum.POSITION_APP, position))
    await send(7, 1, environment())
    assert await values() == expected


@pytest.mark.asyncio
async def test_an_unknown_sender_gets_no_node(real_database):
    await send(1, 9, device(battery_level=80))
    await send(2, 9, status("Hi"))
    assert await values() == {}


@pytest.mark.asyncio
async def test_nodes_api(real_database, clock):
    await add_nodes(1, 2)
    clock(10)
    await send(1, 1, device(battery_level=101))
    await send(2, 1, status("<b>Hi</b>"))
    await send(3, 1, status("secret", to=6))
    await send(4, 2, mesh_packet(PortNum.TEXT_MESSAGE_APP, b"hello"))

    answer = await get_json(api.api_nodes)
    nodes = {node["node_id"]: node for node in answer["nodes"]}
    old = (
        "id node_id long_name short_name hw_model firmware role last_lat last_long last_altitude "
        "channel is_mqtt_gateway first_seen_us last_seen_us"
    ).split()
    assert list(nodes[1])[: len(old)] == old
    assert set(nodes[1]) == {*old, *NEW}
    assert {name: nodes[1][name] for name in NEW} == {
        "battery_level": 101,
        "battery_us": 10_000_000,
        "status": "<b>Hi</b>",
        "status_us": 10_000_000,
    }
    assert {name: nodes[2][name] for name in NEW} == dict.fromkeys(NEW)
    assert "secret" not in str(answer)
