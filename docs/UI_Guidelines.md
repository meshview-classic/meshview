# UI Guidelines

Rules for the pages with a menu, so that the same kind of element looks and behaves the same
everywhere. `/api`, `/heatmap` and `/kiosk` stand alone and do not follow them.

The shared pieces are in four files. Use them instead of making a copy in your page, and look in them
for the details.

- `meshview/templates/base.html`: header, menu, title row and error line
- `meshview/static/site.css`: the `mv-` classes and `port-tag`
- `meshview/static/ui.js`: the `mv.` functions
- `meshview/static/map.js`: the `mapKit.` functions for maps, also on `/heatmap` and `/kiosk`

The site is dark only. Pages load nothing from other sites except map tiles.

## A new page

```html
{% extends "base.html" %}

{% block page_key %}nodes{% endblock %}
{% block page_icon %}📡{% endblock %}
{% block lang_section %}nodelist{% endblock %}

{% block page_tools %}
<button type="button" class="btn btn-sm btn-success" data-translate-lang="export_csv">Export CSV</button>
{% endblock %}

{% block body %}
...
{% endblock %}
```

Write `page_key` and `lang_section` on one line, because the tests read them that way. `head` and `css`
are for the page's own scripts and styles. Link a file in `meshview/static/` as
`{{ static_url('portmaps.js') }}`, so that browsers load the new version after an update. In your script, wait for `await mv.ready` before you use
`mv.config` or show translated texts.

## Title

- A menu page sets `page_key`, its key in the `MENU` list of `ui.js`. That marks the menu entry and
  gives the title.
- Other pages leave `page_key` out, set `page_icon`, and call `mv.setTitle("Packet 123")`.
- The main controls go in `page_tools`, to the right of the title.
- `base.html` wraps the title and body in `container`. For the full width, set `page_class` to
  `container-fluid`. Do not add another container.

## Buttons

Always small: `btn btn-sm` and one of these.

| Class | Meaning | Examples |
|---|---|---|
| `btn-primary` | run it | Search, Apply, Load |
| `btn-success` | take something with you | Export CSV, Share This View, Copy URL |
| `btn-danger` | clear or reset | Clear Filters |
| `btn-warning` | favorites | Show Favorites |
| `btn-outline-secondary text-light` | everything else | Expand, Pause, Next, the arrow beside "Sort by" |
| `btn-light` with `aria-current="true"` | the chosen one of a row, the others as above | the channels of Chat |

A short message about a button goes beside it with `mv.note(button, text)`, never in an `alert()`. It
disappears after 5 seconds. With `mv.note(button, text, { stays: true })` it stays until your page
removes it or the button gets another note. Use that for a message the visitor did not click for.
`mv.copyText(text, button)` copies. On sites without HTTPS, where browsers block that, it shows the text
to copy by hand.

## Filters

Put them in a `mv-tools` row, with `form-select form-select-sm` or `form-control form-control-sm`.
A channel filter starts on "All Channels", and `mv.loadChannels(select)` adds the rest. If it stands
alone, give it a "Channel" label.

Chat has a tab for each preset and a button for each of its channels instead, because it shows conversations.
They list the channels with stored public messages, from `/api/channels?portnum=1`.

For a list of packets, use `mv.channelFilter(select)` instead, after `mv.ready`. A channel used on
several radio presets then has one entry for each, such as "Test (NarrowSlow)". It reads `channel` and
`preset` from the address, writes them back, and returns:

- `matches(packet)`: whether to show a packet from `/api/packets`
- `writeAddress()`: call it when the visitor changes the filter
- `load()`: adds the channels to the list

Never read the drop-down's value or label yourself, because a channel can be named "Test (NarrowSlow)".

## Filters in the address

Filters, searches, sorting and pages are part of the address, so that a view can be shared. The
functions are in `ui.js`, under "The address":

| Function | Does |
|---|---|
| `mv.param(name)`, `mv.params(name)` | reads the first value, or null, and all values |
| `mv.setParams(values, defaults)` | writes them, without empty values and defaults; an array as given, one parameter per entry, also an empty one |
| `mv.readSelect(select, name, {fixed, label})` | sets a drop-down from the address. The optional `label` works as in `mv.fillSelect`, for a value that is not an option yet |
| `mv.fillSelect(select, values, label)` | fills a drop-down and keeps the selected value. The optional `label` gives the text of an option, and its value stays. Roles use `mv.roleName` |

