"""The radio preset of a packet and of each of its reports, learned from the channel names."""

import json
import time
import types
import warnings
from pathlib import Path

import pytest
from sqlalchemy import inspect, select, text

from alembic import command
from meshtastic.protobuf.mqtt_pb2 import MapReport, ServiceEnvelope
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshview import database, migrations, mqtt_database, mqtt_store, store, web  # noqa: F401
from meshview.models import Packet, PacketSeen
from meshview.web_api import api

G1, G2, UNKNOWN = 0xA0000001, 0xA0000002, 0xA0000003
START = 1_800_000_000
HOUR = 3600


@pytest.fixture
def clock(monkeypatch):
    """Our own clock, which the test sets."""
    now = [START]
    monkeypatch.setattr(mqtt_store.time, "time", lambda: now[0])
    return now


async def report(
    packet_id,
    gateway,
    channel,
    rx_time=1_700_000_000,
    portnum=PortNum.TEXT_MESSAGE_APP,
    payload=b"hello",
):
    gateway_id = f"!{gateway:08x}" if isinstance(gateway, int) else gateway
    env = ServiceEnvelope(channel_id=channel, gateway_id=gateway_id)
    env.packet.id = packet_id
    setattr(env.packet, "from", 0xB0000001)
    env.packet.to = 0xFFFFFFFF
    env.packet.rx_time = rx_time
    env.packet.decoded.portnum = portnum
    env.packet.decoded.payload = payload
    await mqtt_store.process_envelope(f"msh/x/2/e/{channel}/{gateway_id}", env)


async def presets(packet_id):
    """The packet's preset, and the preset of each of its reports by gateway."""
    async with mqtt_database.async_session() as session:
        packet = await session.scalar(select(Packet.preset).where(Packet.id == packet_id))
        reports = await session.execute(
            select(PacketSeen.node_id, PacketSeen.preset).where(PacketSeen.packet_id == packet_id)
        )
        return packet, dict(reports.all())


@pytest.mark.asyncio
async def test_the_gateway_tells_the_preset(real_database):
    await report(1, G1, "NarrowSlow")
    await report(2, G1, "Test")
    await report(3, G2, "LongFast")
    await report(4, G2, "Test")
    assert await presets(2) == ("NarrowSlow", {G1: "NarrowSlow"})
    assert await presets(4) == ("LongFast", {G2: "LongFast"})


@pytest.mark.asyncio
async def test_the_channel_name_of_a_map_report_counts(real_database):
    payload = MapReport(long_name="Map Node", short_name="MAP").SerializeToString()
    await report(1, G1, "NarrowSlow", portnum=PortNum.MAP_REPORT_APP, payload=payload)
    await report(2, G1, "Test")
    assert await presets(2) == ("NarrowSlow", {G1: "NarrowSlow"})


@pytest.mark.asyncio
async def test_a_later_gateway_supplies_the_preset(real_database):
    await report(1, G1, "NarrowSlow")
    await report(2, UNKNOWN, "Test")
    assert await presets(2) == (None, {UNKNOWN: None})
    await report(2, G1, "Test")
    assert await presets(2) == ("NarrowSlow", {UNKNOWN: None, G1: "NarrowSlow"})
    await report(3, G2, "LongFast")
    await report(2, G2, "Test")
    assert (await presets(2))[0] == "NarrowSlow"


@pytest.mark.asyncio
async def test_a_gateway_that_changes_its_preset(real_database):
    await report(1, G1, "LongFast")
    await report(2, G1, "Test")
    await report(3, G1, "NarrowSlow")
    await report(4, G1, "Test")
    assert await presets(2) == ("LongFast", {G1: "LongFast"})
    assert await presets(4) == ("NarrowSlow", {G1: "NarrowSlow"})


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("silence", "expected"),
    [(23 * HOUR, "NarrowSlow"), (24 * HOUR, "NarrowSlow"), (24 * HOUR + 1, None)],
)
async def test_a_preset_lasts_24_hours_by_our_clock(real_database, clock, silence, expected):
    # The gateway's clock is wrong, in both directions, so rx_time must not count.
    await report(1, G1, "NarrowSlow", rx_time=4_000_000_000)
    clock[0] += silence
    await report(2, G1, "Test", rx_time=1)
    assert await presets(2) == (expected, {G1: expected})


