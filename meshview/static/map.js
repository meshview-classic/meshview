// What every map shares. /kiosk and /heatmap have no ui.js, so create, latLng and channelColors do
// without it. legend and points need it. Texts come from the page.
window.mapKit = (() => {
    // The colors of links, also in Mesh Graphs.
    const LINK_COLORS = { traceroute: "orange", neighbor: "#049acd" };
    const CHOSEN_COLOR = "red"; // the node that a page is about
    const TOP = 100; // the height of the zoom buttons and the legend, with some air
    // What a small map leaves free around its points: room for the names. On a narrow one the buttons
    // and the legend take nearly the whole width, so the points stay below them.
    const padding = map => ({
        paddingTopLeft: [45, map.getSize().x < 600 ? TOP + 30 : 60],
        paddingBottomRight: [45, 45],
    });

    const tiles = () => L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    });

    // A map with its background, credit and scale. The page sets the view.
    function create(element, { background = tiles(), ...options } = {}) {
        const map = L.map(element, options);
        background.addTo(map);
        L.control.scale({ position: "bottomleft", metric: true, imperial: true }).addTo(map);
        return map;
    }

    // Where a node of the API is, or null.
    const latLng = node =>
        node?.last_lat && node.last_long ? [node.last_lat / 1e7, node.last_long / 1e7] : null;

    /* ---------- Channel colors ---------- */

    const PALETTE = ["#18aa18", "#976049", "#a5508c", "#1898dc", "#3a8846", "#dc1884",
                     "#b8813d", "#b64f35", "#408b18", "#4c719e", "#be379c", "#18aa52"];

    const normalize = channel => String(channel || "Unknown").toLowerCase().replace(/[\s_-]+/g, "");

    function hashToUnit(text) {
        let hash = 2166136261;
        for (let i = 0; i < text.length; i++) {
            hash ^= text.charCodeAt(i);
            hash = Math.imul(hash, 16777619);
        }
        return (hash >>> 0) / 0xffffffff;
    }

    // A function that gives the color of a channel: the one of map_channel_colors, which it takes
    // from the config, or else always the same one for a name.
    function channelColors(configured) {
        const chosen = new Map(Object.entries(configured || {}).map(([name, color]) => [normalize(name), color]));
        return channel => chosen.get(normalize(channel))
            || PALETTE[Math.floor(hashToUnit(String(channel || "Unknown")) * PALETTE.length) % PALETTE.length];
    }

    /* ---------- Legend (needs ui.js) ---------- */

    // A box that names the signs of a map. Returns a function that fills it with
    // { text, color, line: true for a line, sign: what stands in the point }.
    function legend(map) {
        const box = L.DomUtil.create("div", "map-legend");
        const control = L.control({ position: "topright" });
        control.onAdd = () => box;
        control.addTo(map);
        return items => box.replaceChildren(...items.map(({ text, color, line, sign = "" }) => {
            const row = document.createElement("div");
            const mark = document.createElement("i");
            mark.className = line ? "map-line" : "map-point";
            mark.style.cssText = pointColors(color);
            mark.textContent = sign;
            mark.setAttribute("aria-hidden", "true");
            row.append(mark, text);
            return row;
        }));
    }

    const pointColors = color =>
        `background:${color};color:${color.startsWith("#") ? mv.textOn(color) : "#fff"}`;

    /* ---------- Nodes with their names, on the small maps (needs ui.js) ---------- */

    // Returns show(points) and bounds(). A point is
    // { node, position, color, sign, popup, chosen, radius }: the sign is a short text in the point,
    // the radius that of a rounded position. Nodes at one place share a point, which has their number,
    // and a pop-up. It shows the first sign of them, so the shortest way comes first.
    // A name shows where it covers no other name and no point, so zooming in brings more.
    function points(map) {
        const layer = L.layerGroup().addTo(map);
        const openCircle = L.layerGroup().addTo(map);
        let spots = [];

        const nameOf = ({ node }) =>
            String(node.short_name ?? "").trim() || (node.node_id >>> 0).toString(16).padStart(8, "0").slice(-4);

        function circle({ position, radius, color }) {
            if (!radius || radius > mv.MAX_CIRCLE_METERS) return null;
            return L.circle(position, { radius, color, weight: 2, fillOpacity: 0.15, interactive: false });
        }

        function addSpot(all) {
            const [first] = all;
            const { background, text } = mv.nodeColors(first.node.node_id);
            const sign = all.find(point => point.sign)?.sign ?? "";
            const more = all.length > 1 ? `<span class="map-count">+${all.length - 1}</span>` : "";
            const icon = L.divIcon({
                className: "",
                iconSize: [0, 0],
                popupAnchor: [0, -10],
                html: `<div class="map-point${first.chosen ? " map-point-chosen" : ""}" style="${
                    pointColors(first.color)}">${escapeHtml(sign)}${more}</div>
                    <div class="map-label" style="background:${background};color:${text}"><b>${
                    escapeHtml(nameOf(first))}</b></div>`,
            });
            const marker = L.marker(first.position, {
                icon,
                color: first.color,
                zIndexOffset: first.chosen ? 1000 : 0,
            }).addTo(layer);
            marker.bindPopup(all.map(point => point.popup).join("<hr>"), {
                maxWidth: 260,
                maxHeight: 260,
                autoPanPaddingTopLeft: [10, TOP],
                autoPanPaddingBottomRight: [10, 10],
            });
            const element = marker.getElement();
            element.setAttribute("aria-label", all.map(({ node }) => mv.nodeName(node.long_name, node.node_id)).join(", "));
            const around = circle(first);
            if (first.chosen) around?.addTo(layer);
            else if (around) {
                marker.on("popupopen", () => openCircle.addLayer(around));
                marker.on("popupclose", () => openCircle.clearLayers());
            }
            return {
                marker,
                first,
                key: first.position.join(),
                // The number stands out above the point.
                above: more ? 8 : 0,
                label: element.querySelector(".map-label"),
                point: element.querySelector(".map-point"),
            };
        }

        const GAP = 3;
        const overlap = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];

        function placeNames() {
            const placed = spots.map(spot => {
                const { x, y } = map.latLngToLayerPoint(spot.marker.getLatLng());
                return { ...spot, x, y, half: spot.point.offsetWidth / 2 };
            });
            const taken = placed.map(({ x, y, half, above }) =>
                [x - half, y - half - above, x + half + 2 * above, y + half]);
            placed.forEach(({ x, y, half, above, label }) => {
                const [width, height] = [label.offsetWidth / 2, label.offsetHeight];
                // Above the point, or else below it.
                const top = [-half - above - GAP - height, half + GAP].find(offset => {
                    const box = [x - width - 1, y + offset - 1, x + width + 1, y + offset + height + 1];
                    if (taken.some(other => overlap(box, other))) return false;
                    taken.push(box);
                    return true;
                });
                label.style.visibility = top === undefined ? "hidden" : "visible";
                if (top !== undefined) label.style.top = `${top}px`;
            });
        }

        map.on("zoomend", placeNames);

        return {
            show(all) {
                const open = spots.find(({ marker }) => marker.isPopupOpen())?.key;
                layer.clearLayers();
                openCircle.clearLayers();
                const places = new Map();
                // The chosen one first, so that it gets its name.
                for (const point of [...all].sort((a, b) => Boolean(b.chosen) - Boolean(a.chosen))) {
                    const key = point.position.join();
                    if (!places.has(key)) places.set(key, []);
                    places.get(key).push(point);
                }
                spots = [...places.values()].map(addSpot);
                placeNames();
                spots.find(({ key }) => key === open)?.marker.openPopup();
            },
            // What the map has to show: all points, and the circle of the chosen one.
            bounds() {
                const bounds = L.latLngBounds(spots.map(({ first }) => first.position));
                for (const { first } of spots) {
                    if (first.chosen && first.radius && first.radius <= mv.MAX_CIRCLE_METERS) {
                        bounds.extend(L.latLng(first.position).toBounds(2 * first.radius));
                    }
                }
                return bounds;
            },
        };
    }

    // Fits a small map again whenever something changes, until the visitor moves it. After that it
    // stays, until the page calls restart() because it shows something else.
    function keepFitted(map, bounds, maxZoom) {
        let moved = false;
        const release = () => { moved = true; };
        for (const event of ["pointerdown", "wheel", "keydown"]) {
            map.getContainer().addEventListener(event, release, { capture: true, passive: true });
        }
        const fit = () => requestAnimationFrame(() => {
            map.invalidateSize();
            // Without animation: a fit during the one before would get lost.
            const box = bounds();
            if (!moved && box.isValid()) map.fitBounds(box, { ...padding(map), maxZoom, animate: false });
        });
        window.addEventListener("resize", fit);
        window.addEventListener("focus", fit);
        const restart = () => {
            moved = false;
            fit();
        };
        return { fit, release, restart };
    }

    return { LINK_COLORS, CHOSEN_COLOR, tiles, create, latLng, channelColors, legend, points, keepFitted };
})();
