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
const statusFilterButton = document.querySelector("#status-filter-button");
const statusFilterText = document.querySelector("#status-filter-text");
const statusFilterPopover = document.querySelector("#status-filter-popover");
const statusFilterReset = document.querySelector("#status-filter-reset");
const statusCheckboxes = [...document.querySelectorAll("#status-filter-popover input[type='checkbox']")];
const marketCapFilter = document.querySelector("#market-cap-filter");
const schemeFilter = document.querySelector("#scheme-filter");
const stockSearch = document.querySelector("#stock-search");
const stocksBody = document.querySelector("#stocks-body");
const scopeLine = document.querySelector("#scope-line");
const coverageSummaryText = document.querySelector("#coverage-summary-text");
const schemeCoveragePeriod = document.querySelector("#scheme-coverage-period");
const schemeCoverageList = document.querySelector("#scheme-coverage-list");
const coverageCurrentHeading = document.querySelector("#coverage-current-heading");
const coveragePreviousHeading = document.querySelector("#coverage-previous-heading");
const summaryStrip = document.querySelector("#summary-strip");
const marketDataNote = document.querySelector("#market-data-note");
const priceAsOf = document.querySelector("#price-as-of");
const activeFilters = document.querySelector("#active-filters");
const movementTab = document.querySelector("#movement-tab");
const holdingsTab = document.querySelector("#holdings-tab");
const movementView = document.querySelector("#movement-view");
const holdingsView = document.querySelector("#holdings-view");
const holdingsSchemeSelect = document.querySelector("#holdings-scheme-select");
const holdingsMonthSelect = document.querySelector("#holdings-month-select");
const holdingsSearch = document.querySelector("#holdings-search");
const holdingsSchemeName = document.querySelector("#holdings-scheme-name");
const holdingsLatestMonth = document.querySelector("#holdings-latest-month");
const holdingsCount = document.querySelector("#holdings-count");
const holdingsHead = document.querySelector("#holdings-head");
const holdingsBody = document.querySelector("#holdings-body");
const methodologyDisclosure = document.querySelector("#methodology");

let holdingsData = null;
let holdingsLoadPromise = null;

const quantityFormatter = new Intl.NumberFormat("en-IN", {
  maximumFractionDigits: 0,
});

