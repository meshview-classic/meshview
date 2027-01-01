"""What /api/packets says about each type of packet, and what it keeps private."""

import base64
import time

import pytest
import pytest_asyncio
from aiohttp.test_utils import TestClient, TestServer
from google.protobuf.descriptor import FieldDescriptor
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from meshtastic.protobuf.config_pb2 import Config
from meshtastic.protobuf.mesh_beacon_pb2 import MeshBeacon
from meshtastic.protobuf.mesh_pb2 import (
    MeshPacket,
    NeighborInfo,
    Position,
    RouteDiscovery,
    Routing,
    StatusMessage,
    User,
    Waypoint,
)
from meshtastic.protobuf.mqtt_pb2 import MapReport
from meshtastic.protobuf.paxcount_pb2 import Paxcount
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshtastic.protobuf.storeforward_pb2 import StoreAndForward
from meshtastic.protobuf.telemetry_pb2 import Telemetry
from meshview import database, mqtt_database, web
from meshview.decode_payload import DECODE_MAP
from meshview.models import Base, Node, Packet
from meshview.packet_details import DETAILS, DIRECT_IS_PRIVATE

BROADCAST = 0xFFFFFFFF
ONE_NODE = 0x55667788
NOW = int(time.time() * 1_000_000)
NOT_DECODED = "Did not decode"

LoRa = Config.LoRaConfig


def stored(portnum, content, *, to=BROADCAST, packet_id=1, bitfield=None):
    """A packet of the last hour, as the database process stores it."""
    message = MeshPacket(id=packet_id, to=to)
    message.decoded.portnum = portnum
    message.decoded.payload = content if isinstance(content, bytes) else content.SerializeToString()
    if bitfield is not None:
        message.decoded.bitfield = bitfield
    return row(message.SerializeToString(), portnum=portnum, to=to, packet_id=packet_id)


def row(payload, *, portnum=0, to=BROADCAST, packet_id=1):
    return Packet(
        id=packet_id,
        portnum=portnum,
        from_node_id=5,
        to_node_id=to,
        payload=payload,
        import_time_us=NOW - 3600 * 1_000_000,
    )


@pytest_asyncio.fixture
async def show(monkeypatch):
    """Store one packet and return what the API says about it, the same in both forms.

    Without names of fields, it returns those about the content.
    """
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    sessions = async_sessionmaker(engine)
    monkeypatch.setattr(database, "async_session", sessions)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestClient(TestServer(web.create_app())) as client:

        async def ask(packet, *fields):
            fields = fields or ("details", "payload", "payload_size")
            async with sessions() as session:
                await session.merge(packet)
                await session.commit()
            answers = []
            for query in ({}, {"packet_id": packet.id}):
                response = await client.get("/api/packets", params=query)
                assert response.status == 200
                [answer] = (await response.json())["packets"]
                answers.append({k: answer[k] for k in fields})
            assert answers[0] == answers[1]
            return answers[0]

        yield ask
    await engine.dispose()


def beacon():
    made = MeshBeacon(message="Ελάτε", offer_region=LoRa.EU_868, offer_preset=LoRa.LONG_FAST)
    made.offer_channel.name = "Athens"
    made.offer_channel.psk = b"\x01"
    made.offer_frequency_slot = 20
    return made


SF = StoreAndForward

