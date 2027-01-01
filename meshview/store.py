from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from itertools import islice

from sqlalchemy import (
    LargeBinary,
    Text,
    and_,
    bindparam,
    case,
    cast,
    false,
    func,
    literal,
    or_,
    select,
)
from sqlalchemy.orm import aliased

from meshtastic.protobuf.portnums_pb2 import PortNum
from meshview import database
from meshview.models import Node, Packet, PacketSeen, Traceroute

BROADCAST_NODE_ID = 0xFFFFFFFF

# A payload search cannot use an index: it reads every packet in its time range. Look back
# only this far, so that text matching nothing does not read the whole table.
CONTAINS_WINDOW = timedelta(hours=24)

# The search reads the stored bytes, so it must only look at packets that the API shows in full.
# Otherwise a match would reveal the rest one piece at a time, such as a direct message inside a
# Store & Forward packet. Add a port only if nothing in it is ever hidden.
SEARCHABLE_PORTS = (
    PortNum.POSITION_APP,
    PortNum.NODEINFO_APP,
    PortNum.ROUTING_APP,
    PortNum.TRACEROUTE_APP,
    PortNum.NEIGHBORINFO_APP,
    PortNum.MAP_REPORT_APP,
)

# Sent to one node, these hide what someone wrote.
SEARCHABLE_IF_PUBLIC = (PortNum.TEXT_MESSAGE_APP, PortNum.TELEMETRY_APP)

# Text messages are few enough to search further back, but not without end.
MAX_SEARCHED_TEXTS = 20_000


def _payload_contains(dialect, contains):
    """Case-insensitive substring search on the payload.

    On PostgreSQL "_" stands for one byte, so it can differ from SQLite beside non-ASCII letters.
    """
    if dialect != "postgresql":
        return func.lower(cast(Packet.payload, Text)).like(f"%{contains.lower()}%")
    # PostgreSQL casts bytes to hexadecimal. Read them as SQLite does: up to the first zero byte.
    zero = func.position(literal(b"\0", LargeBinary).op("IN")(Packet.payload))
    until_zero = case((zero > 0, func.substr(Packet.payload, 1, zero - 1)), else_=Packet.payload)
    # LATIN1 takes any byte, so the UTF-8 bytes of the search text are compared one by one.
    text = func.lower(func.convert_from(until_zero, "LATIN1").collate("C"))
    wanted = contains.lower().encode().decode("latin-1")
    # SQLite cuts the whole pattern at a zero byte, which PostgreSQL would refuse.
    pattern = f"%{wanted}%".split("\0")[0]
    # SQLite has no escape character, so a backslash is searched as it is.
    return text.like(pattern, escape="")


async def get_node(node_id):
    async with database.async_session() as session:
        result = await session.execute(select(Node).where(Node.node_id == node_id))
        return result.scalar_one_or_none()


def _packet_conditions(from_node_id, to_node_id, node_id, portnum, after, before):
    conditions = []

    # Strict FROM filter
    if from_node_id is not None:
        conditions.append(Packet.from_node_id == from_node_id)

    # Strict TO filter
    if to_node_id is not None:
        conditions.append(Packet.to_node_id == to_node_id)

    # Legacy node_id (either direction)
    if node_id is not None:
        conditions.append(or_(Packet.from_node_id == node_id, Packet.to_node_id == node_id))

    # Port filter
    if portnum is not None:
        conditions.append(Packet.portnum == portnum)

    # Timestamp filters using microseconds
    if after is not None:
        conditions.append(Packet.import_time_us > after)
    if before is not None:
        conditions.append(Packet.import_time_us < before)
    return conditions


def same_text(column, value):
    """Whether a text column holds a value that a visitor gave."""
    # PostgreSQL stores no text with a zero byte, and refuses a query with one.
    return false() if "\0" in value else column == value