const compactQuantityFormatter = new Intl.NumberFormat("en-IN", {
  maximumFractionDigits: 1,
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

function formatSignedQuantity(value) {
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${quantityFormatter.format(Math.abs(value))}`;
}

function formatCompactQuantity(value) {
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  const absoluteValue = Math.abs(value);

  if (absoluteValue >= 10000000) return `${sign}${compactQuantityFormatter.format(absoluteValue / 10000000)} crore`;
  if (absoluteValue >= 100000) return `${sign}${compactQuantityFormatter.format(absoluteValue / 100000)} lakh`;
  return `${sign}${quantityFormatter.format(absoluteValue)}`;
}

function formatCompactHolding(value) {
  if (value >= 10000000) return `${compactQuantityFormatter.format(value / 10000000)} crore`;
  if (value >= 100000) return `${compactQuantityFormatter.format(value / 100000)} lakh`;
  return quantityFormatter.format(value);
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
    <span class="scheme-activity-item" title="${safeScheme} ${change > 0 ? "added" : "reduced"} ${quantityFormatter.format(Math.abs(change))} shares">
      <span class="scheme-name">${safeScheme}</span>
      <span class="scheme-quantity ${direction}">${formatSignedQuantity(change)}</span>
    </span>
  `;
}

function previousMonthKey(monthKey) {
  const date = monthDate(monthKey);
  date.setUTCMonth(date.getUTCMonth() - 1);
  return `${date.getUTCFullYear()}-${String(date.getUTCMonth() + 1).padStart(2, "0")}`;
}

function classifyMovement(previousQuantity, currentQuantity, change) {
  if (previousQuantity === 0 && currentQuantity > 0) return "new";
  if (previousQuantity > 0 && currentQuantity === 0) return "exited";
  if (change > 0) return "increased";
  if (change < 0) return "reduced";
  return "mixed";
}

function movementStocksForSelectedScheme() {
  const selectedScheme = schemeFilter.value;
  const stocks = screener.data[monthSelect.value];
  if (selectedScheme === "all") return stocks;

  return stocks.flatMap((stock) => {
    const schemeMovement = stock.schemes.find((item) => item.scheme === selectedScheme);
    if (!schemeMovement) return [];
    return [{
      ...stock,
      net: schemeMovement.change,
      previousQuantity: schemeMovement.previousQuantity,
      currentQuantity: schemeMovement.currentQuantity,
      status: classifyMovement(
        schemeMovement.previousQuantity,
        schemeMovement.currentQuantity,
        schemeMovement.change,
      ),
      schemes: [schemeMovement],
      isSchemeSpecific: true,
    }];
  });
}

function comparisonSchemesForSelectedMonth() {
  return screener.comparisonSchemes?.[monthSelect.value] || screener.schemes;
}

function renderMovementSchemeOptions(preferredScheme = schemeFilter.value || "all") {
  const comparisonSchemes = comparisonSchemesForSelectedMonth();
  schemeFilter.innerHTML = `
    <option value="all">All schemes (${comparisonSchemes.length})</option>
    ${comparisonSchemes.map((scheme) => `<option value="${escapeHtml(scheme)}">${escapeHtml(scheme)}</option>`).join("")}
  `;
  schemeFilter.value = comparisonSchemes.includes(preferredScheme) ? preferredScheme : "all";
}

function renderSchemeCoverage() {
  const selectedMonth = monthSelect.value;
  const previousMonth = previousMonthKey(selectedMonth);
  const comparisonSchemes = new Set(comparisonSchemesForSelectedMonth());
  const coverage = screener.schemeCoverage || Object.fromEntries(
    screener.schemes.map((scheme) => [scheme, { displayName: scheme, availableMonths: screener.months }]),
  );
  const coverageEntries = Object.entries(coverage).map(([schemeKey, scheme]) => {
    const hasMonth = scheme.availableMonths.includes(selectedMonth);
    const hasPreviousMonth = scheme.availableMonths.includes(previousMonth);
    const inComparison = comparisonSchemes.has(schemeKey);
    const reason = !hasMonth
      ? `No ${monthFormatter.format(monthDate(selectedMonth))} source factsheet`
      : !hasPreviousMonth
        ? `No ${monthFormatter.format(monthDate(previousMonth))} source factsheet`
        : "Included in adjacent-month comparison";
    return { schemeKey, scheme, hasMonth, hasPreviousMonth, inComparison, reason };
  }).sort((left, right) => Number(left.inComparison) - Number(right.inComparison));
  const excluded = coverageEntries.filter((item) => !item.inComparison);
  coverageSummaryText.textContent = excluded.length
    ? `${comparisonSchemes.size} of ${coverageEntries.length} schemes compared · ${excluded.length} excluded because ${excluded.length === 1 ? "a prior or current factsheet is unavailable" : "prior or current factsheets are unavailable"}.`
    : `${comparisonSchemes.size} of ${coverageEntries.length} schemes compared · All tracked schemes have both factsheets.`;
  schemeCoveragePeriod.textContent = `${monthFormatter.format(monthDate(selectedMonth))} compared with ${monthFormatter.format(monthDate(previousMonth))}. Unavailable source months are never treated as zero holdings.`;
  coverageCurrentHeading.textContent = monthFormatter.format(monthDate(selectedMonth));
  coveragePreviousHeading.textContent = monthFormatter.format(monthDate(previousMonth));
  schemeCoverageList.innerHTML = coverageEntries.map(({ scheme, hasMonth, hasPreviousMonth, inComparison, reason }) => {
    return `
      <tr class="${inComparison ? "" : "anomaly"}">
        <td><strong>${escapeHtml(scheme.displayName)}</strong></td>
        <td><span class="coverage-state ${hasMonth ? "available" : "unavailable"}">${hasMonth ? "Available" : "Unavailable"}</span></td>
        <td><span class="coverage-state ${hasPreviousMonth ? "available" : "unavailable"}">${hasPreviousMonth ? "Available" : "Unavailable"}</span></td>
        <td><span class="coverage-state ${inComparison ? "included" : "excluded"}">${inComparison ? "Included" : "Excluded"}</span>${inComparison ? "" : `<span class="coverage-reason">${escapeHtml(reason)}</span>`}</td>
      </tr>
    `;
  }).join("");
}

function movementTrend(stock) {
  const previousMonth = previousMonthKey(monthSelect.value);
  const trendMonths = [previousMonthKey(previousMonth), previousMonth, monthSelect.value];
  const selectedScheme = schemeFilter.value;

  return trendMonths.map((month) => {
    if (!screener.data[month]) return { month, value: null };
    const monthSchemes = screener.comparisonSchemes?.[month] || screener.schemes;
    if (selectedScheme !== "all" && !monthSchemes.includes(selectedScheme)) {
      return { month, value: null };
    }

    const monthlyStock = screener.data[month]?.find((item) => item.isin === stock.isin);
    if (!monthlyStock) return { month, value: 0 };
    if (selectedScheme === "all") return { month, value: monthlyStock.net };

    const schemeMovement = monthlyStock.schemes.find((item) => item.scheme === selectedScheme);
    return { month, value: schemeMovement?.change || 0 };
  });
}

function makeTrendBars(stock) {
  const trend = movementTrend(stock);
  const availableValues = trend.map((item) => item.value).filter(Number.isFinite);
  const maxAbsoluteValue = Math.max(1, ...availableValues.map((value) => Math.abs(value)));
  const baseline = 18;
  const barWidth = 17;
  const barCenters = [18, 56, 94];
  const tooltipCenters = [23, 56, 89];
  const trendDescription = trend.map(({ month, value }) => {
    const label = monthOnlyFormatter.format(monthDate(month));
    return `${label}: ${Number.isFinite(value) ? `${formatSignedQuantity(value)} shares` : "unavailable"}`;
  }).join("; ");
  const bars = trend.map(({ month, value }, index) => {
    const monthLabel = monthOnlyFormatter.format(monthDate(month));
    const shortMonthLabel = monthLabel.slice(0, 3);
    const x = barCenters[index] - (barWidth / 2);
    const isAvailable = Number.isFinite(value);
    const barClass = !isAvailable ? "unavailable" : value > 0 ? "positive" : value < 0 ? "negative" : "neutral";
    const height = !isAvailable ? 4 : value === 0 ? 2 : Math.max(3, (Math.abs(value) / maxAbsoluteValue) * 13);
    const y = !isAvailable ? baseline - 2 : value > 0 ? baseline - height : value < 0 ? baseline : baseline - 1;
    const valueLabel = isAvailable ? `${formatSignedQuantity(value)} shares` : "unavailable";
    const compactValueLabel = isAvailable ? formatCompactQuantity(value) : "Unavailable";
    const accessibleLabel = `${monthLabel}: ${valueLabel}`;
    const tooltipCenter = tooltipCenters[index];

    return `
      <g class="trend-bar-group" tabindex="0" role="img" aria-label="${escapeHtml(accessibleLabel)}">
        <title>${escapeHtml(accessibleLabel)}</title>
        <rect class="trend-bar ${barClass}" x="${x}" y="${y}" width="${barWidth}" height="${height}" rx="2"></rect>
        <g class="trend-value-tooltip" aria-hidden="true">
          <rect x="${tooltipCenter - 23}" y="0.5" width="46" height="14" rx="3"></rect>
          <text x="${tooltipCenter}" y="10">${escapeHtml(compactValueLabel)}</text>
        </g>
        <text class="trend-month-label" x="${barCenters[index]}" y="36">${escapeHtml(shortMonthLabel)}</text>
      </g>
    `;
  }).join("");

  return `
    <div class="trend-chart">
      <svg viewBox="0 0 112 40" role="img" aria-label="Monthly net quantity change in shares, oldest to newest. ${escapeHtml(trendDescription)}">
        <line class="trend-baseline" x1="5" y1="18" x2="107" y2="18"></line>
        ${bars}
      </svg>
    </div>
  `;
}

function makeRow(stock) {
  const netDirection = stock.net >= 0 ? "positive" : "negative";
  const quote = marketData.securities[stock.isin];
  const hasLtp = Number.isFinite(quote?.ltp);
  const hasMarketCap = Number.isFinite(quote?.marketCapCr);
  const ticker = quote?.symbol || "";
  const quoteTitle = quote?.exchange && quote?.symbol
    ? `${quote.exchange}: ${quote.symbol} · EOD ${quote.asOf}`
    : "Market data unavailable";
  const visibleSchemeActivity = stock.schemes.slice(0, 2).map(makeSchemeChip).join("");
  const remainingSchemeActivity = stock.schemes.slice(2).map(makeSchemeChip).join("");
  const allSchemeActivity = stock.schemes.map(makeSchemeChip).join("");
  const schemeCount = stock.schemes.length;
  const remainingSchemeCount = Math.max(0, schemeCount - 2);
  return `
    <tr data-isin="${escapeHtml(stock.isin)}">
      <td>
        <div class="stock-name">${escapeHtml(stock.name)}</div>
        <div class="stock-meta">
          <span>${escapeHtml(stock.industry)}</span>
          ${ticker ? `<span aria-hidden="true">·</span><span class="ticker">${escapeHtml(ticker)}</span>` : ""}
        </div>
      </td>
      <td class="trend-cell">${makeTrendBars(stock)}</td>
      <td class="change-cell">
        <span class="net-value ${netDirection}">${formatSignedQuantity(stock.net)}</span>
        ${stock.isSchemeSpecific ? `
          <span class="quantity-context" title="Previous quantity to current quantity">
            ${quantityFormatter.format(stock.previousQuantity)} → ${quantityFormatter.format(stock.currentQuantity)}
          </span>
        ` : ""}
      </td>
      <td class="status-cell">
        <span class="status-tag ${stock.status}">${statusLabels[stock.status]}</span>
      </td>
      <td class="market-value-cell" title="${escapeHtml(quoteTitle)}">
        <span class="mobile-label">Price</span>
        <span class="market-value${hasLtp ? "" : " unavailable"}">${hasLtp ? priceFormatter.format(quote.ltp) : "Unavailable"}</span>
        ${hasLtp ? "" : '<span class="visually-hidden">No matching EOD quote was available for this ISIN.</span>'}
      </td>
      <td class="market-value-cell" title="${escapeHtml(quoteTitle)}">
        <span class="mobile-label">Market cap</span>
        <span class="market-value${hasMarketCap ? "" : " unavailable"}">${hasMarketCap ? marketCapFormatter.format(quote.marketCapCr) : "Unavailable"}</span>
        ${hasMarketCap ? "" : '<span class="visually-hidden">Market capitalisation was unavailable because no matching EOD quote was found.</span>'}
      </td>
      <td class="schemes-cell">
        <div class="scheme-inline desktop-scheme-activity" aria-label="Scheme activity">
          ${visibleSchemeActivity}
          ${remainingSchemeCount ? `
            <details class="scheme-overflow">
              <summary>${remainingSchemeCount} more</summary>
              <div class="scheme-overflow-list">${remainingSchemeActivity}</div>
            </details>
          ` : ""}
        </div>
        <details class="mobile-scheme-details">
          <summary>${schemeCount} ${schemeCount === 1 ? "scheme" : "schemes"}</summary>
          <div class="mobile-scheme-list">${allSchemeActivity}</div>
        </details>
      </td>
    </tr>
  `;
}

function filteredStocks() {
  const query = stockSearch.value.trim().toLocaleLowerCase("en-IN");
  const selectedStatuses = new Set(
    statusCheckboxes.filter((checkbox) => checkbox.checked).map((checkbox) => checkbox.value),
  );
  const marketCapRange = marketCapFilter.value;
  return movementStocksForSelectedScheme().filter((stock) => {
    const marketCap = marketData.securities[stock.isin]?.marketCapCr;
    const ticker = tickerFor(stock.isin);
    const normalizedName = stock.name.toLocaleLowerCase("en-IN");
    const nameWords = normalizedName.replace(/[^a-z0-9 ]/g, " ").split(/\s+/);
    const matchesShortQuery = query.length <= 3 && (
      nameWords.includes(query)
      || stockInitialism(stock.name) === query
      || ticker.toLocaleLowerCase("en-IN") === query
      || stock.isin.toLocaleLowerCase("en-IN").includes(query)
    );
    const matchesLongQuery = query.length > 3 && [stock.name, stock.isin, stock.industry, ticker, stockInitialism(stock.name)]
      .some((value) => value.toLocaleLowerCase("en-IN").includes(query));
    const matchesQuery = !query || matchesShortQuery || matchesLongQuery;
    const matchesStatus = selectedStatuses.size === 0 || selectedStatuses.has(stock.status);
    const matchesMarketCap = marketCapRange === "all"
      || (Number.isFinite(marketCap) && (
        (marketCapRange === "micro" && marketCap >= 0 && marketCap <= 1000)
        || (marketCapRange === "small" && marketCap > 1000 && marketCap <= 10000)
        || (marketCapRange === "large" && marketCap > 10000)
      ));
    return matchesQuery && matchesStatus && matchesMarketCap;
  });
}

function updateStatusFilterLabel() {
  const selected = statusCheckboxes.filter((checkbox) => checkbox.checked);
  if (selected.length === 0) {
    statusFilterText.textContent = "Status";
  } else if (selected.length === 1) {
    statusFilterText.textContent = statusLabels[selected[0].value];
  } else {
    statusFilterText.textContent = `${selected.length} statuses`;
  }
}

function resetStatusFilter() {
  statusCheckboxes.forEach((checkbox) => {
    checkbox.checked = false;
  });
  updateStatusFilterLabel();
}

function setStatusPopover(open) {
  statusFilterPopover.hidden = !open;
  statusFilterButton.setAttribute("aria-expanded", String(open));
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
  summaryStrip.textContent = `${quantityFormatter.format(counts.changed)} stocks · ${quantityFormatter.format(counts.new + counts.increased)} added/increased · ${quantityFormatter.format(counts.reduced)} reduced · ${quantityFormatter.format(counts.exited)} exited`;
}

function renderActiveFilters() {
  const selectedStatuses = statusCheckboxes.filter((checkbox) => checkbox.checked);
  const filters = [];
  if (stockSearch.value.trim()) filters.push(["search", `Search: ${stockSearch.value.trim()}`]);
  selectedStatuses.forEach((checkbox) => filters.push([`status:${checkbox.value}`, statusLabels[checkbox.value]]));
  if (marketCapFilter.value !== "all") filters.push(["market-cap", marketCapFilter.options[marketCapFilter.selectedIndex].text]);
  if (schemeFilter.value !== "all") filters.push(["scheme", schemeFilter.value]);
  activeFilters.hidden = filters.length === 0;
  activeFilters.innerHTML = filters.length ? `${filters.map(([key, label]) => `<button class="active-filter" type="button" data-clear-filter="${escapeHtml(key)}" aria-label="Remove ${escapeHtml(label)} filter">${escapeHtml(label)}</button>`).join("")}<button class="clear-filters" type="button" data-clear-filter="all">Clear all</button>` : "";
}

function renderRows() {
  const stocks = filteredStocks();
  renderSummary(stocks);
  renderActiveFilters();

  stocksBody.innerHTML = stocks.length
    ? stocks.map(makeRow).join("")
    : `<tr class="empty-state"><td colspan="7"><strong>No matching stocks</strong>Try a different search or filter.</td></tr>`;
}

function renderMonth() {
  const selectedMonth = monthSelect.value;
  const previousMonth = previousMonthKey(selectedMonth);
  const date = monthDate(selectedMonth);
  const monthLabel = monthFormatter.format(date);
  const preferredScheme = schemeFilter.value || "all";

  document.title = `Small-cap portfolio changes — ${monthLabel}`;
  scopeLine.textContent = `${monthOnlyFormatter.format(date)} vs ${monthOnlyFormatter.format(monthDate(previousMonth))} · ${comparisonSchemesForSelectedMonth().length} schemes`;
  renderMovementSchemeOptions(preferredScheme);
  renderSchemeCoverage();
  renderRows();
  if (holdingsData) {
    const scheme = holdingsForSelectedScheme();
    if (scheme?.availableMonths.includes(selectedMonth)) holdingsMonthSelect.value = selectedMonth;
    renderHoldings();
  }
}

function tickerFor(isin) {
  return marketData.securities[isin]?.symbol || "";
}

function holdingsForSelectedScheme() {
  return holdingsData?.schemes[holdingsSchemeSelect.value] || null;
}

function renderHoldingsMonthOptions() {
  const scheme = holdingsForSelectedScheme();
  if (!scheme) return;
  const preferredMonth = scheme.availableMonths.includes(monthSelect.value)
    ? monthSelect.value
    : scheme.availableMonths.at(-1);
  holdingsMonthSelect.innerHTML = scheme.availableMonths
    .slice()
    .reverse()
    .map((month) => `<option value="${month}" ${month === preferredMonth ? "selected" : ""}>${monthFormatter.format(monthDate(month))}</option>`)
    .join("");
}

function filteredHoldings() {
  const scheme = holdingsForSelectedScheme();
  if (!scheme) return [];
  const query = holdingsSearch.value.trim().toLocaleLowerCase("en-IN");
  return scheme.holdings.filter((holding) => {
    if (!query) return true;
    return [holding.name, holding.industry, holding.isin, tickerFor(holding.isin)]
      .some((value) => value.toLocaleLowerCase("en-IN").includes(query));
  });
}

function makeHoldingTrendBars(holding, scheme) {
  const latestMonth = scheme.availableMonths.at(-1);
  const previousMonth = previousMonthKey(latestMonth);
  const trendMonths = [previousMonthKey(previousMonth), previousMonth, latestMonth];
  const trend = trendMonths.map((month) => {
    const value = scheme.availableMonths.includes(month) ? holding.quantities[month] : null;
    return { month, value: Number.isFinite(value) ? value : null };
  });
  const availableValues = trend.map((item) => item.value).filter(Number.isFinite);
  const maxValue = Math.max(1, ...availableValues);
  const baseline = 24;
  const barWidth = 17;
  const barCenters = [18, 56, 94];
  const tooltipCenters = [23, 56, 89];
  const trendDescription = trend.map(({ month, value }) => {
    const label = monthOnlyFormatter.format(monthDate(month));
    return `${label}: ${Number.isFinite(value) ? `${quantityFormatter.format(value)} shares held` : "unavailable"}`;
  }).join("; ");
  const bars = trend.map(({ month, value }, index) => {
    const monthLabel = monthOnlyFormatter.format(monthDate(month));
    const shortMonthLabel = monthLabel.slice(0, 3);
    const x = barCenters[index] - (barWidth / 2);
    const isAvailable = Number.isFinite(value);
    const height = !isAvailable ? 4 : value === 0 ? 2 : Math.max(3, (value / maxValue) * 18);
    const y = !isAvailable ? baseline - 2 : baseline - height;
    const valueLabel = isAvailable ? `${quantityFormatter.format(value)} shares held` : "unavailable";
    const compactValueLabel = isAvailable ? formatCompactHolding(value) : "Unavailable";
    const accessibleLabel = `${monthLabel}: ${valueLabel}`;
    const tooltipCenter = tooltipCenters[index];

    return `
      <g class="trend-bar-group" tabindex="0" role="img" aria-label="${escapeHtml(accessibleLabel)}">
        <title>${escapeHtml(accessibleLabel)}</title>
        <rect class="holding-trend-bar ${isAvailable ? "available" : "unavailable"}" x="${x}" y="${y}" width="${barWidth}" height="${height}" rx="2"></rect>
        <g class="trend-value-tooltip" aria-hidden="true">
          <rect x="${tooltipCenter - 23}" y="0.5" width="46" height="14" rx="3"></rect>
          <text x="${tooltipCenter}" y="10">${escapeHtml(compactValueLabel)}</text>
        </g>
        <text class="trend-month-label" x="${barCenters[index]}" y="40">${escapeHtml(shortMonthLabel)}</text>
      </g>
    `;
  }).join("");

  return `
    <div class="holding-trend-chart">
      <svg viewBox="0 0 112 44" role="img" aria-label="Month-end quantity held, oldest to newest. ${escapeHtml(trendDescription)}">
        <line class="holding-trend-baseline" x1="5" y1="24" x2="107" y2="24"></line>
        ${bars}
      </svg>
    </div>
  `;
}

function renderHoldings() {
  const scheme = holdingsForSelectedScheme();
  if (!scheme) return;
  const selectedMonth = holdingsMonthSelect.value;
  const latestMonth = scheme.availableMonths.at(-1);
  const holdings = filteredHoldings();
  const displayMonths = holdingsData.months.slice().reverse();
  const heldCount = scheme.holdings.filter((holding) => holding.quantities[selectedMonth] > 0).length;

  holdingsSchemeName.textContent = `${scheme.displayName} holdings`;
  holdingsLatestMonth.textContent = `Latest available factsheet: ${monthFormatter.format(monthDate(latestMonth))} · Highlighting ${monthFormatter.format(monthDate(selectedMonth))}`;
  holdingsCount.textContent = quantityFormatter.format(heldCount);
  holdingsHead.innerHTML = `
    <tr>
      <th scope="col">Stock name</th>
      <th scope="col">Ticker</th>
      <th scope="col">Industry</th>
      <th scope="col" class="holding-trend-column" title="Month-end quantity held, oldest to newest">3-month holdings</th>
      ${displayMonths.map((month) => `<th scope="col" class="quantity-column${month === selectedMonth ? " selected-month" : ""}">${monthFormatter.format(monthDate(month))}</th>`).join("")}
    </tr>
  `;
  holdingsBody.innerHTML = holdings.length
    ? holdings.map((holding) => `
      <tr data-isin="${escapeHtml(holding.isin)}">
        <td><div class="stock-name">${escapeHtml(holding.name)}</div></td>
        <td><span class="ticker-value${tickerFor(holding.isin) ? "" : " unavailable"}">${escapeHtml(tickerFor(holding.isin) || "—")}</span></td>
        <td>${escapeHtml(holding.industry)}</td>
        <td class="holding-trend-cell">${makeHoldingTrendBars(holding, scheme)}</td>
        ${displayMonths.map((month) => {
          const quantity = holding.quantities[month];
          const unavailable = !scheme.availableMonths.includes(month) || quantity === null;
          return `<td class="holding-quantity${month === selectedMonth ? " selected-month" : ""}${unavailable ? " unavailable" : ""}">${unavailable ? "Unavailable" : quantityFormatter.format(quantity)}</td>`;
        }).join("")}
      </tr>
    `).join("")
    : `<tr class="empty-state"><td colspan="${4 + holdingsData.months.length}"><strong>No matching holdings</strong>Try another stock, ticker or industry.</td></tr>`;
}

async function loadHoldingsData() {
  if (holdingsData) return holdingsData;
  if (!holdingsLoadPromise) {
    const dataRequest = window.location.protocol === "file:"
      ? new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = "scheme_holdings_data.js?v=20261214-polish";
        script.onload = () => window.SCHEME_HOLDINGS_DATA
          ? resolve(window.SCHEME_HOLDINGS_DATA)
          : reject(new Error("Holdings fallback did not expose data."));
        script.onerror = () => reject(new Error("Holdings fallback could not be loaded."));
        document.head.append(script);
      })
      : fetch("scheme_holdings_data.json")
        .then((response) => {
          if (!response.ok) throw new Error(`Holdings data request failed: ${response.status}`);
          return response.json();
        });

    holdingsLoadPromise = dataRequest
      .then((data) => {
        holdingsData = data;
        holdingsSchemeSelect.innerHTML = Object.entries(data.schemes)
          .map(([key, scheme]) => `<option value="${escapeHtml(key)}">${escapeHtml(scheme.displayName)}</option>`)
          .join("");
        renderHoldingsMonthOptions();
        renderHoldings();
        return data;
      })
      .catch((error) => {
        holdingsBody.innerHTML = `<tr class="empty-state"><td><strong>Holdings data could not be loaded</strong>Use the hosted site or a local web server, then try again.</td></tr>`;
        throw error;
      });
  }
  return holdingsLoadPromise;
}

