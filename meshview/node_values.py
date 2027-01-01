"""The latest battery and status message of a node, kept in its row for the list of nodes.

The rules are those of the page of a node, where the browser reads the packets itself
(`readValues` in node.html).
"""

import math
import unicodedata

from meshtastic.protobuf.mesh_pb2 import MeshPacket
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshview.decode_payload import decode_payload

EVERYONE = 0xFFFFFFFF
# The firmware sends up to 79 bytes. More comes from other software.
MAX_STATUS = 200
# Signs that look like nothing, though Unicode calls them letters or symbols. As in ui.js.
BLANK = "\u2800\u115f\u1160\u3164\uffa0"


def changed_values(mesh_packet: MeshPacket, now_us: int) -> dict:
    """The columns of the sender that a new packet changes, with their values."""
    data = mesh_packet.decoded
    if data.portnum == PortNum.TELEMETRY_APP:
        telemetry = decode_payload(data.portnum, data.payload)
        if telemetry is not None and telemetry.WhichOneof("variant") == "device_metrics":
            return _battery(telemetry.device_metrics, now_us)
    # A direct one is private.
    elif data.portnum == PortNum.NODE_STATUS_APP and mesh_packet.to == EVERYONE:
        message = decode_payload(data.portnum, data.payload)
        if message is not None:
            return _status(message.status, now_us)
    return {}


def _battery(metrics, now_us):
    if 0 < metrics.battery_level < 2**31:
        return {"battery_level": metrics.battery_level, "battery_us": now_us}
    usable = (
        (metrics.voltage > 0 and math.isfinite(metrics.voltage))
        or 0 < metrics.uptime_seconds < 2**31
        or any(
            metrics.HasField(load) and math.isfinite(getattr(metrics, load))
            for load in ("channel_utilization", "air_util_tx")
        )
    )
    # The page of a node shows this packet, without a battery.
    return {"battery_level": None, "battery_us": None} if usable else {}


def _status(text, now_us):
    # PostgreSQL refuses zero bytes.
    text = text.replace("\0", "")[:MAX_STATUS]
    if all(
        char.isspace() or char in BLANK or unicodedata.category(char) in ("Cc", "Cf")
        for char in text
    ):
        return {"status": None, "status_us": None}
    return {"status": text, "status_us": now_us}
