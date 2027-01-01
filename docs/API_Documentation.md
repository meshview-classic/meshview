# API Documentation

Base URL: `http(s)://<host>`

All endpoints return JSON. Timestamps are either ISO 8601 strings or `*_us` values in
microseconds since epoch.

## 1. Nodes API

### GET `/api/nodes`
Returns a list of nodes, with optional filtering.

Query Parameters
- `node_id` (optional, int): Exact node ID.
- `role` (optional, string): Node role.
- `channel` (optional, string): Channel name.
- `hw_model` (optional, string): Hardware model.
- `days_active` (optional, int): Nodes seen within the last N days.

Response Example
```json
{
  "nodes": [
    {
      "id": 42,
      "node_id": 1234,
      "long_name": "Alice",
      "short_name": "A",
      "hw_model": "T-Beam",
      "firmware": "1.2.3",
      "role": "client",
      "last_lat": 377749000,
      "last_long": -1224194000,
      "last_altitude": 125,
      "channel": "main",
      "last_seen_us": 1736370123456789,
      "battery_level": 87,
      "battery_us": 1736370000000000,
      "status": "Solar, 5 dBi at 12 m",
      "status_us": 1736360000000000
    }
  ]
}
```

`last_seen_us` is when Meshview last received any packet of the node, also one that it cannot decrypt.

`last_altitude` is the latest reported altitude in meters above sea level, or `null`
when unknown. It updates with valid node locations from position packets and map reports.
Position packets without altitude preserve the previous value. Map reports lack altitude
field presence, so zero values in map reports also preserve the previous value.
Existing nodes receive altitude as new reports arrive.

`battery_level` is the battery of the latest device telemetry in percent, over 100 on external power, or `null`
if there is none or it did not name the battery. `status` is the latest status message that the node sent to everyone, up to 200 characters,
or `null` if there is none or the latest is empty. It is text from a stranger: escape it. `battery_us` and
`status_us` are when Meshview received them. They stay as long as the node, also when the packet is deleted.

A mesh without nodes, or filters that match none, give an empty list. When the database cannot be
read, the answer has status 500:
```json
{
  "error": "Failed to fetch nodes"
}
```

---

## 2. Packets API

### GET `/api/packets`
Returns packets with optional filters.

Query Parameters
- `packet_id` (optional, int): Return exactly one packet (overrides other filters).
- `limit` (optional, int): Max packets to return, clamped 1-1000. Default: `50`.
- `since` (optional, int): Only packets imported after this microsecond timestamp.
- `portnum` (optional, int): Filter by port number.
- `contains` (optional, string): Payload substring filter. Without `portnum=1` it searches only the last 24 hours, because the search cannot use an index, and only public text messages, public telemetry (port 67) and the types whose content is always shown: ports 3, 4, 5, 70, 71 and 73. With `portnum=1` it searches the newest 20,000 public messages in the time range; direct messages are never found.
- `before` (optional, int): Only packets imported before this microsecond timestamp.
- `channel` (optional, string): Only packets of this channel, in capital or small letters.
- `preset` (optional, string): Only packets heard on this radio preset, such as `LongFast`. It also finds packets without a preset on the channel of exactly that name. `unknown` finds all packets without a preset.
- `from_node_id` (optional, int): Filter by sender node ID.
- `to_node_id` (optional, int): Filter by recipient node ID.
- `node_id` (optional, int): Legacy filter matching either from or to node ID.

A node ID that is not a number, or too large to be one, gives an empty list.

Response Example
```json
{
  "packets": [
    {
      "id": 123,
      "import_time_us": 1736370123456789,
      "channel": "main",
      "preset": "LongFast",
      "from_node_id": 5678,
      "to_node_id": 4294967295,
      "portnum": 1,
      "long_name": "Alice",
      "short_name": "ALIC",
      "payload": "Hello, all!",
      "payload_size": 11,
      "details": null,
      "automatic": false,
      "reaction": false,
      "gateways": 5,
      "to_long_name": "",
      "reply_id": 122
    }
  ],
  "latest_import_time": 1736370123456789
}
```

Notes
- `long_name` and `short_name` are the names of the sender. They are empty when the node is unknown,
  and `null` when it has not sent a name yet. Texts come from the sender, so escape them.
- `preset` is the radio preset that the packet was heard on, such as `LongFast`, or `null` when it is unknown.
- `payload` is text. It is `Did not decode` when the content is hidden, encrypted, not decoded or
  damaged, and `<redacted>` for a direct message.