async def _channel_conditions(session, conditions, channel, preset):
    """Conditions for a channel, in capital or small letters, and for a preset or "unknown".

    `conditions` are the others of the query: only the channels of its packets are compared.
    """
    added = []
    if channel is not None:
        # In Python, because SQLite knows the small letters of ASCII only.
        names = await session.scalars(select(Packet.channel).where(*conditions).distinct())
        wanted = channel.lower()
        added.append(Packet.channel.in_([n for n in names if n and n.lower() == wanted]))
    if preset == "unknown":
        added.append(Packet.preset.is_(None))
    elif preset is not None:
        # A radio names the channel without a name after its preset, so that tells it as well.
        added.append(
            or_(
                same_text(Packet.preset, preset),
                and_(Packet.preset.is_(None), same_text(Packet.channel, preset)),
            )
        )
    return added


@dataclass
class TextPage:
    """Text messages, newest first, and how to go on."""

    packets: list[Packet]
    next_before: int | None  # the `before` of the next page, None if nothing older is stored
    checked_until: int | None  # the time of the newest stored text, also if it does not match


async def get_text_page(
    *,
    from_node_id=None,
    to_node_id=None,
    node_id=None,
    after=None,
    before=None,
    channel=None,
    preset=None,
    contains=None,
    limit=50,
) -> TextPage:
    """One page of text messages. A search reads MAX_SEARCHED_TEXTS of them at most, so it can
    find nothing and still have a next page. Messages of one time can be on two pages."""
    conditions = _packet_conditions(
        from_node_id, to_node_id, node_id, PortNum.TEXT_MESSAGE_APP, after, before
    )
    # A page ends at a time. PostgreSQL would put the messages without one first.
    conditions.append(Packet.import_time_us.is_not(None))
    newest_first = Packet.import_time_us.desc()
    async with database.async_session() as session:
        # Before the messages: one that arrives in between must count as not checked.
        checked_until = await session.scalar(
            select(Packet.import_time_us)
            .where(Packet.portnum == PortNum.TEXT_MESSAGE_APP, Packet.import_time_us.is_not(None))
            .order_by(newest_first)
            .limit(1)
        )
        if contains:
            # Direct messages stay out, or the answer would tell what they contain. The "+ 0" keeps
            # SQLite from using the index on to_node_id: most packets are broadcasts, so it would
            # read nearly all of them.
            conditions.append(Packet.to_node_id + 0 == BROADCAST_NODE_ID)
        conditions += await _channel_conditions(session, conditions, channel, preset)

        if contains:
            # Compared here: SQL would stop at the first zero byte of the packet. The packet around
            # the text can match too, so the caller checks the decoded text.
            texts = (
                await session.execute(
                    select(Packet.id, Packet.payload, Packet.import_time_us)
                    .where(*conditions)
                    .order_by(newest_first)
                    .limit(MAX_SEARCHED_TEXTS)
                )
            ).all()
            wanted = contains.casefold()  # unlike lower(), gives Σ one form
            found = (
                (packet_id, time_us)
                for packet_id, payload, time_us in texts
                if payload and wanted in payload.decode("utf-8", errors="replace").casefold()
            )
            hits = list(islice(found, limit + 1))
            last_us = None
            if len(hits) > limit:
                last_us = hits[limit - 1][1]
            elif len(texts) == MAX_SEARCHED_TEXTS:
                last_us = texts[-1].import_time_us
            conditions = [Packet.id.in_([packet_id for packet_id, _ in hits[:limit]])]

        rows = await session.scalars(
            select(Packet).where(*conditions).order_by(newest_first).limit(limit + 1)
        )
        packets = rows.all()
        if not contains:
            last_us = packets[limit - 1].import_time_us if len(packets) > limit else None

        next_before = None
        if last_us is not None:
            # Others can have the same time as the last one. The next page starts with them again,
            # unless it would be this page once more.
            next_before = last_us if last_us + 1 == before else last_us + 1
        return TextPage(packets[:limit], next_before, checked_until)