function showView(view) {
  const showHoldings = view === "holdings";
  movementView.hidden = showHoldings;
  holdingsView.hidden = !showHoldings;
  movementTab.classList.toggle("active", !showHoldings);
  holdingsTab.classList.toggle("active", showHoldings);
  movementTab.setAttribute("aria-selected", String(!showHoldings));
  holdingsTab.setAttribute("aria-selected", String(showHoldings));
  movementTab.tabIndex = showHoldings ? -1 : 0;
  holdingsTab.tabIndex = showHoldings ? 0 : -1;
  if (showHoldings) loadHoldingsData();
}

function initializeControls() {
  const orderedMonths = screener.months.slice().sort((left, right) => right.localeCompare(left));
  monthSelect.innerHTML = orderedMonths.map((month, index) => `
    <option value="${month}" ${index === 0 ? "selected" : ""}>${monthFormatter.format(monthDate(month))}${index === 0 ? " — Latest" : ""}</option>
  `).join("");

  const marketDate = releaseFormatter.format(new Date(`${marketData.asOf}T00:00:00Z`));
  priceAsOf.textContent = marketDate;
  marketDataNote.textContent = `Market data uses EOD prices as of ${marketDate}; market capitalisation is shown in INR crore.`;
}

monthSelect.addEventListener("change", renderMonth);
statusFilterButton.addEventListener("click", () => {
  setStatusPopover(statusFilterPopover.hidden);
});
statusCheckboxes.forEach((checkbox) => checkbox.addEventListener("change", () => {
  updateStatusFilterLabel();
  renderRows();
}));
statusFilterReset.addEventListener("click", () => {
  resetStatusFilter();
  renderRows();
});
document.addEventListener("click", (event) => {
  if (!event.target.closest(".status-filter-control")) setStatusPopover(false);
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !statusFilterPopover.hidden) {
    setStatusPopover(false);
    statusFilterButton.focus();
  }
});
marketCapFilter.addEventListener("change", renderRows);
schemeFilter.addEventListener("change", renderRows);
stockSearch.addEventListener("input", renderRows);
movementTab.addEventListener("click", () => showView("movement"));
holdingsTab.addEventListener("click", () => showView("holdings"));
holdingsSchemeSelect.addEventListener("change", () => {
  renderHoldingsMonthOptions();
  renderHoldings();
});
holdingsMonthSelect.addEventListener("change", renderHoldings);
holdingsSearch.addEventListener("input", renderHoldings);