- Read the address before you request anything that depends on it, then write it back. Do not
  let an earlier change overwrite it first.
- Write when the page applies a change: for a search after the pause in typing, and with a button, on
  its click. A change replaces the address, so Back leaves the page. Never call `history` yourself.
- Leave defaults out. Keep the `#` part and unknown parameters, as `mv.setParams` does.
- A value from the mesh that is not in its drop-down, such as a quiet channel, stays selected. With
  fixed choices (`fixed: true`), an unknown value means the default.
- When a default changes, old links must keep what they say. Nodes once opened by short name, so `/nodelist?order=desc` and
  `/nodelist?sort=last_seen_us` still mean what they did then.
- Never rename a parameter or value, and never translate one. Shared links use them.
- Anyone can write an address. Put its values into the page only as text or form values, and into
  requests only through `URLSearchParams` or `encodeURIComponent`.

| Page | Parameter | Values | Default |
|---|---|---|---|
| `/nodelist` | `search` | text, trimmed | none |
| | `role`, `channel`, `hw_model`, `firmware` | as in the drop-down | all |
| | `days_active` | 1 to 14 | 3 |
| | `online` | `1` hides offline nodes, whatever `days_active` says | off |
| | `sort` | the `data-sort` name of a column, such as `battery_level` or `first_seen_us` | `last_seen_us`, newest first |
| | `order` | `desc`, or `asc`, which is left out | `asc` with `sort`; alone it sorts by `short_name` |
| `/chat`, `/firehose` | `channel` | channel name | all |
| | `preset` | preset name, `unknown`; on `/firehose` only together with `channel` | all |
| `/chat` | `search` | text, trimmed | none |
| `/top` | `channel` | channel name | all |
| | `page` | from 1 | 1 |
| `/stats` | `channel` | channel name | all |
| | `packets_days`, `nodes_days` | 7, 14, 30, 183, 365, `all` | `all` |
| `/nodegraph` | `channel` | channel name | all |
| | `node_id` | the selected node | none |
| `/map` | `channel` | one for each ticked channel | all ticked |
| | `channels` | `none` when no channel is ticked | absent |
| | `no_channel` | `1` beside `channel` or `channels`: also nodes without a channel | absent |
| | `routers_only`, `mqtt_only` | `1` | off |
| | `lat`, `lng`, `zoom` | position of the map | from the config |
| | `node_id` | the chosen node; no filter, so it leaves the saved ones alone | none |
| `/reliability` | `node_id` | node number | none |
| | `portnum` | 1, 3, 4, 67, `all` | 1 |
| | `limit` | 10 to 100 in tens | 20 |
| `/node/{id}` | `hours` | 1, 6, 24, 48, 72, 120, 168 | all time |
| | `portnum` | a port in the drop-down | all |
| | `charts_days` | 1, 7, `all` | 7 |

Live Map also saves its filters in the browser:

- If the address has `channel`, `channels`, `no_channel`, `routers_only` or `mqtt_only`, all filters come from it.
  Otherwise the saved ones apply, and are written to the address.
- Opening a link saves nothing. The next change by the visitor saves what is on screen.
- A link's filters stay in the address as given until that change.
- The page never adds the position. "Share This View" copies the position and the filters, and adds an
  empty `channel=` if there are no filters, so that the other person's saved ones do not apply.

## Tables and lists

- Tables: `<div class="mv-wrap"><table class="mv-table">`. The wrapper scrolls sideways on phones, so
  the page does not.
- Packets in a table: `mv.packetIdHtml(packet)`, `mv.portHtml(packet)` and `mv.nodeLinkHtml(id, name)`.
  The comment above them shows the rows, including the one with the payload. Load `portmaps.js`.
- A packet that its sender marked as automatic: `mv.automaticHtml(packet)`, a robot sign with the
  words as tooltip and for screen readers, or nothing. `mv.messageRow` and `mv.portHtml` contain it
  already. Anyone can set the mark, so never write that a sender is a bot.
- A short name: `mv.shortNameHtml(nodeId, shortName)`, a label in the color that the node has in the
  Android app, or nothing without a name. Where a cell would be empty, follow it with
  `|| escapeHtml(mv.orMissing(null))`. `mv.messageRow` contains it already. White pop-ups need
  `data-bs-theme="light"` around it, for its border. `mv.nodeColors(nodeId)` gives the colors alone.