@pytest.mark.asyncio
async def test_without_a_gateway_only_the_channel_name_counts(real_database):
    await report(1, "nonsense", "LongFast")
    await report(2, "nonsense", "Test")
    assert await presets(1) == ("LongFast", {})
    assert await presets(2) == (None, {})
    # It also gives a stored packet its preset.
    await report(2, "", "NarrowSlow")
    assert await presets(2) == ("NarrowSlow", {})


@pytest.mark.asyncio
async def test_names_not_on_the_list_teach_nothing(real_database):
    await report(1, G1, "longfast")
    await report(2, G1, "Custom")
    await report(3, G1, "Test")
    for packet_id in (1, 2, 3):
        assert await presets(packet_id) == (None, {G1: None})


@pytest.mark.asyncio
async def test_a_restart_reads_the_presets_from_the_reports(real_database, clock):
    await report(1, G2, "ShortFast")
    clock[0] += 1
    await report(2, G1, "LongFast")
    clock[0] += HOUR
    await report(3, G1, "NarrowSlow")
    clock[0] += HOUR
    await report(4, G1, "Test")

    # G2's only report is now one second too old, the first of G1 exactly 24 hours old.
    clock[0] = START + 1 + 24 * HOUR
    mqtt_store.GATEWAY_PRESETS.clear()
    await mqtt_store.load_gateway_presets()

    await report(5, G1, "Test")
    await report(6, G2, "Test")
    assert await presets(5) == ("NarrowSlow", {G1: "NarrowSlow"})
    assert await presets(6) == (None, {G2: None})


@pytest.mark.asyncio
async def test_a_restart_keeps_a_preset_that_is_exactly_24_hours_old(real_database, clock):
    await report(1, G1, "NarrowSlow")
    clock[0] += 24 * HOUR
    mqtt_store.GATEWAY_PRESETS.clear()
    await mqtt_store.load_gateway_presets()
    assert mqtt_store.GATEWAY_PRESETS == {G1: ("NarrowSlow", START * 1_000_000)}


@pytest.mark.asyncio
async def test_only_the_gateways_that_reported_last_are_remembered(
    real_database, clock, monkeypatch
):
    monkeypatch.setattr(mqtt_store, "MAX_GATEWAY_PRESETS", 3)
    first, second, third, fourth = range(0xA0000011, 0xA0000015)
    for packet_id, (gateway, channel) in enumerate(
        [
            (first, "LongFast"),
            (second, "LongFast"),
            (third, "ShortFast"),
            (first, "NarrowSlow"),  # known the longest, but reported again
            (second, "Test"),  # tells no preset, so it does not count
            (fourth, "TinyFast"),
        ],
        1,
    ):
        clock[0] += 1
        await report(packet_id, gateway, channel)

    expected = [
        (third, ("ShortFast", (START + 3) * 1_000_000)),
        (first, ("NarrowSlow", (START + 4) * 1_000_000)),
        (fourth, ("TinyFast", (START + 6) * 1_000_000)),
    ]
    assert list(mqtt_store.GATEWAY_PRESETS.items()) == expected

    mqtt_store.GATEWAY_PRESETS.clear()
    await mqtt_store.load_gateway_presets()
    assert list(mqtt_store.GATEWAY_PRESETS.items()) == expected

    # After the restart, too, the next one takes the place of the oldest.
    await report(7, second, "LongFast")
    assert list(mqtt_store.GATEWAY_PRESETS) == [first, fourth, second]


@pytest.mark.asyncio
async def test_the_database_process_reads_the_presets_at_startup(
    real_database, monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)  # importing startdb opens its log file
    import startdb

    jobs = {"load_database_from_mqtt", "daily_snapshot_at", "refresh_gateways_hourly"}
    started = set()

    def stand_in(name):
        async def job(*args):
            started.add(name)

        return job

    for name in jobs:
        monkeypatch.setattr(startdb, name, stand_in(name))
    for name in ("backup_enabled", "enabled"):
        monkeypatch.setitem(startdb.CONFIG["cleanup"], name, "False")
    url = mqtt_database.engine.url.render_as_string(hide_password=False)
    monkeypatch.setitem(startdb.CONFIG["database"], "connection_string", url)

    await report(1, G1, "NarrowSlow")
    mqtt_store.GATEWAY_PRESETS.clear()  # as in a new process
    await mqtt_database.engine.dispose()  # main() makes its own engine
    monkeypatch.chdir(Path(__file__).parent.parent)  # alembic.ini has relative paths
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "No path_separator", DeprecationWarning)
        await startdb.main()
    assert started == jobs

    await report(2, G1, "Test")
    assert await presets(2) == ("NarrowSlow", {G1: "NarrowSlow"})