- `payload_size` is the size of the content in bytes as it was sent, or of the encrypted content. It
  is also given when the content is not shown, and `null` when the stored packet cannot be read.
- `automatic` is `true` if the packet is marked as sent by a bot or script, and `false` if not. It
  is `null` when Meshview cannot read the packet: it is damaged, encrypted, or holds neither decoded
  nor encrypted content. The sender sets the mark, so it is no proof. Direct messages have it too.
  Meshtastic knows it since protobufs 2.8.3.
- `reaction` is `true` if the sender marked a public text message as a reaction to the one in `reply_id`, else `false`. Its
  `payload` is usually an emoji, but can be any text. It is always `false` for a direct message.
- `gateways` is how many gateways reported the packet. The sender's own is not counted, since it only says that the packet was
  sent. `0` does not mean that nobody received it: Meshview knows only gateways. It is `null` for map reports (port 73),
  which go to MQTT without radio. It can grow for some time after `import_time_us`.
- `reply_id` is the `id` of the message that this one answers. It is left out if there is none.
- `details` is `null` for ports 1, 3, 4, 5, 67, 70, 71 and 73, unless their content is damaged or it
  is a direct text message (port 1). For all other packets it is an object with `kind`, and the
  fields below. Texts come from the sender, so escape them.

| `kind` | Port | Other fields |
|---|---|---|
| `status` | 36 | `text` |
| `beacon` | 37 | `message`, `channel`, `key` (base64, empty if the offered channel has none), `region`, `preset`, `slot` |
| `store_forward` | 65 | `message` (such as `ROUTER_HEARTBEAT`), `period` in seconds, `saved` and `max` messages, `uptime` in seconds, `count` of history messages |
| `waypoint` | 8 | `name`, `description`, `latitude` and `longitude` in degrees, `expires` (seconds since 1970; `1` means that the sender deleted it) |
| `paxcounter` | 34 | `wifi`, `ble`, `uptime` in seconds |
| `text` | 10, 11, 66 | `text` |
| `redacted` | 1, 8, 10, 11, 36, 37, 66 | None. It was sent to one node instead of everyone. |
| `hidden` | 6, 12, 13 | None. Meshview never decodes these. |
| `encrypted` | 0 | None. Meshview has no key for it. |
| `undecoded` | All others | None. Meshview has no decoder for it. |
| `damaged` | Any | None. The content or the whole packet cannot be read. |

- Fields that a packet does not have are left out, also an unset region and a place that is not on
  Earth. A region, preset or message that Meshview does not know shows as `unknown(99)`, with its
  number.
- The text of a replayed Store & Forward message never shows: `payload` has `<hidden>` instead. The same goes for the
  free text in the host metrics of telemetry (`user_string`) that was sent to one node.
- For `portnum=1` (text messages), packets are filtered to remove sequence-only payloads.
- Packets without a time, which only very old databases have, are left out. `packet_id` still finds them.
- `latest_import_time` is returned when available for incremental polling (microseconds).
- `next_before` is only there for `portnum=1`, when older messages are stored. Use it as `before` for the next page. A page
  can be empty and still have it: sequence-only payloads are removed, and a search stops after 20,000 messages. Messages
  imported at the same time can be on two pages, so compare their `id`.
- `checked_until` is only there for `portnum=1`: the import time of the newest stored text message, also if it does not
  match. Use it as `since` to ask only for what came later.

---

## 3. Channels API

### GET `/api/channels`
Returns channels seen in a time period.

Query Parameters
- `period_type` (optional, string): `hour` or `day`. Default: `hour`.
- `length` (optional, int): Number of periods to look back. Default: `24`.
- `portnum` (optional, int): The channels of all stored packets of this type, whatever the period. Each entry of `presets`
  then has a `count` of packets. For `portnum=1`, only messages to everyone count, so a channel with nothing but direct
  messages is missing.

Response Example
```json
{
  "channels": ["LongFast", "Test"],
  "presets": [
    {"channel": "LongFast", "preset": "LongFast"},
    {"channel": "Test", "preset": "NarrowSlow"},
    {"channel": "Test", "preset": null}
  ]
}
```

Notes
- `presets` has one entry for each combination of channel and radio preset in the period, sorted by
  channel and then by preset. `preset` is `null` when it is unknown, and comes last.
- A channel is spelled as it was received, in both lists.