- Text on a color: `mv.textOn("#ffbf00")` gives black or white, by the rule that short names use. A port label outside of
  `mv.portHtml` takes both colors from `mv.portStyle(portnum)`.
- What a node says about itself, on Nodes: its status stands below its name in `text-body-secondary`, in quotation marks, on one line
  in a table and whole on a card, and nothing stands there without one. When most values of a column can be missing,
  sort those last in both directions, as for the battery.
- What a packet says: `mv.payloadText(packet)`, as plain text with a line break between lines. Never
  show `packet.payload` in its place, except as "Raw Payload" and in a CSV file. It puts the sender's
  text in quotation marks, so that it cannot pass for ours, except for normal text messages. Escape it
  like any text from the mesh.
- Messages: a `mv-messages` list, with `mv.messageRow(packet, icon)` and `mv.addMessage(list, row)`. Its
  columns are time, channel, preset, sender and message. After `mv.ready`, `mv.messagesHead(list)` adds
  their headings in a row before the list, which shows only on a desktop and while there are messages.
  On phones the preset follows the channel in brackets, unless it is unknown or the same.
- How many gateways received a packet: `mv.gatewayBadgeHtml(packet)`, a badge such as "📡 5", or "📡 5 gateways" with
  `{ words: true }` where there is room. It is empty for map reports and answers of older servers. A click lists the gateways,
  without any code on the page. `mv.updateGatewayBadge(root, packet)` raises the number when reports arrive late. The sender's
  own gateway does not count. Never write that a packet was not received: Meshview knows only what gateways report.
- A gateway in a table: `<td class="mv-gateway">${mv.gatewayHtml(report)}</td>`, its short name and link. Long names wrap there, so that
  the other columns fit on a phone.
- Small round buttons are `mv-badge`, in a line of the class `mv-badges`.
- Reactions on Chat are badges below their message. The text of a reaction is whatever its sender likes, so only a
  short one without letters, digits, spaces and signs for the direction of writing becomes a badge. Never loosen
  that: "👍 99" could pass for a count.
- The radio preset of a packet always follows its channel, as `mv.orMissing(packet.preset)`.
- Boxes: `mv-card`.
- A missing value is `mv.orMissing(value)`, which gives "N/A". A number that is still loading is "...",
  and "N/A" if loading failed. Unknown categories, such as a port, are "Unknown". For a node without a
  name, use `mv.nodeName(longName, id)`.
- A name that newcomers may not know: `mv.explain(element, text)`. It gets a dotted line, and hover, tap or keyboard open the plain
  text. Never use a `title` alone for an explanation, because phones do not show it.
- The SNR of a report is `mv.signalHtml(snr, rssi, preset)`: the number, and after it the rating
  of the Android app, which has a color only in tables (`.mv-table`). `mv.signalQuality(snr, rssi, preset)` gives the rating alone, as
  "good", "fair", "bad", "none" or null. There is none without a known preset, without an SNR, or
  when SNR and RSSI are both 0, which means "not measured". `{ unit: " dB" }` as fourth argument puts the unit after the number,
  for tables that say more than the SNR in a column.
- Page texts, in every language, use no long dash and no middle dot. Use a comma, colon or brackets.
- Quiet text is `text-body-secondary`. Bootstrap's `text-secondary` is too dark on our rows, and a test
  finds it.
- Links within Meshview open in the same tab.

## Times

All take microseconds, as the API sends them, and use the visitor's language and time zone.

| Function | Shows | Use for |
|---|---|---|
| `mv.timeHtml(us)` | month, day and time, with the full time as tooltip | lists |
| `mv.formatFullTime(us)` | full date, time and zone | details of one thing |
| `mv.timeAgo(us)` | "8 hr ago" | when a node was last seen |

`mv.formatTime(us)` is `mv.timeHtml(us)` as plain text.

A node is online if it was heard in the last 2 hours, as in the Meshtastic apps: `mv.isOnline(us)`. Where a page says when a
node was last heard, use `mv.onlineHtml(us, text)`. The text is green after a dot if the node is online, and has the full time
as tooltip. Meshview knows only what gateways report, so never write that a node is broken or switched off.

## Loading and errors

- Load with `mv.fetchJson(url)`. It throws on network errors and error statuses.
- When the page's main content fails, call `mv.loadError("nodes", true)`, and the same with `false` once
  it works again. The name is yours; the line below the menu shows while any name has failed.
