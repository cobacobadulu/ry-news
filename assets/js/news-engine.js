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

        thresholds: {
            NFP: 25,
            CPI: 0.1,
            PPI: 0.1,
            PCE: 0.1
        },

        timezone: "Asia/Jakarta",

        // Mencegah pencatatan hasil yang sama berulang.
        duplicateWindowMinutes: 5
    };

    const publishedKeys = new Set();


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
       HELPERS
    ===================================== */

    function validNumber(value) {
        if (
            value === null ||
            value === undefined ||
            value === ""
        ) {
            return null;
        }

        const number = Number(value);

        return Number.isFinite(number) ? number : null;
    }


    function createResult(data) {
        return {
            direction: data.direction || "WAIT",
            event: normalizeEvent(data.event),
            mode: data.mode || "POST_NEWS",
            status: data.status || "WAITING",
            bias: data.bias || "NEUTRAL",
            reason: data.reason || "",
            timestamp: new Date().toISOString(),
            source: data.source || "RY_NEWS_ENGINE"
        };
    }


    /* =====================================
       PRE-NEWS ANALYSIS
    ===================================== */

    function analyzePreNews(data) {
        if (!data || typeof data !== "object") {
            return createResult({
                status: "DATA_UNAVAILABLE",
                reason: "Pre-news analysis data is unavailable."
            });
        }

        const event = normalizeEvent(data.event);

        if (!CONFIG.supportedEvents.includes(event)) {
            return createResult({
                event,
                mode: "PRE_NEWS",
                status: "INVALID_EVENT",
                reason: "Unsupported economic event."
            });
        }

        const factors = data.factors || {};

        const weights = {
            gold_trend: 2,
            usd_trend: -1,
            yields_trend: -1,
            technical_bias: 1
        };

        let score = 0;
        let factorsUsed = 0;
        const details = [];

        const goldTrend = String(
            factors.gold_trend || ""
        ).toUpperCase();

        if (["UP", "DOWN"].includes(goldTrend)) {
            const value = goldTrend === "UP" ? 1 : -1;

            score += value * weights.gold_trend;
            factorsUsed++;

            details.push({
                factor: "gold_trend",
                value: goldTrend
            });
        }

        const usdTrend = String(
            factors.usd_trend || ""
        ).toUpperCase();

        if (["UP", "DOWN"].includes(usdTrend)) {
            const value = usdTrend === "UP" ? 1 : -1;

            score += value * weights.usd_trend;
            factorsUsed++;

            details.push({
                factor: "usd_trend",
                value: usdTrend
            });
        }

        const yieldsTrend = String(
            factors.yields_trend || ""
        ).toUpperCase();

        if (["UP", "DOWN"].includes(yieldsTrend)) {
            const value = yieldsTrend === "UP" ? 1 : -1;

            score += value * weights.yields_trend;
            factorsUsed++;

            details.push({
                factor: "yields_trend",
                value: yieldsTrend
            });
        }

        const technicalBias = String(
            factors.technical_bias || ""
        ).toUpperCase();

        if (["BUY", "SELL"].includes(technicalBias)) {
            score += technicalBias === "BUY" ? 1 : -1;
            factorsUsed++;

            details.push({
                factor: "technical_bias",
                value: technicalBias
            });
        }

        if (factorsUsed < 3) {
            return createResult({
                event,
                mode: "PRE_NEWS",
                status: "INSUFFICIENT_DATA",
                reason: "At least three valid market factors are required."
            });
        }

        let direction = "WAIT";

        if (score >= 3) {
            direction = "BUY";
        } else if (score <= -3) {
            direction = "SELL";
        }

        return createResult({
            event,
            mode: "PRE_NEWS",
            direction,
            status: direction === "WAIT"
                ? "NEUTRAL_BIAS"
                : "PRELIMINARY",
            bias: direction,
            reason: `Pre-news score: ${score}. ${factorsUsed} market factors evaluated.`,
            score,
            factorsUsed,
            factorDetails: details
        });
    }


    /* =====================================
       POST-NEWS VALIDATION
    ===================================== */

    function validatePostNews(data) {
        if (!data || typeof data !== "object") {
            return "Invalid news data.";
        }

        const event = normalizeEvent(data.event);

        if (!CONFIG.supportedEvents.includes(event)) {
            return "Unsupported economic event.";
        }

        if (event === "FOMC") {
            const tone = String(data.tone || "")
                .toUpperCase();

            if (!["HAWKISH", "DOVISH"].includes(tone)) {
                return "FOMC tone is not confirmed.";
            }

            return null;
        }

        const actual = validNumber(data.actual);
        const forecast = validNumber(data.forecast);

        if (actual === null || forecast === null) {
            return "Actual and forecast data are required.";
        }

        return null;
    }


    /* =====================================
       ECONOMIC DATA INTERPRETATION
    ===================================== */

    function analyzeEconomicData(data) {
        const event = normalizeEvent(data.event);

        const actual = validNumber(data.actual);
        const forecast = validNumber(data.forecast);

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

        const expectedGold = difference > 0
            ? "DOWN"
            : "UP";

        return {
            bias: difference > 0
                ? "ABOVE_FORECAST"
                : "BELOW_FORECAST",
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
        const tone = String(data.tone || "")
            .toUpperCase();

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

        const direction = String(
            reaction.gold || ""
        ).toUpperCase();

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
       POST-NEWS ANALYSIS
    ===================================== */

    function analyzePostNews(data) {
        const validationError = validatePostNews(data);

        if (validationError) {
            return createResult({
                event: data?.event,
                mode: "POST_NEWS",
                status: "DATA_UNAVAILABLE",
                reason: validationError
            });
        }

        const event = normalizeEvent(data.event);

        const newsAnalysis = event === "FOMC"
            ? analyzeFOMC(data)
            : analyzeEconomicData(data);

        if (newsAnalysis.expectedGold === "WAIT") {
            return createResult({
                event,
                mode: "POST_NEWS",
                status: "NO_CLEAR_SURPRISE",
                reason: newsAnalysis.reason
            });
        }

        const confirmation = confirmMarketReaction(
            newsAnalysis.expectedGold,
            data.marketReaction
        );

        if (!confirmation.confirmed) {
            return createResult({
                event,
                mode: "POST_NEWS",
                status: "WAITING_CONFIRMATION",
                bias: newsAnalysis.bias,
                reason: `${newsAnalysis.reason} ${confirmation.reason}`
            });
        }

        const direction =
            confirmation.direction === "UP"
                ? "BUY"
                : "SELL";

        return createResult({
            event,
            mode: "POST_NEWS",
            direction,
            status: "CONFIRMED",
            bias: newsAnalysis.bias,
            reason: `${newsAnalysis.reason} ${confirmation.reason}`
        });
    }


    /* =====================================
       MAIN ANALYSIS
    ===================================== */

    function analyze(data) {
        const mode = String(
            data?.mode || "POST_NEWS"
        ).toUpperCase();

        if (mode === "PRE_NEWS") {
            return analyzePreNews(data);
        }

        if (mode === "POST_NEWS") {
            return analyzePostNews(data);
        }

        return createResult({
            event: data?.event,
            mode,
            status: "INVALID_MODE",
            reason: "Analysis mode must be PRE_NEWS or POST_NEWS."
        });
    }


    /* =====================================
       HISTORY PUBLISHING
    ===================================== */

    function publishHistory(result) {
        if (
            typeof RYHistory === "undefined" ||
            !RYHistory.isInitialized()
        ) {
            return false;
        }

        if (
            !["BUY", "SELL", "WAIT"].includes(result.direction) ||
            !CONFIG.supportedEvents.includes(result.event)
        ) {
            return false;
        }

        const key = [
            result.mode,
            result.event,
            result.direction,
            result.status,
            result.timestamp.slice(0, 16)
        ].join("-");

        if (publishedKeys.has(key)) {
            return false;
        }

        const added = RYHistory.add({
            timestamp: result.timestamp,
            event: result.event,
            direction: result.direction,
            status: result.status,
            reason: result.reason,
            source: result.source
        });

        if (added) {
            publishedKeys.add(key);
        }

        return added;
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

        if (result.status === "CONFIRMED") {
            publishHistory(result);
        }

        console.log("RY News Analysis:", result);

        return result;
    }


    /* =====================================
       PUBLIC API
    ===================================== */

    return {
        analyze,
        analyzePreNews,
        analyzePostNews,
        publish,
        normalizeEvent
    };

})();


/* =========================================
   ENGINE READY
========================================= */

console.log(
    "RY News: Economic News Engine initialized."
);