async def get_packets(
    from_node_id=None,
    to_node_id=None,
    node_id=None,  # legacy
    portnum=None,
    after=None,
    contains=None,  # substring search
    limit=50,
    before=None,
    channel=None,
    preset=None,
):
    if portnum == PortNum.TEXT_MESSAGE_APP:
        page = await get_text_page(
            from_node_id=from_node_id,
            to_node_id=to_node_id,
            node_id=node_id,
            after=after,
            before=before,
            channel=channel,
            preset=preset,
            contains=contains,
            limit=limit,
        )
        return page.packets

    async with database.async_session() as session:
        conditions = _packet_conditions(from_node_id, to_node_id, node_id, portnum, after, before)
        # Only very old databases have packets without a time. PostgreSQL would put them first, and
        # with "nulls last" it could not use the index.
        conditions.append(Packet.import_time_us.is_not(None))

        # Case-insensitive substring search on payload (BLOB → TEXT)
        if contains:
            window_start = datetime.now(timezone.utc) - CONTAINS_WINDOW  # noqa: UP017
            conditions.append(Packet.import_time_us > int(window_start.timestamp() * 1_000_000))
            conditions.append(_payload_contains(session.get_bind().dialect.name, contains))
            conditions.append(
                or_(
                    Packet.portnum.in_(SEARCHABLE_PORTS),
                    and_(
                        Packet.portnum.in_(SEARCHABLE_IF_PUBLIC),
                        Packet.to_node_id == BROADCAST_NODE_ID,
                    ),
                )
            )

        conditions += await _channel_conditions(session, conditions, channel, preset)
        result = await session.execute(
            select(Packet).where(*conditions).order_by(Packet.import_time_us.desc()).limit(limit)
        )
        return result.scalars().all()


async def get_nodeinfo_payloads(node_id):
    """Return the payloads of every stored NODEINFO_APP packet from a node, newest first."""
    async with database.async_session() as session:
        result = await session.execute(
            select(Packet.payload)
            .where(Packet.from_node_id == node_id, Packet.portnum == PortNum.NODEINFO_APP)
            .order_by(Packet.import_time_us.desc().nulls_last())
        )
        return result.scalars().all()


async def get_port_counts(node_id: int, times: list[int]):
    """Count the packets from or to a node by port, in each period between neighboring times.

    A period includes its first time, not its last one.
    """
    counts = [
        func.sum(
            case((and_(Packet.import_time_us >= start, Packet.import_time_us < end), 1), else_=0)
        )
        for start, end in zip(times, times[1:], strict=False)
    ]
    query = (
        select(Packet.portnum, *counts)
        .where(
            or_(Packet.from_node_id == node_id, Packet.to_node_id == node_id),
            Packet.import_time_us >= times[0],
            Packet.import_time_us < times[-1],
            Packet.portnum.is_not(None),
        )
        .group_by(Packet.portnum)
        .order_by(Packet.portnum)
    )
    async with database.async_session() as session:
        result = await session.execute(query)
        return [{"portnum": portnum, "counts": list(sums)} for portnum, *sums in result]


async def get_packet(packet_id):
    async with database.async_session() as session:
        q = select(Packet).where(Packet.id == packet_id)
        result = await session.execute(q)
        return result.scalar_one_or_none()


async def get_packets_seen(packet_id):
    async with database.async_session() as session:
        result = await session.execute(
            select(PacketSeen)
            .where(PacketSeen.packet_id == packet_id)
            .order_by(PacketSeen.import_time_us.desc())
        )
        return result.scalars()


async def get_gateway_counts(packet_ids: list[int]) -> dict[int, int]:
    """Count the gateways that received each packet, without its sender: that one only sent it.

    A packet that is not stored is missing.
    """
    if not packet_ids:
        return {}
    # One lookup for each packet. With a join, PostgreSQL reads all packets for a long page.
    gateways = (
        select(func.count(PacketSeen.node_id.distinct()))
        .where(
            PacketSeen.packet_id == Packet.id,
            or_(Packet.from_node_id.is_(None), PacketSeen.node_id != Packet.from_node_id),
        )
        .correlate(Packet)
        .scalar_subquery()
    )
    async with database.async_session() as session:
        result = await session.execute(select(Packet.id, gateways).where(Packet.id.in_(packet_ids)))
        return {packet_id: count for packet_id, count in result}


