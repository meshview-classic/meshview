"""What Chat asks the API: messages by channel, preset and time, page by page."""

import time

import pytest
import pytest_asyncio
from aiohttp.test_utils import TestClient, TestServer

from meshtastic.protobuf.mesh_pb2 import MeshPacket
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshview import mqtt_database, store, web
from meshview.models import Packet

ALL = 0xFFFFFFFF
NODE = 0x55667788
# A higher id is newer, by a microsecond, unless a test gives another time.
START = int(time.time() * 1_000_000) - 3600 * 1_000_000


def stored(packet_id, words="hello", *, channel="LongFast", preset=None, to=ALL, at=None, port=1):
    message = MeshPacket(id=packet_id, to=to)
    message.decoded.portnum = port or 0
    message.decoded.payload = words.encode()
    return Packet(
        id=packet_id,
        portnum=port,
        from_node_id=5,
        to_node_id=to,
        payload=message.SerializeToString(),
        import_time_us=START + (packet_id if at is None else at),
        channel=channel,
        preset=preset,
    )


@pytest_asyncio.fixture
async def ask(real_database):
    """Store packets, then return what the API answers, on both databases."""
    async with TestClient(TestServer(web.create_app())) as client:

        async def answer(packets=(), path="/api/packets", status=200, **query):
            async with mqtt_database.async_session() as session:
                session.add_all(packets)
                await session.commit()
            response = await client.get(path, params=query)
            assert response.status == status
            return await response.json()

        yield answer


@pytest_asyncio.fixture
async def ids(ask):
    async def answer(packets=(), **query):
        return [packet["id"] for packet in (await ask(packets, **query))["packets"]]

    return answer


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "asked"),
    [
        ("Test", "test"),
        ("ΣΤΑΘΜΟΣ", "σταθμος"),
        ("Тест", "ТЕСТ"),
        ("100%", "100%"),
        ("a_b", "a_b"),
    ],
)
async def test_channel_ignores_case(ids, name, asked):
    others = [stored(2, channel="axb"), stored(3, channel="1000"), stored(4, channel=None)]
    await ids([stored(1, channel=name), stored(5, channel=name.lower()), *others])
    assert await ids(portnum=1, channel=asked) == [5, 1]
    assert await ids(portnum=1, channel=asked, contains="hello") == [5, 1]
    assert await ids(portnum=1, channel="nowhere") == []


@pytest.mark.asyncio
async def test_channel_works_for_other_ports(ids):
    await ids(
        [
            stored(1, port=PortNum.PRIVATE_APP, channel="Test"),
            stored(2, port=PortNum.PRIVATE_APP),
            stored(3, channel="Test"),
        ]
    )
    assert await ids(portnum=int(PortNum.PRIVATE_APP), channel="test") == [1]
    assert await ids(channel="test") == [3, 1]


@pytest_asyncio.fixture
async def presets(ids):
    await ids(
        [
            stored(1, channel="LongFast"),
            stored(2, channel="LongFast", preset="LongFast"),
            stored(3, channel="Test", preset="LongFast"),
            stored(4, channel="Test", preset="NarrowSlow"),
            stored(5, channel="Test"),
        ]
    )
    return ids


@pytest.mark.asyncio
async def test_preset_by_name(presets):
    # Without a preset, a message on the channel named LongFast was heard on LongFast.
    assert await presets(portnum=1, preset="LongFast") == [3, 2, 1]
    assert await presets(portnum=1, preset="LongFast", channel="test") == [3]
    assert await presets(preset="NarrowSlow") == [4]


@pytest.mark.asyncio
async def test_preset_unknown(presets):
    assert await presets(portnum=1, preset="unknown") == [5, 1]
    assert await presets(portnum=1, preset="unknown", channel="Test") == [5]


@pytest.mark.asyncio
@pytest.mark.parametrize("preset", ["\0", "LongFast\0"])
async def test_preset_with_a_zero_byte_finds_nothing(presets, preset):
    # PostgreSQL refuses such a text.
    assert await presets(portnum=1, preset=preset) == []
    assert await presets(preset=preset) == []


