"""Filters of /api/packets: impossible node ids, and text searches on a busy mesh."""

import time

import pytest
import pytest_asyncio
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from meshtastic.protobuf.mesh_beacon_pb2 import MeshBeacon
from meshtastic.protobuf.mesh_pb2 import MeshPacket, User
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshtastic.protobuf.storeforward_pb2 import StoreAndForward
from meshview import database, decode_payload, store, web
from meshview.models import Base, Packet

BROADCAST = 0xFFFFFFFF
NOW = int(time.time() * 1_000_000)


def text(packet_id, words, *, to=BROADCAST, sender=5, bitfield=None):
    """A text message; a higher id is newer."""
    message = MeshPacket(id=packet_id, to=to)
    message.decoded.portnum = PortNum.TEXT_MESSAGE_APP
    message.decoded.payload = words.encode()
    if bitfield is not None:
        message.decoded.bitfield = bitfield  # follows the text in the stored packet
    return Packet(
        id=packet_id,
        portnum=PortNum.TEXT_MESSAGE_APP,
        from_node_id=sender,
        to_node_id=to,
        payload=message.SerializeToString(),
        import_time_us=NOW - 48 * 3600 * 1_000_000 + packet_id,
    )


@pytest_asyncio.fixture
async def search(monkeypatch):
    """Store packets, then ask /api/packets for ids."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    sessions = async_sessionmaker(engine)
    monkeypatch.setattr(database, "async_session", sessions)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestClient(TestServer(web.create_app())) as client:

        async def ask(packets=(), **query):
            async with sessions() as session:
                session.add_all(packets)
                await session.commit()
            response = await client.get("/api/packets", params=query)
            assert response.status == 200
            return [packet["id"] for packet in (await response.json())["packets"]]

        yield ask
    await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["node_id", "from_node_id", "to_node_id"])
async def test_an_impossible_node_has_no_packets(search, name):
    assert await search([text(1, "hello")], limit=5) == [1]
    for value in ("abc", "99999999999999999999", "!00000005"):
        assert await search(**{name: value}) == [], value


@pytest.mark.asyncio
async def test_node_filters_still_work(search):
    await search([text(1, "hello"), text(2, "hello", sender=6)])
    assert await search(node_id="5") == [1]
    assert await search(node_id="0x5") == [1]
    assert await search(from_node_id="6") == [2]
    assert await search(to_node_id=str(BROADCAST)) == [2, 1]
    assert await search(node_id="") == [2, 1]


@pytest.mark.asyncio
async def test_a_text_search_looks_beyond_the_newest_messages(search):
    chatter = [text(n, f"chatter {n}") for n in range(10, 1500)]
    await search([text(1, "Here! #MyNet"), text(2, "Ночь #mynet"), *chatter])
    assert await search(portnum="1", contains="#MYNET", limit=1000) == [2, 1]
    assert await search(portnum="1", contains="ночь", limit=1000) == [2]
    assert await search(portnum="1", contains="#mynet", limit=1) == [2]
    assert await search(portnum="1", contains="chatter", limit=1000) == list(range(1499, 499, -1))
    since = NOW - 48 * 3600 * 1_000_000 + 1
    assert await search(portnum="1", contains="#mynet", since=since) == [2]
    assert await search(portnum="1", contains="#mynet", from_node_id="6") == []


@pytest.mark.asyncio
async def test_a_text_search_never_finds_direct_messages(search):
    await search([text(1, "public secret"), text(2, "my secret", to=7)])
    # With one of them taking up the limit, the answer would tell that it matches.
    assert await search(portnum="1", contains="secret", limit=1) == [1]


@pytest.mark.asyncio
async def test_a_text_search_reads_a_limited_number_of_messages(search, monkeypatch):
    monkeypatch.setattr(store, "MAX_SEARCHED_TEXTS", 3)
    await search([text(n, "tag" if n < 3 else "other") for n in range(1, 6)])
    assert await search(portnum="1", contains="tag") == []
    assert await search(portnum="1", contains="other") == [5, 4, 3]


@pytest.mark.asyncio
@pytest.mark.parametrize("tag", ["#ΑΘΗΝΑΣ", "#αθηνας", "#Αθήνας"])
async def test_a_text_search_finds_words_ending_in_sigma(search, tag):
    # Lower case of Σ depends on what follows it, here the "H" of the bitfield.
    words = "#ΑΘΉΝΑΣ" if "ή" in tag else "#ΑΘΗΝΑΣ"
    await search([text(1, words, bitfield=1), text(2, words), text(3, f"{words} 73")])
    assert await search(portnum="1", contains=tag) == [3, 2, 1]


@pytest.mark.asyncio
async def test_a_text_search_reads_only_its_time_range(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    monkeypatch.setattr(database, "async_session", async_sessionmaker(engine))
    asked = []
    event.listen(
        engine.sync_engine,
        "before_cursor_execute",
        lambda conn, cursor, statement, parameters, *rest: asked.append((statement, parameters)),
    )
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        asked.clear()
        await store.get_packets(portnum=PortNum.TEXT_MESSAGE_APP, contains="x", after=NOW)
        statement, parameters = asked[0]
        async with engine.connect() as conn:
            plan = await conn.exec_driver_sql(f"EXPLAIN QUERY PLAN {statement}", parameters)
            steps = [row[-1] for row in plan]
        assert len(steps) == 1 and "idx_packet_import_time_us" in steps[0], steps
    finally:
        await engine.dispose()


def packet(packet_id, portnum, payload, *, to=BROADCAST):
    """A packet of the last hour, as a search without a port reads it."""
    message = MeshPacket(id=packet_id, to=to)
    message.decoded.portnum = portnum
    message.decoded.payload = payload
    return Packet(
        id=packet_id,
        portnum=portnum,
        from_node_id=5,
        to_node_id=to,
        payload=message.SerializeToString(),
        import_time_us=NOW - 3600 * 1_000_000,
    )


@pytest.mark.asyncio
async def test_a_search_never_finds_what_the_api_does_not_show(search):
    # Finding them would reveal their contents one piece at a time.
    beacon = MeshBeacon(message="join needle")
    beacon.offer_channel.psk = b"needle0123456789"
    replayed = StoreAndForward(
        rr=StoreAndForward.ROUTER_TEXT_DIRECT, text=b"needle in a direct message"
    )
    to = 0x55667788
    hidden = [
        packet(1, PortNum.MESH_BEACON_APP, beacon.SerializeToString()),
        packet(2, PortNum.STORE_FORWARD_APP, replayed.SerializeToString(), to=to),
        packet(3, PortNum.DETECTION_SENSOR_APP, b"needle", to=to),
        packet(4, PortNum.TEXT_MESSAGE_COMPRESSED_APP, b"needle", to=to),
        packet(5, PortNum.ADMIN_APP, b"needle", to=to),
        packet(6, PortNum.TEXT_MESSAGE_APP, b"needle", to=to),
        packet(7, 300, b"needle"),
    ]
    shown = [
        packet(8, PortNum.TEXT_MESSAGE_APP, b"needle"),
        packet(9, PortNum.NODEINFO_APP, User(long_name="needle").SerializeToString()),
    ]
    ports = {stored.id: str(stored.portnum) for stored in hidden}
    await search(hidden + shown)
    assert sorted(await search(contains="needle")) == [8, 9]
    for packet_id, portnum in ports.items():
        assert packet_id not in await search(contains="needle", portnum=portnum), portnum


def test_a_payload_that_does_not_decode_is_not_logged(capfd, caplog):
    # It can hold a direct message or a key.
    for portnum in (PortNum.TEXT_MESSAGE_APP, PortNum.NODEINFO_APP):
        assert decode_payload.decode_payload(portnum, b"\xffneedle") is None
    out, err = capfd.readouterr()
    assert "needle" not in out + err + caplog.text
    assert "port 1, 7 bytes" in caplog.text