---

## 4. Stats API

### GET `/api/stats`
Returns packet statistics aggregated by time periods, with optional filtering.
The periods are in UTC.

Query Parameters
- `period_type` (optional, string): `hour` or `day`. Default: `hour`.
- `length` (optional, int): Number of periods to include. Default: `24`.
- `channel` (optional, string): Filter by channel (case-insensitive).
- `portnum` (optional, int): Filter by port number.
- `to_node` (optional, int): Filter by destination node ID.
- `from_node` (optional, int): Filter by source node ID.
- `node` (optional, int): If provided, return combined `sent` and `seen` totals for that node.

Response Example (series)
```json
{
  "period_type": "hour",
  "length": 24,
  "channel": "LongFast",
  "portnum": 1,
  "to_node": 12345678,
  "from_node": 87654321,
  "data": [
    { "period": "2025-08-08 14:00", "count": 10 },
    { "period": "2025-08-08 15:00", "count": 7 }
  ]
}
```

Response Example (`node` totals)
```json
{
  "node_id": 12345678,
  "period_type": "hour",
  "length": 24,
  "sent": 42,
  "seen": 58
}
```

---

### GET `/api/stats/count`
Returns total packet counts, optionally filtered.

Unfiltered totals are cached for 100 times as long as counting them took, at most five minutes
by default (`stats_cache_seconds` under `[server]`). A request after that waits up to one second
for the new totals. If counting takes longer or fails, it receives the previous totals, and the
count goes on in the background. If the initial count fails, the endpoint
returns HTTP 503 with a `Retry-After` header until another attempt is allowed.

Query Parameters
- `packet_id` (optional, int): Filter packet_seen by packet ID.
- `period_type` (optional, string): `hour` or `day`.
- `length` (optional, int): Number of periods to include.
- `channel` (optional, string): Filter by channel.
- `from_node` (optional, int): Filter by source node ID.
- `to_node` (optional, int): Filter by destination node ID.

Response Example
```json
{
  "total_packets": 12345,
  "total_seen": 67890
}
```

---

### GET `/api/stats/top`
Returns nodes sorted by packets seen, with pagination. Nodes with the same count are sorted by
node ID.

Query Parameters
- `period_type` (optional, string): `hour` or `day`. Default: `day`.
- `length` (optional, int): Number of periods to include. Default: `1`.
- `channel` (optional, string): Filter by channel.
- `limit` (optional, int): Max nodes to return. Default: `20`, max `100`.
- `offset` (optional, int): Pagination offset. Default: `0`.

Response Example
```json
{
  "total": 250,
  "limit": 20,
  "offset": 0,
  "nodes": [
    {
      "node_id": 1234,
      "long_name": "Alice",
      "short_name": "A",
      "channel": "main",
      "sent": 100,
      "seen": 240,
      "avg": 2.4
    }
  ]
}
```

---

### GET `/api/stats/ports`
Counts the packets of each type that a node sent or that were addressed to it, in each period
between neighboring times. A period includes its first time, not its last one. Ports without
packets are left out, and so are packets without a type.

Query Parameters
- `node_id` (required, int): Node ID.
- `times` (required): 2 to 32 rising times in microseconds since the epoch, separated by commas.

Wrong input gives status 400 with a JSON `error`.

Example: `/api/stats/ports?node_id=1234&times=1798156800000000,1798243200000000,1798329600000000`

Response Example
```json
{
  "node_id": 1234,
  "times": [1798156800000000, 1798243200000000, 1798329600000000],
  "ports": [
    { "portnum": 1, "counts": [0, 2] },
    { "portnum": 3, "counts": [4, 1] }
  ]
}
```

---

## 5. Edges API

### GET `/api/edges`
Returns network edges (connections between nodes) based on traceroutes and neighbor info.
Traceroute edges are collected over the last 12 hours. Neighbor edges are based on
port 71 packets.

A completed traceroute is observed as a response packet, whose `from`/`to` are reversed
with respect to the traced path, so edges are built as `to -> route[] -> from`. `route[]`
may contain `0xFFFFFFFF` placeholders for hops the mesh could not identify; the edges on
either side of such a placeholder are omitted, because the nodes around an unknown hop
are not neighbours.

Query Parameters
- `type` (optional, string): `traceroute` or `neighbor`. If omitted, returns both.
- `node_id` (optional, int): Filter edges to only those touching a node.