@pytest.mark.asyncio
async def test_messages_without_a_time_do_not_end_the_pages(ask):
    """Only very old databases have them. PostgreSQL sorts them before all others."""
    old = [stored(9), stored(10), stored(11)]
    for packet in old:
        packet.import_time_us = None
    first = await ask([*old, stored(1), stored(2), stored(3)], portnum=1, limit=2)
    assert [packet["id"] for packet in first["packets"]] == [3, 2]
    second = await ask(portnum=1, limit=2, before=first["next_before"])
    assert [packet["id"] for packet in second["packets"]] == [2, 1]  # they overlap by one
    assert "next_before" not in second
    found = await ask(portnum=1, limit=2, contains="hello")
    assert [packet["id"] for packet in found["packets"]] == [3, 2]


@pytest.mark.asyncio
async def test_a_packet_without_a_port_does_not_break_the_list(ask):
    packets = (await ask([stored(1), stored(2, port=None)]))["packets"]
    assert [(packet["id"], packet["portnum"]) for packet in packets] == [(2, None), (1, 1)]


@pytest.mark.asyncio
async def test_before_is_exclusive(ids):
    await ids([stored(1), stored(2), stored(3), stored(4)])
    assert await ids(portnum=1, before=START + 3) == [2, 1]
    assert await ids(before=START + 3) == [2, 1]
    assert await ids(portnum=1, before=START + 4, since=START + 1) == [3, 2]
    assert await ids(portnum=1, before=START + 3, contains="hello") == [2, 1]


async def read_pages(ask, **query):
    """The ids of each page, following next_before to the end."""
    pages = []
    while True:
        answer = await ask(portnum=1, **query)
        pages.append([packet["id"] for packet in answer["packets"]])
        if "next_before" not in answer:
            return pages
        assert len(pages) < 50
        query["before"] = answer["next_before"]


@pytest.mark.asyncio
@pytest.mark.parametrize("query", [{}, {"contains": "hello"}, {"channel": "longfast"}])
async def test_pages_reach_every_message(ask, query):
    # Ids 149 to 152 have one time, across the edge of the first page.
    same_time = {n: 150 for n in range(149, 153)}
    await ask([stored(n, at=same_time.get(n)) for n in range(1, 251)])
    pages = await read_pages(ask, limit=100, **query)
    assert {n for page in pages for n in page} == set(range(1, 251))
    assert len(pages) == 3


@pytest.mark.asyncio
async def test_a_full_last_page_has_nothing_after_it(ask):
    await ask([stored(n) for n in range(1, 101)])
    assert len(await read_pages(ask, limit=100)) == 1
    assert "next_before" not in await ask(portnum=1, limit=100, since=START + 50)


@pytest.mark.asyncio
async def test_many_messages_of_one_time_do_not_stop_the_pages(ask):
    await ask([stored(n, at=10) for n in range(2, 8)] + [stored(1, at=1)])
    pages = await read_pages(ask, limit=3)
    assert pages[-1] == [1]


@pytest.mark.asyncio
async def test_pages_pass_sequence_texts(ask):
    texts = [stored(n) for n in range(1, 11)]
    await ask(texts + [stored(100 + n, f"seq {n}") for n in range(150)])
    pages = await read_pages(ask, limit=100)
    assert pages[0] == []
    assert pages[1] == list(range(10, 0, -1))


@pytest.mark.asyncio
async def test_search_continues(ask, monkeypatch):
    monkeypatch.setattr(store, "MAX_SEARCHED_TEXTS", 10)
    await ask([stored(n, "needle" if n == 6 else "hay") for n in range(1, 21)])
    pages = await read_pages(ask, contains="needle")
    assert pages[0] == []
    assert [6] in pages


@pytest.mark.asyncio
async def test_search_never_finds_direct_messages(ids):
    await ids([stored(1, "secret"), stored(2, "secret", to=NODE, preset="LongFast")])
    for query in ({}, {"channel": "LongFast"}, {"preset": "LongFast"}, {"before": START + 9}):
        assert await ids(portnum=1, contains="secret", **query) == [1], query


@pytest.mark.asyncio
async def test_checked_until(ask):
    assert "checked_until" not in await ask(portnum=1)
    await ask([stored(1), stored(2), stored(3, port=PortNum.PRIVATE_APP)])
    for query in ({}, {"contains": "nothing"}, {"channel": "none"}, {"since": START + 2}):
        assert (await ask(portnum=1, **query))["checked_until"] == START + 2, query
    assert "checked_until" not in await ask()
    assert "next_before" not in await ask(limit=1)