activeFilters.addEventListener("click", (event) => {
  const button = event.target.closest("[data-clear-filter]");
  if (!button) return;
  const filter = button.dataset.clearFilter;
  if (filter === "all" || filter === "search") stockSearch.value = "";
  if (filter === "all" || filter === "market-cap") marketCapFilter.value = "all";
  if (filter === "all" || filter === "scheme") schemeFilter.value = "all";
  if (filter === "all") resetStatusFilter();
  if (filter.startsWith("status:")) {
    const status = filter.split(":")[1];
    const checkbox = statusCheckboxes.find((item) => item.value === status);
    if (checkbox) checkbox.checked = false;
    updateStatusFilterLabel();
  }
  renderRows();
});

[movementTab, holdingsTab].forEach((tab) => tab.addEventListener("keydown", (event) => {
  if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
  event.preventDefault();
  const nextTab = event.key === "ArrowRight" || event.key === "End" ? holdingsTab : movementTab;
  showView(nextTab === holdingsTab ? "holdings" : "movement");
  nextTab.focus();
}));

function openMethodologyFromHash() {
  if (window.location.hash !== "#methodology") return;
  methodologyDisclosure.open = true;
  window.requestAnimationFrame(() => methodologyDisclosure.querySelector("summary").focus());
}

window.addEventListener("hashchange", openMethodologyFromHash);

initializeControls();
renderMonth();
openMethodologyFromHash();