NEW_TYPES = [
    (
        PortNum.WAYPOINT_APP,
        Waypoint(
            id=7,
            name="North gate",
            description="Meeting point",
            latitude_i=379800000,
            longitude_i=-237200000,
            expire=1_800_000_000,
        ),
        {
            "kind": "waypoint",
            "name": "North gate",
            "description": "Meeting point",
            "latitude": 37.98,
            "longitude": -23.72,
            "expires": 1_800_000_000,
        },
        'name: "North gate"',
    ),
    (
        PortNum.WAYPOINT_APP,
        Waypoint(name="North gate"),
        {"kind": "waypoint", "name": "North gate"},
        'name: "North gate"',
    ),
    (
        PortNum.PAXCOUNTER_APP,
        Paxcount(wifi=12, ble=30, uptime=600),
        {"kind": "paxcounter", "wifi": 12, "ble": 30, "uptime": 600},
        "wifi: 12\nble: 30\nuptime: 600",
    ),
    (
        PortNum.NODE_STATUS_APP,
        StatusMessage(status="On solar"),
        {"kind": "status", "text": "On solar"},
        'status: "On solar"',
    ),
    (
        PortNum.MESH_BEACON_APP,
        beacon(),
        {
            "kind": "beacon",
            "message": "Ελάτε",
            "channel": "Athens",
            "key": "AQ==",
            "region": "EU_868",
            "preset": "LONG_FAST",
            "slot": 20,
        },
        r'psk: "\001"',
    ),
    (
        PortNum.STORE_FORWARD_APP,
        SF(rr=SF.ROUTER_HEARTBEAT, heartbeat=SF.Heartbeat(period=900)),
        {"kind": "store_forward", "message": "ROUTER_HEARTBEAT", "period": 900},
        "rr: ROUTER_HEARTBEAT\nheartbeat {\n  period: 900\n}",
    ),
    (
        PortNum.STORE_FORWARD_APP,
        SF(
            rr=SF.ROUTER_STATS,
            stats=SF.Statistics(messages_saved=120, messages_max=3000, up_time=60),
        ),
        {
            "kind": "store_forward",
            "message": "ROUTER_STATS",
            "saved": 120,
            "max": 3000,
            "uptime": 60,
        },
        "messages_saved: 120",
    ),
    (
        PortNum.STORE_FORWARD_APP,
        SF(rr=SF.ROUTER_HISTORY, history=SF.History(history_messages=12, window=5)),
        {"kind": "store_forward", "message": "ROUTER_HISTORY", "count": 12},
        "history_messages: 12",
    ),
    (
        PortNum.STORE_FORWARD_APP,
        SF(rr=SF.ROUTER_TEXT_BROADCAST, original_id=9, text=b"seen before"),
        {"kind": "store_forward", "message": "ROUTER_TEXT_BROADCAST"},
        'rr: ROUTER_TEXT_BROADCAST\ntext: "<hidden>"\noriginal_id: 9',
    ),
    (PortNum.RANGE_TEST_APP, b"seq 42", {"kind": "text", "text": "seq 42"}, "seq 42"),
    (PortNum.DETECTION_SENSOR_APP, b"Door", {"kind": "text", "text": "Door"}, "Door"),
    (PortNum.ALERT_APP, "Φωτιά".encode(), {"kind": "text", "text": "Φωτιά"}, "Φωτιά"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(("portnum", "content", "details", "payload"), NEW_TYPES)
async def test_each_new_type(show, portnum, content, details, payload):
    answer = await show(stored(portnum, content))
    assert answer["details"] == details
    assert payload in answer["payload"]
    size = len(content) if isinstance(content, bytes) else content.ByteSize()
    assert answer["payload_size"] == size


@pytest.mark.asyncio
async def test_store_forward_numbers_show_also_when_sent_to_one_node(show):
    content = SF(rr=SF.CLIENT_HISTORY, history=SF.History(history_messages=3))
    answer = await show(stored(PortNum.STORE_FORWARD_APP, content, to=ONE_NODE))
    assert answer["details"] == {"kind": "store_forward", "message": "CLIENT_HISTORY", "count": 3}
    answer = await show(stored(PortNum.PAXCOUNTER_APP, Paxcount(wifi=1), to=ONE_NODE))
    assert answer["details"] == {"kind": "paxcounter", "wifi": 1, "ble": 0, "uptime": 0}


@pytest.mark.asyncio
async def test_the_text_in_telemetry_shows_only_when_sent_to_everyone(show):
    content = Telemetry(time=7, host_metrics={"uptime_seconds": 9, "user_string": "Hello"})
    shown = 'time: 7\nhost_metrics {\n  uptime_seconds: 9\n%s}'
    answer = await show(stored(PortNum.TELEMETRY_APP, content))
    assert (answer["details"], answer["payload"]) == (None, shown % '  user_string: "Hello"\n')
    answer = await show(stored(PortNum.TELEMETRY_APP, content, to=ONE_NODE))
    assert (answer["details"], answer["payload"]) == (None, shown % '  user_string: "<hidden>"\n')
    assert answer["payload_size"] == content.ByteSize()

    content.host_metrics.ClearField("user_string")
    answer = await show(stored(PortNum.TELEMETRY_APP, content, to=ONE_NODE))
    assert answer["payload"] == shown % ""


def texts_in(message_type, path=""):
    """The fields of a message and of the messages in it that hold text or bytes."""
    for field in message_type.fields:
        if field.type in (FieldDescriptor.TYPE_STRING, FieldDescriptor.TYPE_BYTES):
            yield path + field.name
        elif field.message_type:
            yield from texts_in(field.message_type, f"{path}{field.name}.")


def test_telemetry_has_no_other_text():
    """Telemetry sent to one node shows, except for this field."""
    assert list(texts_in(Telemetry.DESCRIPTOR)) == ["host_metrics.user_string"]


UINT32, BOOL = FieldDescriptor.TYPE_UINT32, FieldDescriptor.TYPE_BOOL


def test_store_forward_has_no_new_fields():
    """_store_forward_payload shows these messages whole."""
    known = {
        SF.Heartbeat: {"period": UINT32, "secondary": UINT32},
        SF.Statistics: {
            "messages_total": UINT32,
            "messages_saved": UINT32,
            "messages_max": UINT32,
            "up_time": UINT32,
            "requests": UINT32,
            "requests_history": UINT32,
            "heartbeat": BOOL,
            "return_max": UINT32,
            "return_window": UINT32,
        },
        SF.History: {"history_messages": UINT32, "window": UINT32, "last_request": UINT32},
    }
    for message, fields in known.items():
        found = {field.name: field.type for field in message.DESCRIPTOR.fields}
        assert found == fields, "Decide whether the new field may show, then add it here"


@pytest.mark.asyncio
async def test_a_beacon_with_less(show):
    async def details(content):
        return (await show(stored(PortNum.MESH_BEACON_APP, content)))["details"]

    assert await details(MeshBeacon(message="Join us")) == {"kind": "beacon", "message": "Join us"}

    without_key = MeshBeacon()
    without_key.offer_channel.name = "Open"
    assert await details(without_key) == {"kind": "beacon", "channel": "Open", "key": ""}

    key = bytes(range(224, 256))
    with_key = MeshBeacon()
    with_key.offer_channel.psk = key
    shown = await details(with_key)
    assert shown["channel"] == ""
    assert base64.b64decode(shown["key"], validate=True) == key

    # 0 is a value here: LONG_FAST, and a slot that follows from the channel's name.
    zeros = MeshBeacon(offer_preset=LoRa.LONG_FAST, offer_frequency_slot=0)
    assert await details(zeros) == {"kind": "beacon", "preset": "LONG_FAST", "slot": 0}


@pytest.mark.asyncio
async def test_unknown_enum_values(show):
    answer = await show(
        stored(PortNum.MESH_BEACON_APP, MeshBeacon(offer_region=99, offer_preset=99))
    )
    assert answer["details"] == {
        "kind": "beacon",
        "region": "unknown(99)",
        "preset": "unknown(99)",
    }
    answer = await show(stored(PortNum.STORE_FORWARD_APP, SF(rr=99)))
    assert answer["details"] == {"kind": "store_forward", "message": "unknown(99)"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "place",
    [
        {"latitude_i": 910000000, "longitude_i": 237200000},
        {"latitude_i": 379800000, "longitude_i": -1810000000},
        {"latitude_i": 379800000},
        {"longitude_i": 237200000},
    ],
)
async def test_a_place_that_is_none(show, place):
    answer = await show(stored(PortNum.WAYPOINT_APP, Waypoint(name="Gate", **place)))
    assert answer["details"] == {"kind": "waypoint", "name": "Gate"}


def encrypted(content):
    return row(MeshPacket(id=1, to=BROADCAST, encrypted=content).SerializeToString())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("packet", "kind", "payload", "size"),
    [
        (row(b"\xff\xff"), "damaged", NOT_DECODED, None),
        (row(None), "damaged", NOT_DECODED, None),
        (encrypted(b"x" * 48), "encrypted", NOT_DECODED, 48),
        (encrypted(b""), "encrypted", NOT_DECODED, 0),
        (stored(PortNum.ADMIN_APP, b"needle"), "hidden", NOT_DECODED, 6),
        (stored(PortNum.KEY_VERIFICATION_APP, b"needle"), "hidden", NOT_DECODED, 6),
        (stored(PortNum.REMOTE_SHELL_APP, b"needle"), "hidden", NOT_DECODED, 6),
        (stored(PortNum.ADMIN_APP, b"needle", to=ONE_NODE), "hidden", NOT_DECODED, 6),
        (stored(PortNum.RANGE_TEST_APP, b"seq 42", to=ONE_NODE), "redacted", "<redacted>", 6),
        (stored(PortNum.NODE_STATUS_APP, b"\xff", to=ONE_NODE), "redacted", "<redacted>", 1),
        (stored(300, b"needle"), "undecoded", NOT_DECODED, 6),
        (stored(0, b"needle"), "undecoded", NOT_DECODED, 6),
        (row(MeshPacket(id=1).SerializeToString()), "undecoded", NOT_DECODED, 0),
        (stored(PortNum.NODE_STATUS_APP, b"\xff"), "damaged", NOT_DECODED, 1),
    ],
)
async def test_the_kinds_without_content(show, packet, kind, payload, size):
    assert await show(packet) == {
        "details": {"kind": kind},
        "payload": payload,
        "payload_size": size,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("portnum", sorted(DECODE_MAP))
async def test_damaged_content(show, portnum):
    assert await show(stored(portnum, b"\xff\xff")) == {
        "details": {"kind": "damaged"},
        "payload": NOT_DECODED,
        "payload_size": 2,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("portnum", [PortNum.NODE_STATUS_APP, PortNum.MESH_BEACON_APP])
async def test_a_text_that_is_not_utf8_is_damaged(show, portnum):
    # Field 1 of both is a text, here of the byte 0xff.
    answer = await show(stored(portnum, b"\x0a\x01\xff"))
    assert answer["details"] == {"kind": "damaged"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("bitfield", "automatic"),
    [(4, True), (5, True), (7, True), (0, False), (3, False), (8, False), (None, False)],
)
async def test_a_packet_marked_as_automatic(show, bitfield, automatic):
    packet = stored(PortNum.TEXT_MESSAGE_APP, b"Hello", bitfield=bitfield)
    assert await show(packet, "automatic", "payload") == {
        "automatic": automatic,
        "payload": "Hello",
    }


@pytest.mark.asyncio
async def test_a_direct_text_shows_the_mark_only(show):
    packet = stored(PortNum.TEXT_MESSAGE_APP, b"Hello", to=ONE_NODE, bitfield=4)
    assert await show(packet, "automatic", "details", "payload") == {
        "automatic": True,
        "details": {"kind": "redacted"},
        "payload": "<redacted>",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "packet",
    [
        encrypted(b"x" * 48),
        encrypted(b""),
        row(b"\xff\xff"),
        row(None),
        row(MeshPacket(id=1).SerializeToString()),
    ],
    ids=["encrypted", "encrypted and empty", "damaged", "no packet", "neither"],
)
async def test_no_mark_without_readable_content(show, packet):
    assert await show(packet, "automatic") == {"automatic": None}


@pytest.mark.asyncio
async def test_the_names_of_the_sender(show):
    packet = stored(PortNum.TEXT_MESSAGE_APP, b"Hello")
    assert await show(packet, "long_name", "short_name") == {"long_name": "", "short_name": ""}
    packet.from_node = Node(id="!00000005", node_id=5, long_name="Hill Top", short_name="HILL")
    assert await show(packet, "long_name", "short_name") == {
        "long_name": "Hill Top",
        "short_name": "HILL",
    }


NEEDLE = b"needle0123456789"


def private_packets():
    offer = MeshBeacon(message=NEEDLE.decode())
    offer.offer_channel.name = "needle"
    offer.offer_channel.psk = NEEDLE
    texts = {
        PortNum.TEXT_MESSAGE_APP: NEEDLE,
        PortNum.WAYPOINT_APP: Waypoint(name=NEEDLE.decode(), description=NEEDLE.decode()),
        PortNum.DETECTION_SENSOR_APP: NEEDLE,
        PortNum.ALERT_APP: NEEDLE,
        PortNum.NODE_STATUS_APP: StatusMessage(status=NEEDLE.decode()),
        PortNum.MESH_BEACON_APP: offer,
        PortNum.RANGE_TEST_APP: NEEDLE,
    }
    contents = [(port, content, ONE_NODE) for port, content in texts.items()]
    contents += [(port, b"\xff" + NEEDLE, ONE_NODE) for port in texts]
    for rr in (SF.ROUTER_TEXT_DIRECT, SF.ROUTER_TEXT_BROADCAST):
        for to in (ONE_NODE, BROADCAST):
            contents.append((PortNum.STORE_FORWARD_APP, SF(rr=rr, text=NEEDLE), to))
    contents.append((PortNum.STORE_FORWARD_APP, b"\xff" + NEEDLE, BROADCAST))
    host = Telemetry(host_metrics={"uptime_seconds": 9, "user_string": NEEDLE.decode()})
    contents.append((PortNum.TELEMETRY_APP, host, ONE_NODE))
    contents.append((PortNum.TELEMETRY_APP, b"\xff" + NEEDLE, ONE_NODE))
    return [
        stored(port, content, to=to, packet_id=number)
        for number, (port, content, to) in enumerate(contents, 1)
    ]


def reveals_needle(text):
    text = text.replace("\\", "")
    # Base64 depends on where the needle starts within three bytes.
    encoded = [base64.b64encode(b"\0" * n + b"needle012").decode()[4:12] for n in range(3)]
    return (
        "needle" in text
        or b"needle".hex() in text.lower().replace("x", "").replace(" ", "")
        or any(piece in text for piece in encoded)
    )


def test_the_needle_is_recognized():
    for n in range(3):
        assert reveals_needle(base64.b64encode(b"x" * n + NEEDLE).decode())
    assert reveals_needle(NEEDLE.hex()) and reveals_needle(f"key: {NEEDLE}")
    assert reveals_needle("".join(f"\\x{byte:02x}" for byte in NEEDLE))
    assert not reveals_needle("<redacted> <hidden> ROUTER_TEXT_DIRECT")


@pytest.mark.asyncio
async def test_private_messages_never_show(real_database, capfd, caplog):
    packets = private_packets()
    ports = {packet.id: packet.portnum for packet in packets}
    async with mqtt_database.async_session() as session:
        session.add_all(packets)
        await session.commit()

    async with TestClient(TestServer(web.create_app())) as client:

        async def ask(**query):
            response = await client.get("/api/packets", params=query)
            assert response.status == 200
            return await response.text(), (await response.json())["packets"]

        text, found = await ask()
        assert {packet["id"] for packet in found} == set(ports)
        assert not reveals_needle(text)
        for packet_id in ports:
            text, found = await ask(packet_id=packet_id)
            assert len(found) == 1
            assert not reveals_needle(text)

        # Chat asks for one port, and the text messages have a filter of their own there.
        for portnum in set(ports.values()):
            text, found = await ask(portnum=portnum)
            assert {packet["id"] for packet in found} == {i for i in ports if ports[i] == portnum}
            assert not reveals_needle(text)

        # Before searching, because the access log holds the address of a search.
        out, err = capfd.readouterr()
        assert not reveals_needle(out + err + caplog.text)

        assert (await ask(contains="needle"))[1] == []
        for portnum in set(ports.values()):
            assert (await ask(contains="needle", portnum=portnum))[1] == [], portnum


THE_EIGHT = [
    (PortNum.TEXT_MESSAGE_APP, b"Hello", "Hello"),
    (
        PortNum.POSITION_APP,
        Position(latitude_i=379800000, longitude_i=237200000, altitude=70),
        "latitude_i: 379800000\nlongitude_i: 237200000\naltitude: 70",
    ),
    (
        PortNum.NODEINFO_APP,
        User(id="!00000005", long_name="Alice", short_name="AL"),
        'id: "!00000005"\nlong_name: "Alice"\nshort_name: "AL"',
    ),
    (PortNum.ROUTING_APP, Routing(error_reason=Routing.Error.NONE), "ACK"),
    (PortNum.ROUTING_APP, Routing(error_reason=Routing.Error.NO_ROUTE), "NAK: NO_ROUTE"),
    (
        PortNum.TELEMETRY_APP,
        Telemetry(time=7, device_metrics={"battery_level": 90}),
        "time: 7\ndevice_metrics {\n  battery_level: 90\n}",
    ),
    (
        PortNum.TRACEROUTE_APP,
        RouteDiscovery(route=[1, 2], snr_towards=[4]),
        "route: 1\nroute: 2\nsnr_towards: 4",
    ),
    (
        PortNum.NEIGHBORINFO_APP,
        NeighborInfo(node_id=5, neighbors=[{"node_id": 6, "snr": 1.5}]),
        "node_id: 5\nneighbors {\n  node_id: 6\n  snr: 1.5\n}",
    ),
    (
        PortNum.MAP_REPORT_APP,
        MapReport(long_name="Alice", num_online_local_nodes=3),
        'long_name: "Alice"\nnum_online_local_nodes: 3',
    ),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(("portnum", "content", "payload"), THE_EIGHT)
async def test_the_types_of_today_are_unchanged(show, portnum, content, payload):
    answer = await show(stored(portnum, content))
    assert (answer["details"], answer["payload"]) == (None, payload)
    size = len(content) if isinstance(content, bytes) else content.ByteSize()
    assert answer["payload_size"] == size


def test_every_decoder_has_a_decision_about_direct_messages():
    """A new decoder must not show direct messages by accident."""
    assert DECODE_MAP.keys() - DETAILS.keys() == {1, 3, 4, 5, 67, 70, 71, 73}
    assert set(DIRECT_IS_PRIVATE) - DETAILS.keys() == {1}
    assert DETAILS.keys() - set(DIRECT_IS_PRIVATE) == {34, 65}


@pytest.mark.asyncio
@pytest.mark.parametrize("content", [b"Hello", b"", b"Hello\xff"])
async def test_a_direct_text_is_redacted(show, content):
    answer = await show(stored(PortNum.TEXT_MESSAGE_APP, content, to=ONE_NODE))
    assert answer == {
        "details": {"kind": "redacted"},
        "payload": "<redacted>",
        "payload_size": len(content),
    }


@pytest.mark.asyncio
async def test_an_empty_payload(show):
    answer = await show(stored(PortNum.TEXT_MESSAGE_APP, b""))
    assert answer == {"details": None, "payload": "", "payload_size": 0}
    answer = await show(stored(PortNum.NODE_STATUS_APP, b""))
    assert answer == {
        "details": {"kind": "status", "text": ""},
        "payload": "",
        "payload_size": 0,
    }
