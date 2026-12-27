// Purpose: classify the EOD date using India's calendar, independently of holdings.
// Input: an ISO date and optional current instant. Output: date/age/status metadata.
// Run: loaded by index.html; verify with node --test tests/test_market_data_freshness.cjs.
const MarketFreshness = (() => {
  const WARNING_AFTER_DAYS = 3;
  const DAY_MS = 86400000;
  const indiaDate = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit",
  });

  function dateNumber(value) {
    if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
    const timestamp = Date.parse(`${value}T00:00:00Z`);
    if (!Number.isFinite(timestamp) || new Date(timestamp).toISOString().slice(0, 10) !== value) return null;
    return timestamp / DAY_MS;
  }

  function evaluate(asOf, now = new Date()) {
    const date = dateNumber(asOf);
    if (date === null) {
      return { status: "unavailable", asOf: null, ageDays: null,
        label: "Date unavailable", explanation: "The EOD date is missing or invalid. Verify market prices against official exchange data." };
    }
    if (!(now instanceof Date) || !Number.isFinite(now.getTime())) {
      return { status: "unavailable", asOf, ageDays: null,
        label: "Age unavailable", explanation: "The current date could not be checked. Verify market prices against official exchange data." };
    }
    const parts = Object.fromEntries(indiaDate.formatToParts(now).map(part => [part.type, part.value]));
    const today = dateNumber(`${parts.year}-${parts.month}-${parts.day}`);
    const ageDays = today - date;
    if (ageDays < 0) {
      return { status: "unavailable", asOf, ageDays,
        label: "Date needs review", explanation: "The EOD date is in the future in India. Verify the source date before using market prices." };
    }
    const stale = ageDays > WARNING_AFTER_DAYS;
    const age = ageDays === 0 ? "Today (India)" : `${ageDays} calendar ${ageDays === 1 ? "day" : "days"} old`;
    return { status: stale ? "stale" : "recent", asOf, ageDays,
      label: stale ? `Prices may be stale · ${age}` : age,
      explanation: "Not live quotes. Warning after 3 calendar days; weekends and holidays count (India)." };
  }

  return Object.freeze({ evaluate, warningAfterDays: WARNING_AFTER_DAYS });
})();