async def get_json(handler, match_info=None, **query):
    """The answer of an API handler. Importing web gave the API what it needs."""
    request = types.SimpleNamespace(query=query, match_info=match_info or {})
    return json.loads((await handler(request)).text)


@pytest.mark.asyncio
async def test_the_packets_of_the_api_hold_the_preset(real_database):
    await report(1, G1, "NarrowSlow")
    await report(2, G1, "Test")
    await report(3, UNKNOWN, "Test")

    listed = (await get_json(api.api_packets))["packets"]
    assert {p["id"]: p["preset"] for p in listed} == {1: "NarrowSlow", 2: "NarrowSlow", 3: None}
    for packet_id, preset in ((2, "NarrowSlow"), (3, None)):
        (packet,) = (await get_json(api.api_packets, packet_id=str(packet_id)))["packets"]
        assert packet["preset"] == preset


@pytest.mark.asyncio
async def test_the_reports_of_the_api_hold_the_preset(real_database):
    await report(1, G1, "NarrowSlow")
    await report(2, UNKNOWN, "Test")
    await report(2, G1, "Test")

    seen = (await get_json(api.api_packets_seen, match_info={"packet_id": "2"}))["seen"]
    assert {row["node_id"]: row["preset"] for row in seen} == {UNKNOWN: None, G1: "NarrowSlow"}


@pytest.mark.asyncio
async def test_the_channels_of_the_api_come_with_their_presets(real_database):
    await report(1, UNKNOWN, "Test")
    await report(2, G1, "NarrowSlow")
    await report(3, G1, "Test")
    await report(4, G1, "Test")
    await report(5, G2, "LongFast")
    await report(6, G2, "Test")

    assert await get_json(api.api_channels) == {
        "channels": ["LongFast", "NarrowSlow", "Test"],
        "presets": [
            {"channel": "LongFast", "preset": "LongFast"},
            {"channel": "NarrowSlow", "preset": "NarrowSlow"},
            {"channel": "Test", "preset": "LongFast"},
            {"channel": "Test", "preset": "NarrowSlow"},
            {"channel": "Test", "preset": None},
        ],
    }


@pytest.mark.asyncio
async def test_the_presets_of_a_channel_have_the_same_order_on_both_databases(real_database):
    # A database that sorts by language puts VeryLongSlow before VLongSlow.
    now_us = int(time.time() * 1_000_000)
    stored = [None, "VeryLongSlow", "LongFast", "VLongSlow", "LongFast"]
    async with mqtt_database.async_session() as session:
        session.add_all(
            Packet(id=i, channel="Bots", preset=preset, import_time_us=now_us)
            for i, preset in enumerate(stored, 1)
        )
        session.add(Packet(id=10, preset="ShortFast", import_time_us=now_us))  # no channel
        await session.commit()

    assert await store.get_channel_presets_in_period("hour", 24) == [
        ("Bots", "LongFast"),
        ("Bots", "VLongSlow"),
        ("Bots", "VeryLongSlow"),
        ("Bots", None),
    ]


async def columns(table):
    async with mqtt_database.engine.connect() as connection:
        found = await connection.run_sync(lambda sync: inspect(sync).get_columns(table))
    return {column["name"] for column in found}


async def migrate(step, revision):
    url = mqtt_database.engine.url.render_as_string(hide_password=False)
    # A pooled connection may hold a statement prepared for the old columns.
    await mqtt_database.engine.dispose()
    await database.engine.dispose()
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "No path_separator", DeprecationWarning)
        step(migrations.get_alembic_config(url), revision)


async def stored_rows():
    async with mqtt_database.engine.connect() as connection:
        return [
            (await connection.execute(text(f"SELECT count(*) FROM {table}"))).scalar_one()
            for table in ("packet", "packet_seen")
        ]


@pytest.mark.asyncio
async def test_the_migration_goes_down_and_up_with_rows(real_database):
    await report(1, G1, "NarrowSlow")

    await migrate(command.downgrade, "7b3e9d5a1c24")
    for model in (Packet, PacketSeen):
        assert "preset" not in await columns(model.__tablename__)
    assert await stored_rows() == [1, 1]

    await migrate(command.upgrade, "head")
    for model in (Packet, PacketSeen):
        assert await columns(model.__tablename__) == set(model.__table__.columns.keys())
        assert "preset" in model.__table__.columns
    assert await stored_rows() == [1, 1]
    assert await presets(1) == (None, {G1: None})
