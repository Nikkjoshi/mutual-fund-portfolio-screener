// Browser behavior for searching, filtering, summarizing, and rendering portfolio movements.
const screener = window.SCREENER_DATA;
const marketData = window.MARKET_DATA;

if (!screener) {
  throw new Error("Screener data was not loaded.");
}

if (!marketData) {
  throw new Error("Daily market data was not loaded.");
}

const statusLabels = {
  new: "New position",
  increased: "Increased",
  reduced: "Reduced",
  exited: "Exited",
  mixed: "Mixed",
};

const monthSelect = document.querySelector("#month-select");
const statusFilter = document.querySelector("#status-filter");
const marketCapFilter = document.querySelector("#market-cap-filter");
const schemeFilter = document.querySelector("#scheme-filter");
const stockSearch = document.querySelector("#stock-search");
const stocksBody = document.querySelector("#stocks-body");
const titleMonth = document.querySelector("#title-month");
const releaseDate = document.querySelector("#release-date");
const tableSummary = document.querySelector("#table-summary");
const summaryStrip = document.querySelector("#summary-strip");
const marketDataNote = document.querySelector("#market-data-note");

const quantityFormatter = new Intl.NumberFormat("en-IN", {
  maximumFractionDigits: 0,
});

const priceFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const marketCapFormatter = new Intl.NumberFormat("en-IN", {
  maximumFractionDigits: 0,
});

const monthFormatter = new Intl.DateTimeFormat("en-IN", {
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});

const monthOnlyFormatter = new Intl.DateTimeFormat("en-IN", {
  month: "long",
  timeZone: "UTC",
});

const releaseFormatter = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});

function monthDate(monthKey) {
  const [year, month] = monthKey.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, 1));
}

function releaseDateFor(monthKey) {
  const date = monthDate(monthKey);
  return new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 12));
}

