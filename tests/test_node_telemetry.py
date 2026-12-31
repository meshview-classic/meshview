"""The telemetry of a node as numbers, for the charts on its page."""

import json
import pathlib
import time

import pytest
import pytest_asyncio
from aiohttp.test_utils import TestClient, TestServer

from meshtastic.protobuf.mesh_pb2 import MeshPacket
from meshtastic.protobuf.telemetry_pb2 import Telemetry
from meshview import mqtt_database, store, web
from meshview.models import Packet

NODE = 5
OTHER = 6
ALL = 0xFFFFFFFF
START = 1_800_000_000_000_000
SENDER_TIME = 1_234_567_890


def at(number):
    return START + number


def telemetry(number, *, sender=NODE, to=ALL, when=at, **blocks):
    """A telemetry packet: telemetry(1, device_metrics={"voltage": 4})."""
    message = Telemetry(time=SENDER_TIME)
    for block, fields in blocks.items():
        getattr(message, block).SetInParent()
        for name, value in fields.items():
            setattr(getattr(message, block), name, value)
    return stored(number, message.SerializeToString(), sender=sender, to=to, when=when)


def stored(number, payload, *, sender=NODE, to=ALL, when=at):
    packet = MeshPacket(id=number, to=to)
    packet.decoded.portnum = 67
    packet.decoded.payload = payload
    return row(number, packet.SerializeToString(), sender=sender, to=to, when=when)


def row(number, payload, *, sender=NODE, to=ALL, when=at, portnum=67):
    return Packet(
        id=number,
        portnum=portnum,
        from_node_id=sender,
        to_node_id=to,
        payload=payload,
        import_time_us=when(number),
        channel="LongFast",
    )


def strict(text):
    """Parse JSON as a browser does, which refuses NaN and Infinity."""

    def refuse(word):
        raise AssertionError(f"{word} in the answer")

    return json.loads(text, parse_constant=refuse)


@pytest_asyncio.fixture
async def ask(real_database):
    """Store packets and return what the API answers, on both databases."""
    async with TestClient(TestServer(web.create_app())) as client:

        async def answer(*packets, node_id=NODE, status=200):
            async with mqtt_database.async_session() as session:
                session.add_all(packets)
                await session.commit()
            response = await client.get(f"/api/node/{node_id}/telemetry")
            assert response.status == status
            return strict(await response.text())

        yield answer


@pytest.mark.asyncio
async def test_values_by_kind(ask):
    device = {
        "battery_level": 87,
        "voltage": 4.02,
        "channel_utilization": 12.4,
        "air_util_tx": 1.8,
        "uptime_seconds": 99,
    }
    environment = {
        "temperature": 21.5,
        "relative_humidity": 40.1,
        "barometric_pressure": 1013.2,
        "soil_temperature": 9,
        "voltage": 9,
    }
    answer = await ask(
        telemetry(1, device_metrics=device), telemetry(2, environment_metrics=environment)
    )
    assert set(answer) == {"now_us", "cut", "device", "environment"}
    assert answer["cut"] is False
    assert answer["device"] == [
        {
            "import_time_us": at(1),
            "battery_level": 87,
            "voltage": 4.02,
            "channel_utilization": 12.4,
            "air_util_tx": 1.8,
        }
    ]
    assert answer["environment"] == [
        {
            "import_time_us": at(2),
            "temperature": 21.5,
            "relative_humidity": 40.1,
            "barometric_pressure": 1013.2,
        }
    ]


@pytest.mark.asyncio
async def test_newest_first(ask):
    answer = await ask(*(telemetry(n, device_metrics={"voltage": n}) for n in (2, 3, 1)))
    assert [reading["voltage"] for reading in answer["device"]] == [3, 2, 1]


