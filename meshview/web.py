"""Main web server routes and page rendering for Meshview."""

import asyncio
import functools
import hashlib
import logging
import os
import pathlib
import re
import ssl
from dataclasses import dataclass

import pydot
from aiohttp import web
from google.protobuf import text_format
from google.protobuf.message import Message
from jinja2 import Environment, PackageLoader, Undefined, select_autoescape
from markupsafe import Markup

from meshtastic.protobuf.mesh_pb2 import Routing
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshview import (
    config,
    database,
    decode_payload,
    migrations,
    models,
    packet_details,
    store,
    traceroute,
)
from meshview.deps import check_optional_deps
from meshview.web_api import api

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(filename)s:%(lineno)d [pid:%(process)d] %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)
SEQ_REGEX = re.compile(r"seq \d+")
CONFIG = config.CONFIG

# Bit 2 of Data.bitfield. The app of the sender sets it for a message that nobody typed.
AUTOMATIC_FLAG = 4

env = Environment(loader=PackageLoader("meshview"), autoescape=select_autoescape())


@functools.cache
def static_url(name):
    """The address of a file in static/. It changes with the content, so that a browser that kept
    an older copy loads the new one after an update."""
    content = (pathlib.Path(__file__).parent / "static" / name).read_bytes()
    return f"/static/{name}?v={hashlib.sha256(content).hexdigest()[:8]}"


env.globals["static_url"] = static_url

# Start Database
database.init_database(CONFIG["database"]["connection_string"])
check_optional_deps()

BASE_DIR = os.path.dirname(__file__)
LANG_DIR = os.path.join(BASE_DIR, "lang")


@dataclass
class Packet:
    """UI-friendly packet wrapper for templates and API payloads."""

    id: int
    packet_id: int | None
    from_node_id: int
    from_node: models.Node
    to_node_id: int
    to_node: models.Node
    channel: str
    preset: str | None
    portnum: int
    data: str
    raw_mesh_packet: object
    raw_payload: object
    payload: str
    payload_size: int | None
    details: dict | None
    pretty_payload: Markup
    import_time_us: int
    automatic: bool | None  # as the sender says; None if the packet cannot be read
    reaction: bool  # a public text that its sender marked as a reaction to another message

    @classmethod
    def from_model(cls, packet):
        """Convert a Packet ORM model into a presentation-friendly Packet."""
        mesh_packet, payload = decode_payload.decode(packet)
        details, described_payload = packet_details.describe(
            mesh_packet, payload, packet.to_node_id == store.BROADCAST_NODE_ID
        )
        payload_size = None
        pretty_payload = None
        automatic = None
        reaction = False

        if mesh_packet:
            # Before the payload is cleared: that turns any packet into a decoded one.
            if mesh_packet.WhichOneof("payload_variant") == "decoded":
                automatic = bool(mesh_packet.decoded.bitfield & AUTOMATIC_FLAG)
            # Damaged and direct texts have details.
            reaction = (
                packet.portnum == PortNum.TEXT_MESSAGE_APP
                and details is None
                and mesh_packet.decoded.emoji != 0
                and mesh_packet.decoded.reply_id != 0
            )
            # Only one of the two is set. Clearing the payload also removes the encrypted content.
            payload_size = len(mesh_packet.encrypted or mesh_packet.decoded.payload)
            mesh_packet.decoded.payload = b""
            text_mesh_packet = text_format.MessageToString(mesh_packet)
        else:
            text_mesh_packet = "Did node decode"

        if described_payload is not None:
            text_payload = described_payload
        elif payload is None:
            text_payload = "Did not decode"
        elif (
            packet.portnum == PortNum.ROUTING_APP
            and isinstance(payload, Routing)
            and payload.WhichOneof("variant") == "error_reason"
        ):
            # error_reason NONE is the implicit ACK, not a failure.
            text_payload = (
                "ACK"
                if payload.error_reason == Routing.Error.NONE
                else f"NAK: {decode_payload.enum_name(Routing.Error, payload.error_reason)}"
            )
        elif isinstance(payload, Message):
            text_payload = text_format.MessageToString(payload)
        elif isinstance(payload, bytes):
            text_payload = payload.decode("utf-8", errors="replace")  # decode bytes safely
        else:
            text_payload = str(payload)

        if payload:
            if (
                packet.portnum == PortNum.POSITION_APP
                and getattr(payload, "latitude_i", None)
                and getattr(payload, "longitude_i", None)
            ):
                pretty_payload = Markup(
                    f'<a href="https://www.google.com/maps/search/?api=1&query={payload.latitude_i * 1e-7},{payload.longitude_i * 1e-7}" target="_blank">map</a>'
                )

        packet_id = None
        if mesh_packet and mesh_packet.id:
            packet_id = mesh_packet.id

        return cls(
            id=packet.id,
            packet_id=packet_id,
            from_node=packet.from_node,
            from_node_id=packet.from_node_id,
            to_node=packet.to_node,
            to_node_id=packet.to_node_id,
            channel=packet.channel,
            preset=packet.preset,
            portnum=packet.portnum,
            data=text_mesh_packet,
            payload=text_payload,  # now always a string
            payload_size=payload_size,
            details=details,
            pretty_payload=pretty_payload,
            import_time_us=packet.import_time_us,  # <-- include microseconds
            raw_mesh_packet=mesh_packet,
            raw_payload=payload,
            automatic=automatic,
            reaction=reaction,
        )