# The page of a node lists the gateways that heard it directly. A busy node has thousands of packets
# and a made-up one thousands of reports, so only the latest are read, and not all are listed.
MAX_DIRECT_PACKETS = 1_000
MAX_DIRECT_REPORTS = 10_000
MAX_DIRECT_GATEWAYS = 100
MAX_DIRECT_NODES = 100

# A gateway received the packet without a relay, and by radio.
IS_DIRECT = and_(
    PacketSeen.hop_start > 0,
    PacketSeen.hop_limit == PacketSeen.hop_start,
    # Both are 0 if the packet did not come by radio.
    or_(
        func.coalesce(PacketSeen.rx_snr, 1) != 0,
        func.coalesce(PacketSeen.rx_rssi, 1) != 0,
    ),
)


async def get_direct_gateways(node_id: int):
    """The gateways that received a node without a relay, each with its newest such report.

    Returns their number and the first of them: the newest packet first, then the best SNR. The
    node's own gateway does not count, and neither does a report that no radio measured.
    """
    packets = (
        # PostgreSQL would sort packets without a time first.
        select(Packet.id, Packet.import_time_us)
        .where(Packet.from_node_id == node_id, Packet.import_time_us > 0)
        .order_by(Packet.import_time_us.desc())
        .limit(MAX_DIRECT_PACKETS)
        .subquery()
    )
    reports = (
        select(
            PacketSeen.node_id,
            PacketSeen.rx_snr,
            PacketSeen.rx_rssi,
            PacketSeen.preset,
            PacketSeen.import_time_us.label("reported_us"),
            packets.c.id.label("packet_id"),
            packets.c.import_time_us,
        )
        .join(packets, PacketSeen.packet_id == packets.c.id)
        .where(PacketSeen.node_id != node_id, IS_DIRECT)
        .order_by(packets.c.import_time_us.desc())
        .limit(MAX_DIRECT_REPORTS)
        .subquery()
    )
    age = func.row_number().over(
        partition_by=reports.c.node_id,
        order_by=(
            reports.c.import_time_us.desc(),
            reports.c.packet_id.desc(),
            reports.c.reported_us.desc(),
        ),
    )
    by_age = select(reports, age.label("age")).subquery()

    def order(rows):
        return (
            rows.c.import_time_us.desc(),
            rows.c.packet_id.desc(),
            rows.c.rx_snr.desc().nulls_last(),
            rows.c.node_id,
        )

    listed = (
        select(by_age, func.count().over().label("total"))
        .where(by_age.c.age == 1)
        .order_by(*order(by_age))
        .limit(MAX_DIRECT_GATEWAYS)
        .subquery()
    )
    # The names only for those listed: with thousands of made-up gateways, PostgreSQL can read all
    # nodes for each one.
    newest = (
        select(listed, Node.long_name, Node.short_name)
        .outerjoin(Node, Node.node_id == listed.c.node_id)
        .order_by(*order(listed))
    )
    async with database.async_session() as session:
        rows = (await session.execute(newest)).all()
        return (rows[0].total if rows else 0), rows


async def get_directly_heard(gateway_id: int):
    """The nodes that a gateway received without a relay, each with its newest such report.

    Returns their number and the first of them, the newest report first. Its own packets do not
    count, and neither does a report that no radio measured.
    """
    reports = (
        # PostgreSQL would sort reports without a time first.
        select(
            PacketSeen.packet_id,
            PacketSeen.rx_snr,
            PacketSeen.rx_rssi,
            PacketSeen.preset,
            PacketSeen.import_time_us,
        )
        .where(PacketSeen.node_id == gateway_id, PacketSeen.import_time_us > 0, IS_DIRECT)
        # The "+ 0" keeps PostgreSQL from using the index on the time: for a gateway that has no
        # direct reports it would read those of all gateways.
        .order_by((PacketSeen.import_time_us + 0).desc())
        .limit(MAX_DIRECT_REPORTS)
        .subquery()
    )
    age = func.row_number().over(
        partition_by=Packet.from_node_id,
        order_by=(reports.c.import_time_us.desc(), reports.c.packet_id.desc()),
    )
    by_age = (
        select(reports, Packet.from_node_id.label("node_id"), age.label("age"))
        .join(Packet, Packet.id == reports.c.packet_id)
        .where(Packet.from_node_id != gateway_id)
        .subquery()
    )

    def order(rows):
        return rows.c.import_time_us.desc(), rows.c.packet_id.desc()

    listed = (
        select(by_age, func.count().over().label("total"))
        .where(by_age.c.age == 1)
        .order_by(*order(by_age))
        .limit(MAX_DIRECT_NODES)
        .subquery()
    )
    newest = (
        select(listed, Node.long_name, Node.short_name)
        .outerjoin(Node, Node.node_id == listed.c.node_id)
        .order_by(*order(listed))
    )
    async with database.async_session() as session:
        rows = (await session.execute(newest)).all()
        return (rows[0].total if rows else 0), rows