Response Example
```json
{
  "edges": [
    { "from": 12345678, "to": 87654321, "type": "traceroute" },
    { "from": 11111111, "to": 22222222, "type": "neighbor" }
  ]
}
```

---

## 6. Config API

### GET `/api/snapshots/daily`

Returns stored daily snapshots. For new snapshots, `packet_count` is the number of
packet records imported during `date` (00:00 UTC inclusive to the next midnight
exclusive). The scheduled capture records the previous complete UTC day. Repeated
observations of the same packet are not counted separately. `node_count` counts distinct
packet senders whose packets were imported or observed during that UTC day (including
observations of previously imported packets). `gateway_count` counts distinct MQTT
gateways with packet observations imported during that day. These are activity counts,
not database totals; recipients alone do not count as active nodes. Activity uses local
import timestamps, not device timestamps. Older snapshots retain their originally stored
counts and are not automatically converted. Counts depend on the packet and observation
history still retained at capture time.

### GET `/api/config`
Returns the site configuration that the pages use. The MQTT broker, cleanup schedule,
credentials and database connection string are not returned.

`site.map_channel_colors` contains channel color overrides from the optional
`[map_channel_colors]` INI section. Each entry is `channel = #RRGGBB`; invalid colors
are omitted. Channel matching on the map ignores case, spaces, hyphens, and underscores.
Unlisted channels use generated colors. For example:

```ini
[map_channel_colors]
LongFast = #4363d8
LocalChat = #18aa18
```

Restart the web server and reload the map after changing these settings. Omitting
the section uses generated colors for every channel.

Response Example
```json
{
  "site": {
    "domain": "example.com",
    "language": "en",
    "title": "Meshview",
    "message": "",
    "starting": "/chat",
    "nodes": "true",
    "chat": "true",
    "everything": "true",
    "graphs": "true",
    "stats": "true",
    "net": "true",
    "map": "true",
    "top": "true",
    "meshview_world": "false",
    "map_top_left_lat": 39.0,
    "map_top_left_lon": -123.0,
    "map_bottom_right_lat": 36.0,
    "map_bottom_right_lon": -121.0,
    "map_interval": 3,
    "firehose_interval": 3,
    "weekly_net_message": "Weekly Mesh check-in message.",
    "net_tag": "#BayMeshNet",
    "version": "3.0.0"
  }
}
```

---

## 7. Language API

### GET `/api/lang`
Returns translation strings.

Query Parameters
- `lang` (optional, string): Language code (e.g., `en`, `es`). Default from config or `en`.
- `section` (optional, string): Return only one section (e.g., `nodelist`, `firehose`).

Response Example
```json
{
  "title": "Meshview",
  "search_placeholder": "Search..."
}
```

---

## 8. Packets Seen API

### GET `/api/packets_seen/{packet_id}`
Returns packet_seen entries for a packet.

Path Parameters
- `packet_id` (required, int): Packet ID.

Query Parameters
- `relays` (optional): `1` adds `relay_candidates` to each report. Finding them takes several more
  queries, so ask only when you use them.

Response Example, with `?relays=1`
```json
{
  "seen": [
    {
      "packet_id": 123,
      "node_id": 456,
      "long_name": "Hill Top",
      "short_name": "HILL",
      "rx_time": "2025-07-22T12:45:00",
      "hop_limit": 6,
      "hop_start": 7,
      "relay_node": 164,
      "relay_candidates": [3221225636],
      "channel": "main",
      "preset": "LongFast",
      "rx_snr": 5.0,
      "rx_rssi": -90,
      "topic": "msh/region/#",
      "import_time_us": 1736370123456789
    }
  ]
}
```

Notes
- `long_name` and `short_name` are the names of the gateway, or `null` when they are unknown. They come from the gateway, so
  escape them.
- `preset` is the radio preset that this gateway heard the packet on, or `null` when it is unknown.
- `relay_node` is the last byte of the ID of the node that sent the packet to this gateway, or
  `null` when the report does not tell it. A node ID that ends in `00` is sent as 255.
- `relay_candidates` is there only with `relays=1`, otherwise the field is left out. It lists the
  IDs of the nodes that the byte can stand for: their ID ends in it, and the gateway has heard them
  with 0 hops, or they have heard the gateway with 0 hops. The sender and the gateway are left out.
  At most 10, by node ID. It is empty when none is found, when the gateway heard the sender
  directly, and for all but the latest 200 reports of a packet. Of the nodes whose ID ends the same
  way, only the 1,000 that Meshview has known longest are looked at.