- Failed extras, such as node names, only go to the console.
- Never show a failure as "not found", as zero or as an empty list.
- A list that loaded but is empty says so in a `mv-empty` line, such as "No packets found."

## Pop-ups

```html
<div class="mv-pop" id="details-pop" hidden>
    <div class="mv-card">...</div>
</div>
```

`mv.openPopup(element, title)` adds the title and ✕. The pop-up closes with ✕, Esc or a click outside,
or with `mv.closePopup(element)`. Clean up on its `mv:close` event. To enlarge an ECharts chart, use
`mv.expandChart(chart, title)`.

## Charts and maps

- `mv.dateLabels(count, rotate)` as the `media` of a chart with one label for each day keeps the dates below it readable on phones.
- A chart over time has times to scale and ends now, by the server's clock. See "Charts over time" in `node.html`: `chartSpan`, `timeAxis` and
  `lineData`. As in the Android app, a line stops where two readings are more than 3 times the usual spacing apart, at least 5 minutes. Never join a gap,
  and never write that a node was off: Meshview only has no reading. If the server gives only the newest part, say so and start the chart there.
- Traceroute links are orange and neighbor links `#049acd`: `mapKit.LINK_COLORS`.
- A map: load `map.js` and call `mapKit.create(element)`, which gives it the background, the credit and the scale. Never add tiles yourself.
  The color of a channel is `mapKit.channelColors(mv.config.site.map_channel_colors)(channel)`, the same on every map.
- Nodes on a small map: `mapKit.points(map)`. Its `show(points)` draws them with their short names, where there is room, and its `bounds()`
  says what the map has to show. The node that the page is about is `chosen`. A number in the point, its `sign`, says what its color means.
  Live Map has too many nodes for names, so it keeps its dots.
- A small map has a legend, `mapKit.legend(map)`, with only what is drawn. `mapKit.keepFitted` fits the map until the visitor moves it. Never
  move it after that.
- The pop-up of a node is `mv.nodePopupHtml(node, more)`: the same lines on every map, and then `more`, which are the lines that only this page
  has, from `mv.popupLine(label, text)`.
- Create a map after `mv.ready`, so that its zoom buttons are translated.
- Most positions are rounded by the radio. `mv.positionRadius(last_lat, last_long)` takes the numbers of the API and gives
  how far the node can be from there in meters, or null if the position is exact. `mv.distance(meters)` writes it as
  "2.9 km (1.8 mi)". Draw a circle of that size, up to `mv.MAX_CIRCLE_METERS`. Never draw a rounded position in a way that looks more exact.
- Leaflet must know when its box changes size. If something other than the window changes it, call
  `map.invalidateSize()`.

## Translations

- Every text a visitor sees is in `en.json`, `es.json` and `ru.json` in `meshview/lang/`, in the section
  your page names in `lang_section`. Texts that several pages use are in `base`.
- In HTML, use `data-translate-lang="key"`, or `data-translate-lang-title` and
  `data-translate-lang-placeholder` for those attributes. The translation replaces everything inside
  the element, so keep icons outside of it.
- In scripts, use `mv.t("key", "English text")`. Write the key out, because the tests look for it.
  For HTML you add later, call `mv.translate(element)`; it translates what is inside the element.
- Write whole texts with placeholders, such as `Showing {count} nodes`, instead of putting pieces
  together, because languages order the words differently.
- For a text that depends on a number, use `mv.plural("key", number, { one, other })` with the English
  texts. It replaces `{n}` with the number. The language files hold `key_one` and `key_other` in
  English, plus `key_many` in Spanish and `key_few` and `key_many` in Russian.
- The tests check that each text has the same placeholders in all languages.
- Port, hardware and channel names stay as they are.
- Roles go through `mv.roleName`, which gives the names of the Meshtastic apps, the same in every
  language. Escape the result. The names are in `static/roles.js`, and in `web.py` for the traceroute
  pictures; a test compares both. CSV files, the address and the API keep the raw value, such as
  `ROUTER_LATE`.

## Text from the mesh

Anyone can send names and messages containing HTML. Set them with `textContent`, or pass them through
`escapeHtml()` before `innerHTML`. `mv.setTitle`, `mv.note` and the pop-up title take plain text, and
the `mv.` functions that return HTML escape what they are given.

## Phones

A phone is up to 768 px wide. No page may scroll sideways as a whole at 390 px.

`tests/test_ui_consistency.py` checks every template for missing translations and copies of shared pieces.
