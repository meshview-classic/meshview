"""What the API says about a packet beyond its payload, and what it keeps private.

Everything here comes from strangers on the mesh. Each object is built field by field, so that a
field added by a later protobuf update does not show by itself.
"""

import base64

from google.protobuf import text_format

from meshtastic.protobuf.config_pb2 import Config
from meshtastic.protobuf.mesh_pb2 import MeshPacket
from meshtastic.protobuf.portnums_pb2 import PortNum
from meshtastic.protobuf.storeforward_pb2 import StoreAndForward
from meshtastic.protobuf.telemetry_pb2 import Telemetry
from meshview.decode_payload import DECODE_MAP, enum_name

# Never decoded: they control nodes and hold keys.
HIDDEN_PORTS = (PortNum.ADMIN_APP, PortNum.KEY_VERIFICATION_APP, PortNum.REMOTE_SHELL_APP)

# These hold what someone wrote, so they show only when sent to everyone.
DIRECT_IS_PRIVATE = (
    PortNum.TEXT_MESSAGE_APP,
    PortNum.WAYPOINT_APP,
    PortNum.DETECTION_SENSOR_APP,
    PortNum.ALERT_APP,
    PortNum.NODE_STATUS_APP,
    PortNum.MESH_BEACON_APP,
    PortNum.RANGE_TEST_APP,
)


def _text(text):
    return {"kind": "text", "text": text}


def _status(status):
    return {"kind": "status", "text": status.status}


def _beacon(beacon):
    details = {"kind": "beacon"}
    if beacon.message:
        details["message"] = beacon.message
    if beacon.HasField("offer_channel"):
        details["channel"] = beacon.offer_channel.name
        # Public like the rest: the firmware calls a beacon an open invitation.
        details["key"] = base64.b64encode(beacon.offer_channel.psk).decode()
    if beacon.offer_region != Config.LoRaConfig.UNSET:
        details["region"] = enum_name(Config.LoRaConfig.RegionCode, beacon.offer_region)
    if beacon.HasField("offer_preset"):
        details["preset"] = enum_name(Config.LoRaConfig.ModemPreset, beacon.offer_preset)
    if beacon.HasField("offer_frequency_slot"):
        details["slot"] = beacon.offer_frequency_slot
    return details


def _store_forward(message):
    details = {
        "kind": "store_forward",
        "message": enum_name(StoreAndForward.RequestResponse, message.rr),
    }
    if message.HasField("heartbeat"):
        details["period"] = message.heartbeat.period
    if message.HasField("stats"):
        details["saved"] = message.stats.messages_saved
        details["max"] = message.stats.messages_max
        details["uptime"] = message.stats.up_time
    if message.HasField("history"):
        details["count"] = message.history.history_messages
    return details


def _store_forward_payload(message):
    """The fields as text, without the message that is replayed to one node."""
    shown = StoreAndForward(rr=message.rr, original_id=message.original_id)
    variant = message.WhichOneof("variant")
    if variant == "text":
        shown.text = b"<hidden>"
    elif variant in ("heartbeat", "stats", "history"):
        getattr(shown, variant).CopyFrom(getattr(message, variant))
    return text_format.MessageToString(shown)


def _direct_telemetry_payload(telemetry):
    """The fields as text, without the one that the sender can write what they like in."""
    if not telemetry.host_metrics.user_string:
        return None
    shown = Telemetry()
    shown.CopyFrom(telemetry)
    shown.host_metrics.user_string = "<hidden>"
    return text_format.MessageToString(shown)


def _waypoint(waypoint):
    details = {"kind": "waypoint"}
    if waypoint.name:
        details["name"] = waypoint.name
    if waypoint.description:
        details["description"] = waypoint.description
    if waypoint.HasField("latitude_i") and waypoint.HasField("longitude_i"):
        latitude, longitude = waypoint.latitude_i / 1e7, waypoint.longitude_i / 1e7
        if abs(latitude) <= 90 and abs(longitude) <= 180:
            details["latitude"] = latitude
            details["longitude"] = longitude
    if waypoint.expire:
        details["expires"] = waypoint.expire
    return details


def _paxcounter(count):
    return {"kind": "paxcounter", "wifi": count.wifi, "ble": count.ble, "uptime": count.uptime}


DETAILS = {
    PortNum.WAYPOINT_APP: _waypoint,
    PortNum.DETECTION_SENSOR_APP: _text,
    PortNum.ALERT_APP: _text,
    PortNum.PAXCOUNTER_APP: _paxcounter,
    PortNum.NODE_STATUS_APP: _status,
    PortNum.MESH_BEACON_APP: _beacon,
    PortNum.STORE_FORWARD_APP: _store_forward,
    PortNum.RANGE_TEST_APP: _text,
}


def describe(
    mesh_packet: MeshPacket | None, payload, broadcast: bool
) -> tuple[dict | None, str | None]:
    """Return ``details`` for the API, and the text to show as payload.

    ``mesh_packet`` and ``payload`` come from ``decode_payload.decode``. The details are None for
    the types that show only as payload. The text is None to show the payload as it is.
    """
    if mesh_packet is None:
        return {"kind": "damaged"}, None
    if mesh_packet.WhichOneof("payload_variant") == "encrypted":
        return {"kind": "encrypted"}, None

    portnum = mesh_packet.decoded.portnum
    if portnum in HIDDEN_PORTS:
        return {"kind": "hidden"}, None
    # Before looking at the payload: a damaged one can still hold readable text.
    if portnum in DIRECT_IS_PRIVATE and not broadcast:
        return {"kind": "redacted"}, "<redacted>"
    if portnum not in DECODE_MAP:
        return {"kind": "undecoded"}, None
    if payload is None:
        return {"kind": "damaged"}, None
    if portnum == PortNum.TELEMETRY_APP and not broadcast:
        return None, _direct_telemetry_payload(payload)
    if portnum not in DETAILS:
        return None, None

    text = _store_forward_payload(payload) if portnum == PortNum.STORE_FORWARD_APP else None
    return DETAILS[portnum](payload), text