# For the charts of a node. One with three kinds of telemetry every half hour sends 2,016 in 14 days.
# The page says this number too.
MAX_TELEMETRY = 5_000


async def get_telemetry(node_id: int):
    """The newest telemetry packets of a node, newest first, and whether it has more.

    Each has only `import_time_us` and `payload`, because reading whole packets takes longer.
    """
    query = (
        select(Packet.import_time_us, Packet.payload)
        .where(
            Packet.from_node_id == node_id,
            Packet.portnum == PortNum.TELEMETRY_APP,
            Packet.import_time_us > 0,
        )
        .order_by(Packet.import_time_us.desc())
        .limit(MAX_TELEMETRY + 1)
    )
    async with database.async_session() as session:
        rows = (await session.execute(query)).all()
    return rows[:MAX_TELEMETRY], len(rows) > MAX_TELEMETRY


# A made-up packet can have thousands of reports and a byte thousands of made-up nodes, so
# relays are looked up for the latest reports only, among a limited number of nodes, and only
# a few of them are named. A real mesh would need about 256,000 nodes to reach the node limit.
MAX_RELAY_REPORTS = 200
MAX_NODES_PER_ENDING = 1_000
MAX_RELAY_CANDIDATES = 10


def relay_key(report):
    """The gateway and byte to look up for a report, or None if it has no relay to find."""
    hop_start = report.hop_start or 0  # NULL in old rows
    if not report.relay_node or (hop_start > 0 and report.hop_limit == hop_start):
        return None
    return report.node_id, report.relay_node


def _heard_directly(heard, gateway):
    """Whether the gateway has reported a packet of the node `heard` with 0 hops.

    The nesting makes both databases start from the packets of one node, never from all
    reports of a gateway.
    """
    p, s = aliased(Packet), aliased(PacketSeen)
    # Either node can be a column of the outer query. Without correlate_except, the inner
    # select would read that table again, and any node would count.
    report = (
        select(1)
        .where(
            s.packet_id == p.id,
            s.node_id == gateway,
            s.hop_start > 0,
            s.hop_limit == s.hop_start,
        )
        .correlate_except(s)
    )
    packets = select(1).where(p.from_node_id == heard, report.exists()).correlate_except(p)
    # Without the offset, PostgreSQL can turn this around and read all reports of the gateway.
    return packets.offset(0).exists()


