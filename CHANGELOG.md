# Changelog

## Unreleased

### What you will notice
- Live Map shows how rough a position is. Most radios round it on purpose, often to 700 m or 3 km. A click on such a node draws a circle around it, and the pop-up says "within 2.9 km". Dots now stand exactly on the position that the node sent. Before, they were moved by up to 15 m.
- Nodes at the same spot share one dot with their number on Live Map, and a click lists them. Before, they covered each other, and only the top one could be clicked. The dot is gray if they are on different channels, and the number counts only what the filters show.
- Live Map has a search for nodes, by name, short name or ID. Searching again shows the next one that fits. The address names the chosen node, so a link such as `/map?node_id=1234567890` opens it, and "Share This View" includes it.
- The pop-ups of Live Map no longer hide under the legend and the other boxes, where there is room.
- Chat reaches back to the oldest stored message: "Show older messages" below the list adds 100 at a time. Before, it showed the newest 100 of all channels only, so a quiet channel could look empty.
- Chat has a tab for each radio preset, with a button for each of its channels, instead of the drop-down. Nodes on different presets cannot hear each other, so "Test" on two presets is two conversations. All channels with stored public messages are there, not only those of the last 24 hours. Old links keep working, and `/chat?preset=NarrowSlow` is new. Messages without a known preset are under "All Presets", and those on a channel named after a preset also under that preset.
- Chat shows reactions as badges below their message, such as "👍 2", instead of a row for each. A click shows who sent them and when. A reaction whose message is not on the page stays a row, and so does every reaction in a search.
- Replies on Chat quote the message they answer as long as it is stored. Before, an older one showed only as a number.
- Chat, Weekly Net, See Everything and the packet list of a node show how many gateways received a packet, with a badge such as "📡 5 gateways" or "📡 5". A click lists them with hops and signal. The sender's own gateway does not count, because it only says that the packet was sent. A 0 means that no other gateway reported it, not that nobody received it: Meshview knows nothing of nodes without MQTT.
- "Seen By" on the page of a packet counts each gateway once and leaves out the sender's own, which has a note in the list now. Before, it counted every report.
- Chat has a search for public messages, in the chosen channel. Direct messages are never found.
- Roles carry the names of the Meshtastic apps, such as "Router Late" instead of `ROUTER_LATE`: on Nodes, the page of a node and its map, Live Map, Mesh Graphs, the role charts of Stats, the kiosk and the traceroute pictures at `/graph/traceroute/{packet_id}`. CSV files, links and the API keep the values as before.
- Every packet of a node now counts for when it was last heard. Before, only positions, node infos and map reports did, so nodes that sent telemetry, texts or traceroutes looked silent, were missing from Nodes and Live Map, and could be deleted by the daily cleanup. A node gets the right time with its next packet after the update.
- Nodes opens with the last heard node on top. Before, it opened by short name. Links that name an order keep it, and the CSV file has the order of the list, as before. A click on "Last heard" after sorting by another column shows the newest first.
- Nodes can be sorted on phones, with "Sort by" and an arrow above the list.
- Nodes says how many of the listed nodes are online, and "Hide offline nodes" hides the others. Online means heard in the last 2 hours, as in the apps. A link such as `/nodelist?online=1` opens the list that way. Nodes, Live Map and the page of a node show their "Last heard" in green with a dot.
- Nodes shows the battery of each node, or "Powered" on external power, and its status message below the name. Point at them to see when they came. An old value stays until newer telemetry or a newer status replaces or removes it. Only a status that was sent to everyone shows.
- Nodes shows when each node was first heard. Sort by it to find new nodes. A node that the daily cleanup deleted counts as new when it returns.
- Nodes can be sorted by battery and "First heard", also on phones. Nodes without a value stay at the end. The CSV file has three new columns after the old ones: battery, status and "First heard".
- The page of a node shows its latest battery, voltage, uptime and channel load as text, with their age. Before, they were only in the charts, which are closed on phones. A node on external power says "Powered". Values that a node does not send are left out, and old ones stay with their age. "Channel Utilization" and "Air Util Tx" are explained on hover or tap.
- The page of a node shows "Heard directly by": the gateways that received it without a relay in between, each with the signal and time of its newest report. It looks at the latest 1,000 packets of the node, and the node's own gateway does not count. An empty list does not mean that nobody hears the node, because Meshview knows only what gateways report.
- The page of a gateway shows "Hears directly": the nodes that it received without a relay in between, each with the signal and time of its newest report. It looks at the latest 10,000 direct reports of the gateway.
- The map on the page of a node draws a circle around a rounded position, as Live Map does, and its pop-ups say "within 2.9 km".
- All maps work alike now. The pop-ups say the same about a node, in the same order, and then what only that page knows, such as hops or reliability. Each small map has a legend, and every map has the same background, scale and credit.
- The maps of a node, a packet and Reliability show the short names of the nodes. A name that would cover another one or a dot shows only after zooming in. Nodes at the same spot share a dot and a pop-up.
- Live Map has one box for the filters and the legend, which now says what the colors and sizes of the dots mean. On phones and in low windows it is closed at first, so more of the map shows.
- Live Map shows nodes that never named their channel, and has the box "N/A" for them. Before, they were missing, whatever the filters said.
- The charts "Battery & Voltage", "Air & Channel Utilization" and "Environment Metrics" on the page of a node have times to scale. Where readings are missing, the line stops, also after the last reading. A gap means only that Meshview has no reading. As in the Android app, a gap is more than 3 times the usual spacing, and more than 5 minutes.
- They show the last 7 days, and a drop-down offers 24 hours and all that is stored. Before, they showed the newest 50 telemetry packets, often less than a day. The address keeps the choice as `charts_days`. The CSV files have the same columns, the chosen time, and rows only for readings of that chart.
- The chart "Neighbors" has the same times, gaps and choice of time. A neighbor that is missing from a report has a gap in its line.
- "Environment Metrics" shows only the air's temperature. Before, the temperature of the soil could take its place.
- "Air & Channel Utilization" shows only what a node reports in its device metrics, as the values at the top of its page do. Before, its local statistics counted too.
- The voltage in the "Battery & Voltage" chart is only the node's own. Before, voltages of its power and environment sensors were mixed into the line and the CSV file. A node that sends only those no longer has this chart.
- "Last Seen", and "Last Update" on the page of a node, are now "Last heard", as in the apps. "First Update" there is "First heard". The CSV file of Nodes has the new word as its column heading. Its values did not change.
- The page of a traceroute lists its hops with the SNR at which each node received the packet, and the rating of the Android app. "Outgoing route" is the way to the traced node, "Return route" the way of the answer. If an answer was seen arriving, its route comes first and the others are on click. If not, all routes that gateways saw are there. "SNR unknown" means that a hop did not report one, or that the values do not fit the route.
- The picture on the page of a traceroute has the SNR on its arrows, in dB, except on phones, where its legend now stands below it. An unknown hop is "?" instead of 4294967295, and two of them are two nodes. A request that its target reported now ends there.
- "Seen By" on the page of a packet rates the SNR of each report as the Android app does: Good, Fair, Bad or None, by the radio preset. The pop-ups of its map show the word too. Reports without a known preset, such as those of older packets, or without a measurement keep the number alone.
- The number beside a packet type, such as (67), is a lighter gray, because it was hard to read.
- If the address of a PostgreSQL database in `config.ini` cannot be read, Meshview stops with one line that says what to do. Before, its log could show a part of the password.
- The new setting `backups_to_keep` says how many daily backups to keep. **The update deletes no backups:** without this line in your `config.ini`, Meshview keeps all of them, as before, and they fill the disk over time. To change that, add `backups_to_keep = 14` under `[cleanup]` and restart. The next backup that works then deletes all but the newest 14, also those from before the update. [Backups made by hand](README-Docker.md#how-many-backups-are-kept) do not count and stay. New installations keep 14.
- The log warns when the daily backup does not work: after each failed one, and at the start if the last one failed or the last good one is more than 2 days old. It says when the last good backup was. Before, only the reason of the failure was there.
- The daily backup checks its copy of the database. If the copy is damaged, the backup counts as failed. Before, a damaged database was backed up as if all was well.
- The legends of `/heatmap` and `/kiosk` no longer cover the credit of the map, and `/kiosk` names OpenStreetMap. The boxes to tick in the layer list of Live Map are white like the list.
- `/kiosk` no longer stops when a node has no channel. Before, its filters and the blinking of its dots did not work then. Channels with similar names, such as "Test" and "TEST", have a box each. A channel that you hide stays hidden, also if no node was on it for a while.
- `/kiosk` gives channels the colors of Live Map, also those of `[map_channel_colors]`. Hiding a channel takes its dots away, without leaving rings that can be clicked. `/kiosk` and `/heatmap` say when the nodes cannot be loaded, and `/kiosk` works without the config.
- Live Map no longer draws links to nodes that the filters hide.
- The map on the page of a node stays where you moved it. Before, it jumped back when you returned to the window. Its neighbor links are blue, as on Live Map.
- The map of a packet draws a circle around a rounded position of the sender. If no position is known, a line of text stands there instead of a map of the world. The map now names OpenStreetMap.
- Reliability shows gateways that heard less than half of the packets on its map and in its bands, as "Below 50%". Before, they were only in the list.
- Mesh Graphs has another color for the role Client Base, which had the one of neighbor links.
- Nodes on phones: the arrow beside "Sort by" tells screen readers which way the list is sorted, and very long words wrap on the cards. "Loading nodes..." stays until the nodes are there, also if a filter changes meanwhile.
- In the picture on the page of a traceroute, a link that there and back use in the same direction has two arrows. Before, one covered the other and its number.
- With `backups_to_keep`, the log names a backup that Meshview cannot read. Such a file stays and does not count.
- Packet types and hop numbers on light colors, such as yellow and orange, have black text. White was hard to read there.
- Packet lists say "deleted" or "expired" beside such a waypoint, "No counts" for a Paxcounter packet without any, and "1 byte" instead of "1 bytes".

### API
- `/api/nodes` has the new fields `battery_level`, `battery_us`, `status` and `status_us`: the latest battery and public status message of each node, and when they came.
- `/health` has two new fields in `backup`: `warning`, which is `true` if the daily backup does not work, and `last_good_at`, the time of the last good one.
- `/api/packets` has the new filters `channel`, `preset` and `before`. With `portnum=1`, the new fields `next_before` and `checked_until` say how to get older and newer messages.
- `/api/packets` has the new field `reaction`: `true` if the sender marked a public text message as a reaction to another one. `reply_id` is now also there with `packet_id=`.
- `/api/packets` has the new field `gateways`: how many gateways reported the packet, without the sender's own. It is `null` for map reports.
- `/api/packets_seen/{packet_id}` has the new fields `long_name` and `short_name`: the names of the gateway.
- The new `/api/node/{node_id}/heard_directly_by` lists the gateways that received a node without a relay, each with the signal and time of its newest report.
- The new `/api/node/{node_id}/hears_directly` lists the nodes that a gateway received without a relay, in the same way.
- The new `/api/node/{node_id}/telemetry` gives the battery, voltage, channel load, temperature, humidity and pressure that a node sent, as numbers with their time.
- `/api/traceroute/{packet_id}` has the new fields `snr_paths`, every reported way with the SNR of each hop in dB, and `preset` in `packet`.
- `/api/channels` has the new parameter `portnum`: the channels of all stored packets of that type, with their number.
- On PostgreSQL, a text filter with a zero byte (`%00`) no longer gives an error 500 in `/api/nodes`, `/api/stats`, `/api/stats/count` and `/api/stats/top`. It finds nothing, as on SQLite.
- `/api/packets` and `/api/edges` leave out packets without a time, which only very old databases have. On PostgreSQL, they came before the newest ones. `packet_id=` still finds them.
- `/health` no longer gives an error 500 if `backup_file` in the status file is not text. It is `null` then.
- The free text in telemetry (`user_string` of the host metrics) no longer shows if it was sent to one node only: `/api/packets` says `<hidden>`. The numbers stay. `contains` searches only telemetry that was sent to everyone.
- `/api/stats/count` answers an unknown `period_type` with status 400 instead of 500.

### Upgrading from 1.2.0 or 1.2.1
The database changes: nodes get columns for their latest battery and status message. They are empty at first
and fill as the nodes send both again. Make a backup first.

#### Going back to 1.2.0 or 1.2.1
They do not start with the changed database: the log says "Can't locate revision". Stop Meshview and undo the change
first. This keeps all packets and nodes, and removes only the new columns.
For 1.1.0, use the same steps with `44612e74a798` instead of `c5e8a1f3d720`, and `v1.1.0` instead of `v1.2.1`.

- **Docker:** run this with your container name and the image of the version you leave, then start a container with the
  older image and the same volumes.

  ```bash
  docker run --rm --volumes-from meshview --entrypoint /opt/venv/bin/alembic ghcr.io/meshview-classic/meshview:latest downgrade c5e8a1f3d720
  ```

  If your container starts with another `--config` path, add `-e MESHVIEW_CONFIG=PATH` with that path after `--rm`.
  If it reaches PostgreSQL by a container name, add `--network NAME` there too, with the name of the network they share.

- **Manual installation:** run these in your Meshview folder, then start Meshview. If your configuration is not
  `config.ini` in that folder, put `MESHVIEW_CONFIG=PATH` before the first command.

  ```bash
  ./env/bin/alembic downgrade c5e8a1f3d720
  ```

  ```bash
  git checkout v1.2.1
  ```

## Meshview Classic 1.2.1 (December 29, 2026)

This release makes the daily backup complete: before, it could miss the newest data. Short names now look as in the
official Android app, and packets that a bot marked as automatic show a robot sign. The database does not change.

### Upgrading to Meshview Classic 1.2.1

**Manual installations must run `./env/bin/pip install -r requirements.txt` after `git pull`, in the Meshview
folder.** From another folder it fails. The Meshtastic protobufs, which Meshview decodes packets with, are no longer
part of the repository, so `git pull` alone removes them. Without this command, Meshview stops at the start and names it.

**Docker users with daily backups must copy them out before they update.** The default `backup_dir` was `./backups`,
a folder inside the container, and updating removes the container with all backups in it. If your `config.ini` has
this value, run this first, with your container name:

```bash
docker cp meshview:/app/backups .
```

Then set `backup_dir = /var/lib/meshview/backups` in your `config.ini`, so that new backups are kept. Look at `backup` in
`/health` too. If its status is `error`, the last backup failed. With the old folder, all of them can have failed, with
"Permission denied" in the log. If Docker does not find the folder, there are no backups in it.

From 1.1.0 or older, also read [Upgrading to Meshview Classic 1.2.0](#upgrading-to-meshview-classic-120). From Meshview
3.0.9.1, follow [Upgrading to Meshview Classic 1.0.0](#upgrading-to-meshview-classic-100). Those steps install the latest release.

### What you will notice
- Packets that their sender marked as automatic, such as those of bots and scripts, show a robot sign (🤖): on Chat and Weekly Net after the sender, on See Everything and the page of a node beside the packet type, and on the page of the packet with the words "Marked as automatic by the sender". The sender's app sets this mark, so it is no proof, and a bot can leave it out. Meshtastic has it since protobufs 2.8.3. Stored packets show it too.
- Short names look as in the official Android app: a label in the color of the node, which comes from its ID. This is on Nodes, Top Traffic Nodes, the page of a node, the info box of Mesh Graphs, and the pop-ups of nodes on the maps. Chat and Weekly Net now show the short name too, before the sender's name. Very long short names are cut with "...".
- Direct text messages show as "Direct message (hidden)", in the site's language, on all pages, like the other types of direct messages. Before, they showed as `<redacted>`. The CSV file of a node's packets keeps `<redacted>`.
- A public text that cannot be read shows as "Damaged content" on Chat and the Live Map too. The Live Map shows compressed texts as "Not decoded", with their size, like the other pages.
- The daily backup now contains the newest data. Before, it copied only `packets.db` and missed what SQLite still had in `packets.db-wal`, so **backups made by earlier versions can be incomplete**.
- Meshview receives packets during the backup, and a failed backup leaves no half file. A backup needs free space for one uncompressed copy of the database while it runs. If there is too little, it does not start, and the log says so.
- The Docker guide explains how to [make a backup by hand](README-Docker.md#making-a-backup-by-hand) and how to [restore one](README-Docker.md#restoring-a-backup), also for manual installations.
- New Docker configurations keep the backups in `/var/lib/meshview/backups`, next to the database.
- A PostgreSQL password with an encoded character works, such as `%40` for `@`. Before, Meshview did not start with it. `%%40` means the same.

### API
- `/api/packets` has the new field `automatic`: `true` if the sender marked the packet as automatic, `false` if not, and `null` if Meshview cannot read the packet.
- `/api/packets` has the new field `short_name`: the short name of the sender, like `long_name`.
- `details` of a direct text message in `/api/packets` is now `{"kind": "redacted"}` instead of `null`. `payload` stays `<redacted>`. If you have a tool that reads `details`, check that it expects this.
- A direct text that cannot be read gets the same, instead of `Did not decode` and the kind `damaged`.

### Commands and installation
- `alembic` stops with a message when it cannot find the address of the database. Before, it created an empty `packets.db` and worked on that, always so in Docker. `create_migration.py` stops too, and no longer prints the address, which can hold a password.
- If the address cannot be read, for example because of an `@` or `:` in the password, both say so without showing any of it.
- The new environment variable `MESHVIEW_CONFIG` names the configuration file for Meshview and `alembic`. `--config` wins over it.
- The Docker image sets `MESHVIEW_CONFIG` to `/etc/meshview/config.ini`. A container started with a command of its own, without `--config`, now reads that file instead of `/app/config.ini`. To keep the old one, add `--config /app/config.ini` to the command, or `-e MESHVIEW_CONFIG=/app/config.ini` to `docker run`.
- pip now downloads the Meshtastic protobufs from GitHub, checks them and generates the Python code. The version is still 2.8.4, so Meshview decodes the same as before.
- Installing needs access to GitHub as well as to PyPI. On Linux (x86, ARM 64 and ARMv7), macOS and Windows it needs nothing else. Other systems also need a C++ compiler and more time.
- The published Docker images contain the protobufs already. If you build the image yourself, the build needs access to GitHub.
- [Updating the protobufs](docs/Updating-Protobufs.md) takes one command that pins a release, and no separate environment.

### Going back to 1.1.0
Going back to 1.2.0 needs no command for the database. Start the older version with the same configuration and data.

1.1.0 does not start with the database of 1.2.0 or later: its log says "Can't locate revision". Stop Meshview and undo
the changes first. This is the recommended way: it keeps all packets and removes only the presets and relays.

- **Docker:** run this with your container name, then start a container with the `1.1.0` image and the same volumes.

  ```bash
  docker run --rm --volumes-from meshview --entrypoint /opt/venv/bin/alembic ghcr.io/meshview-classic/meshview:1.2.1 downgrade 44612e74a798
  ```

  If your container starts with another `--config` path, add `-e MESHVIEW_CONFIG=PATH` with that path after `--rm`.
  If it reaches PostgreSQL by a container name, add `--network NAME` there too, with the name of the network they share.

- **Manual installation:** run these in your Meshview folder, then start Meshview. If your configuration is not
  `config.ini` in that folder, put `MESHVIEW_CONFIG=PATH` before the first command.

  ```bash
  ./env/bin/alembic downgrade 44612e74a798
  ```

  ```bash
  git checkout v1.1.0
  ```

If that does not work, [restore a backup](README-Docker.md#restoring-a-backup) from before the update to 1.2.0. Do not start the
new version afterwards, or it changes the database again: see "Going back to an older version" there. You lose the packets that
came after the backup, and it can be incomplete.

## Meshview Classic 1.2.0 (December 28, 2026)

This release closes two leaks of private content, so it is recommended for everyone. It also shows more
about each packet: the radio preset it was heard on, the node that relayed it, and what the packet types
say that were not decoded before. Filters are now part of the page address, so you can share a view by
copying its address. For example, `/nodelist?role=ROUTER&channel=NarrowSlow` lists the routers on the
NarrowSlow channel. Existing links and bookmarks keep working.

The database changes, so read [Upgrading to Meshview Classic 1.2.0](#upgrading-to-meshview-classic-120) first.

### Security and privacy
- Searching packets by their content through the API (`contains`) could reveal content that Meshview does not show, piece by piece, such as direct messages sent as another type than text, for example inside Store & Forward. It now finds only public text messages and types whose content is always shown.
- A payload that cannot be decoded is no longer written to the log, because it can hold a direct message or a key. The log names only its port and size. Database errors in the log no longer show the values of the statement, which can hold a whole packet.

### Links that keep your filters
- Filters are in the address of Nodes, Chat, See Everything, Mesh Graphs, Live Map, Stats, Top Traffic Nodes, Reliability and node pages. Links also keep the search and sorting on Nodes, the page on Top Traffic Nodes and the selected node on Mesh Graphs. Favorites are not part of a link.
- "Share This View" on Live Map includes the filters. A shared link changes your saved filters only once you change a filter, which saves everything on screen. Your saved filters now show in the address too. An address that lists channels shows only those: a new channel is not ticked there, but it is when you open Live Map from the menu.
- On Nodes, a chosen value that is no longer in its list stays selected, instead of going back to "All".

### Radio presets and relays
- Messages and packets show the radio preset they were heard on, such as LongFast or NarrowSlow, beside their channel. It is on Chat, Weekly Net, See Everything, packet pages and the packet list of a node, whose CSV file ends with two new columns, Channel and Preset. "Seen By" on a packet page shows the preset of each gateway. Meshview takes it from the channel names that a gateway reports. If it is unknown, as for packets stored before the update, it shows "N/A". Chat and See Everything fill it in by themselves if another gateway supplies it within seconds.
- On Chat and See Everything, a channel used on several presets has one filter entry for each, such as "Test (LongFast)" and "Test (NarrowSlow)". The address keeps the choice, as in `/chat?channel=Test&preset=NarrowSlow`. A link with only a channel still shows all of its messages.
- "Seen By" on a packet page has a column "Relayed by", with the node that passed the packet on to each gateway. A packet carries only the last byte of that node's ID, shown as two characters such as "a4", followed by the names of the nodes it can be. These are nodes with that byte that had direct contact with the gateway, so a name can be wrong or missing. A gateway that heard the sender itself shows "Direct". Packets stored before the update show "N/A" or "Direct".

### Packet types
- See Everything, node pages and packet pages show what eight more packet types say: Node Status, Mesh Beacon, Store & Forward, Waypoint, Paxcounter, Range Test, Detection Sensor and Alert. The lines are in the site's language, such as `"Join us"` and `Channel "Athens", key AQ==, EU_868` for a Mesh Beacon or "Heartbeat, every 15 minutes" for Store & Forward. What a sender wrote is in quotation marks. On a packet page the lines are under "Content", above "Raw Payload". A packet without readable content says why: direct messages, replayed messages and admin packets are hidden, and others are encrypted, not decoded or damaged. Before, they all showed "Did not decode".
- A node page shows the latest status text the node sent, with its age, in a new row "Status". There is no row if the node sent none, if its latest one is empty or if it was sent to a single node.
- More packet types have a name and a color: Remote Shell, Mesh Beacon, Paging, LoRaWAN Bridge, ATAK V2, LoRa OTA and GroupAlarm. Packets of port 0 are now called "Encrypted" instead of "Unknown".
- The size column in the packet list of a node shows the size of the content as it was sent, also for hidden packets. Before, it showed the length of the text on the page.
- A packet page shows a location only for a position or a map report. Before, a text message containing `latitude_i:` could set one.
- The Meshtastic protocol definitions are updated to 2.8.4, so new hardware models show their name.

### Fixes
- On PostgreSQL, the daily cleanup works. Before, it always failed and the database kept growing. The first cleanup after the update can take some minutes on a large database. Packets that arrive meanwhile are stored after it.
- The daily cleanup and the list of channels no longer depend on the time zone of the server. West of UTC, the cleanup deleted data some hours too early.
- Packets per Day on the node page counts every packet. Before, busy nodes showed too few, and the first day was incomplete. The counts come from a new API address, `/api/stats/ports`.
- A node that has not reported a packet over MQTT for a day no longer counts as an MQTT gateway, until it reports again. Before, it stayed one forever. This changes the MQTT column on Nodes, the gateway filter on Live Map, and the gateway count and charts on Stats, which can show fewer gateways after the update.
- A gateway that is heard before its own node info is marked as an MQTT gateway as soon as its node is known. Before, its node page said "MQTT Gateway: No" until the next restart. The same happened to a gateway that the cleanup had deleted and that came back. Made-up gateway IDs no longer fill the memory.
- On a new installation, Total Packets no longer shows an old number for minutes.
- Top Traffic Nodes lists nodes with the same count by node ID. Before, a node could show on two pages or on none.
- On Mesh Graphs, a node found by a search or a link stays in the middle, also when the window changes size, until you click, drag or zoom. When a link names a node that is not in the graph, the message about it stays until your next search or channel change.
- On PostgreSQL, statistics count days and hours in UTC, and searching packets by their content through the API finds readable text. Both now match SQLite.
- On an iPhone or iPad, tapping a search box or a drop-down no longer zooms the page in. The pages `/kiosk` and `/heatmap` fit the width of a phone, instead of showing in miniature.
- After an update, browsers load the new scripts and styles at once. Before, a returning visitor could get a new page with old scripts.

### Texts
- Missing values show as "N/A" instead of a dash. A number that could not be loaded shows "N/A" too, and "..." while it is loading. Before, both looked the same.
- Chat and Weekly Net have headings above their columns.
- Spanish and Russian texts were reviewed throughout. Some menu names changed: Mesh Graphs is now "Grafo de la malla" and "Граф сети", Weekly Net is "Ronda semanal" and "Еженедельная перекличка", and Live Map is "Mapa en vivo" and "Онлайн-карта".
- In Spanish and Russian, times such as "5 min ago", the node count and days on Nodes and the title of a gateway's packet list in Reliability now read correctly.

### API
- The API decodes more packet types: Node Status, Mesh Beacon, Store & Forward, Waypoint, Paxcounter, Range Test, Detection Sensor and Alert. `/api/packets` has two new fields: `payload_size`, the size of the content in bytes, and `details`, the content of these types as JSON. For other packets that show no content, `details` says why: encrypted, hidden, not decoded or damaged. A beacon shows the channel key it offers, because a beacon is a public invitation. Replayed Store & Forward messages never show, and neither do the other types with text or a place when they are sent to one node.
- The API has the preset too: `preset` in `/api/packets` and `/api/packets_seen`, and the list `presets` in `/api/channels`, with each channel and the presets it is used on.
- `/api/packets_seen` has two new fields for this: `relay_node`, the byte, and, when asked with `?relays=1`, `relay_candidates`, the node IDs it can be.

### Upgrading to Meshview Classic 1.2.0

Back up your database first. The first start of the new version adds one index and three columns to it.
That took less than a second on a test database with 850,000 packets. `config.ini` and the Python packages
do not change.

- **Docker:** pull the new image and recreate the container. See [Updating](README-Docker.md#updating). If you use the `1.1` tag, change it to `1.2`.
- **Manual installation:** run `git pull` in your Meshview folder, then restart Meshview.
- **Packets from before the update** have no preset and no "Relayed by". The new lines for more packet types show for them too.
- **Old log files** can still hold payloads that could not be decoded. Delete them if others can read them.
- **Tools that read the API:** in `/api/packets`, `payload` now holds the content of eight more packet types instead of "Did not decode". A search with `contains` finds only public text messages and ports 3, 4, 5, 67, 70, 71 and 73.

#### Going back to 1.1.0
1.1.0 does not start with the changed database: its log says "Can't locate revision". Restore your backup, or undo
the changes. Undoing them keeps all packets and removes only the presets and relays. Stop Meshview first.

- **Docker:** run this with your container name, then start a container with the `1.1.0` image and the same volumes.

  ```bash
  docker run --rm --volumes-from meshview --entrypoint /opt/venv/bin/python ghcr.io/meshview-classic/meshview:1.2.0 -c "from alembic import command; from meshview.config import CONFIG; from meshview.migrations import get_alembic_config; command.downgrade(get_alembic_config(CONFIG['database']['connection_string']), '44612e74a798')" --config /etc/meshview/config.ini
  ```

- **Manual installation:** run these in your Meshview folder, then start Meshview.

  ```bash
  ./env/bin/alembic downgrade 44612e74a798
  ```

  ```bash
  git checkout v1.1.0
  ```

From Meshview 3.0.9.1, follow [Upgrading to Meshview Classic 1.0.0](#upgrading-to-meshview-classic-100).
Those steps install the latest release.

## Meshview Classic 1.1.0 — December 26, 2026

All pages with a menu now share one look and behave the same way. The pages, their addresses and the
menu are the same as before. See [Upgrading to Meshview Classic 1.1.0](#upgrading-to-meshview-classic-110).

### What looks different
- Mesh Graphs is dark, like the other pages. It starts with a new "All Channels" choice that shows every channel at once. You can drag nodes, and a search moves the view to the node it finds.
- Every page has its title in the same place, and the menu marks the page you are on. "Live Feed" is now called "See Everything", like its menu entry.
- Button colors have a meaning: blue runs something, green exports or shares, red clears, yellow is for favorites, and everything else is grey.
- Tables, filters and links look the same on every page. Missing values show as "—" instead of "N/A" or an empty cell, and the Nodes page lists a node without a name as "Node" with its number.
- Times follow your browser's language and time zone. Only the dates on the Stats charts still come from the server, normally in UTC. Lists of packets and messages show the date too; point at a time to see it in full.
- On Live Map and Mesh Graphs, traceroute links are orange and neighbor links are blue.
- Expanded charts, QR codes and the packet list in Reliability open in the same kind of pop-up. Close it with ✕, Esc or a click outside.
- Links to traceroutes open in the same tab.

### Phones
- Pages no longer scroll sideways. Wide tables scroll on their own, and the menu is one row that you can swipe.
- The charts on the node page start closed. Tap one to open it.
- Export CSV on the Nodes page includes the nodes. On phones the file had none.
- The search box in Reliability has a normal height, and the boxes in Mesh Graphs no longer cover each other.

### Fixes
- When data cannot be loaded, the page says so. Before, it looked empty, showed zeros or kept loading. Pages that refresh by themselves also recover by themselves.
- An unknown packet, traceroute or node gets a clear message, and empty lists say that they are empty.
- The legend on Live Map is on the map again, with a background.
- Reliability starts with an empty search instead of a node from another mesh. Packets whose reports could not be loaded no longer count as missed.
- Weekly Net shows new check-ins without a reload, and nodes without a name no longer appear as "undefined".
- See Everything also shows the names of nodes that joined after you opened the page.
- Temperatures below zero are in the Environment chart on the node page and in its CSV file.
- The CSV file of the "Packets per Day" chart holds the counts. Before, it had only a header.
- A node with a known location has a map on its page, also when none of its position packets are stored. Predicted Coverage works there too, and says when there is nothing to draw.
- Weekly Net finds early check-ins on a busy mesh too. It searches the newest 20,000 text messages instead of 1,000.
- `/node/` or `/api/packets` with an invalid node number no longer lists everyone's packets.
- The map on a packet's page no longer zooms in all the way when only the sender's position is known.
- Copy and share buttons show the link to copy by hand when the browser blocks copying, as it does on sites without HTTPS.
- Mesh Graphs, Reliability and Traceroute are translated into Spanish and Russian, and missing texts on other pages are filled in. No native speaker has checked the new texts yet, so corrections are welcome. Browsers and screen readers are now told which language a page is in.
- `/api/nodes` returns HTTP 500 when the database fails, instead of an empty list. If you have tools that read it, check that they handle this.

### Other changes
- Meshview no longer keeps running without storing packets when one of its two processes dies. `mvrun.py` stops both, so Docker's restart policy can start them again.
- The web server waits for a database upgrade that takes more than a minute, instead of giving up.
- The development setup script (`setup-dev.sh`) works from a fresh clone again.
- Add [guidelines](docs/UI_Guidelines.md) for the look of new pages.
- Update the [contributor guide](CONTRIBUTING.md) for Meshview Classic.
- Rewrite the README, move the release history to this changelog, and fix the Docker guide: its quick start did not work with empty folders.

### Upgrading to Meshview Classic 1.1.0

From 1.0.x, the database and `config.ini` do not change, so you can also go back. A backup is still a
good idea.

- **Docker:** pull the new image and recreate the container. See [Updating](README-Docker.md#updating). If you use the `1.0` tag, change it to `1.1`.
- **Manual installation:** run `git pull` in your Meshview folder, then restart Meshview. From 1.0.0, also run `./env/bin/pip install -r requirements.txt`; Python 3.13 or newer is required.
- **Tools that read the API:** `/api/nodes` now returns HTTP 500 when the database fails, and `/api/packets` returns an empty list for an invalid node number.

From Meshview 3.0.9.1, follow [Upgrading to Meshview Classic 1.0.0](#upgrading-to-meshview-classic-100).
Those steps install the latest release.

## Meshview Classic 1.0.1 — December 25, 2026

This release has security updates, so it is recommended for everyone. See
[Upgrading to Meshview Classic 1.0.1](#upgrading-to-meshview-classic-101).

### Security and privacy
- Update all Python packages to their latest versions. This includes security fixes for the web server (aiohttp).
- The web server can no longer change a SQLite database, only read it. This was always intended but never took effect.
- Remove the outdated Swagger page (`/api-chat`). Pages no longer load any scripts or styles from other sites, only map tiles.
- Pages and API responses no longer name the Python and aiohttp versions, or include raw error text.
- Building the Docker image locally no longer copies your `config.ini` and `.env` into it.

### Docker
- The image is much smaller, because it no longer installs packages Meshview does not use.
- `/version` and `/health` report the image's git revision instead of `unknown`.
- The coverage help link on the node page works.

### Other changes
- The MeshviewWorld menu link is hidden by default. To show it, set `meshview_world = True` under `[site]` and restart the web server.
- `/version` returns `classic 1.0.1` instead of just the number, to identify the site as Meshview Classic. `/health` still returns the number alone.
- Remove unused code and files.

### Upgrading to Meshview Classic 1.0.1

From 1.0.0, the database and `config.ini` do not change, so you can also go back to 1.0.0. A backup
is still a good idea.

- **Docker:** pull the new image and recreate the container. See [Updating](README-Docker.md#updating).
- **Manual installation:** Python 3.13 or newer is required. Run these commands in your Meshview folder, then restart Meshview:

  ```bash
  git pull
  ./env/bin/pip install -r requirements.txt
  ```

From Meshview 3.0.9.1, follow [Upgrading to Meshview Classic 1.0.0](#upgrading-to-meshview-classic-100).
Those steps install the latest release.

## Meshview Classic 1.0.0 — December 25, 2026

**Back up your database before upgrading.** See [Upgrading to Meshview Classic 1.0.0](#upgrading-to-meshview-classic-100).

### Security and privacy
- Escape text sent by mesh nodes in pages, chart tooltips, and the traceroute graph.
- Protect CSV exports from cells that spreadsheets would run as formulas.
- Stop logging decryption keys, and stop log messages from being forged through request values or MQTT topics.
- Stop showing server paths, the MQTT broker, and the cleanup schedule in `/health` and `/api/config`.
- Serve JavaScript libraries from Meshview instead of outside CDNs. Map tiles and the Swagger page (`api-chat.html`) still load from other sites.

### Reliability and speed
- One malformed packet no longer breaks API endpoints or stops node updates.
- Skip MQTT messages larger than a mesh node can send.
- Limit how much traceroute data a single request can draw.
- Return HTTP 400 instead of 500 for invalid numbers in API requests.
- Try the next key when a wrong key only appears to decrypt a packet. Packets that no key can decrypt are still shown.
- The live map and kiosk map recover if their first request fails.
- Add a database index for packet lookups by node.
- Cache total packet counts for five minutes. Change this with `stats_cache_seconds` under `[server]`.
- Limit API searches of packet contents to the last 24 hours. The Net page is not affected.

### Other changes
- Include the node's public key in its contact QR code.
- Show the date in the neighbor chart tooltip.
- Ignore positions within one degree of 0,0.
- Store node altitude and return it from `/api/nodes`.
- The documented `conversations` and `firehose_interval` options now work. Earlier sample files misspelled the second as `firehose_interal`; that spelling still works.
- Update the Meshtastic protobufs.

Thanks to [nullrouten0](https://github.com/nullrouten0), [Pablo Revilla](https://github.com/pablorevilla-meshtastic), Mike Benner, and [formiification](https://github.com/formiification), whose Meshview changes are included or adapted here.

### Upgrading to Meshview Classic 1.0.0

You can upgrade from Meshview 3.0.9.1. Databases last used by Meshview 4.0.1 also work.
Your existing `config.ini` keeps working.

The upgrade changes the database, and Meshview 3.0.9.1 cannot open it afterwards. To go back,
restore your backup.

1. Stop Meshview.
2. Back up the database. For SQLite, copy `packets.db` and any `packets.db-wal` and
   `packets.db-shm` files next to it. For PostgreSQL, use `pg_dump`.
3. Get the new version.
   - **Docker:** change the image to `ghcr.io/meshview-classic/meshview:latest`, then recreate the
     container with the same volumes.
   - **Manual installation:** run these commands in your Meshview folder:

     ```bash
     git remote add classic https://github.com/meshview-classic/meshview.git
     git fetch classic
     git checkout -b classic-main classic/main
     ./env/bin/pip install -r requirements.txt
     ```
4. Start Meshview. It updates the database on its own.

If you have tools that read MQTT or cleanup settings from `/api/config`, or file paths from
`/health`, note that these are no longer returned.

## Earlier Meshview versions

These versions were released by the original project.

### Version 3.0.9.1 — November 4, 2026 — Out-of-band map fix

This out-of-band update fixes maps failing to load after an upstream `leaflet.heat`
release changed the JavaScript format served by the unversioned CDN URL. The browser
could no longer load the plugin, leaving the map blank and breaking the heatmap page.

- Pin `leaflet.heat` to the compatible `0.2.0` release on the map, node, and heatmap pages, with an integrity hash to verify the downloaded script ([PR #188](https://github.com/pablorevilla-meshtastic/meshview/pull/188)).
- This patch contains the map dependency fix and version metadata updates; no database migration or configuration changes are required.
- Docker installations must pull the updated image and recreate the container to apply the fix; restarting the existing container alone does not update its image.

### Version 3.0.9 — October 2026

- Protobufs: refreshed Meshtastic schemas and Python type stubs to upstream commit `569a2b3ae7b6bda1a7ab177463a55d8ede3bef53`; updated the refresh script to handle custom metadata options.
- Live map: added animated packet traces from senders to reporting gateways and configurable channel colors through the optional `[map_channel_colors]` section in `config.ini`.
- Daily snapshots: new snapshots report activity for the previous complete UTC day, including newly imported packets, unique packet senders observed that day, and gateways that reported packets that day. Existing historical snapshots keep their original counts.
- Node tracking: record nodes from packet activity before their node information arrives, and preserve known positions when map reports have missing or invalid coordinates.
- Neighbor SNR chart: show the last seven days and the 15 neighbors with the most data points, distinguish neighbors with identical short names, and fix CSV export.
- MQTT reliability: skip malformed messages and invalid node IDs without stopping packet ingestion.
- Security and privacy: escape mesh-provided text in web pages, restrict language and static file requests to their intended directories, and prevent payload searches from matching redacted direct messages.
- Coverage API: validate and bound request parameters, and run coverage calculations off the event loop to keep the web server responsive.
- Contributors: thanks to [nullrouten0](https://github.com/nullrouten0) and Nathan for the neighbor SNR chart, MQTT reliability, security, privacy, and coverage API fixes; Manuel Villaverde for improving map channel color visibility; and [Pablo Revilla](https://github.com/pablorevilla-meshtastic) for the live map, node tracking, and daily snapshot updates.

#### Updating your configuration for 3.0.9

Add the following section at the end of your existing `config.ini` to use these map channel colors.
If `[map_channel_colors]` already exists, update that section instead of adding a duplicate.

```ini
# Map channel color overrides. Use six-digit hex colors; other channels get generated colors.
# Names ignore case, spaces, hyphens, and underscores. Restart the web server after editing.
[map_channel_colors]
LongFast = #4363d8
LongSlow = #000075
VeryLongSlow = #808000
MediumSlow = #008080
MediumFast = #e6194b
ShortSlow = #911eb4
ShortFast = #f58231
LongModerate = #46f0f0
ShortTurbo = #f032e6
```

Restart the web server and reload the map after saving. This section is optional;
channels without an override use generated colors.

### Version 3.0.8 — September 2026
- Map updates: added OpenTopoMap as a selectable base map, improved map controls, and fixed several map/node display edge cases.
- Traceroute: added a dedicated traceroute page, corrected route path orientation in graph edges, and improved traceroute API/documentation support.
- Routing display: show ROUTING ACK/NAK packets clearly instead of reporting misleading `error_reason: NONE` values.
- MQTT/decryption: expanded Meshtastic one-byte PSK shorthand support in `mqtt.secondary_keys`.
- Health/maintenance: added cleanup status reporting to the health page and fixed timezone handling in health reporting.
- UI/API fixes: improved Firehose, Node, and Top channel handling, including showing all channels where expected.
- Contributors: thanks to [giannoug](https://github.com/giannoug) for fixes to ROUTING ACK/NAK display, `mqtt.secondary_keys` PSK shorthand handling, and traceroute path orientation, plus jschrempp and the Meshview community for testing and feedback included in this release.

### Version 3.0.7 — May 2026
- Reliability report: added a dedicated reliability page for checking how well a selected node is heard across the mesh, including heard/missed status, packet counts, hop counts, gateway tables, and a map view.
- Node list/map UX: added node list filtering for wider active-node ranges, included all database nodes where appropriate, and made map node colors persistent across reboots.
- QR/API fixes: corrected QR code generation when a node role is missing or unavailable.
- Database cleanup: removed stored node public key data and added the Alembic migration to drop `node.public_key`.
- Protobufs: refreshed  Meshtastic protobuf Python modules to upstream commit 
- Tooling: improved the protobuf updater so it supports raw commit SHAs, the newer upstream `meshtastic/*.proto` layout, generated `.pyi` stubs, and the vendored `nanopb`/`serial_hal` outputs.

### Version 3.0.6 — March 2026
- Daily snapshots: added the `daily_snapshot` table, scheduled snapshot capture, and `/api/snapshots/daily` for historical node, packet, and gateway counts. These originally stored database totals; version 3.0.9 changes new snapshots to daily activity counts.
- Stats/UI: expanded stats views with snapshot data and added channel filters to Chat and Firehose.
- Map/node fixes: corrected node location handling, map popup behavior, packet page display, and node list sorting.
- Ingestion/API reliability: improved duplicate `PacketSeen` handling, guarded invalid node info packets, and made traceroute/edge APIs more tolerant of decode failures.
- Language support: added Russian translations.

### Version 3.0.5 — February 2026
- **IMPORTANT:** the predicted coverage feature requires the extra `pyitm` dependency. If it is not installed, the coverage API will return 503.
  - Ubuntu install (inside the venv): `./env/bin/pip install pyitm`
- Coverage: predicted coverage overlay (Longley‑Rice area mode) with perimeter rendering and documentation.
- UI: added QR code display for quick node/app access.
- Gateways: persistent gateway tracking (`is_mqtt_gateway`) and UI indicators in nodes, map popups, and stats.
- Map UX: deterministic jitter for overlapping nodes; edges follow jittered positions.
- Tooling: Meshtastic protobuf updater script with `--check` and `UPSTREAM_REV.txt` tracking.


### Version 3.0.4 — Late January 2026
- Database: multi‑DB support, PostgreSQL scripts, WAL config for SQLite, cleanup query timing fixes, removal of import time columns, and various time‑handling fixes.
- UI/UX: extensive updates to node.html, nodelist.html, top.html, and packet.html (paging, stats, distance, status/favorites), plus net view changes to 12‑hour window.
- API/logic: weekly mesh query fix, node list performance improvement, backwards‑compatibility and other bug fixes.
- MQTT reader: configurable skip‑node list and secondary decryption keys.
- Docs/ops: multiple documentation updates, updated site list, container workflow fixes/tests, README updates.

### Version 3.0.2 — January 2026
- Changes to the Database to will make it so that there is a need for space when updating to the latest. SQlite requires to rebuild the database when droping a column. ( we are droping some of the old columns) so make sure you have 1.2x the size of the db of space in your environment. Depending on how big your db is it would take a long time.
  
### Version 3.0.1 — December 2025

#### 🌐 Multi-Language Support (i18n)
- New `/api/lang` endpoint for serving translations  
- Section-based translation loading (e.g., `?section=firehose`)  
- Default language controlled via config file language section
- JSON-based translation files for easy expansion  
- Core pages updated to support `data-translate-lang` attributes  

#### 🛠 Improvements
- Updated UI elements across multiple templates for localization readiness  
- General cleanup to support future language additions  

### Version 3.0.0 update - November 2025

**Major Infrastructure Improvements:**

* **Database Migrations**: Alembic integration for safe schema upgrades and database versioning
* **Automated Backups**: Independent database backup system with gzip compression (separate from cleanup)
* **Development Tools**: Quick setup script (`setup-dev.sh`) with pre-commit hooks for code quality
* **Docker Support**: Pre-built containers now available on GitHub Container Registry with automatic builds - ogarcia 

**New Features:**

* **Traceroute Return Path**: Log and display return path data for traceroute packets - jschrempp 
* **Microsecond Timestamps**: Added `import_time_us` columns for higher precision time tracking

**Technical Improvements:**

* Migration from manual SQL to Alembic-managed schema
* Container images use `uv` for faster dependency installation
* Python 3.13 support with slim Debian-based images
* Documentation collection in `docs/` directory
* API routes moved to separate modules for better organization
* /version and /health endpoints added for monitoring

See [README-Docker.md](README-Docker.md) for container deployment and [docs/](docs/) for technical documentation.

### Version 2.0.7 update - September 2025
* New database maintenance capability to automatically keep a specific number of days of data.
* Added configuration for update intervals for both the Live Map and the Firehose pages.

### Version 2.0.6 update - August 2025
* New Live Map (Shows packet feed live)
* New API /api/config (See API documentation)
* New API /api/edges (See API documentation)
* Adds edges to the map (click to see traceroute and neighbours)


### Version 2.0.4 update - August 2025
* New statistic page with more data.
* New API /api/stats (See API documentation).
* Inprovement on "See Everything" and "Conversation" pages.
* Tracking of replies with links to original message.

### Version 2.0.3 update - June 2025
* Moved more graphs to eCharts.
* Addedd smooth updating for "Conversations" and "See everything" sections.
* Now you can turn on and off "Quick Links".
* Network graphs are now dynamically generated depending on your mesh and the presets in use.
* Download node's packet information for the last 3 days to .csv file.
* Display distance traveled by packet.

### Updating from 2.x to 3.x
We are adding the use of Alembic. If using GitHub
Update your codebase by running the pull command
```bash
cd meshview
git pull origin master
```
Install Alembic in your environment
```bash
./env/bin/pip install alembic
```
Start your scripts or services. This process will update your database with the latest schema.
