import logging

from google.protobuf.message import DecodeError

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

logger = logging.getLogger(__name__)


def text_message(payload):
    return payload.decode("utf-8")


# The firmware keeps at most 8 hops in each direction (none of 66,709 real traceroutes in 17
# days of bay-area traffic had more). A longer route can only be forged, and one with
# thousands of hops makes every page that draws it slow, so treat it as undecodable.
MAX_ROUTE_HOPS = 8


def route_discovery(payload):
    route = RouteDiscovery.FromString(payload)
    if max(len(route.route), len(route.route_back)) > MAX_ROUTE_HOPS:
        return None
    return route


DECODE_MAP = {
    PortNum.POSITION_APP: Position.FromString,
    PortNum.NEIGHBORINFO_APP: NeighborInfo.FromString,
    PortNum.NODEINFO_APP: User.FromString,
    PortNum.TELEMETRY_APP: Telemetry.FromString,
    PortNum.TRACEROUTE_APP: route_discovery,
    PortNum.ROUTING_APP: Routing.FromString,
    PortNum.TEXT_MESSAGE_APP: text_message,
    PortNum.MAP_REPORT_APP: MapReport.FromString,
    PortNum.WAYPOINT_APP: Waypoint.FromString,
    PortNum.DETECTION_SENSOR_APP: text_message,
    PortNum.ALERT_APP: text_message,
    PortNum.PAXCOUNTER_APP: Paxcount.FromString,
    PortNum.NODE_STATUS_APP: StatusMessage.FromString,
    PortNum.MESH_BEACON_APP: MeshBeacon.FromString,
    PortNum.STORE_FORWARD_APP: StoreAndForward.FromString,
    PortNum.RANGE_TEST_APP: text_message,
}


def enum_name(enum_type, value):
    """Return the name of a protobuf enum value, or ``unknown(N)`` if it is not defined.

    These values come from packets on the mesh, so a newer firmware or a forged packet
    can carry a number the bundled protobufs do not know. ``Name()`` raises on those.
    """
    try:
        return enum_type.Name(value)
    except ValueError:
        return f"unknown({value})"


def decode_payload(portnum, payload):
    if portnum not in DECODE_MAP:
        return None
    try:
        payload = DECODE_MAP[portnum](payload)
    except (DecodeError, UnicodeDecodeError):
        # Never the payload itself: it can hold a direct message or a key.
        logger.warning("Could not decode a payload: port %d, %d bytes", portnum, len(payload))
        return None
    return payload


def decode(packet):
    if packet.payload is None:
        return None, None
    try:
        mesh_packet = MeshPacket.FromString(packet.payload)
    except DecodeError:
        return None, None

    payload = decode_payload(mesh_packet.decoded.portnum, mesh_packet.decoded.payload)
    if payload is None:
        return mesh_packet, None

    return mesh_packet, payload
