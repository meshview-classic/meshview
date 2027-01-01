"""Writing to the database works the same on SQLite and on PostgreSQL."""

import asyncio
import json
import random
import time
import types
from datetime import datetime, timezone

import pytest
from aiohttp import web
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import DBAPIError

import meshview.web  # noqa: F401  (sets up the API)
from meshtastic.protobuf.mesh_pb2 import Position, RouteDiscovery, User
from meshtastic.protobuf.mqtt_pb2 import MapReport, ServiceEnvelope
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshview import database, mqtt_database, mqtt_store, store
from meshview.models import DailySnapshot, Node, Packet, PacketSeen, Traceroute
from meshview.web_api import api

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
async def test_a_database_error_does_not_show_the_packet(real_database):
    # A failed store is logged with its error, and a packet can hold a direct message.
    statement = text("SELECT * FROM missing_table WHERE payload = :payload")
    for module in (mqtt_database, database):
        async with module.async_session() as session:
            with pytest.raises(DBAPIError) as failed:
                await session.execute(statement, {"payload": "needle"})

        assert "missing_table" in str(failed.value)
        assert "needle" not in str(failed.value)


@pytest.fixture
def west_of_utc():
    """The computer's clock is eight hours behind UTC, or seven in summer."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("TZ", "America/Los_Angeles")
        time.tzset()
        yield
    time.tzset()


@pytest.mark.asyncio
async def test_cleanup(real_database, west_of_utc, monkeypatch, tmp_path):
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
    # Two hours before the limit of 14 days, which must not move with the computer's time zone.
    new = now_us - 14 * DAY_US + 2 * 3600 * 1_000_000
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


async def add(*rows):
    async with mqtt_database.async_session() as session:
        for row in rows:
            session.add(row)
            await session.flush()  # PostgreSQL needs a packet before its reception
        await session.commit()


def hour_old_us():
    return int((time.time() - 3600) * 1_000_000)


async def get_json(handler, **query):
    response = await handler(types.SimpleNamespace(query=query))
    return json.loads(response.text)


@pytest.mark.asyncio
async def test_periods_are_utc(real_database):
    sent_us = hour_old_us()
    await add(Packet(id=1, import_time_us=sent_us))
    sent = datetime.fromtimestamp(sent_us / 1_000_000, timezone.utc)  # noqa: UP017

    hours = await store.get_packet_stats("hour", 24)
    days = await store.get_packet_stats("day", 2)

    assert hours["data"] == [{"period": sent.strftime("%Y-%m-%d %H:00"), "count": 1}]
    assert days["data"] == [{"period": sent.strftime("%Y-%m-%d"), "count": 1}]


@pytest.mark.asyncio
async def test_contains(real_database):
    payloads = {
        1: b"\x0d\x00Needle",  # SQLite stops at a zero byte
        2: b"\x0dNeedle\x00x",
        3: "привет".encode(),
        4: b"\xffback\\slash",
        5: b"a%b",
    }
    sent_us = hour_old_us()
    await add(
        *(
            Packet(id=i, portnum=PortNum.POSITION_APP, payload=payload, import_time_us=sent_us)
            for i, payload in payloads.items()
        ),
        Packet(
            id=6,
            portnum=PortNum.TEXT_MESSAGE_APP,
            to_node_id=5,
            payload=b"secretneedle",
            import_time_us=sent_us,
        ),
        Packet(
            id=7,
            portnum=PortNum.MESH_BEACON_APP,
            to_node_id=store.BROADCAST_NODE_ID,
            payload=b"secretneedle",
            import_time_us=sent_us,
        ),
    )

    async def found(search):
        return [packet.id for packet in await store.get_packets(contains=search)]

    assert await found("needle") == [2]
    assert await found("NEEDLE") == [2]
    assert await found("ПРИВЕТ") == [3]
    assert await found("k\\s") == [4]
    assert await found("a%b") == [5]
    # SQLite cuts the pattern at a zero byte, which leaves "%needle": payloads ending in it.
    assert await found("needle\0zzz") == [2]
    assert await found("secretneedle") == []


@pytest.mark.asyncio
async def test_packets_without_a_time_are_not_listed(real_database):
    """Very old databases have some. PostgreSQL put them before the newest."""
    sent_us = hour_old_us()
    port = PortNum.POSITION_APP
    await add(
        *(Packet(id=i, portnum=port, from_node_id=7, to_node_id=8) for i in (1, 2, 3)),
        *(
            Packet(id=i, portnum=port, from_node_id=7, to_node_id=8, import_time_us=sent_us + i)
            for i in (4, 5)
        ),
    )

    async def listed(**query):
        answer = await get_json(api.api_packets, **query)
        return [packet["id"] for packet in answer["packets"]]

    assert await listed(limit="2") == [5, 4]
    for query in ({}, {"portnum": "3"}, {"from_node_id": "7"}, {"node_id": "8"}):
        assert await listed(**query) == [5, 4], query
    assert await listed(packet_id="1") == [1]


@pytest.mark.asyncio
async def test_top_has_a_fixed_order(real_database):
    node_ids = list(range(1, 31))
    shuffled = random.Random(0).sample(node_ids, len(node_ids))
    await add(*(Node(id=f"!{node_id:08x}", node_id=node_id) for node_id in shuffled))

    listed = []
    for offset in (0, 10, 20):
        page = await get_json(api.api_stats_top, limit="10", offset=str(offset))
        listed += [node["node_id"] for node in page["nodes"]]

    assert listed == node_ids


@pytest.mark.asyncio
async def test_statistics_answer(real_database, monkeypatch):
    monkeypatch.setattr(api, "STATS_TOTALS", api.TotalsCache(300))
    sent_us = hour_old_us()
    await add(
        Packet(id=1, from_node_id=1, to_node_id=2, channel="LongFast", import_time_us=sent_us),
        PacketSeen(packet_id=1, node_id=3, rx_time=0, import_time_us=sent_us),
    )
    one = {"total_packets": 1, "total_seen": 1}

    assert await get_json(api.api_stats_count) == one
    assert (
        await get_json(
            api.api_stats_count,
            period_type="hour",
            length="24",
            channel="longfast",
            from_node="1",
            to_node="2",
        )
        == one
    )
    assert await store.get_channel_presets_in_period("hour", 24) == [("LongFast", None)]


@pytest.mark.asyncio
async def test_port_counts(real_database):
    packets = [  # portnum, time, from, to
        (3, 100, 7, 8),
        (3, 199, 8, 7),
        (3, 200, 7, 7),
        (1, 299, 7, 8),
        (1, 300, 7, 8),
        (1, 99, 7, 8),
        (67, 150, 8, 9),
        (None, 150, 7, 8),
    ]
    await add(
        *(
            Packet(id=i, portnum=port, import_time_us=sent, from_node_id=source, to_node_id=target)
            for i, (port, sent, source, target) in enumerate(packets, 1)
        )
    )

    assert await store.get_port_counts(7, [100, 200, 300]) == [
        {"portnum": 1, "counts": [0, 1]},
        {"portnum": 3, "counts": [2, 1]},
    ]
    assert await get_json(api.api_stats_ports, node_id="7", times="100,200,300") == {
        "node_id": 7,
        "times": [100, 200, 300],
        "ports": [{"portnum": 1, "counts": [0, 1]}, {"portnum": 3, "counts": [2, 1]}],
    }


@pytest.mark.asyncio
async def test_port_counts_have_no_limit(real_database):
    await add(
        *(Packet(id=i, portnum=1, from_node_id=7, import_time_us=100) for i in range(1, 1501))
    )

    assert await store.get_port_counts(7, [100, 200]) == [{"portnum": 1, "counts": [1500]}]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "query",
    [
        {"times": "1,2"},
        {"node_id": "abc", "times": "1,2"},
        {"node_id": "7"},
        {"node_id": "7", "times": "1"},
        {"node_id": "7", "times": ",".join(map(str, range(33)))},
        {"node_id": "7", "times": "2,1"},
        {"node_id": "7", "times": "1,1"},
        {"node_id": "7", "times": "1,x"},
        {"node_id": "7", "times": "1,99999999999999999999"},
    ],
)
async def test_ports_endpoint_refuses_wrong_input(query):
    with pytest.raises(web.HTTPBadRequest) as refused:
        await get_json(api.api_stats_ports, **query)

    assert refused.value.content_type == "application/json"
    assert json.loads(refused.value.text)["error"]


@pytest.mark.asyncio
async def test_channels_of_the_last_day(real_database, west_of_utc):
    hour_us = 3600 * 1_000_000
    now_us = int(time.time() * 1_000_000)
    await add(
        Packet(id=1, channel="Recent", import_time_us=now_us - 20 * hour_us),
        Packet(id=2, channel="Old", import_time_us=now_us - 26 * hour_us),
    )

    assert await store.get_channel_presets_in_period("hour", 24) == [("Recent", None)]


@pytest.mark.asyncio
async def test_the_signal_of_each_hop(real_database):
    def route(**fields):
        return RouteDiscovery(route=[2], snr_towards=[25, -14], **fields).SerializeToString()

    rows = [
        (3, route(route_back=[3], snr_back=[-39])),
        (1, route(route_back=[3], snr_back=[-39, 0])),
        (4, b"\xff\xff broken"),
        (5, RouteDiscovery(route=range(10, 19), snr_towards=[4] * 10).SerializeToString()),
    ]
    await add(
        Packet(id=70, from_node_id=9, to_node_id=1, channel="LongFast", preset="LongFast"),
        Packet(id=71, from_node_id=9, to_node_id=1),
        *(
            Traceroute(
                packet_id=70, gateway_node_id=gateway, done=True, route=data, import_time_us=i
            )
            for i, (gateway, data) in enumerate(rows, 1)
        ),
    )

    async def answer(packet_id):
        request = types.SimpleNamespace(match_info={"packet_id": str(packet_id)})
        return json.loads((await api.api_traceroute(request)).text)

    data = await answer(70)
    assert data.pop("snr_paths") == {
        "forward": [{"path": [1, 2, 9], "snr": [None, 6.25, -3.5], "complete": True}],
        "reverse": [
            {"path": [9, 3], "snr": [None, -9.75], "complete": False},
            {"path": [9, 3, 1], "snr": [None, -9.75, 0], "complete": True},
        ],
    }
    assert data["packet"].pop("preset") == "LongFast"
    # Everything else is as it was in 1.2.1.
    group = {"done": True, "forward_hops": [2], "reverse_hops": [3]}
    assert data == {
        "packet": {
            "id": 70,
            "from": 9,
            "to": 1,
            "initiator": 1,
            "target": 9,
            "channel": "LongFast",
        },
        "traceroute_packets": [
            {"index": 0, "gateway_node_id": 3, **group, "reverse_complete": False},
            {"index": 1, "gateway_node_id": 1, **group, "reverse_complete": True},
        ],
        "unique_forward_paths": [{"path": [2], "count": 2, "complete": True}],
        "unique_reverse_paths": [[3]],
        "winning_paths": {"forward": [[1, 2, 9]], "reverse": [[9, 3], [9, 3, 1]]},
    }

    without_route = await answer(71)
    assert without_route["packet"]["preset"] is None
    assert without_route["snr_paths"] == {"forward": [], "reverse": []}
