# Changelog

## Meshview Classic 1.3.0 (January 1, 2027)

This release shows more of what the Meshtastic apps show, for the whole network: who is online, who hears whom, and how good
the signal was. It also closes a leak of private text, so it is recommended for everyone.

- **Nodes** shows who is online, with battery, status message and "First heard". Every packet now counts for "Last heard".
- **Chat** reaches back to the oldest stored message, has a search, tabs for presets, and reactions as badges.
- **The maps** work alike, and show how rough a position is. Live Map finds nodes by name.
- **The page of a node** shows its latest battery and channel load, who hears it directly, and charts with true times and gaps.
- **Traceroutes** show the signal at each hop, and packets show how many gateways received them.
- **Daily backups** can be limited in number, and Meshview warns when they do not work.

The database changes, so read [Upgrading to Meshview Classic 1.3.0](#upgrading-to-meshview-classic-130) first.

### Security and privacy
- Telemetry can carry a free text (`user_string` in the host metrics). If it was sent to one node only, Meshview showed it all the same, on the pages and in the API. It now says `<hidden>` there, and a search with `contains` looks only at telemetry that was sent to everyone. The numbers stay.
- If the address of a PostgreSQL database in `config.ini` cannot be read, Meshview stops with one line that says what to do. Before, its log could show a part of the password.

### Nodes
- Every packet of a node counts for when it was last heard. Before, only positions, node infos and map reports did, so nodes that sent only telemetry, texts or traceroutes looked silent, were missing from Nodes and Live Map, and could be deleted by the daily cleanup. A node gets the right time with its next packet after the update.
- The last heard node is on top. Before, the list opened by short name. Links that name an order keep it.
- The list says how many nodes are online, and "Hide offline nodes" hides the others, also with the link `/nodelist?online=1`. Online means heard in the last 2 hours, as in the apps. Nodes, the page of a node and the pop-ups of the maps mark it with a green dot beside "Last heard".
- New are the battery, or "Powered" on external power, the status message below the name, and when a node was first heard. Point at battery or status to see when it came. Only a status that was sent to everyone shows. A node that the daily cleanup deleted counts as new when it returns.
- Phones can sort the list too, with "Sort by" and an arrow above it. Very long names wrap there.
- The CSV file has three new columns at the end: battery, status and "First heard".

### Chat
- "Show older messages" below the list goes back to the oldest stored message, 100 at a time. Before, Chat had only the newest 100 of all channels, so a quiet channel could look empty.
- Each radio preset has a tab with buttons for its channels, instead of the drop-down. If there are many, the rest are under "More...". Nodes on different presets cannot hear each other, so "Test" on two presets is two conversations. All channels with stored public messages are there. Old links keep working, and `/chat?preset=NarrowSlow` is new.
- A search finds public messages in the chosen channel. It never finds direct messages.
- Reactions are badges below their message, such as "👍 2". A click shows who sent them and when.
- A reply quotes the message it answers as long as that is stored. Before, an older one was only a number.

### Maps
- Most radios round their position on purpose, often to 700 m or 3 km. The maps now draw a circle around such a node and say "within 2.9 km": Live Map when you click it, the page of a node around its latest position, and the page of a packet around the sender. Dots stand exactly where the node said it is. Before, Live Map moved them by up to 15 m.
- Nodes at the same spot share one dot. On Live Map it has their number, and a click lists them. On the maps of a node, a packet and Reliability it has a sign such as "+2" for the others, and one pop-up for all. Before, they covered each other.
- The pop-ups on Live Map and on the maps of a node, a packet and Reliability say the same about a node, in the same order. Those three small maps also have a legend, and show short names where there is room. Zoom in to see more of them.
- Live Map has a search by name, short name or ID. It finds nodes heard in the last 3 days, and searching again shows the next match. The address names the chosen node, so a link such as `/map?node_id=1234567890` opens it.
- Live Map has one box for filters and legend, closed at first on phones. It no longer leaves out nodes that never named their channel: they have the box "N/A". It no longer draws links to nodes that the filters hide.
- The map of a node stays where you moved it. Before, it jumped back when you returned to the window.
- `/kiosk` has the channel colors of Live Map, also those of `[map_channel_colors]`, and a box for each channel, also for names as similar as "Test" and "TEST". A hidden channel stays hidden. A node without a channel no longer breaks its filters. `/kiosk` and `/heatmap` say when the nodes cannot be loaded.

### The page of a node
- The latest battery, voltage, uptime and channel load stand there as text, with their age. Before, they were only in the charts, which are closed on phones, and the uptime was not shown.
- "Heard directly by" lists the gateways that received the node without a relay, with signal and time. It looks at the node's latest 1,000 packets. An empty list does not mean that nobody hears the node: Meshview knows only what gateways report.
- "Hears directly", on the page of a gateway, lists the nodes that it received without a relay. It looks at the gateway's latest 10,000 direct reports.
- The charts of battery, channel use and environment show the last 7 days, or 24 hours or all time, up to the newest 5,000 telemetry packets. Before, they showed the newest 50, often less than a day. The chart of neighbors has the same choice. The CSV files have the chosen time.
- The times in the charts are to scale, and a line stops where readings are missing. As in the Android app, a gap is more than 3 times the usual spacing, and more than 5 minutes. It means only that Meshview has no reading.
- The charts no longer mix values of different sources: the voltage is only the node's own, not that of its sensors, the temperature is that of the air, not of the soil, and channel use comes only from the device metrics. A node that sends only sensor voltages no longer has a battery chart.

### Packets, traceroutes and signal
- Chat, Weekly Net, See Everything and the packet list of a node show how many gateways received a packet, such as "📡 5". A click lists them with hops and signal. The sender's own gateway does not count. 0 means that no other gateway reported the packet, not that nobody received it.
- "Seen By" on the page of a packet counts in the same way: each gateway once, without the sender's own. Before, it counted every report.
- The SNR has the rating of the Android app beside it: Good, Fair, Bad or None, by the radio preset. Without a known preset or a measurement, the number stands alone.
- The page of a traceroute lists the hops of "Outgoing route" and "Return route", with the SNR at which each node received the packet. "SNR unknown" means that a hop did not report one, or that the values do not fit the route.
- The picture there has the SNR on its arrows, except on phones. An unknown hop is "?" instead of 4294967295, and a link that there and back use in the same direction has two arrows.
- Packet lists say "deleted" or "expired" beside such a waypoint, and "No counts" for a Paxcounter packet without any.

### Names and colors
- Roles have the names of the Meshtastic apps, such as "Router Late" instead of `ROUTER_LATE`. CSV files, links and the API keep the old values.
- "Last Seen" and "Last Update" are now "Last heard", as in the apps, and "First Update" is "First heard". This is also the new heading of that column in the CSV file of Nodes.
- Mesh Graphs has a new color for Client Base, which had the one of neighbor links.
- Labels in light colors, such as yellow, have black text, and the number beside a packet type is a lighter gray. Both were hard to read.
- Reliability shows gateways that heard less than half of the packets on its map and in its bands, as "Below 50%". Before, they were only in the list.

### Daily backups
- The new setting `backups_to_keep` says [how many daily backups to keep](README-Docker.md#how-many-backups-are-kept). Without it, Meshview keeps all of them, as before. New installations keep 14.
- The log and `/health` warn when the daily backup of a SQLite database does not work: if the last one failed, or the last good one is more than 2 days old.
- A backup of a damaged database counts as failed. Before, it looked as if all was well.

### API
- `/api/nodes` has the new fields `battery_level`, `battery_us`, `status` and `status_us`. `last_seen_us` now counts every packet, so `days_active` can find more nodes than before.
- `/api/packets` has the new filters `channel`, `preset` and `before`, and the new fields `gateways`, how many gateways other than the sender's own reported the packet (`null` for map reports), and `reaction`. With `portnum=1`, `next_before` and `checked_until` say how to get older and newer messages. `reply_id` is now also there with `packet_id=`.
- New are `/api/node/{node_id}/heard_directly_by`, `/api/node/{node_id}/hears_directly`, and `/api/node/{node_id}/telemetry` with the readings as numbers.
- `/api/traceroute/{packet_id}` has the new fields `snr_paths`, every reported route with the SNR of each hop in dB, and `preset` in `packet`.
- `/api/packets_seen/{packet_id}` has the new fields `long_name` and `short_name` of the gateway.
- `/api/channels?portnum=` gives the channels of all stored packets of a type, with their number.
- `backup` in `/health` has the new fields `warning` and `last_good_at`. `/health` no longer fails if the backup's status file holds a wrong file name.
- `/api/stats/count` answers an unknown `period_type` with status 400 instead of 500. On PostgreSQL, a text filter with a zero byte (`%00`) finds nothing, as on SQLite, instead of giving an error 500.
- `/api/packets` and `/api/edges` leave out packets without a time, which only very old databases have. `packet_id=` still finds them.

### Upgrading to Meshview Classic 1.3.0
[Make a backup](README-Docker.md#making-a-backup-by-hand) first. Meshview then changes the database by itself at the start: nodes get columns for
their latest battery and status message. They are empty at first, and fill as the nodes send both again.

- **Docker:** pull the new image and recreate the container, also with docker-compose. See [Updating](README-Docker.md#updating). If you use the `1.2` tag, change it to `1.3`.
- **Manual installation:** run `git pull` in your Meshview folder, then restart Meshview.

**The update deletes no backups.** If you use daily backups and have no `backups_to_keep` in your `config.ini`, they fill the disk over time. To change that, add
`backups_to_keep = 14` under `[cleanup]` and restart. The next backup that works then deletes all but the newest 14, also those from before the
update. [Backups made by hand](README-Docker.md#how-many-backups-are-kept) do not count and stay.

From 1.2.0 or older, first read [Upgrading to Meshview Classic 1.2.1](#upgrading-to-meshview-classic-121): manual installations need one more
command, and some Docker users must copy their backups out.

#### Going back to 1.2.1, 1.2.0 or 1.1.0
These versions do not start with the changed database: the log says "Can't locate revision". Stop Meshview and undo the change
first. This keeps all packets and nodes, and removes only the new columns.
For 1.1.0, use `44612e74a798` instead of `c5e8a1f3d720`. That also removes the presets and relays.

- **Docker:** run this with your container name. It needs the image of 1.3.0, also if you go back further. Then start a container with the
  image of the older version, such as `ghcr.io/meshview-classic/meshview:1.2.1`, and the same volumes.

  ```bash
  docker run --rm --volumes-from meshview --entrypoint /opt/venv/bin/alembic ghcr.io/meshview-classic/meshview:1.3.0 downgrade c5e8a1f3d720
  ```

  Do not start the 1.3.0 container again, or it changes the database again. With docker-compose, stop it with `docker compose stop`, run
  the command, write the older version in `image:`, and run `docker compose up -d`.

  If your container starts with another `--config` path, add `-e MESHVIEW_CONFIG=PATH` with that path after `--rm`.
  If it reaches PostgreSQL by a container name, add `--network NAME` there too, with the name of the network they share.

- **Manual installation:** run these in your Meshview folder, then start Meshview. If your configuration is not
  `config.ini` in that folder, put `MESHVIEW_CONFIG=PATH` before the first command. For 1.2.0 or 1.1.0, change the version in the second command.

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