async def get_relay_candidates(sender, reports):
    """The nodes that can have relayed a packet to the gateways of its latest reports.

    A candidate's ID ends in the reported byte, and the node and the gateway have heard each
    other directly. Returns node IDs by (gateway, byte).
    """
    keys = {relay_key(report) for report in reports[:MAX_RELAY_REPORTS]} - {None}
    if not keys:
        return {}

    # The firmware sends an ID that ends in 00 as ff, because 0 means no relay.
    endings = {byte: (byte, 0) if byte == 0xFF else (byte,) for _, byte in keys}
    async with database.async_session() as session:
        # The nodes known longest come first: made-up ones arrive later and do not push them out.
        ending = Node.node_id % 256
        age = func.row_number().over(
            partition_by=ending,
            order_by=(func.coalesce(Node.first_seen_us, 0), Node.node_id),
        )
        nodes_by_age = (
            select(Node.node_id, age.label("age"))
            .where(ending.in_([end for ends in endings.values() for end in ends]))
            .subquery()
        )
        ids = await session.scalars(
            select(nodes_by_age.c.node_id).where(nodes_by_age.c.age <= MAX_NODES_PER_ENDING)
        )
        by_ending = {}
        for node_id in ids:
            by_ending.setdefault(node_id % 256, []).append(node_id)

        # One query for all gateways and bytes: building it anew for each one is slow.
        gateway = bindparam("gateway", type_=PacketSeen.node_id.type)
        listed = bindparam("nodes", expanding=True)
        direct_contact = (
            select(Node.node_id)
            .where(
                Node.node_id.in_(listed),
                or_(
                    _heard_directly(Node.node_id, gateway),
                    # Most nodes are no gateway and report nothing. Asking that first saves
                    # reading all packets of the gateway for each of them.
                    and_(
                        select(1).where(PacketSeen.node_id == Node.node_id).exists(),
                        _heard_directly(gateway, Node.node_id),
                    ),
                ),
            )
            .order_by(Node.node_id)
            .limit(MAX_RELAY_CANDIDATES)
        )

        candidates = {}
        for gateway_id, byte in keys:
            nodes = [
                node_id
                for end in endings[byte]
                for node_id in by_ending.get(end, ())
                if node_id not in (sender, gateway_id)
            ]
            if nodes:
                found = await session.scalars(
                    direct_contact, {"gateway": gateway_id, "nodes": nodes}
                )
                candidates[gateway_id, byte] = found.all()
    return candidates


# Every TRACEROUTE message stores a row under its packet id, so anyone who can publish can add
# thousands. Real ones have a few dozen (one per gateway that heard it; the most seen in 17 days
# of bay-area traffic was 72), so only the earliest rows are used.
MAX_TRACEROUTE_ROWS = 200


async def get_traceroute(packet_id):
    async with database.async_session() as session:
        result = await session.execute(
            select(Traceroute)
            .where(Traceroute.packet_id == packet_id)
            .order_by(Traceroute.import_time_us)
            .limit(MAX_TRACEROUTE_ROWS)
        )
        return result.scalars()


async def get_traceroutes(since):
    if isinstance(since, datetime):
        since_us = int(since.timestamp() * 1_000_000)
    else:
        since_us = int(since)
    async with database.async_session() as session:
        stmt = (
            select(Traceroute)
            .where(Traceroute.import_time_us > since_us)
            .order_by(Traceroute.import_time_us)
        )
        stream = await session.stream_scalars(stmt)
        async for tr in stream:
            yield tr


async def get_nodes(node_id=None, role=None, channel=None, hw_model=None, days_active=None):
    """
    Fetches nodes from the database based on optional filtering criteria.

    Parameters:
        node_id
        role (str, optional): The role of the node (converted to uppercase for consistency).
        channel (str, optional): The communication channel associated with the node.
        hw_model (str, optional): The hardware model of the node.

    Returns:
        list: A list of Node objects that match the given criteria.
    """
    async with database.async_session() as session:
        # print(channel)  # Debugging output (consider replacing with logging)

        # Start with a base query selecting all nodes
        query = select(Node)

        # Apply filters based on provided parameters
        if node_id is not None:
            try:
                node_id_int = int(node_id)
            except (TypeError, ValueError):
                node_id_int = node_id
            query = query.where(Node.node_id == node_id_int)
        if role is not None:
            query = query.where(same_text(Node.role, role.upper()))  # Ensure role is uppercase
        if channel is not None:
            query = query.where(same_text(Node.channel, channel))
        if hw_model is not None:
            query = query.where(same_text(Node.hw_model, hw_model))

        if days_active is not None:
            now_us = int(datetime.now(timezone.utc).timestamp() * 1_000_000)  # noqa: UP017
            cutoff_us = now_us - int(timedelta(days_active).total_seconds() * 1_000_000)
            query = query.where(Node.last_seen_us > cutoff_us)

        # Exclude nodes with missing last_seen_us
        query = query.where(Node.last_seen_us.is_not(None))

        # Order results by long_name in ascending order
        query = query.order_by(Node.short_name.asc())

        # Execute the query and retrieve results
        result = await session.execute(query)
        nodes = result.scalars().all()
        return nodes  # Return the list of nodes


