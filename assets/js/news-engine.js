/* =========================================
   RY NEWS - GOLD INTELLIGENCE
   Economic News Analysis Engine
========================================= */

"use strict";

const RYNewsEngine = (() => {

    /* =====================================
       CONFIGURATION
    ===================================== */

    const CONFIG = {
        supportedEvents: ["NFP", "CPI", "PPI", "PCE", "FOMC"],

        // Minimum difference between actual and forecast.
        thresholds: {
            NFP: 25,
            CPI: 0.1,
            PPI: 0.1,
            PCE: 0.1
        },

        timezone: "Asia/Jakarta"
    };


    /* =====================================
       EVENT NORMALIZATION
    ===================================== */

    function normalizeEvent(event) {
        const value = String(event || "")
            .trim()
            .toUpperCase();

        const aliases = {
            "NONFARM PAYROLLS": "NFP",
            "NON-FARM PAYROLLS": "NFP",
            "CONSUMER PRICE INDEX": "CPI",
            "PRODUCER PRICE INDEX": "PPI",
            "PERSONAL CONSUMPTION EXPENDITURES": "PCE",
            "FEDERAL RESERVE": "FOMC",
            "FEDERAL OPEN MARKET COMMITTEE": "FOMC"
        };

        return aliases[value] || value;
    }


    /* =====================================
       VALIDATION
    ===================================== */

    function validateData(data) {
        if (!data || typeof data !== "object") {
            return "Invalid news data.";
        }

        const event = normalizeEvent(data.event);

        if (!CONFIG.supportedEvents.includes(event)) {
            return "Unsupported economic event.";
        }

        if (event === "FOMC") {
            if (!["HAWKISH", "DOVISH"].includes(
                String(data.tone || "").toUpperCase()
            )) {
                return "FOMC tone is not confirmed.";
            }

            return null;
        }

        const actual = Number(data.actual);
        const forecast = Number(data.forecast);

        if (
            data.actual === null ||
            data.actual === undefined ||
            data.forecast === null ||
            data.forecast === undefined ||
            !Number.isFinite(actual) ||
            !Number.isFinite(forecast)
        ) {
            return "Actual and forecast data are required.";
        }

        return null;
    }


    /* =====================================
       ECONOMIC DATA INTERPRETATION
    ===================================== */

    function analyzeEconomicData(data) {
        const event = normalizeEvent(data.event);

        const actual = Number(data.actual);
        const forecast = Number(data.forecast);

        const difference = actual - forecast;
        const threshold = CONFIG.thresholds[event];

        if (Math.abs(difference) < threshold) {
            return {
                bias: "NEUTRAL",
                expectedGold: "WAIT",
                difference,
                reason: `${event} result is too close to forecast.`
            };
        }

        let expectedGold;

        if (event === "NFP") {
            // Stronger employment data generally pressures gold.
            expectedGold = difference > 0 ? "DOWN" : "UP";
        } else {
            // Higher inflation generally pressures gold
            // through expectations of tighter monetary policy.
            expectedGold = difference > 0 ? "DOWN" : "UP";
        }

        return {
            bias: difference > 0 ? "ABOVE_FORECAST" : "BELOW_FORECAST",
            expectedGold,
            difference,
            reason: `${event} actual result was ${
                difference > 0 ? "above" : "below"
            } forecast.`
        };
    }


    /* =====================================
       FOMC INTERPRETATION
    ===================================== */

    function analyzeFOMC(data) {
        const tone = String(data.tone).toUpperCase();

        if (tone === "HAWKISH") {
            return {
                bias: "HAWKISH",
                expectedGold: "DOWN",
                reason: "Hawkish Fed communication may pressure gold."
            };
        }

        return {
            bias: "DOVISH",
            expectedGold: "UP",
            reason: "Dovish Fed communication may support gold."
        };
    }


    /* =====================================
       MARKET REACTION CONFIRMATION
    ===================================== */

    function confirmMarketReaction(expectedGold, reaction) {
        if (!reaction || typeof reaction !== "object") {
            return {
                confirmed: false,
                reason: "Market reaction data is unavailable."
            };
        }

        const direction = String(reaction.gold || "").toUpperCase();

        if (!["UP", "DOWN"].includes(direction)) {
            return {
                confirmed: false,
                reason: "Gold price reaction is not confirmed."
            };
        }

        if (direction !== expectedGold) {
            return {
                confirmed: false,
                reason: "Gold price reaction contradicts the news bias."
            };
        }

        return {
            confirmed: true,
            direction,
            reason: "Gold price reaction confirms the news bias."
        };
    }


    /* =====================================
       MAIN ANALYSIS
    ===================================== */

    function analyze(data) {
        const validationError = validateData(data);

        if (validationError) {
            return {
                direction: "WAIT",
                event: normalizeEvent(data?.event),
                status: "DATA_UNAVAILABLE",
                reason: validationError,
                timestamp: new Date().toISOString()
            };
        }

        const event = normalizeEvent(data.event);

        const newsAnalysis = event === "FOMC"
            ? analyzeFOMC(data)
            : analyzeEconomicData(data);

        if (newsAnalysis.expectedGold === "WAIT") {
            return {
                direction: "WAIT",
                event,
                status: "NO_CLEAR_SURPRISE",
                reason: newsAnalysis.reason,
                timestamp: new Date().toISOString()
            };
        }

        const confirmation = confirmMarketReaction(
            newsAnalysis.expectedGold,
            data.marketReaction
        );

        if (!confirmation.confirmed) {
            return {
                direction: "WAIT",
                event,
                status: "WAITING_CONFIRMATION",
                reason: `${newsAnalysis.reason} ${confirmation.reason}`,
                timestamp: new Date().toISOString()
            };
        }

        const direction =
            confirmation.direction === "UP" ? "BUY" : "SELL";

        return {
            direction,
            event,
            status: "CONFIRMED",
            bias: newsAnalysis.bias,
            reason: `${newsAnalysis.reason} ${confirmation.reason}`,
            timestamp: new Date().toISOString()
        };
    }


    /* =====================================
       PUBLISH RESULT TO DASHBOARD
    ===================================== */

    function publish(data) {
        const result = analyze(data);

        if (typeof RYDashboard !== "undefined") {
            RYDashboard.updateSignal({
                direction: result.direction,
                timestamp: result.timestamp,
                event: result.event || "Unknown event",
                status: result.status,
                reason: result.reason
            });
        }

        console.log("RY News Analysis:", result);

        return result;
    }


    /* =====================================
       PUBLIC FUNCTIONS
    ===================================== */

    return {
        analyze,
        publish,
        normalizeEvent
    };

})();


/* =========================================
   ENGINE READY
========================================= */

console.log("RY News: Economic News Engine initialized.");
