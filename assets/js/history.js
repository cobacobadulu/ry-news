
/* =========================================
   RY NEWS - GOLD INTELLIGENCE
   Signal History Manager
========================================= */

"use strict";

const RYHistory = (() => {

    const CONFIG = {
        historyURL: "data/signal-history.json",
        timezone: "Asia/Jakarta",
        supportedEvents: ["NFP", "CPI", "PPI", "PCE", "FOMC"],
        supportedSignals: ["BUY", "SELL", "WAIT"],
        supportedModes: ["PRE_NEWS", "POST_NEWS", "HISTORICAL"],
        maxRecords: 5000
    };

    let records = [];
    let initialized = false;

    const historyList = document.getElementById("history-list");


    /* =====================================
       HELPERS
    ===================================== */

    function createId() {
        return "ry-" +
            Date.now().toString(36) +
            "-" +
            Math.random().toString(36).slice(2, 9);
    }


    function parseTimestamp(record) {
        if (record.timestamp) {
            const date = new Date(record.timestamp);

            if (!Number.isNaN(date.getTime())) {
                return date;
            }
        }

        if (record.date && record.time) {
            const timezone =
                record.timezone === "UTC" ? "+00:00" : "+07:00";

            const date = new Date(
                `${record.date}T${record.time}:00${timezone}`
            );

            if (!Number.isNaN(date.getTime())) {
                return date;
            }
        }

        return null;
    }


    function formatWIB(timestamp) {
        const date = new Date(timestamp);

        if (Number.isNaN(date.getTime())) {
            return "Invalid date";
        }

        return new Intl.DateTimeFormat("id-ID", {
            timeZone: CONFIG.timezone,
            day: "2-digit",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
            hour12: false
        }).format(date) + " WIB";
    }


    function normalizeMode(record) {
        const mode = String(record.mode || "")
            .toUpperCase();

        if (CONFIG.supportedModes.includes(mode)) {
            return mode;
        }

        const status = String(record.status || "")
            .toUpperCase();

        if (status === "HISTORICAL") {
            return "HISTORICAL";
        }

        return "POST_NEWS";
    }


    function normalizeRecord(record) {
        if (!record || typeof record !== "object") {
            return null;
        }

        const direction = String(
            record.direction || record.signal || ""
        ).toUpperCase();

        const event = String(record.event || "")
            .toUpperCase();

        const timestamp = parseTimestamp(record);

        if (!CONFIG.supportedSignals.includes(direction)) {
            return null;
        }

        if (!CONFIG.supportedEvents.includes(event)) {
            return null;
        }

        if (!timestamp) {
            return null;
        }

        const eventTimestamp = record.eventTimestamp
            ? new Date(record.eventTimestamp)
            : null;

        return {
            id: String(record.id || createId()),

            timestamp: timestamp.toISOString(),

            eventTimestamp:
                eventTimestamp &&
                !Number.isNaN(eventTimestamp.getTime())
                    ? eventTimestamp.toISOString()
                    : null,

            event,
            direction,

            mode: normalizeMode(record),

            status: String(
                record.status || "RECORDED"
            ).toUpperCase(),

            reason: String(record.reason || ""),

            source: String(
                record.source || "UNSPECIFIED"
            ).toUpperCase(),

            score: Number.isFinite(Number(record.score))
                && record.score !== null
                && record.score !== ""
                    ? Number(record.score)
                    : null
        };
    }


    /* =====================================
       DUPLICATE CHECK
    ===================================== */

    function isDuplicate(record) {
        return records.some(item => {

            if (item.id === record.id) {
                return true;
            }

            return (
                item.timestamp === record.timestamp &&
                item.event === record.event &&
                item.direction === record.direction &&
                item.mode === record.mode &&
                item.source === record.source
            );
        });
    }


    /* =====================================
       SORT RECORDS
    ===================================== */

    function sortRecords() {
        records.sort((a, b) =>
            new Date(b.timestamp) - new Date(a.timestamp)
        );

        records = records.slice(0, CONFIG.maxRecords);
    }


    /* =====================================
       RENDER HISTORY
    ===================================== */

    function render() {
        if (!historyList) return;

        if (!records.length) {
            historyList.innerHTML = `
                <div class="empty-state">
                    No historical signals available yet.
                </div>
            `;
            return;
        }

        historyList.replaceChildren();

        records.forEach(record => {

            const row = document.createElement("div");
            row.className = "history-row";

            const date = document.createElement("span");
            date.textContent = formatWIB(record.timestamp);

            const event = document.createElement("span");
            event.textContent = record.event;

            const signal = document.createElement("strong");
            signal.textContent = record.direction;

            signal.className =
                record.direction === "BUY" ? "signal-buy" :
                record.direction === "SELL" ? "signal-sell" :
                "signal-wait";

            const mode = document.createElement("span");
            mode.className = "history-mode";
            mode.textContent =
                record.mode.replace("_", "-");

            const status = document.createElement("span");
            status.className = "history-status";
            status.textContent = record.status;

            row.append(date, event, signal, mode, status);

            historyList.appendChild(row);
        });
    }


    /* =====================================
       LOAD JSON HISTORY
    ===================================== */

    async function load() {
        try {
            const response = await fetch(
                CONFIG.historyURL,
                { cache: "no-store" }
            );

            if (!response.ok) {
                throw new Error(
                    `History request failed: ${response.status}`
                );
            }

            const data = await response.json();

            if (!Array.isArray(data)) {
                throw new Error(
                    "Invalid history JSON format."
                );
            }

            records = data
                .map(normalizeRecord)
                .filter(Boolean);

            sortRecords();
            render();

            initialized = true;

            console.log(
                `RY News: ${records.length} history records loaded.`
            );

            return records;

        } catch (error) {
            console.warn(
                "RY News History:",
                error.message
            );

            records = [];
            render();

            initialized = true;

            return [];
        }
    }


    /* =====================================
       ADD NEW RECORD
    ===================================== */

    function add(record) {
        const normalized = normalizeRecord(record);

        if (!normalized) {
            console.warn(
                "RY News: Invalid history record."
            );
            return false;
        }

        if (isDuplicate(normalized)) {
            console.warn(
                "RY News: Duplicate record ignored."
            );
            return false;
        }

        records.unshift(normalized);

        sortRecords();
        render();

        return true;
    }


    /* =====================================
       EXPORT JSON BACKUP
    ===================================== */

    function exportJSON() {
        const content = JSON.stringify(
            records,
            null,
            2
        );

        const blob = new Blob(
            [content],
            { type: "application/json" }
        );

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;
        link.download = "ry-news-signal-history.json";

        document.body.appendChild(link);
        link.click();
        link.remove();

        URL.revokeObjectURL(url);
    }


    /* =====================================
       FILTER BY DATE
    ===================================== */

    function getByDate(startDate, endDate) {
        const start = new Date(startDate);
        const end = new Date(endDate);

        if (
            Number.isNaN(start.getTime()) ||
            Number.isNaN(end.getTime())
        ) {
            return [];
        }

        return records.filter(record => {
            const timestamp = new Date(record.timestamp);

            return timestamp >= start &&
                timestamp <= end;
        });
    }


    /* =====================================
       FILTER BY MODE
    ===================================== */

    function getByMode(mode) {
        const normalizedMode = String(mode || "")
            .toUpperCase();

        return records.filter(record =>
            record.mode === normalizedMode
        );
    }


    /* =====================================
       PUBLIC API
    ===================================== */

    return {
        load,
        add,
        render,
        exportJSON,
        getByDate,
        getByMode,

        getAll() {
            return [...records];
        },

        isInitialized() {
            return initialized;
        }
    };

})();


/* =========================================
   INITIALIZE HISTORY
========================================= */

document.addEventListener("DOMContentLoaded", () => {
    RYHistory.load();
});