def node_id_to_hex(node_id):
    """Format a node_id in Meshtastic hex notation."""
    if node_id is None or isinstance(node_id, Undefined):
        return "Invalid node_id"  # i... have no clue
    if node_id == 4294967295:
        return "^all"
    else:
        return f"!{hex(node_id)[2:].zfill(8)}"


DOT_LABEL_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
DOT_LABEL_MAX_CHARS = 100


# The names of the Meshtastic apps, as in static/roles.js.
ROLE_NAMES = {
    "CLIENT": "Client",
    "CLIENT_BASE": "Client Base",
    "CLIENT_HIDDEN": "Client Hidden",
    "CLIENT_MUTE": "Client Mute",
    "LOST_AND_FOUND": "Lost and Found",
    "REPEATER": "Repeater",
    "ROUTER": "Router",
    "ROUTER_CLIENT": "Router Client",
    "ROUTER_LATE": "Router Late",
    "SENSOR": "Sensor",
    "TAK": "TAK",
    "TAK_TRACKER": "TAK Tracker",
    "TRACKER": "Tracker",
}


def dot_label_text(value):
    """Return a stored string so that a Graphviz label shows it as plain text.

    Names come from packets on the mesh. pydot quotes a label and escapes any `"` in it,
    but leaves backslashes alone, and Graphviz reads `\\` followed by `"` as a backslash and
    then the end of the string. Whatever follows in the name would be parsed as part of the
    graph. Doubling the backslashes keeps the whole name inside the label.

    Two more things in a name make Graphviz or the browser reject the graph: control
    characters (Graphviz stops at a NUL, and others are not allowed in the SVG it writes)
    and length (a quoted string may not exceed 16384 bytes). Control characters become
    spaces and the text is cut to 100 characters; the firmware allows 39 bytes for a long
    name.
    """
    text = DOT_LABEL_CONTROL_CHARS.sub(" ", str(value))[:DOT_LABEL_MAX_CHARS]
    return text.replace("\\", "\\\\")


# Initialize API module with dependencies
api.init_api_module(Packet, SEQ_REGEX, LANG_DIR)

# Create main routes table
routes = web.RouteTableDef()


@routes.get("/")
async def index(request):
    """
    Redirect root URL '/' to the page specified in CONFIG['site']['starting'].
    Defaults to '/map' if not set.
    """
    # Get the starting page from config
    starting_url = CONFIG["site"].get("starting", "/map")  # default to /map if not set
    raise web.HTTPFound(location=starting_url)


# redirect for backwards compatibility
@routes.get("/packet_list/{packet_id}")
async def redirect_packet_list(request):
    packet_id = request.match_info["packet_id"]
    raise web.HTTPFound(location=f"/node/{packet_id}")