- The candidates are worked out from one byte and can be wrong: the node that relayed the packet can
  be missing, and a listed node can be another one with the same byte.

---

### GET `/api/node/{node_id}/heard_directly_by`
Returns the gateways that received a node without a relay in between, each with its newest such report.

Path Parameters
- `node_id` (required, int): Node ID.

Response Example
```json
{
  "total": 1,
  "gateways": [
    {
      "node_id": 456,
      "long_name": "Hill Top",
      "short_name": "HILL",
      "rx_snr": 5.0,
      "rx_rssi": -90,
      "preset": "LongFast",
      "import_time_us": 1736370123456789
    }
  ]
}
```

Notes
- Looks at the latest 1,000 packets of the node, and at up to 10,000 direct reports of them.
- A report is direct if its `hop_start` is above 0 and its `hop_limit` is the same. The node's own gateway does not count, and
  neither does a report with an SNR and RSSI of 0, which no radio measured.
- The newest packet comes first, and for the same packet the best SNR. `import_time_us` is when the packet first arrived.
- `total` counts the gateways of those reports, and `gateways` lists up to 100 of them.
- `long_name` and `short_name` come from the gateway, so escape them. They, `rx_snr`, `rx_rssi` and `preset` are `null` when unknown.
- An empty list does not mean that nobody receives the node: Meshview knows only what gateways report.

---

### GET `/api/node/{node_id}/hears_directly`
Returns the nodes that a gateway received without a relay in between, each with its newest such report.

Path Parameters
- `node_id` (required, int): Node ID of the gateway.

Response Example
```json
{
  "total": 1,
  "nodes": [
    {
      "node_id": 123,
      "long_name": "Harbor Home",
      "short_name": "HOME",
      "rx_snr": 5.0,
      "rx_rssi": -90,
      "preset": "LongFast",
      "import_time_us": 1736370123456789
    }
  ]
}
```

Notes
- Looks at the latest 10,000 direct reports of the gateway. What counts as direct is the same as for `heard_directly_by`, and the
  gateway's own packets do not count.
- The newest report comes first. `import_time_us` is when it arrived.
- `total` counts the nodes of those reports, and `nodes` lists up to 100 of them.
- `long_name` and `short_name` come from the node, so escape them. They, `rx_snr`, `rx_rssi` and `preset` are `null` when unknown.
- The list is empty for a node that has reported nothing, such as one that is no gateway.

---

### GET `/api/node/{node_id}/telemetry`
Returns the device and environment metrics that a node sent, as numbers, for charts.

Path Parameters
- `node_id` (required, int): Node ID.

Response Example
```json
{
  "now_us": 1736370999000000,
  "cut": false,
  "device": [
    {
      "import_time_us": 1736370123456789,
      "battery_level": 87,
      "voltage": 4.02,
      "channel_utilization": 12.4,
      "air_util_tx": 1.8
    }
  ],
  "environment": [
    {
      "import_time_us": 1736370123456000,
      "temperature": 21.5,
      "relative_humidity": 40.1,
      "barometric_pressure": 1013.2
    }
  ]
}
```

Notes
- Reads the newest 5,000 telemetry packets of the node, of all kinds. `cut` is `true` if it has more. Both lists start with the newest.
- A field that the node did not send is left out, and so is one that is not a finite number. Nothing else is checked: a node can send any number.
- A `battery_level` above 100 means that the node has external power, and 0 that it was not measured.
- All times are the server's. `now_us` is when it answered.

---

## 9. Traceroute API

### GET `/api/traceroute/{packet_id}`
Returns traceroute details and derived paths for a packet.

Path Parameters
- `packet_id` (required, int): Packet ID.

A completed traceroute is observed as a response packet, whose `from`/`to` are reversed
with respect to the traced path. `initiator` and `target` resolve this: the forward path
runs `initiator -> forward_hops -> target` and the return path runs
`target -> reverse_hops -> initiator`, in both directions of travel. `forward_hops` and
`reverse_hops` contain only the intermediate hops, never the endpoints.

A gateway usually reports a response that is still travelling home, so `reverse_hops` is
often incomplete. `reverse_complete` says whether that observation had reached the
initiator; only then does the corresponding `winning_paths.reverse` entry end at the
initiator.