function formatSignedQuantity(value) {
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${quantityFormatter.format(Math.abs(value))}`;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function stockInitialism(name) {
  const ignoredWords = new Set([
    "and", "of", "the", "india", "indian", "limited", "ltd", "company",
  ]);
  return name
    .replace(/[^a-zA-Z0-9 ]/g, " ")
    .split(/\s+/)
    .filter((word) => word && !ignoredWords.has(word.toLocaleLowerCase("en-IN")))
    .map((word) => word[0])
    .join("")
    .toLocaleLowerCase("en-IN");
}

function makeSchemeChip({ scheme, change }) {
  const direction = change > 0 ? "added" : "reduced";
  const safeScheme = escapeHtml(scheme);
  return `
    <span class="scheme-chip ${direction}" title="${safeScheme} ${change > 0 ? "added" : "reduced"} ${quantityFormatter.format(Math.abs(change))} shares">
      <span class="scheme-name">${safeScheme}</span>
      <span class="scheme-quantity">${formatSignedQuantity(change)}</span>
    </span>
  `;
}

function makeRow(stock) {
  const netDirection = stock.net >= 0 ? "positive" : "negative";
  const quote = marketData.securities[stock.isin];
  const hasLtp = Number.isFinite(quote?.ltp);
  const hasMarketCap = Number.isFinite(quote?.marketCapCr);
  const quoteTitle = quote?.exchange && quote?.symbol
    ? `${quote.exchange}: ${quote.symbol} · EOD ${quote.asOf}`
    : "Market data unavailable";
  return `
    <tr data-isin="${escapeHtml(stock.isin)}">
      <td>
        <div class="stock-name">${escapeHtml(stock.name)}</div>
        <div class="stock-meta">
          <span>${escapeHtml(stock.industry)}</span>
          <span aria-hidden="true">·</span>
          <span class="isin">${escapeHtml(stock.isin)}</span>
        </div>
      </td>
      <td class="change-cell">
        <span class="net-value ${netDirection}">${formatSignedQuantity(stock.net)}</span>
      </td>
      <td class="status-cell">
        <span class="status-tag ${stock.status}">${statusLabels[stock.status]}</span>
      </td>
      <td class="market-value-cell" title="${escapeHtml(quoteTitle)}">
        <span class="market-value${hasLtp ? "" : " unavailable"}">${hasLtp ? priceFormatter.format(quote.ltp) : "—"}</span>
      </td>
      <td class="market-value-cell" title="${escapeHtml(quoteTitle)}">
        <span class="market-value${hasMarketCap ? "" : " unavailable"}">${hasMarketCap ? `₹${marketCapFormatter.format(quote.marketCapCr)} Cr` : "—"}</span>
      </td>
      <td class="schemes-cell">
        <div class="scheme-list">${stock.schemes.map(makeSchemeChip).join("")}</div>
      </td>
    </tr>
  `;
}

function filteredStocks() {
  const query = stockSearch.value.trim().toLocaleLowerCase("en-IN");
  const status = statusFilter.value;
  const marketCapRange = marketCapFilter.value;
  const scheme = schemeFilter.value;

  return screener.data[monthSelect.value].filter((stock) => {
    const marketCap = marketData.securities[stock.isin]?.marketCapCr;
    const normalizedName = stock.name.toLocaleLowerCase("en-IN");
    const nameWords = normalizedName.replace(/[^a-z0-9 ]/g, " ").split(/\s+/);
    const matchesShortQuery = query.length <= 3 && (
      nameWords.includes(query)
      || stockInitialism(stock.name) === query
      || stock.isin.toLocaleLowerCase("en-IN").includes(query)
    );
    const matchesLongQuery = query.length > 3 && [stock.name, stock.isin, stock.industry, stockInitialism(stock.name)]
      .some((value) => value.toLocaleLowerCase("en-IN").includes(query));
    const matchesQuery = !query || matchesShortQuery || matchesLongQuery;
    const matchesStatus = status === "all" || stock.status === status;
    const matchesMarketCap = marketCapRange === "all"
      || (Number.isFinite(marketCap) && (
        (marketCapRange === "micro" && marketCap >= 0 && marketCap <= 1000)
        || (marketCapRange === "small" && marketCap > 1000 && marketCap <= 10000)
        || (marketCapRange === "large" && marketCap > 10000)
      ));
    const matchesScheme = scheme === "all" || stock.schemes.some((item) => item.scheme === scheme);
    return matchesQuery && matchesStatus && matchesMarketCap && matchesScheme;
  });
}

function movementCounts(stocks) {
  return stocks.reduce(
    (counts, stock) => {
      counts.changed += 1;
      counts[stock.status] += 1;
      return counts;
    },
    { changed: 0, new: 0, increased: 0, reduced: 0, exited: 0, mixed: 0 },
  );
}

function renderSummary(stocks) {
  const counts = movementCounts(stocks);
  const stats = [
    [counts.changed, "Stocks changed"],
    [counts.new + counts.increased, "Net additions"],
    [counts.reduced, "Net reductions"],
    [counts.exited, "Full exits"],
  ];

  summaryStrip.innerHTML = stats.map(([value, label]) => `
    <div class="summary-stat">
      <span class="summary-value">${quantityFormatter.format(value)}</span>
      <span class="summary-label">${label}</span>
    </div>
  `).join("");
}

function renderRows() {
  const allStocks = screener.data[monthSelect.value];
  const stocks = filteredStocks();
  const monthLabel = monthFormatter.format(monthDate(monthSelect.value));

  tableSummary.textContent = stocks.length === allStocks.length
    ? `${monthLabel} · all ${quantityFormatter.format(allStocks.length)} changed stocks · ${screener.schemes.length} schemes tracked`
    : `${monthLabel} · showing ${quantityFormatter.format(stocks.length)} of ${quantityFormatter.format(allStocks.length)} changed stocks`;
  renderSummary(stocks);

  stocksBody.innerHTML = stocks.length
    ? stocks.map(makeRow).join("")
    : `<tr class="empty-state"><td colspan="6"><strong>No matching stocks</strong>Try a different search or filter.</td></tr>`;
}

function renderMonth() {
  const selectedMonth = monthSelect.value;
  const date = monthDate(selectedMonth);
  const monthLabel = monthFormatter.format(date);
  const monthOnly = monthOnlyFormatter.format(date);

  document.title = `Stocks to Read — ${monthLabel}`;
  titleMonth.textContent = `(${monthOnly} Factsheets)`;
  releaseDate.textContent = `${monthLabel} factsheets · available from ${releaseFormatter.format(releaseDateFor(selectedMonth))}`;
  statusFilter.value = "all";
  marketCapFilter.value = "all";
  schemeFilter.value = "all";
  stockSearch.value = "";
  renderRows();
}

function initializeControls() {
  monthSelect.innerHTML = screener.months.map((month, index) => `
    <option value="${month}" ${index === 0 ? "selected" : ""}>${monthFormatter.format(monthDate(month))}</option>
  `).join("");

  schemeFilter.innerHTML = ["<option value=\"all\">All schemes</option>"]
    .concat(screener.schemes.map((scheme) => `<option value="${escapeHtml(scheme)}">${escapeHtml(scheme)}</option>`))
    .join("");

  const marketDate = releaseFormatter.format(new Date(`${marketData.asOf}T00:00:00Z`));
  marketDataNote.textContent = ` LTP and market cap are EOD values as of ${marketDate}; market cap is shown in INR crore.`;
}

monthSelect.addEventListener("change", renderMonth);
statusFilter.addEventListener("change", renderRows);
marketCapFilter.addEventListener("change", renderRows);
schemeFilter.addEventListener("change", renderRows);
stockSearch.addEventListener("input", renderRows);

initializeControls();
renderMonth();