# Generic static HTML route
@routes.get("/{page}")
async def serve_page(request):
    """Serve static HTML pages from meshview/static."""
    page = request.match_info["page"]

    # default to index.html if no extension
    if not page.endswith(".html"):
        page = f"{page}.html"

    # aiohttp lets an encoded slash (%2F) through a single path segment, so resolve the
    # final path and make sure it is still inside the static directory.
    static_root = (pathlib.Path(__file__).parent / "static").resolve()
    html_file = (static_root / page).resolve()
    if static_root not in html_file.parents or not html_file.is_file():
        raise web.HTTPNotFound(text=f"Page '{page}' not found")

    content = html_file.read_text(encoding="utf-8")
    # These pages are no templates, so their links to our own scripts get the version here.
    content = re.sub(
        r'(?<=")/static/(?!vendor/)([\w-]+\.(?:js|css))(?=")',
        lambda link: static_url(link[1]),
        content,
    )
    return web.Response(text=content, content_type="text/html")


@routes.get("/docs/{doc}")
async def serve_doc(request):
    """Serve documentation files from docs/ (markdown)."""
    doc = request.match_info["doc"]
    docs_root = pathlib.Path(__file__).parent.parent / "docs"
    doc_path = (docs_root / doc).resolve()

    if not doc_path.is_file() or docs_root not in doc_path.parents:
        raise web.HTTPNotFound(text="Document not found")

    content = doc_path.read_text(encoding="utf-8")
    return web.Response(text=content, content_type="text/markdown")


@routes.get("/net")
async def net(request):
    return web.Response(
        text=env.get_template("net.html").render(),
        content_type="text/html",
    )


@routes.get("/map")
async def map(request):
    template = env.get_template("map.html")
    return web.Response(text=template.render(), content_type="text/html")


@routes.get("/reliability")
async def reliability(request):
    template = env.get_template("reliability.html")
    return web.Response(text=template.render(), content_type="text/html")


@routes.get("/nodelist")
async def nodelist(request):
    template = env.get_template("nodelist.html")
    return web.Response(
        text=template.render(),
        content_type="text/html",
    )


@routes.get("/firehose")
async def firehose(request):
    return web.Response(
        text=env.get_template("firehose.html").render(),
        content_type="text/html",
    )


@routes.get("/chat")
async def chat(request):
    template = env.get_template("chat.html")
    return web.Response(
        text=template.render(),
        content_type="text/html",
    )


@routes.get("/packet/{packet_id}")
async def new_packet(request):
    template = env.get_template("packet.html")
    return web.Response(
        text=template.render(),
        content_type="text/html",
    )


@routes.get("/node/{from_node_id}")
async def firehose_node(request):
    template = env.get_template("node.html")
    return web.Response(
        text=template.render(),
        content_type="text/html",
    )


@routes.get("/nodegraph")
async def nodegraph(request):
    template = env.get_template("nodegraph.html")
    return web.Response(
        text=template.render(),
        content_type="text/html",
    )


@routes.get("/top")
async def top(request):
    template = env.get_template("top.html")
    return web.Response(
        text=template.render(),
        content_type="text/html",
    )


@routes.get("/stats")
async def stats(request):
    template = env.get_template("stats.html")
    return web.Response(
        text=template.render(),
        content_type="text/html",
    )


@routes.get("/traceroute/{packet_id}")
async def traceroute_page(request):
    template = env.get_template("traceroute.html")
    return web.Response(
        text=template.render(),
        content_type="text/html",
    )


