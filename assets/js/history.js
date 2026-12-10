/* =========================================
   RY NEWS - GOLD INTELLIGENCE
   Signal History Manager
========================================= */

"use strict";

const RYHistory = (() => {

    /* =====================================
       CONFIGURATION
    ===================================== */

    const CONFIG = {
        historyURL: "data/signal-history.json",
        timezone: "Asia/Jakarta",
        supportedEvents: ["NFP", "CPI", "PPI", "PCE", "FOMC"],
        supportedSignals: ["BUY", "SELL", "WAIT"],
        maxRecords: 5000
    };


    /* =====================================
       STATE
    ===================================== */

    let records = [];
    let initialized = false;


    /* =====================================
       DOM ELEMENTS
    ===================================== */

    const historyList = document.getElementById("history-list");


    /* =====================================
       HELPERS
    ===================================== */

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


    function normalizeRecord(record) {
        if (!record || typeof record !== "object") {
            return null;
        }

        const direction = String(record.direction || "")
            .toUpperCase();

        const event = String(record.event || "")
            .toUpperCase();

        const timestamp = new Date(record.timestamp);

        if (!CONFIG.supportedSignals.includes(direction)) {
            return null;
        }

        if (!CONFIG.supportedEvents.includes(event)) {
            return null;
        }

        if (Number.isNaN(timestamp.getTime())) {
            return null;
        }

        return {
            id: String(record.id || createId()),
            timestamp: timestamp.toISOString(),
            event,
            direction,
            status: String(record.status || "RECORDED"),
            reason: String(record.reason || ""),
            source: String(record.source || "UNSPECIFIED")
        };
    }


    function createId() {
        return "ry-" +
            Date.now().toString(36) +
            "-" +
            Math.random().toString(36).slice(2, 9);
    }


    /* =====================================
       DUPLICATE CHECK
    ===================================== */

    function isDuplicate(record) {
        return records.some(item =>
            item.id === record.id ||
            (
                item.timestamp === record.timestamp &&
                item.event === record.event &&
                item.direction === record.direction
            )
        );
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
                    No verified historical signals available yet.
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

            row.append(date, event, signal);
            historyList.appendChild(row);
        });
    }


    /* =====================================
       LOAD JSON HISTORY
    ===================================== */

    async function load() {
        try {
            const response = await fetch(CONFIG.historyURL, {
                cache: "no-store"
            });

            if (!response.ok) {
                throw new Error(
                    `History request failed: ${response.status}`
                );
            }

            const data = await response.json();

            if (!Array.isArray(data)) {
                throw new Error("Invalid history JSON format.");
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
            console.warn("RY News History:", error.message);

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
            console.warn("RY News: Invalid history record.");
            return false;
        }

        if (isDuplicate(normalized)) {
            console.warn("RY News: Duplicate record ignored.");
            return false;
        }

        records.unshift(normalized);

        sortRecords();
        render();

        return true;
    }


    /* =====================================
       SAVE LOCAL BACKUP
    ===================================== */

    function exportJSON() {
        const content = JSON.stringify(records, null, 2);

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
       FILTER HISTORY BY DATE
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

            return timestamp >= start && timestamp <= end;
        });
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