`winning_paths` is built from response observations, since a response proves the request
reached the target. `complete` on a `unique_forward_paths` entry says whether some
response reported that hop list, and so whether it is known to end at the target.

`snr_paths` holds every reported way with the signal of each hop, without repeats and in the order of
the reports. Reports of the same way are one entry, with the first known value of each hop. `path` includes the nodes at both ends. `snr` has one value for each node of `path`: the
SNR in dB at which that node received the packet from the one before it. It is `null` for the first
node, for a hop that did not report one, and for all hops if the values do not fit the route. Here
`complete` says whether the packet was seen arriving at the end of that way. A request has no
`reverse` ways. Node 4294967295 stands for a hop that did not add itself. A value of exactly 0 can
also mean that the hop was over MQTT.

`preset` is the radio preset of the packet, or `null` if it is not known.

Response Example
```json
{
  "packet": {
    "id": 123,
    "from": 222,
    "to": 111,
    "initiator": 111,
    "target": 222,
    "channel": "main",
    "preset": "LongFast"
  },
  "traceroute_packets": [
    {
      "index": 0,
      "gateway_node_id": 333,
      "done": true,
      "forward_hops": [444, 555],
      "reverse_hops": [555, 444],
      "reverse_complete": true
    }
  ],
  "unique_forward_paths": [
    { "path": [444, 555], "count": 2, "complete": true }
  ],
  "unique_reverse_paths": [
    [555, 444]
  ],
  "winning_paths": {
    "forward": [[111, 444, 555, 222]],
    "reverse": [[222, 555, 444, 111]]
  },
  "snr_paths": {
    "forward": [
      { "path": [111, 444, 555, 222], "snr": [null, 6.25, null, -3.5], "complete": true }
    ],
    "reverse": [
      { "path": [222, 555, 444, 111], "snr": [null, 8, -12.5, 5.75], "complete": true }
    ]
  }
}
```

---

## 10. Health API

### GET `/health`
Returns service health and database status. Server file paths are not reported: a
backup is named by its file name only. Unreadable status files and failed cleanups or
backups only report that they failed; the details go to the server logs.

`backup.warning` is `true` if the last backup failed, if the last good one is more than 2 days old, or if there was
none in the first 2 days. It is always `false` if backups are off, and for PostgreSQL. `backup.last_good_at` is the time of
the last good backup, or `null` if none is known. A failed backup does not change the `status` of Meshview or the status code.
`last_run` is missing before the first backup.

Response Example
```json
{
  "status": "healthy",
  "timestamp": "2025-07-22T12:45:00+00:00",
  "version": "3.0.3",
  "git_revision": "abc1234",
  "cleanup": {
    "enabled": true,
    "days_to_keep": 14,
    "scheduled_time": "02:00",
    "vacuum": false,
    "status": "ok",
    "last_run": {
      "status": "ok",
      "started_at": "2026-06-04T09:00:00+00:00",
      "completed_at": "2026-06-04T09:00:03+00:00",
      "cutoff_at": "2026-05-21T09:00:00+00:00",
      "days_to_keep": 14,
      "vacuum_requested": false,
      "vacuum_completed": false,
      "rows_deleted": {
        "packet": 1200,
        "packet_seen": 3400,
        "traceroute": 42,
        "node": 3
      },
      "error": null
    }
  },
  "backup": {
    "enabled": true,
    "scheduled_time": "02:00",
    "status": "ok",
    "warning": false,
    "last_good_at": "2026-06-04T09:00:02+00:00",
    "last_run": {
      "status": "ok",
      "started_at": "2026-06-04T09:00:00+00:00",
      "completed_at": "2026-06-04T09:00:02+00:00",
      "backup_file": "packets_backup_20260604_090000.db.gz",
      "original_size_bytes": 12939444,
      "compressed_size_bytes": 4211560,
      "compression_percent": 67.5,
      "error": null
    }
  },
  "database": "connected",
  "database_size": "12.34 MB",
  "database_size_bytes": 12939444
}
```

---

## 11. Version API

### GET `/version`
Returns version metadata. `version` starts with `classic` to identify Meshview Classic;
`/health` and `/api/config` return the number alone. The revision is `unknown` when it cannot
be determined.

Response Example
```json
{
  "version": "classic 1.2.1",
  "release_date": "2026-12-29",
  "git_revision": "6bf80672fe30df6ffca74331c23815d920bd1d1b",
  "git_revision_short": "6bf8067"
}
```