async def get_packet_stats(
    period_type: str = "day",
    length: int = 14,
    channel: str | None = None,
    portnum: int | None = None,
    to_node: int | None = None,
    from_node: int | None = None,
):
    now = datetime.now(timezone.utc)  # noqa: UP017

    if period_type == "hour":
        start_time = now - timedelta(hours=length)
        time_format_sqlite = "%Y-%m-%d %H:00"
        time_format_pg = "YYYY-MM-DD HH24:00"
    elif period_type == "day":
        start_time = now - timedelta(days=length)
        time_format_sqlite = "%Y-%m-%d"
        time_format_pg = "YYYY-MM-DD"
    else:
        raise ValueError("period_type must be 'hour' or 'day'")

    async with database.async_session() as session:
        dialect = session.get_bind().dialect.name
        if dialect == "postgresql":
            period_expr = func.to_char(
                # to_char would otherwise use the time zone of the server.
                func.timezone("UTC", func.to_timestamp(Packet.import_time_us / 1_000_000.0)),
                time_format_pg,
            )
        else:
            period_expr = func.strftime(
                time_format_sqlite,
                func.datetime(Packet.import_time_us / 1_000_000, "unixepoch"),
            )

        q = select(
            period_expr.label("period"),
            func.count().label("count"),
        ).where(Packet.import_time_us >= int(start_time.timestamp() * 1_000_000))

        # Filters
        if channel:
            q = q.where(same_text(func.lower(Packet.channel), channel.lower()))
        if portnum is not None:
            q = q.where(Packet.portnum == portnum)
        if to_node is not None:
            q = q.where(Packet.to_node_id == to_node)
        if from_node is not None:
            q = q.where(Packet.from_node_id == from_node)

        q = q.group_by('period').order_by('period')

        result = await session.execute(q)
        data = [{"period": row.period, "count": row.count} for row in result]

        return {
            "period_type": period_type,
            "length": length,
            "channel": channel,
            "portnum": portnum,
            "to_node": to_node,
            "from_node": from_node,
            "data": data,
        }


def _by_channel_and_preset(rows):
    """Rows that start with a channel and a preset, as they come by channel, then by preset with
    the unknown (None) last. Those without a channel are left out."""
    rows = [tuple(row) for row in rows if row[0] is not None]
    # The presets are sorted here: the databases do not agree on the order of their names.
    place = {channel: i for i, channel in enumerate(dict.fromkeys(row[0] for row in rows))}
    rows.sort(key=lambda row: (place[row[0]], row[1] is None, row[1] or ""))
    return rows


async def get_channel_presets_in_period(
    period_type: str = "hour", length: int = 24
) -> list[tuple[str, str | None]]:
    """
    Returns the distinct (channel, preset) pairs of packets over a given period, sorted by
    channel, then by preset with the unknown (None) last.
    period_type: "hour" or "day"
    length: number of hours or days to look back
    """
    now_us = int(datetime.now().timestamp() * 1_000_000)

    if period_type == "hour":
        delta_us = length * 3600 * 1_000_000
    elif period_type == "day":
        delta_us = length * 86400 * 1_000_000
    else:
        raise ValueError("period_type must be 'hour' or 'day'")

    start_us = now_us - delta_us

    async with database.async_session() as session:
        stmt = (
            select(Packet.channel, Packet.preset)
            .where(Packet.import_time_us >= start_us)
            .distinct()
            .order_by(Packet.channel)
        )

        result = await session.execute(stmt)

        return _by_channel_and_preset(result)


