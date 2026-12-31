"""Assemble node paths from Meshtastic RouteDiscovery payloads.

A traceroute response carries the endpoints reversed with respect to the path
being traced: `to` is the node that started the traceroute and `from` is the node
that answered. Only the response direction is affected, so both orientations are
handled here rather than at each call site.
"""

# Firmware inserts this into route[] as a placeholder for a hop it could not identify.
NODENUM_BROADCAST = 0xFFFFFFFF


def return_is_complete(route):
    """True when the response was seen after it reached the node that started it.

    Relays append both their ID and their SNR, but the final recipient appends only its
    SNR, so one spare SNR entry means the return trip finished. Gateways usually report
    a response that is still in flight, where the remaining hops are not known yet.
    """
    return len(route.snr_back) == len(route.route_back) + 1


def forward_path(from_node_id, to_node_id, hops, done, gateway_node_id=None):
    """Path towards the traced node, starting at the node that began the traceroute."""
    if done:
        return [node for node in (to_node_id, *hops, from_node_id) if node is not None]

    path = [node for node in (from_node_id, *hops) if node is not None]
    # Some nodes add themselves to the route before uplinking.
    if gateway_node_id is not None and (not path or path[-1] != gateway_node_id):
        path.append(gateway_node_id)
    return path


def return_path(from_node_id, to_node_id, hops, complete):
    """Path back from the traced node, starting at the node that answered."""
    path = [node for node in (from_node_id, *hops) if node is not None]
    if complete and to_node_id is not None:
        path.append(to_node_id)
    return path


def edges(path):
    """Consecutive pairs of a path, skipping links that run through an unknown hop."""
    for a, b in zip(path, path[1:], strict=False):
        if NODENUM_BROADCAST in (a, b):
            continue
        yield a, b


def endpoints(from_node_id, to_node_id, done):
    """The (initiator, target) of the traceroute, regardless of packet direction."""
    if done:
        return to_node_id, from_node_id
    return from_node_id, to_node_id


def _in_db(value):
    """An SNR in dB. The firmware sends quarters of a dB as int8, and -128 for unknown."""
    return value / 4 if -127 <= value <= 127 else None


def way(start, end, hops, snr, gateway_node_id, reached=False):
    """One reported direction of a traceroute, with the SNR at which each node received it.

    Every node that receives the packet adds its SNR, and all but the last one add their ID too. So a
    way that arrived has one value more than hops. One still on its way has as many, and ends at the
    gateway that reported it. Anything else cannot be matched, and an SNR at the wrong hop is worse
    than none. `reached` says that the packet itself proves the arrival, as an answer does.
    """
    if start is None or end is None:
        return None
    fits = len(snr) == len(hops) + 1
    complete = fits or reached
    path = [start, *hops, end] if complete else [start, *hops]
    if len(path) < 2:
        return None
    if not complete:
        fits = len(snr) == len(hops) and hops[-1] == gateway_node_id
    values = [_in_db(value) for value in snr] if fits else [None] * (len(path) - 1)
    return {"path": path, "snr": [None, *values], "complete": complete}


def snr_paths(from_node_id, to_node_id, reports):
    """All ways that gateways reported of one packet, without repeats, in the order of the reports.

    `reports` are (route, done, gateway_node_id). A question has no way back yet.
    """
    forward, reverse = {}, {}

    def add(ways, found):
        if found is None:
            return
        known = ways.setdefault(tuple(found["path"]), found)
        known["complete"] = known["complete"] or found["complete"]
        known["snr"] = [
            new if old is None else old for old, new in zip(known["snr"], found["snr"], strict=True)
        ]

    for route, done, gateway in reports:
        start, end = endpoints(from_node_id, to_node_id, done)
        add(forward, way(start, end, route.route, route.snr_towards, gateway, reached=bool(done)))
        if done:
            add(reverse, way(end, start, route.route_back, route.snr_back, gateway))
    return {"forward": list(forward.values()), "reverse": list(reverse.values())}
