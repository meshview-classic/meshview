/* Shared by every page with a menu: config and texts, titles, times, requests, the error line,
   pop-ups and copying. base.html loads it in the head, so page scripts can use `mv` at once.
   Wait for `mv.ready` before using `mv.config` or showing translated texts. */
(function () {
    const mv = (window.mv = {});
    const { page: pageKey, langSection } = document.currentScript.dataset;

    const MENU = [
        { key: "nodes", url: "/nodelist", name: "Nodes" },
        { key: "chat", url: "/chat", name: "Chat" },
        { key: "everything", url: "/firehose", name: "See Everything" },
        { key: "graphs", url: "/nodegraph", name: "Mesh Graphs" },
        { key: "net", url: "/net", name: "Weekly Net" },
        { key: "map", url: "/map", name: "Live Map" },
        { key: "stats", url: "/stats", name: "Stats" },
        { key: "top", url: "/top", name: "Top Traffic Nodes" },
    ];

    /* ---------- Requests and the error line ---------- */

    // Throws on network errors and error statuses. For the latter, error.status is set.
    mv.fetchJson = async function (url) {
        const response = await fetch(url);
        if (!response.ok) {
            const error = new Error(`${url} answered ${response.status}`);
            error.status = response.status;
            throw error;
        }
        return response.json();
    };

    const failedSources = new Set();

    function showErrorLine() {
        const line = document.getElementById("mv-error");
        line.textContent = mv.t("load_error", "Couldn't load data. Try reloading the page.");
        line.hidden = failedSources.size === 0;
    }

    // The line shows while any source has failed, so each source must report its own recovery.
    mv.loadError = function (source, failed) {
        if (failed) failedSources.add(source);
        else failedSources.delete(source);
        showErrorLine();
    };

    /* ---------- The address ---------- */

    // Filters are kept in the address, so that a view can be shared. Parameter names and values must
    // never change, because shared links use them. Only these functions call `history`.

    // The first value, or null if the address does not have the parameter.
    mv.param = name => new URLSearchParams(location.search).get(name);

    mv.params = name => new URLSearchParams(location.search).getAll(name);

    // Writes the values in the order given, without a new step for the Back button. A null or empty
    // value and a default are left out. An array writes one parameter per entry, exactly as given.
    mv.setParams = function (values, defaults = {}) {
        const url = new URL(location.href);
        for (const [name, value] of Object.entries(values)) {
            url.searchParams.delete(name);
            if (Array.isArray(value)) {
                for (const entry of value) url.searchParams.append(name, entry);
            } else if (value !== null && value !== undefined && value !== ""
                && !(Object.hasOwn(defaults, name) && String(value) === String(defaults[name]))) {
                url.searchParams.append(name, value);
            }
        }
        if (url.href === location.href) return;
        try {
            history.replaceState(history.state, "", url);
        } catch (error) {
            console.error("Failed to update the address:", error); // Safari limits how often
        }
    };

    // Sets a filter from the address, or to its default: what the HTML marks as selected, or else
    // the first option. A value without an option gets one, unless the choices are fixed.
    mv.readSelect = function (select, name, { fixed = false, label = value => value } = {}) {
        const options = [...select.options];
        const fallback = options.find(option => option.defaultSelected) || options[0];
        let value = mv.param(name) ?? fallback.value;
        if (!options.some(option => option.value === value)) {
            if (fixed) value = fallback.value;
            else select.add(new Option(label(value), value)); // as text: an address is free
        }
        select.value = value;
    };

    // Replaces the options after the first ("All"). The selected value stays selected, as the last
    // option if it is not among them. `label` gives the text of an option, its value stays. Names
    // come from the mesh, so they are set as text.
    mv.fillSelect = function (select, values, label = value => value) {
        const selected = select.value;
        const add = value => select.add(new Option(label(value), value));
        select.length = 1;
        for (const value of values) add(value);
        select.value = selected;
        if (select.value !== selected) {
            add(selected);
            select.value = selected;
        }
    };

    /* ---------- Channels ---------- */

    // Adds the channels to a filter. A failure only leaves the choice out.
    mv.loadChannels = async function (select) {
        try {
            const { channels = [], error } = await mv.fetchJson("/api/channels");
            if (error) console.error("Failed to load the channels:", error);
            mv.fillSelect(select, channels);
        } catch (error) {
            console.error("Failed to load the channels:", error);
        }
    };

    // The channel filter of See Everything, kept in the address as `channel` and `preset`.
    // A channel used on several known presets gets one entry for each, and one for "unknown". Every
    // entry holds its channel and preset as data, because a channel can be named like another entry.
    // Call it after mv.ready.
    mv.channelFilter = function (select) {
        const chosen = () => select.selectedOptions[0].dataset; // empty for "All Channels"
        const sameChannel = (a, b) => (a || "").toLowerCase() === (b || "").toLowerCase();

        // Without a preset, the entry is for the whole channel.
        function addEntry(channel, preset) {
            let label = channel;
            if (preset === "unknown") {
                label = mv.t("channel_unknown_preset", "{channel} (unknown preset)")
                    .replace("{channel}", () => channel); // a function, as a name can contain "$&"
            } else if (preset) {
                label = `${channel} (${preset})`;
            }
            const option = new Option(label, label);
            option.dataset.channel = channel;
            if (preset) option.dataset.preset = preset;
            select.add(option);
            return option;
        }

        function matches(packet) {
            const { channel, preset } = chosen();
            if (!channel) return true;
            return sameChannel(packet.channel, channel)
                && (!preset || (packet.preset || "unknown") === preset);
        }

        function writeAddress() {
            const { channel, preset } = chosen();
            mv.setParams({ channel, preset });
        }

        // Fills the list. The chosen entry stays chosen, as the last one if it is not in the list.
        // A failure only leaves the choice out.
        async function load() {
            try {
                const answer = await mv.fetchJson("/api/channels");
                if (answer.error) console.error("Failed to load the channels:", answer.error);
                const { channels = [], presets = channels.map(channel => ({ channel })) } = answer;

                // "Test" and "test" are one channel, spelled like the first of them.
                const used = new Map();
                for (const { channel, preset } of presets) {
                    if (!channel) continue;
                    const key = channel.toLowerCase();
                    if (!used.has(key)) used.set(key, { channel, known: new Set(), unknown: false });
                    if (preset) used.get(key).known.add(preset);
                    else used.get(key).unknown = true;
                }

                const before = chosen();
                select.length = 1;
                for (const { channel, known, unknown } of used.values()) {
                    if (known.size < 2) {
                        addEntry(channel);
                        continue;
                    }
                    for (const preset of [...known].sort()) addEntry(channel, preset);
                    if (unknown) addEntry(channel, "unknown");
                }
                const entry = [...select.options].find(
                    ({ dataset }) =>
                        sameChannel(dataset.channel, before.channel) && dataset.preset === before.preset
                );
                (entry || addEntry(before.channel, before.preset)).selected = true;
            } catch (error) {
                console.error("Failed to load the channels:", error);
            }
        }

        // The browser may have restored another choice, but the address decides.
        const channel = mv.param("channel");
        (channel ? addEntry(channel, mv.param("preset")) : select.options[0]).selected = true;
        writeAddress();
        return { matches, writeAddress, load };
    };

    /* ---------- Config and texts ---------- */

    mv.config = { site: {} };
    let baseTexts = {}; // the menu and footer use only these, as a page may reuse a key such as "map"
    let texts = {}; // base, with the page's section on top

    const configLoaded = mv.fetchJson("/api/config").then(
        config => (mv.config = config),
        error => {
            console.error("Failed to load the config:", error);
            return mv.config;
        }
    );

    async function loadSection(section) {
        if (!section) return {};
        const lang = encodeURIComponent(mv.config.site.language || "en");
        try {
            return await mv.fetchJson(`/api/lang?lang=${lang}&section=${section}`);
        } catch (error) {
            console.error(`Failed to load the "${section}" texts:`, error);
            return {};
        }
    }

    const baseText = (key, fallback) => baseTexts[key] || fallback;

    // The page's section, then base, then the English fallback.
    mv.t = (key, fallback) => texts[key] || fallback;

    // The text for a number, in the plural form that the site's language needs, from the keys
    // key_one, key_few, key_many and key_other. `english` holds the fallbacks: { one, other }.
    mv.plural = function (key, number, english) {
        let rules;
        try {
            rules = new Intl.PluralRules(mv.config.site.language || "en");
        } catch {
            rules = new Intl.PluralRules("en"); // the config holds a code that it refuses
        }
        const text = texts[`${key}_${rules.select(number)}`] || texts[`${key}_other`]
            || english[Number(number) === 1 ? "one" : "other"];
        return text.replace("{n}", number);
    };

    // Replaces the whole content of an element, so keep icons and sort arrows outside of it.
    mv.translate = function (root = document) {
        const setters = {
            "data-translate-lang": (el, text) => (el.textContent = text),
            "data-translate-lang-title": (el, text) => (el.title = text),
            "data-translate-lang-placeholder": (el, text) => (el.placeholder = text),
        };
        for (const [attribute, set] of Object.entries(setters)) {
            for (const el of root.querySelectorAll(`[${attribute}]`)) {
                const text = texts[el.getAttribute(attribute)];
                if (text) set(el, text);
            }
        }
    };

    /* ---------- Title, header and menu ---------- */

    let title = null;

    mv.setTitle = function (text) {
        title = String(text ?? "");
        const heading = document.getElementById("mv-heading");
        if (heading) heading.textContent = title;
        document.title = [title, mv.config.site.title].filter(Boolean).join(" - ");
    };

    function renderFrame() {
        const site = mv.config.site;
        document.getElementById("site-header").innerHTML =
            `<strong>${site.title || ""} ${site.domain ? `(${site.domain})` : ""}</strong>`;
        document.getElementById("site-message").textContent = site.message || "";
        document.getElementById("site-version").textContent =
            `Meshview Classic ${site.version || ""}`;
        const footer = document.getElementById("footer");
        footer.innerHTML = baseText("footer", footer.innerHTML);

        const entries = MENU.filter(({ key }) => site[key] === "true").map(({ key, url, name }) => {
            const text = escapeHtml(baseText(key, name));
            return key === pageKey
                ? `<span class="here" aria-current="page">${text}</span>`
                : `<a href="${url}">${text}</a>`;
        });
        if (site.meshview_world === "true") {
            entries.push(
                '<a href="https://meshview.world" target="_blank" rel="noopener noreferrer">MeshviewWorld</a>'
            );
        }
        const menu = document.getElementById("site-menu");
        menu.innerHTML = entries.join("&nbsp;-&nbsp;");

        // On phones the row scrolls sideways. Start with the current entry in the middle.
        const here = menu.querySelector(".here")?.getBoundingClientRect();
        if (here) {
            const row = menu.getBoundingClientRect();
            menu.scrollLeft += here.left + here.width / 2 - (row.left + row.width / 2);
        }

        // A title that the page has already set wins over the menu name.
        const menuEntry = MENU.find(({ key }) => key === pageKey);
        if (title !== null) mv.setTitle(title);
        else if (menuEntry) mv.setTitle(baseText(pageKey, menuEntry.name));
        else document.title = `Meshview - ${site.title || ""}`;
    }

    /* ---------- Missing values ---------- */

    // The value as text, or "N/A" if there is none. Zero is a value. Escape the result as usual.
    mv.orMissing = value =>
        value === null || value === undefined || value === ""
            ? mv.t("missing", "N/A")
            : String(value);

    /* ---------- Roles ---------- */

    // The name of a role: an unknown one as it is, a missing one "N/A". Escape the result as usual.
    mv.roleName = role => window.ROLE_NAMES.get(role) ?? mv.orMissing(role);

    /* ---------- Signal ---------- */

    // The spreading factor of each radio preset that mqtt_store.py knows.
    const SPREADING_FACTORS = new Map([
        ["ShortFast", 7], ["ShortTurbo", 7], ["NarrowFast", 7], ["TinyFast", 7],
        ["ShortSlow", 8], ["NarrowSlow", 8], ["TinySlow", 8],
        ["MediumFast", 9], ["MediumTurbo", 9], ["LiteFast", 9],
        ["MediumSlow", 10], ["LiteSlow", 10],
        ["LongFast", 11], ["LongMod", 11], ["LongModerate", 11], ["LongTurbo", 11],
        ["LongSlow", 12], ["VeryLongSlow", 12], ["VLongSlow", 12],
    ]);

    // The rating of the Meshtastic Android app: "good", "fair", "bad" or "none", by how far the SNR
    // is above the limit of the preset. null without a known preset or a measurement. An SNR and
    // RSSI of 0 together mean "not measured".
    mv.signalQuality = function (snr, rssi, preset) {
        const factor = SPREADING_FACTORS.get(preset);
        if (factor === undefined || snr === null || snr === undefined) return null;
        if (snr === 0 && rssi === 0) return null;
        const margin = snr - (-7.5 - 2.5 * (factor - 7));
        if (margin > 0) return "good";
        if (margin > -5.5) return "fair";
        return margin >= -7.5 ? "bad" : "none";
    };

    const SIGNAL_WORDS = {
        good: () => mv.t("signal_good", "Good"),
        fair: () => mv.t("signal_fair", "Fair"),
        bad: () => mv.t("signal_bad", "Bad"),
        none: () => mv.t("signal_none", "None"),
    };

    // The SNR, and its rating if it has one. `unit` follows the number, such as " dB".
    mv.signalHtml = function (snr, rssi, preset, { unit = "" } = {}) {
        const number = escapeHtml(mv.orMissing(snr) + unit);
        const quality = mv.signalQuality(snr, rssi, preset);
        return quality
            ? `${number} <span class="mv-signal-${quality}">${escapeHtml(SIGNAL_WORDS[quality]())}</span>`
            : number;
    };

    /* ---------- Times: microseconds since 1970, in the browser's language and zone ---------- */

    // The formatter is kept, because making one for each date slows long lists down.
    function dateFormat(options) {
        const format = new Intl.DateTimeFormat([], options);
        return us => {
            if (!(Number(us) > 0)) return mv.orMissing(null);
            const date = new Date(us / 1000);
            return Number.isNaN(date.getTime()) ? String(date) : format.format(date);
        };
    }

    mv.formatTime = dateFormat({
        month: "numeric",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
        second: "2-digit",
    });

    mv.formatFullTime = dateFormat({
        year: "numeric",
        month: "long",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
        second: "2-digit",
        timeZoneName: "short",
    });

    mv.timeHtml = us =>
        Number(us) > 0
            ? `<span title="${escapeHtml(mv.formatFullTime(us))}">${escapeHtml(mv.formatTime(us))}</span>`
            : escapeHtml(mv.orMissing(null));

    mv.timeAgo = function (us) {
        if (!(Number(us) > 0)) return mv.orMissing(null);
        const minutes = Math.floor((Date.now() - us / 1000) / 60000);
        if (minutes < 1) return mv.t("time_just_now", "just now");
        if (minutes < 60) return mv.t("time_min_ago", "{n} min ago").replace("{n}", minutes);
        const hours = Math.floor(minutes / 60);
        if (hours < 24) return mv.t("time_hr_ago", "{n} hr ago").replace("{n}", hours);
        return mv.plural("time_days_ago", Math.floor(hours / 24), {
            one: "{n} day ago",
            other: "{n} days ago",
        });
    };

    // Online as in the Meshtastic apps and firmware: heard less than 2 hours ago. `now` is in ms.
    const ONLINE_MS = 2 * 60 * 60 * 1000;
    mv.isOnline = (us, now = Date.now()) => Number(us) > 0 && now - us / 1000 < ONLINE_MS;

    // `text` says when a node was last heard. It gets the full time as tooltip, and is green after
    // a dot if the node is online.
    mv.onlineHtml = function (us, text, now = Date.now()) {
        if (!(Number(us) > 0)) return escapeHtml(text);
        const title = `title="${escapeHtml(mv.formatFullTime(us))}"`;
        if (!mv.isOnline(us, now)) return `<span ${title}>${escapeHtml(text)}</span>`;
        const label = escapeHtml(mv.t("online", "Online"));
        return `<span class="mv-online" ${title}><span role="img" aria-label="${label}">●</span> ${
            escapeHtml(text)}</span>`;
    };

    /* ---------- Explanations ---------- */

    let explanation = null; // the open one

    // Puts a dotted line below a name and explains it with a plain text, on hover, tap and focus. Esc
    // and a tap elsewhere close it, which phones do not do by themselves. Only one is open at a time.
    // Without the fading: a tooltip that opens again while it fades out would vanish.
    mv.explain = function (element, text) {
        element.classList.add("mv-explained");
        element.tabIndex = 0;
        element.setAttribute("role", "button");
        const tooltip = new bootstrap.Tooltip(element, { title: text, trigger: "hover focus", animation: false });
        element.addEventListener("show.bs.tooltip", () => {
            if (explanation !== tooltip) explanation?.hide();
            explanation = tooltip;
        });
        element.addEventListener("hide.bs.tooltip", () => {
            if (explanation === tooltip) explanation = null;
        });
        // After Esc the name still has the focus and the mouse, so only this opens it again.
        element.addEventListener("click", () => {
            if (explanation !== tooltip) tooltip.show();
        });
        element.addEventListener("keydown", event => {
            if (event.key !== "Enter" && event.key !== " ") return;
            event.preventDefault(); // Space would scroll
            element.click();
        });
    };

    document.addEventListener("keydown", event => {
        if (event.key === "Escape") explanation?.hide();
    });
    document.addEventListener("pointerdown", event => {
        if (event.target.closest(".mv-explained, .tooltip")) return;
        explanation?.hide();
        // iPhones leave the focus on the name, and then the next tap on it would not keep it open.
        document.querySelector(".mv-explained:focus")?.blur();
    }, true);

    /* ---------- Pop-ups ----------
       Expected markup, with the page's own content inside the card:
         <div class="mv-pop" id="qr-pop" hidden>
             <div class="mv-card">...</div>
         </div>
       openPopup adds the title and ✕ at the top of the card. The card is up to 520px wide; set
       another max-width on it if needed. Set up charts after openPopup, when their box has a size,
       and dispose of them on "mv:close". Only one pop-up is open at a time. */

    let openPop = null;
    let opener = null;
    let lastClicked = null;
    let pressedOutside = false;

    mv.openPopup = function (el, title) {
        if (openPop && openPop !== el) mv.closePopup(openPop);
        if (!openPop) {
            const focused = document.activeElement;
            opener = focused && focused !== document.body ? focused : lastClicked;
        }
        openPop = el;

        let head = el.querySelector(".mv-pop-head");
        if (!head) {
            head = document.createElement("div");
            head.className = "mv-pop-head";
            head.innerHTML = '<strong></strong><button type="button" class="btn-close"></button>';
            el.querySelector(".mv-card").prepend(head);
        }
        const close = head.querySelector(".btn-close");
        close.setAttribute("aria-label", mv.t("close", "Close"));
        el.setAttribute("role", "dialog");
        el.setAttribute("aria-modal", "true");
        titlePopup(el, String(title ?? ""));
        el.hidden = false;
        close.focus();
    };

    function titlePopup(el, text) {
        el.querySelector(".mv-pop-head strong").textContent = text;
        el.setAttribute("aria-label", text);
    }

    mv.closePopup = function (el) {
        if (el !== openPop) return;
        openPop = null;
        el.hidden = true;
        opener?.focus();
        el.dispatchEvent(new CustomEvent("mv:close"));
    };

    // Safari does not focus a button on click. Runs before the button's own click handler.
    document.addEventListener(
        "click",
        event => (lastClicked = event.target.closest("button, a, [role=button]")),
        true
    );

    // Selecting text and letting go outside the card must not close it, so the press counts too.
    document.addEventListener("mousedown", event => {
        pressedOutside = event.target === openPop;
    });
    document.addEventListener("click", event => {
        if (!openPop) return;
        const outside = pressedOutside && event.target === openPop;
        if (outside || openPop.querySelector(".mv-pop-head .btn-close").contains(event.target)) {
            mv.closePopup(openPop);
        }
    });
    document.addEventListener("keydown", event => {
        if (!openPop) return;
        if (event.key === "Escape") mv.closePopup(openPop);
        if (event.key === "Tab") keepFocusInside(event);
    });

    function keepFocusInside(event) {
        const controls = [
            ...openPop.querySelectorAll("a[href], button, input, select, textarea, [tabindex]"),
        ].filter(el => !el.disabled && el.tabIndex >= 0 && el.getClientRects().length > 0);
        const edge = event.shiftKey ? controls[0] : controls.at(-1);
        if (document.activeElement !== edge && openPop.contains(document.activeElement)) return;
        event.preventDefault();
        (event.shiftKey ? controls.at(-1) : controls[0]).focus();
    }

    /* ---------- Charts, for pages that load ECharts ---------- */

    // The `media` of a chart with so many dates below it. A narrow chart cuts off slanted or centred
    // dates at its edges. There it shows the first and the last one, which start and end at their mark
    // unless there are so few that the edges are far away.
    mv.dateLabels = function (count, rotate = 0) {
        const axisLabel = options => ({ xAxis: { axisLabel: options } });
        const aligned = count > 5;
        return [
            {
                query: { maxWidth: 600 },
                option: axisLabel({
                    rotate: 0,
                    // ECharts would hide both dates if they touched.
                    fontSize: 11,
                    showMinLabel: true,
                    showMaxLabel: true,
                    interval: index => index === 0 || index === count - 1,
                    alignMinLabel: aligned ? "left" : null,
                    alignMaxLabel: aligned ? "right" : null,
                }),
            },
            {
                option: axisLabel({
                    rotate,
                    fontSize: 12,
                    showMinLabel: null,
                    showMaxLabel: null,
                    interval: "auto",
                    alignMinLabel: null,
                    alignMaxLabel: null,
                }),
            },
        ];
    };

    let expanded = null;

    // A copy of an ECharts chart in a pop-up of its own.
    mv.expandChart = function (chart, title) {
        let pop = document.getElementById("mv-chart-pop");
        if (!pop) {
            pop = document.createElement("div");
            pop.id = "mv-chart-pop";
            pop.className = "mv-pop";
            pop.hidden = true;
            pop.innerHTML = '<div class="mv-card"><div class="mv-chart"></div></div>';
            pop.addEventListener("mv:close", () => {
                expanded.dispose();
                expanded = null;
            });
            document.body.append(pop);
        }
        mv.openPopup(pop, title);
        expanded?.dispose();
        const box = pop.querySelector(".mv-chart");
        const option = chart.getOption();
        // A legend listed below the chart needs the height it had; the pop-up then scrolls.
        const listed = option.legend?.[0]?.orient === "vertical";
        box.style.minHeight = listed ? `${chart.getHeight()}px` : "";
        expanded = echarts.init(box);
        expanded.setOption(option);
    };

    window.addEventListener("resize", () => expanded?.resize());

    /* ---------- Notes and copying ---------- */

    function addNote(button, ...content) {
        if (button.nextElementSibling?.classList.contains("mv-note")) {
            button.nextElementSibling.remove();
        }
        const note = document.createElement("span");
        note.className = "mv-note";
        note.setAttribute("role", "status");
        button.after(note);
        note.append(...content);
        return note;
    }

    // Goes after 5 seconds. With `stays`, the page or the next note removes it.
    mv.note = function (button, text, { stays = false } = {}) {
        const note = addNote(button, text);
        if (!stays) setTimeout(() => note.remove(), 5000);
    };

    // Browsers block copying on sites without HTTPS. Then the text stays on show to copy by hand.
    mv.copyText = async function (text, button) {
        try {
            await navigator.clipboard.writeText(text);
            mv.note(button, mv.t("copied", "Copied!"));
        } catch {
            const field = document.createElement("input");
            field.className = "form-control form-control-sm";
            field.readOnly = true;
            field.value = text;
            const label = document.createElement("label");
            label.append(mv.t("copy_by_hand", "Copy this text:"), field);
            addNote(button, label);
            field.select();
        }
    };

    /* ---------- Positions ---------- */

    // How far a node can be from its position, in meters, or null if the position is exact. Takes the
    // whole numbers of the API. A radio that rounds cuts both to a grid and sends the middle of the
    // cell, so both end in the same number of zero bits. An exact one hardly ever has 12 of them.
    mv.positionRadius = function (latitude, longitude) {
        const zeros = value => (value ? 31 - Math.clz32(value & -value) : 0);
        const count = zeros(latitude);
        return count >= 12 && count === zeros(longitude) ? 2 ** count * 1e-7 * 111320 : null;
    };

    // Wider circles say nothing on a map.
    mv.MAX_CIRCLE_METERS = 25000;

    // "2.9 km (1.8 mi)"
    mv.distance = function (meters) {
        const number = value => (value < 100 ? value.toFixed(1) : Math.round(value));
        const metric = meters < 1000 ? `${Math.round(meters)} m` : `${number(meters / 1000)} km`;
        const miles = meters / 1609.344;
        return `${metric} (${miles < 0.1 ? `${Math.round(meters / 0.3048)} ft` : `${number(miles)} mi`})`;
    };

    // "within 2.9 km (1.8 mi)"
    mv.withinText = radius =>
        mv.t("position_within", "within {distance}").replace("{distance}", mv.distance(radius));

    /* ---------- Pop-ups of maps ---------- */

    // One line: a label and a text, or "N/A".
    mv.popupLine = (label, text) =>
        `<b>${escapeHtml(label)}:</b> ${escapeHtml(mv.orMissing(text || null))}<br>`;

    // What every map says about a node of the API, the same and in the same order, and then `more`,
    // the HTML of what only this page knows. Leaflet's pop-ups are white, so it is light in them.
    mv.nodePopupHtml = function (node, more = "") {
        const name = node.long_name?.trim() || node.short_name?.trim() || mv.nodeName("", node.node_id);
        return `
            <div data-bs-theme="light">
                <b><a href="/node/${node.node_id}">${escapeHtml(name)}</a></b>
                ${mv.shortNameHtml(node.node_id, node.short_name)}<br>
                <b>${escapeHtml(mv.t("last_heard", "Last heard"))}:</b> ${
                    mv.onlineHtml(node.last_seen_us, mv.timeAgo(node.last_seen_us))}<br>
                ${mv.popupLine(mv.t("role", "Role"), mv.roleName(node.role))}
                ${mv.popupLine(mv.t("hw_model", "Hardware Model"), node.hw_model)}
                ${mv.popupLine(mv.t("channel", "Channel"), node.channel)}
                ${mv.popupLine(mv.t("node_id", "Node ID"), node.node_id)}
                ${more}
            </div>`;
    };

    /* ---------- Messages: rows of a .mv-messages list, on Chat and Weekly Net ---------- */

    mv.nodeName = (longName, nodeId) =>
        (longName || "").trim() || `${mv.t("node_fallback", "Node")} ${nodeId}`;

    // The headings of the columns, in a row before the list. The CSS hides it while the list is empty
    // and on phones. It stays outside of the list, because pages count and sort the list's children.
    mv.messagesHead = function (list) {
        const head = document.createElement("div");
        head.className = "mv-messages-head";
        for (const text of [
            mv.t("time", "Time"),
            mv.t("channel", "Channel"),
            mv.t("preset", "Preset"),
            mv.t("from", "From"),
            mv.t("message", "Message"),
        ]) {
            const cell = document.createElement("span");
            cell.textContent = text;
            head.append(cell);
        }
        list.before(head);
    };

    // Black or white, for text on a color such as "#ffbf00", by the rule of the official Android app.
    mv.textOn = function (background) {
        const [r, g, b] = [1, 3, 5].map(at => parseInt(background.slice(at, at + 2), 16));
        return (r * 0.299 + g * 0.587 + b * 0.114) / 255 > 0.5 ? "#000000" : "#ffffff";
    };

    // The colors of a node in the official Android app (NodeColors.kt): the last three bytes of its
    // ID are red, green and blue. Anything but a number gives black.
    mv.nodeColors = function (nodeId) {
        const background = `#${(nodeId & 0xffffff).toString(16).padStart(6, "0")}`;
        return { background, text: mv.textOn(background) };
    };

    // A short name as a label in the color of its node, or "" without one. The tooltip has the whole
    // name, because the label cuts long ones.
    mv.shortNameHtml = function (nodeId, shortName) {
        const name = String(shortName ?? "").trim();
        // Invisible characters alone are no name. Within one they stay: they join emoji.
        if (!name.replace(/[\p{Cf}\s]/gu, "")) return "";
        const html = escapeHtml(name);
        const { background, text } = mv.nodeColors(nodeId);
        return `<span class="mv-short-name" title="${html}"
            style="background:${background};color:${text}">${html}</span>`;
    };

    // The sign of a packet that its sender marked as automatic, or "". Anyone can set the mark, so
    // the words say who did. Only true counts: null means unknown, and older servers send nothing.
    mv.automaticHtml = function (packet) {
        if (packet.automatic !== true) return "";
        const words = escapeHtml(mv.t("sent_automatically", "Marked as automatic by the sender"));
        return `<span role="img" title="${words}" aria-label="${words}">🤖</span>`;
    };

    // A packet from /api/packets as a row: time, channel, preset, sender and message. Its link to the
    // packet shows the icon. On phones the preset follows the channel in brackets, unless the row has
    // the class mv-channel-only: the preset is unknown, or the same as the channel.
    // Pages rely on this: the last child is the message cell, and data-time is import_time_us.
    mv.messageRow = function (packet, icon) {
        const row = document.createElement("div");
        row.dataset.time = packet.import_time_us || 0;
        const channelOnly = !packet.preset || packet.preset === packet.channel;
        row.classList.toggle("mv-channel-only", channelOnly);
        const details = mv.t("view_packet_details", "View packet details");
        row.innerHTML = `
            <span>${mv.timeHtml(packet.import_time_us)}</span>
            <span><a href="/packet/${packet.id}" title="${escapeHtml(details)}">${escapeHtml(icon)}</a>
                ${escapeHtml(mv.orMissing(packet.channel))}</span>
            <span>${escapeHtml(mv.orMissing(packet.preset))}</span>
            <span>${mv.shortNameHtml(packet.from_node_id, packet.short_name)}
                <a href="/node/${packet.from_node_id}">${escapeHtml(
                    mv.nodeName(packet.long_name, packet.from_node_id)
                )}</a> ${mv.automaticHtml(packet)}</span>
            <span>${escapeHtml(mv.payloadText(packet)).replace(/\n/g, "<br>")}</span>`;
        return row;
    };

    // Newest on top, in whatever order the answers arrive. For rows with their import_time_us as
    // data-time, such as those of mv.messageRow. Rows without one stay below the row before them.
    mv.addMessage = function (list, row) {
        const older = [...list.children].find(
            other => Number(other.dataset.time) < Number(row.dataset.time)
        );
        list.insertBefore(row, older || null);
    };

    /* ---------- Packets in a .mv-table, as on See Everything ----------
       A packet's row is followed by a row with its payload:
         <tr>...<td>${mv.packetIdHtml(packet)}</td>...<td>${mv.portHtml(packet)}</td></tr>
         <tr class="payload-row"><td class="payload-cell" colspan="7">${escapeHtml(mv.payloadText(packet))}</td></tr>
       The page loads portmaps.js for the port names. */

    const notANode = text => `<span class="fst-italic text-body-secondary">${escapeHtml(text)}</span>`;

    // A sender or receiver. Without a name, the link shows the id.
    mv.nodeLinkHtml = function (nodeId, name) {
        if (nodeId === 0xffffffff) return notANode(mv.t("all_broadcast", "All"));
        if (nodeId === 1) return notANode(mv.t("direct_to_mqtt", "direct to MQTT"));
        return `<a href="/node/${nodeId}">${escapeHtml(name || nodeId)}</a>`;
    };

    // The arrow that shows the payload row, the Packet ID as a link to the packet, and the badge with
    // the number of its gateways.
    mv.packetIdHtml = function (packet) {
        const none = (title, text) =>
            `<span class="text-body-secondary" title="${escapeHtml(title)}">${escapeHtml(text)}</span>`;
        let id;
        if (packet.packet_id) {
            id = `<a href="/packet/${packet.storage_id || packet.id}">${packet.packet_id}</a>`;
        } else if (packet.portnum === 73) {
            id = none(
                mv.t("mqtt_map_report", "MQTT map report"),
                mv.t("not_a_packet", "Not a Packet")
            );
        } else {
            id = none(mv.t("no_packet_id", "No Meshtastic packet ID"), mv.orMissing(null));
        }
        return `<span class="toggle-btn">▶</span>${id} ${mv.gatewayBadgeHtml(packet)}`.trimEnd();
    };

    // Replaces every {name} in one go, so that a value containing "{key}" or "$&" stays as it is.
    const fill = (text, values) =>
        text.replace(/\{(\w+)\}/g, (placeholder, name) => values[name] ?? placeholder);

    // Text from the sender. It stays in one pair of quotation marks, so that it cannot pass for ours:
    // one space for any white space, as many spaces would push its words to a line of their own, and
    // no characters that change the direction of writing. Some characters are blank without counting
    // as white space, such as U+2800. Right-to-left letters are isolated, or they would swap the
    // numbers after them.
    const quote = text => {
        const words = String(text)
            .replace(/[\u202a-\u202e\u2066-\u2069\u200e\u200f\u061c]/g, "")
            .replace(/[\s\x85\u2800\u115f\u1160\u3164\uffa0]+/g, " ")
            .replace(/"/g, "'");
        const rightToLeft = 
            /[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc\u{10800}-\u{10fff}\u{1e800}-\u{1efff}]/u.test(words);
        return rightToLeft ? `"\u2068${words}\u2069"` : `"${words}"`;
    };

    // Puts the size in the text, or leaves its bracket out if the size is not known.
    const withSize = (text, size) =>
        Number.isInteger(size)
            ? fill(text, {
                  size: mv.plural("payload_size", size, { one: "{n} byte", other: "{n} bytes" }),
              })
            : text.replace(/ \([^)]*\{size\}[^)]*\)/, "");

    function beaconText({ message, channel, key, region, preset, slot }) {
        const offer = [];
        if (channel !== undefined) {
            const text = key
                ? mv.t("payload_beacon_channel", "Channel {name}, key {key}")
                : mv.t("payload_beacon_no_key", "Channel {name}, no key");
            offer.push(fill(text, { name: quote(channel), key }));
        }
        if (region !== undefined) offer.push(region);
        if (preset !== undefined) offer.push(preset);
        if (slot !== undefined) {
            offer.push(fill(mv.t("payload_beacon_slot", "slot {n}"), { n: slot }));
        }
        const lines = [offer.join(", ")];
        if (message !== undefined) lines.unshift(quote(message));
        return lines.filter(Boolean).join("\n");
    }

    function storeForwardText({ message, period, saved, max, count }) {
        switch (message) {
            case "ROUTER_HEARTBEAT": {
                const minutes = Math.round((period || 0) / 60);
                if (minutes < 1) return mv.t("payload_heartbeat", "Heartbeat");
                return mv.plural("payload_heartbeat_every", minutes, {
                    one: "Heartbeat, every {n} minute",
                    other: "Heartbeat, every {n} minutes",
                });
            }
            case "ROUTER_STATS":
                if (saved === undefined) break;
                return fill(mv.t("payload_stats", "Statistics: {saved} of {max} messages saved"), {
                    saved,
                    max,
                });
            case "ROUTER_HISTORY":
                if (count === undefined) break;
                return mv.plural("payload_history", count, {
                    one: "History: {n} message follows",
                    other: "History: {n} messages follow",
                });
            case "ROUTER_TEXT_DIRECT":
            case "ROUTER_TEXT_BROADCAST":
                return mv.t("payload_replayed", "Replayed message (hidden)");
            case "ROUTER_PING":
            case "CLIENT_PING":
                return mv.t("payload_sf_ping", "Ping");
            case "ROUTER_PONG":
            case "CLIENT_PONG":
                return mv.t("payload_sf_pong", "Pong");
            case "ROUTER_BUSY":
                return mv.t("payload_sf_busy", "Busy");
            case "ROUTER_ERROR":
            case "CLIENT_ERROR":
                return mv.t("payload_sf_error", "Error");
            case "CLIENT_ABORT":
                return mv.t("payload_sf_abort", "Request to stop");
            case "CLIENT_HISTORY":
                return mv.t("payload_sf_ask_history", "Request for history");
            case "CLIENT_STATS":
                return mv.t("payload_sf_ask_stats", "Request for statistics");
        }
        return fill(mv.t("payload_sf_other", "Message {name}"), { name: message });
    }

    // `expires` is in seconds. The apps delete a waypoint by sending it again with a 1 there.
    function waypointText({ name, description, latitude, longitude, expires }) {
        const words = [name, description].filter(text => text !== undefined).map(quote);
        const parts = words.length ? [words.join(": ")] : [];
        if (latitude !== undefined) parts.push(latitude.toFixed(5), longitude.toFixed(5));
        if (expires === 1) parts.push(mv.t("payload_waypoint_deleted", "deleted"));
        else if (expires * 1000 < Date.now()) {
            parts.push(mv.t("payload_waypoint_expired", "expired"));
        }
        return parts.join(", ");
    }

    // A counter that runs has an uptime, so without one the packet holds no counts.
    function paxcounterText(details) {
        const { wifi, ble, uptime } = details;
        if (!wifi && !ble && !uptime) return mv.t("payload_pax_none", "No counts");
        return fill(mv.t("payload_pax", "{wifi} Wi-Fi and {ble} Bluetooth devices"), details);
    }

    function detailsText(details, size) {
        switch (details?.kind) {
            case "status":
            case "text":
                return quote(details.text);
            case "beacon":
                return beaconText(details);
            case "store_forward":
                return storeForwardText(details);
            case "waypoint":
                return waypointText(details);
            case "paxcounter":
                return paxcounterText(details);
            case "redacted":
                return mv.t("payload_redacted", "Direct message (hidden)");
            case "hidden":
                return mv.t("payload_hidden", "Hidden");
            case "encrypted":
                return withSize(
                    mv.t("payload_encrypted", "Encrypted, no key for it ({size})"),
                    size
                );
            case "undecoded":
                return withSize(mv.t("payload_undecoded", "Not decoded ({size})"), size);
            case "damaged":
                return withSize(mv.t("payload_damaged", "Damaged content ({size})"), size);
        }
        return "";
    }

    // What a packet from /api/packets says, as plain text with "\n" between lines. Escape it as usual.
    // It is the payload for types without `details`, for kinds that this page does not know, and for a
    // beacon or waypoint with nothing to show.
    mv.payloadText = packet =>
        detailsText(packet.details, packet.payload_size) || (packet.payload ?? "");

    // The colors of a port label, for its style attribute.
    mv.portStyle = function (portnum) {
        const color = window.PORT_COLOR_MAP[portnum] || "#6c757d";
        return `background-color:${color};color:${mv.textOn(color)}`;
    };

    // The port label, with a map pin for a position, a link for a traceroute and the sign of an
    // automatic packet.
    mv.portHtml = function (packet) {
        const { portnum } = packet;
        const payload = packet.payload || "";
        let html = `<span class="port-tag" style="${mv.portStyle(portnum)}"
            title="${escapeHtml(mv.payloadText(packet))}">${window.PORT_LABEL_MAP[portnum] || "Unknown"}</span>`;
        if (Number.isInteger(portnum)) html += ` <span class="text-body-secondary">(${portnum})</span>`;
        if (portnum === 3) {
            const latitude = payload.match(/latitude_i:\s*(-?\d+)/);
            const longitude = payload.match(/longitude_i:\s*(-?\d+)/);
            if (latitude && longitude) {
                const position = `${latitude[1] / 1e7},${longitude[1] / 1e7}`;
                html += ` <a class="ms-1" href="https://www.google.com/maps?q=${position}"
                    target="_blank" rel="noopener">📍</a>`;
            }
        }
        if (portnum === 70) {
            const traceId = payload.match(/ID:\s*(\d+)/i)?.[1] || packet.id;
            html += ` <a class="ms-1" href="/traceroute/${traceId}">⮕</a>`;
        }
        return `${html} ${mv.automaticHtml(packet)}`;
    };

    document.addEventListener("click", event => {
        const button = event.target.closest(".mv-table .toggle-btn");
        if (!button) return;
        const expanded = button.closest("tr").classList.toggle("expanded");
        button.textContent = expanded ? "▼" : "▶";
    });

    /* ---------- The gateways that received a packet ---------- */

    const MAX_LISTED_GATEWAYS = 100; // a forged packet can have thousands

    const receivedBy = count => count
        ? mv.plural("received_by_n", count, {
            one: "Received by {n} gateway",
            other: "Received by {n} gateways",
        })
        : mv.t("gateways_none", "No other gateway reported it.");

    function fillGatewayBadge(badge, count) {
        const words = "words" in badge.dataset;
        badge.dataset.count = count;
        badge.classList.toggle("mv-none", count === 0);
        badge.textContent = `📡 ${words
            ? mv.plural("gateways_n", count, { one: "{n} gateway", other: "{n} gateways" })
            : count}`;
        badge.title = receivedBy(count);
        badge.setAttribute("aria-label", badge.title);
    }

    // The badge with the number of gateways of a packet from /api/packets, or "" if it has none, as
    // a map report and the packets of an older server. The sender's own gateway does not count. A
    // click lists the gateways. "words" adds the word "gateways", for pages with room for it.
    mv.gatewayBadgeHtml = function (packet, { words = false } = {}) {
        if (typeof packet.gateways !== "number") return "";
        const badge = document.createElement("button");
        badge.type = "button";
        badge.className = "mv-badge mv-gateways";
        badge.dataset.gateways = packet.id;
        badge.dataset.from = packet.from_node_id;
        if (words) badge.dataset.words = "";
        fillGatewayBadge(badge, packet.gateways);
        return badge.outerHTML;
    };

    // Reports arrive late, so the number of a packet can grow. It never goes down: a lower one comes
    // from an older answer. The badge stays the same element and keeps the focus.
    mv.updateGatewayBadge = function (root, packet) {
        const badge = root.querySelector(`[data-gateways="${Number(packet.id)}"]`);
        if (badge && packet.gateways > Number(badge.dataset.count)) fillGatewayBadge(badge, packet.gateways);
    };

    let gatewaysPop = null;
    let gatewaysAsked = 0; // answers to an earlier click are dropped

    function gatewaysPopup() {
        if (gatewaysPop) return gatewaysPop;
        gatewaysPop = document.createElement("div");
        gatewaysPop.className = "mv-pop";
        gatewaysPop.id = "gateways-pop";
        gatewaysPop.hidden = true;
        const headings = [mv.t("gateway", "Gateway"), mv.t("hops", "Hops"), mv.t("snr", "SNR")];
        gatewaysPop.innerHTML = `
            <div class="mv-card">
                <div class="mv-wrap"><table class="mv-table">
                    <thead><tr>${headings.map(text => `<th>${escapeHtml(text)}</th>`).join("")}</tr></thead>
                    <tbody></tbody>
                </table></div>
                <p class="mv-empty"></p>
                <a>🔎 ${escapeHtml(baseText("view_packet_details", "View packet details"))}</a>
            </div>`;
        document.body.append(gatewaysPop);
        return gatewaysPop;
    }

    // null if the radio did not say how many hops it allowed at the start.
    const hopsOf = ({ hop_start: start, hop_limit: limit }) =>
        start > 0 && typeof limit === "number" ? Math.max(0, start - limit) : null;

    // The nearest first, then the best SNR.
    const byReception = (a, b) =>
        (hopsOf(a) ?? Infinity) - (hopsOf(b) ?? Infinity) || (b.rx_snr ?? -Infinity) - (a.rx_snr ?? -Infinity) || 0;

    // The short name and the link of a gateway, for a table cell of the class "mv-gateway".
    mv.gatewayHtml = ({ node_id: id, long_name: longName, short_name: shortName }) =>
        `${mv.shortNameHtml(id, shortName)} <a href="/node/${id}">${escapeHtml(mv.nodeName(longName, id))}</a>`;

    function gatewayRow(report) {
        const hops = hopsOf(report);
        let distance = mv.orMissing(hops);
        if (hops === 0) distance = mv.t("relay_direct", "Direct");
        else if (hops) distance = mv.plural("hops_n", hops, { one: "{n} hop", other: "{n} hops" });
        return `
            <tr>
                <td class="mv-gateway">${mv.gatewayHtml(report)}</td>
                <td>${escapeHtml(distance)}</td>
                <td>${mv.signalHtml(report.rx_snr, report.rx_rssi, report.preset)}</td>
            </tr>`;
    }

    async function openGateways(badge) {
        const asked = ++gatewaysAsked;
        const { gateways: id, from } = badge.dataset;
        const pop = gatewaysPopup();
        const [table, note] = [pop.querySelector(".mv-wrap"), pop.querySelector(".mv-empty")];
        const show = (rows, text) => {
            table.hidden = !rows;
            note.hidden = !text;
            table.querySelector("tbody").innerHTML = rows;
            note.textContent = text;
        };
        show("", mv.t("loading_gateways", "Loading gateways..."));
        pop.querySelector(".mv-card > a").href = `/packet/${id}`;
        mv.openPopup(pop, badge.title);
        const isOld = () => asked !== gatewaysAsked || pop.hidden;
        let seen;
        try {
            ({ seen } = await mv.fetchJson(`/api/packets_seen/${id}`));
        } catch (error) {
            console.error("Failed to load the gateways of the packet:", id, error);
            if (!isOld()) show("", mv.t("gateways_failed", "Couldn't load the gateways."));
            return;
        }
        if (isOld()) return;
        const best = new Map(); // gateway -> its best report
        for (const report of seen.sort(byReception)) {
            if (String(report.node_id) !== from && !best.has(report.node_id)) best.set(report.node_id, report);
        }
        if (!best.size && Number(badge.dataset.count)) {
            // The cleanup deletes the reports together with the packet.
            return show("", mv.t("gateways_gone", "The reports are no longer stored."));
        }
        mv.updateGatewayBadge(document, { id, gateways: best.size });
        titlePopup(pop, receivedBy(best.size));
        show([...best.values()].slice(0, MAX_LISTED_GATEWAYS).map(gatewayRow).join(""), "");
    }

    document.addEventListener("click", event => {
        const badge = event.target.closest("[data-gateways]");
        if (badge) openGateways(badge);
    });

    /* ---------- Start ---------- */

    const pageParsed = new Promise(resolve =>
        document.addEventListener("DOMContentLoaded", resolve, { once: true })
    );

    mv.ready = (async () => {
        try {
            await configLoaded;
            document.documentElement.lang = mv.config.site.language || "en";
            const [base, page] = await Promise.all([loadSection("base"), loadSection(langSection)]);
            baseTexts = base;
            texts = { ...base, ...page };
            await pageParsed;
            renderFrame();
            showErrorLine();
            if (langSection) mv.translate();
            // For every map made after mv.ready.
            L.Control.Zoom.mergeOptions({
                zoomInTitle: mv.t("zoom_in", "Zoom in"),
                zoomOutTitle: mv.t("zoom_out", "Zoom out"),
            });
        } catch (error) {
            console.error("Failed to set up the page:", error);
        } finally {
            await pageParsed;
            document.body.classList.add("ready");
        }
    })();
})();