@pytest.mark.asyncio
async def test_other_kinds_are_left_out(ask):
    answer = await ask(
        telemetry(1, power_metrics={"ch1_voltage": 5}),
        telemetry(2, host_metrics={"uptime_seconds": 5, "user_string": "private"}),
        telemetry(3, air_quality_metrics={"pm10_standard": 5}),
        row(4, MeshPacket(id=4).SerializeToString(), portnum=1),
    )
    assert answer["device"] == answer["environment"] == []


@pytest.mark.asyncio
async def test_missing_and_zero(ask):
    answer = await ask(
        telemetry(1, device_metrics={"battery_level": 0, "air_util_tx": 0}),
        telemetry(2, device_metrics={}),
    )
    # A packet without any value still counts for the usual spacing.
    assert answer["device"] == [
        {"import_time_us": at(2)},
        {"import_time_us": at(1), "battery_level": 0, "air_util_tx": 0},
    ]


@pytest.mark.asyncio
async def test_not_a_number(ask):
    answer = await ask(
        telemetry(
            1,
            environment_metrics={
                "temperature": float("nan"),
                "relative_humidity": float("inf"),
                "barometric_pressure": float("-inf"),
            },
        ),
        telemetry(2, environment_metrics={"temperature": 3.4e38, "relative_humidity": -1e-40}),
    )
    assert answer["environment"][1] == {"import_time_us": at(1)}
    assert answer["environment"][0]["temperature"] == 3.4e38


@pytest.mark.asyncio
async def test_unreadable_packets(ask):
    encrypted = MeshPacket(id=4, encrypted=b"secret")
    answer = await ask(
        row(1, None),
        row(2, b"\xff\xff\xff"),
        stored(3, b"\xff\xff\xff"),
        row(4, encrypted.SerializeToString()),
        stored(5, b""),
        telemetry(6, device_metrics={"voltage": 4}),
    )
    assert answer["device"] == [{"import_time_us": at(6), "voltage": 4}]
    assert answer["environment"] == []


@pytest.mark.asyncio
async def test_packets_without_a_time(ask):
    answer = await ask(
        telemetry(1, device_metrics={"voltage": 1}, when=lambda _: None),
        telemetry(2, device_metrics={"voltage": 2}, when=lambda _: 0),
        telemetry(3, device_metrics={"voltage": 3}),
    )
    assert [reading["voltage"] for reading in answer["device"]] == [3]


@pytest.mark.asyncio
async def test_limit(ask, monkeypatch):
    monkeypatch.setattr(store, "MAX_TELEMETRY", 2)
    answer = await ask(*(telemetry(n, device_metrics={"voltage": n}) for n in (1, 2)))
    assert (answer["cut"], len(answer["device"])) == (False, 2)
    answer = await ask(telemetry(3, device_metrics={"voltage": 3}))
    assert answer["cut"] is True
    assert [reading["voltage"] for reading in answer["device"]] == [3, 2]


@pytest.mark.asyncio
async def test_only_what_the_node_sent(ask):
    answer = await ask(telemetry(1, sender=OTHER, to=NODE, device_metrics={"voltage": 1}))
    assert answer["device"] == []


@pytest.mark.asyncio
async def test_no_sender_time(ask):
    answer = await ask(telemetry(1, device_metrics={"voltage": 1}))
    assert str(SENDER_TIME) not in json.dumps(answer)
    assert abs(answer["now_us"] - time.time() * 1_000_000) < 60_000_000


@pytest.mark.asyncio
@pytest.mark.parametrize(("node_id", "status"), [("abc", 400), (2**63, 400), (123, 200), (-1, 200)])
async def test_wrong_numbers(ask, node_id, status):
    answer = await ask(node_id=node_id, status=status)
    if status == 200:
        assert answer["device"] == answer["environment"] == []


def test_page_names_the_same_limit():
    page = pathlib.Path(web.__file__).parent / "templates" / "node.html"
    assert f"const MAX_TELEMETRY = {store.MAX_TELEMETRY};" in page.read_text()