async def get_channel_counts(portnum: int) -> list[tuple[str, str | None, int]]:
    """Counts all stored packets of a type by (channel, preset), in the order of
    get_channel_presets_in_period. Direct text messages are left out."""
    conditions = [Packet.portnum == portnum]
    if portnum == PortNum.TEXT_MESSAGE_APP:
        conditions.append(Packet.to_node_id + 0 == BROADCAST_NODE_ID)  # as in get_text_page
    async with database.async_session() as session:
        result = await session.execute(
            select(Packet.channel, Packet.preset, func.count())
            .where(*conditions)
            .group_by(Packet.channel, Packet.preset)
            .order_by(Packet.channel)
        )
        return _by_channel_and_preset(result)


async def get_total_packet_count(
    period_type: str | None = None,
    length: int | None = None,
    channel: str | None = None,
    from_node: int | None = None,
    to_node: int | None = None,
):
    """
    Count total packets, with ALL filters optional.
    If no filters -> return ALL packets ever.
    Uses import_time_us (microseconds).
    """

    # CASE 1: no filters -> count everything
    if (
        period_type is None
        and length is None
        and channel is None
        and from_node is None
        and to_node is None
    ):
        async with database.async_session() as session:
            q = select(func.count(Packet.id))
            res = await session.execute(q)
            return res.scalar() or 0

    # CASE 2: filtered mode -> compute time window using import_time_us
    now_us = int(datetime.now().timestamp() * 1_000_000)

    if period_type is None:
        period_type = "day"
    if length is None:
        length = 1

    if period_type == "hour":
        start_time_us = now_us - (length * 3600 * 1_000_000)
    elif period_type == "day":
        start_time_us = now_us - (length * 86400 * 1_000_000)
    else:
        raise ValueError("period_type must be 'hour' or 'day'")

    async with database.async_session() as session:
        q = select(func.count(Packet.id)).where(Packet.import_time_us >= start_time_us)

        if channel:
            q = q.where(same_text(func.lower(Packet.channel), channel.lower()))
        if from_node:
            q = q.where(Packet.from_node_id == from_node)
        if to_node:
            q = q.where(Packet.to_node_id == to_node)

        res = await session.execute(q)
        return res.scalar() or 0


async def get_total_packet_seen_count(
    packet_id: int | None = None,
    period_type: str | None = None,
    length: int | None = None,
    channel: str | None = None,
    from_node: int | None = None,
    to_node: int | None = None,
):
    """
    Count total PacketSeen rows.
    - If packet_id is provided -> count only that packet's seen entries.
    - Otherwise match EXACT SAME FILTERS as get_total_packet_count.
    Uses import_time_us for time window.
    """

    # SPECIAL CASE: direct packet_id lookup
    if packet_id is not None:
        async with database.async_session() as session:
            q = select(func.count(PacketSeen.packet_id)).where(PacketSeen.packet_id == packet_id)
            res = await session.execute(q)
            return res.scalar() or 0

    # No filters -> return ALL seen entries
    if (
        period_type is None
        and length is None
        and channel is None
        and from_node is None
        and to_node is None
    ):
        async with database.async_session() as session:
            q = select(func.count(PacketSeen.packet_id))
            res = await session.execute(q)
            return res.scalar() or 0

    # Compute time window
    now_us = int(datetime.now().timestamp() * 1_000_000)

    if period_type is None:
        period_type = "day"
    if length is None:
        length = 1

    if period_type == "hour":
        start_time_us = now_us - (length * 3600 * 1_000_000)
    elif period_type == "day":
        start_time_us = now_us - (length * 86400 * 1_000_000)
    else:
        raise ValueError("period_type must be 'hour' or 'day'")

    # JOIN Packet so we can apply identical filters
    async with database.async_session() as session:
        q = (
            select(func.count(PacketSeen.packet_id))
            .join(Packet, Packet.id == PacketSeen.packet_id)
            .where(Packet.import_time_us >= start_time_us)
        )

        if channel:
            q = q.where(same_text(func.lower(Packet.channel), channel.lower()))
        if from_node:
            q = q.where(Packet.from_node_id == from_node)
        if to_node:
            q = q.where(Packet.to_node_id == to_node)

        res = await session.execute(q)
        return res.scalar() or 0