@pytest.mark.asyncio
@pytest.mark.parametrize("before", ["x", str(2**70)])
async def test_bad_before(ids, before):
    assert await ids([stored(1)], portnum=1, before=before) == [1]


THUMB = "👍".encode()


def reaction_to(packet_id, reply_id, emoji, *, to=ALL, payload=THUMB, port=1):
    message = MeshPacket(id=packet_id, to=to)
    message.decoded.portnum = port or 0
    message.decoded.payload = payload
    message.decoded.reply_id = reply_id
    message.decoded.emoji = emoji
    packet = stored(packet_id, to=to, port=port)
    packet.payload = message.SerializeToString()
    return packet


async def both_forms(ask, packet_id, packets=()):
    [listed] = (await ask(packets))["packets"]
    [alone] = (await ask(packet_id=packet_id))["packets"]
    return listed, alone


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("emoji", "reply_id", "to", "reaction"),
    [
        (1, 7, ALL, True),
        (128077, 7, ALL, True),
        (0, 7, ALL, False),
        (1, 0, ALL, False),
        (1, 7, NODE, False),  # nothing more about a direct message
    ],
)
async def test_reaction(ask, emoji, reply_id, to, reaction):
    for packet in await both_forms(ask, 1, [reaction_to(1, reply_id, emoji, to=to)]):
        assert packet["reaction"] is reaction


@pytest.mark.asyncio
async def test_other_ports_and_unreadable_packets_are_no_reactions(ask):
    encrypted = stored(3, port=0)
    encrypted.payload = MeshPacket(id=3, to=ALL, encrypted=b"??").SerializeToString()
    damaged = stored(4)
    damaged.payload = b"\xff\xff"
    packets = [
        reaction_to(1, 7, 1, port=PortNum.TELEMETRY_APP),
        reaction_to(2, 7, 1, payload=b"\xff"),  # no text
        encrypted,
        damaged,
    ]
    answer = await ask(packets)
    assert [packet["reaction"] for packet in answer["packets"]] == [False] * 4


@pytest.mark.asyncio
async def test_one_packet_has_its_reply_id(ask):
    for packet in await both_forms(ask, 1, [reaction_to(1, 7, 0)]):
        assert packet["reply_id"] == 7


@pytest.mark.asyncio
async def test_a_packet_without_a_reply_has_no_reply_id(ask):
    for packet in await both_forms(ask, 1, [stored(1)]):
        assert "reply_id" not in packet


@pytest.fixture
def channel_packets():
    old = -13 * 24 * 3600 * 1_000_000
    return [
        stored(1, channel="Old", at=old),
        stored(2, channel="Test", preset="NarrowSlow"),
        stored(3, channel="Test", preset="NarrowSlow"),
        stored(4, channel="Test"),
        stored(5, channel="Test", preset="NarrowSlow", to=NODE),
        stored(6, channel="PKI", to=NODE),
        stored(7, channel=None),
        stored(8, channel="Test", preset="LongFast"),
        stored(9, channel="Sensors", port=PortNum.PRIVATE_APP, to=NODE),
    ]


@pytest.mark.asyncio
async def test_channel_counts(ask, channel_packets):
    assert await ask(channel_packets, "/api/channels", portnum=1) == {
        "channels": ["Old", "Test"],
        "presets": [
            {"channel": "Old", "preset": None, "count": 1},
            {"channel": "Test", "preset": "LongFast", "count": 1},
            {"channel": "Test", "preset": "NarrowSlow", "count": 2},
            {"channel": "Test", "preset": None, "count": 1},
        ],
    }
    answer = await ask(path="/api/channels", portnum=int(PortNum.PRIVATE_APP))
    assert answer["presets"] == [{"channel": "Sensors", "preset": None, "count": 1}]


@pytest.mark.asyncio
async def test_channels_without_portnum_are_unchanged(ask, channel_packets):
    answer = await ask(channel_packets, "/api/channels")
    assert sorted(answer["channels"]) == ["PKI", "Sensors", "Test"]
    assert all(set(entry) == {"channel", "preset"} for entry in answer["presets"])


@pytest.mark.asyncio
@pytest.mark.parametrize("portnum", ["x", str(2**40)])
async def test_channels_with_a_bad_portnum(ask, portnum):
    await ask(path="/api/channels", status=400, portnum=portnum)
