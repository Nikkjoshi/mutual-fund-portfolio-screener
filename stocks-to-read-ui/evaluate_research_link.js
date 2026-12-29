// Purpose: resolve verified current NSE ISIN identities to Screener.in company pages.
// Input: ISIN and MARKET_DATA metadata. Output: encoded Screener.in URL or null.
// Run: loaded by index.html; verify with node --test tests/test_research_links.cjs.
const ResearchLink = (() => {
  const COMPANY_BASE = "https://www.screener.in/company/";

  function resolve(isin, marketData) {
    if (typeof isin !== "string" || !isin) return null;
    const symbols = marketData && typeof marketData === "object" ? marketData.symbols : null;
    if (!symbols || typeof symbols !== "object") return null;
    const metadata = symbols[isin];
    if (!metadata || typeof metadata !== "object") return null;
    const symbol = typeof metadata.symbol === "string" ? metadata.symbol.trim() : "";
    if (!symbol) return null;
    if (metadata.historical !== false) return null;
    if (metadata.source !== "NSE bhavcopy") return null;
    return `${COMPANY_BASE}${encodeURIComponent(symbol)}/`;
  }

  return Object.freeze({ resolve });
})();