# Keep !!
@routes.get("/graph/traceroute/{packet_id}")
async def graph_traceroute(request):
    try:
        packet_id = api.parse_db_int(request.match_info['packet_id'])
    except ValueError:
        raise web.HTTPBadRequest(text="packet_id must be an integer") from None
    traceroutes = list(await store.get_traceroute(packet_id))

    packet = await store.get_packet(packet_id)
    if not packet:
        return web.Response(
            status=404,
        )

    node_ids = set()
    for tr in traceroutes:
        route = decode_payload.decode_payload(PortNum.TRACEROUTE_APP, tr.route)
        if route is None:
            continue
        node_ids.add(tr.gateway_node_id)
        for node_id in route.route:
            node_ids.add(node_id)
    node_ids.add(packet.from_node_id)
    node_ids.add(packet.to_node_id)

    nodes = {}
    async with asyncio.TaskGroup() as tg:
        for node_id in node_ids:
            nodes[node_id] = tg.create_task(store.get_node(node_id))

    graph = pydot.Dot('traceroute', graph_type="digraph")

    paths = set()
    node_color = {}
    mqtt_nodes = set()
    saw_reply = set()
    dest = None
    node_seen_time = {}
    for tr in traceroutes:
        if tr.done:
            saw_reply.add(tr.gateway_node_id)
        if tr.done and dest:
            continue
        route = decode_payload.decode_payload(PortNum.TRACEROUTE_APP, tr.route)
        if route is None:
            continue
        path = traceroute.forward_path(
            packet.from_node_id,
            packet.to_node_id,
            route.route,
            tr.done,
            tr.gateway_node_id,
        )
        if not path:
            continue
        if tr.done:
            dest = path[-1]

        if not tr.done and tr.gateway_node_id not in node_seen_time and tr.import_time_us:
            node_seen_time[path[-1]] = tr.import_time_us

        mqtt_nodes.add(tr.gateway_node_id)
        node_color[path[-1]] = '#' + hex(hash(tuple(path)))[3:9]
        paths.add(tuple(path))

    used_nodes = set()
    for path in paths:
        used_nodes.update(path)

    import_times = [tr.import_time_us for tr in traceroutes if tr.import_time_us]
    if import_times:
        first_time = min(import_times)
    else:
        first_time = 0

    for node_id in used_nodes:
        node = await nodes[node_id]
        if not node:
            node_name = node_id_to_hex(node_id)
        else:
            node_name = (
                f'[{dot_label_text(node.short_name)}] {dot_label_text(node.long_name)}\n'
                f'{node_id_to_hex(node_id)}\n{dot_label_text(ROLE_NAMES.get(node.role, node.role))}'
            )
        if node_id in node_seen_time:
            ms = (node_seen_time[node_id] - first_time) / 1000
            node_name += f'\n {ms:.2f}ms'
        style = 'dashed'
        if node_id == dest:
            style = 'filled'
        elif node_id in mqtt_nodes:
            style = 'solid'

        if node_id in saw_reply:
            style += ', diagonals'

        graph.add_node(
            pydot.Node(
                str(node_id),
                label=node_name,
                shape='box',
                color=node_color.get(node_id, 'black'),
                style=style,
                href=f"/node/{node_id}",
            )
        )

    for path in paths:
        color = '#' + hex(hash(tuple(path)))[3:9]
        for src, dest in zip(path, path[1:], strict=False):
            graph.add_edge(pydot.Edge(src, dest, color=color))

    return web.Response(
        body=graph.create_svg(),
        content_type="image/svg+xml",
    )


async def harden_headers(request, response):
    """Do not name the software versions, and stop browsers from guessing file types."""
    response.headers.pop("Server", None)
    response.headers["X-Content-Type-Options"] = "nosniff"


def create_app():
    app = web.Application()
    app.on_response_prepare.append(harden_headers)
    app.router.add_static("/static/", pathlib.Path(__file__).parent / "static")
    app.add_routes(api.routes)  # Add API routes
    app.add_routes(routes)  # Add main web routes
    return app


async def run_server():
    """Start the aiohttp web server after migrations are complete."""
    # Wait for database migrations to complete before starting web server
    logger.info("Checking database schema status...")
    database_url = CONFIG["database"]["connection_string"]

    # Wait for migrations to complete (writer app responsibility)
    await migrations.wait_for_migrations(database.engine, database_url)

    logger.info("Database schema verified - starting web server")

    app = create_app()

    # Check if access logging should be disabled
    enable_access_log = CONFIG.get("logging", {}).get("access_log", "False").lower() == "true"
    access_log_handler = None if not enable_access_log else logging.getLogger("aiohttp.access")

    runner = web.AppRunner(app, access_log=access_log_handler)
    await runner.setup()
    if CONFIG["server"]["tls_cert"]:
        ssl_context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        ssl_context.load_cert_chain(CONFIG["server"]["tls_cert"])
        logger.info(f"TLS enabled with certificate: {CONFIG['server']['tls_cert']}")
    else:
        ssl_context = None
        logger.info("TLS disabled")
    if host := CONFIG["server"]["bind"]:
        port = CONFIG["server"]["port"]
        protocol = "https" if ssl_context else "http"
        site = web.TCPSite(runner, host, port, ssl_context=ssl_context)
        await site.start()
        api.STATS_TOTALS.start_refresh()
        # Display localhost instead of wildcard addresses for usability
        display_host = "localhost" if host in ("0.0.0.0", "*", "::") else host
        logger.info(f"Web server started at {protocol}://{display_host}:{port}")
    while True:
        await asyncio.sleep(3600)  # sleep forever
