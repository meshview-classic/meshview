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
    window._siteConfigPromise = configLoaded; // for pages that do not use mv.ready yet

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

    /* ---------- Times: microseconds since 1970, in the browser's language and zone ---------- */

    function formatDate(us, options) {
        return Number(us) > 0 ? new Date(us / 1000).toLocaleString([], options) : "—";
    }

    mv.formatTime = us =>
        formatDate(us, {
            month: "numeric",
            day: "numeric",
            hour: "numeric",
            minute: "2-digit",
            second: "2-digit",
        });

    mv.formatFullTime = us =>
        formatDate(us, {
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
            : "—";

    mv.timeAgo = function (us) {
        if (!(Number(us) > 0)) return "—";
        const minutes = Math.floor((Date.now() - us / 1000) / 60000);
        if (minutes < 1) return mv.t("time_just_now", "just now");
        if (minutes < 60) return `${minutes} ${mv.t("time_min_ago", "min ago")}`;
        const hours = Math.floor(minutes / 60);
        if (hours < 24) return `${hours} ${mv.t("time_hr_ago", "hr ago")}`;
        const days = Math.floor(hours / 24);
        if (days === 1) return `1 ${mv.t("time_day_ago", "day ago")}`;
        return `${days} ${mv.t("time_days_ago", "days ago")}`;
    };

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
        const text = String(title ?? "");
        const close = head.querySelector(".btn-close");
        head.querySelector("strong").textContent = text;
        close.setAttribute("aria-label", mv.t("close", "Close"));
        el.setAttribute("role", "dialog");
        el.setAttribute("aria-modal", "true");
        el.setAttribute("aria-label", text);
        el.hidden = false;
        close.focus();
    };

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

    mv.note = function (button, text) {
        const note = addNote(button, text);
        setTimeout(() => note.remove(), 5000);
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

    /* ---------- Messages: rows of a .mv-messages list, on Chat and Weekly Net ---------- */

    mv.nodeName = (longName, nodeId) =>
        (longName || "").trim() || `${mv.t("node_fallback", "Node")} ${nodeId}`;

    // A packet from /api/packets as a row. Its link to the packet shows the icon.
    // Pages rely on this: the last child is the message cell, and data-time is import_time_us.
    mv.messageRow = function (packet, icon) {
        const row = document.createElement("div");
        row.dataset.time = packet.import_time_us || 0;
        const details = mv.t("view_packet_details", "View packet details");
        row.innerHTML = `
            <span>${mv.timeHtml(packet.import_time_us)}</span>
            <span><a href="/packet/${packet.id}" title="${escapeHtml(details)}">${escapeHtml(icon)}</a>
                ${escapeHtml(packet.channel || "—")}</span>
            <span><a href="/node/${packet.from_node_id}">${escapeHtml(
                mv.nodeName(packet.long_name, packet.from_node_id)
            )}</a></span>
            <span>${escapeHtml(packet.payload).replace(/\n/g, "<br>")}</span>`;
        return row;
    };

    // Newest on top, in whatever order the answers arrive. For rows made by mv.messageRow.
    mv.addMessage = function (list, row) {
        const older = [...list.children].find(
            other => Number(other.dataset.time) < Number(row.dataset.time)
        );
        list.insertBefore(row, older || null);
    };

    /* ---------- Start ---------- */

    const pageParsed = new Promise(resolve =>
        document.addEventListener("DOMContentLoaded", resolve, { once: true })
    );

    mv.ready = (async () => {
        try {
            await configLoaded;
            const [base, page] = await Promise.all([loadSection("base"), loadSection(langSection)]);
            baseTexts = base;
            texts = { ...base, ...page };
            await pageParsed;
            renderFrame();
            showErrorLine();
            if (langSection) mv.translate();
        } catch (error) {
            console.error("Failed to set up the page:", error);
        } finally {
            await pageParsed;
            document.body.classList.add("ready");
        }
    })();
})();
