// Browser behavior for searching, filtering, summarizing, and rendering portfolio movements.
const screener = window.SCREENER_DATA;
const marketData = window.MARKET_DATA || { asOf: null, securities: {} };

const CATEGORY_ORDER = ["small_cap", "large_cap", "mid_cap", "multi_cap"];
const CATEGORY_COPY = {
  small_cap: {
    label: "Small Cap",
    adjective: "Small-cap",
    heading: "Small-cap portfolio changes",
    description: "Month-on-month changes in stocks held by selected small-cap schemes, including companies outside the small-cap universe.",
  },
  large_cap: {
    label: "Large Cap",
    adjective: "Large-cap",
    heading: "Large-cap portfolio changes",
    description: "Month-on-month changes in stocks held by selected large-cap schemes, including only schemes in the Large Cap category.",
  },
  mid_cap: {
    label: "Mid Cap",
    adjective: "Mid-cap",
    heading: "Mid-cap portfolio changes",
    description: "Month-on-month changes in stocks held by selected mid-cap schemes, including only schemes in the Mid Cap category.",
  },
  multi_cap: {
    label: "Multi Cap",
    adjective: "Multi-cap",
    heading: "Multi-cap portfolio changes",
    description: "Month-on-month changes in stocks held by selected multi-cap schemes, including only schemes in the Multi Cap category.",
  },
};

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
const marketCapSortButtons = [...document.querySelectorAll("[data-market-cap-sort]")];
const marketCapHeading = document.querySelector(".market-cap-column");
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
const pageTitle = document.querySelector("#page-title");
const pageDescription = document.querySelector(".page-description");
const categoryNavigation = document.querySelector("#category-navigation");
const dataError = document.querySelector("#data-error");
const viewSwitcher = document.querySelector(".view-switcher");
const requestSchemeButton = document.querySelector("#request-scheme");

let holdingsData = null;
let holdingsLoadPromise = null;
let holdingsLoadError = null;
let currentCategory = "small_cap";
let currentView = "movement";
let marketDataError = "";
let marketCapSortDirection = null;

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

function companyNameHtml(name, isin) {
  const url = typeof ResearchLink === "undefined" ? null : ResearchLink.resolve(isin, marketData);
  if (!url) return escapeHtml(name);
  return `<a class="company-link" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" title="Open on Screener.in (opens in a new tab; use Cmd/Ctrl-click or middle-click to keep this page active)">${escapeHtml(name)}<span class="company-link-arrow" aria-hidden="true">↗</span></a>`;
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

function categoryLabel(category) {
  return CATEGORY_COPY[category]?.label
    || screener?.categories?.[category]?.label
    || category.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function categoryCopy(category) {
  const label = categoryLabel(category);
  const adjective = label.replace(/\s+Cap$/i, "-cap").toLocaleLowerCase("en-IN");
  return CATEGORY_COPY[category] || {
    label,
    adjective,
    heading: `${label} portfolio changes`,
    description: `Month-on-month changes in stocks held by selected ${label} schemes in this category.`,
  };
}

function setDataError(message) {
  if (!dataError) return;
  dataError.hidden = !message;
  dataError.textContent = message || "";
}

function renderDataError(categoryMessage = "") {
  setDataError([categoryMessage, marketDataError].filter(Boolean).join(" "));
}

function isPlainObject(value) {
  return Boolean(value && typeof value === "object" && !Array.isArray(value));
}

function isValidCategoryPayload(payload) {
  return Boolean(
    isPlainObject(payload)
    && isPlainObject(payload.data)
    && Array.isArray(payload.schemes)
    && isPlainObject(payload.schemeCoverage)
    && isPlainObject(payload.comparisonSchemes)
    && Array.isArray(payload.months),
  );
}

function rawCategoryPayload(category) {
  if (!isPlainObject(screener)) return null;
  if (isPlainObject(screener.categories) && Object.keys(screener.categories).length) {
    return screener.categories[category] || null;
  }
  if (category !== "small_cap") return null;
  return {
    category: "small_cap",
    label: "Small Cap",
    schemes: screener.schemes,
    schemeCoverage: screener.schemeCoverage,
    comparisonSchemes: screener.comparisonSchemes,
    months: screener.months,
    data: screener.data,
    summary: screener.summary,
  };
}

function activePayload() {
  const payload = rawCategoryPayload(currentCategory);
  return isValidCategoryPayload(payload) ? payload : null;
}

function dataCategories() {
  if (!isPlainObject(screener)) return [];
  if (isPlainObject(screener.categories) && Object.keys(screener.categories).length) {
    const order = Array.isArray(screener.categoryOrder)
      ? screener.categoryOrder.filter((category) => typeof category === "string")
      : Object.keys(screener.categories);
    return [...new Set([...order, ...Object.keys(screener.categories)])];
  }
  return ["small_cap"];
}

function categoryMonths(payload) {
  if (!payload || !Array.isArray(payload.months)) return [];
  return payload.months.slice().sort((left, right) => right.localeCompare(left));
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
  const payload = activePayload();
  if (!payload) return [];
  const selectedScheme = schemeFilter.value;
  const stocks = payload.data[monthSelect.value] || [];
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
  const payload = activePayload();
  if (!payload) return [];
  return payload.comparisonSchemes?.[monthSelect.value] || payload.schemes || [];
}

function renderMovementSchemeOptions(preferredScheme = schemeFilter.value || "all") {
  const payload = activePayload();
  const comparisonSchemes = comparisonSchemesForSelectedMonth();
  schemeFilter.disabled = !payload || comparisonSchemes.length === 0;
  schemeFilter.innerHTML = `
    <option value="all">All schemes (${comparisonSchemes.length})</option>
    ${comparisonSchemes.map((scheme) => `<option value="${escapeHtml(scheme)}">${escapeHtml(scheme)}</option>`).join("")}
  `;
  schemeFilter.value = comparisonSchemes.includes(preferredScheme) ? preferredScheme : "all";
}

function renderSchemeCoverage() {
  const payload = activePayload();
  if (!payload || !monthSelect.value) {
    coverageSummaryText.textContent = "No category data is available for coverage.";
    schemeCoveragePeriod.textContent = "";
    schemeCoverageList.innerHTML = "";
    coverageCurrentHeading.textContent = "Current month";
    coveragePreviousHeading.textContent = "Previous month";
    return;
  }
  const selectedMonth = monthSelect.value;
  const previousMonth = previousMonthKey(selectedMonth);
  const comparisonSchemes = new Set(comparisonSchemesForSelectedMonth());
  const coverage = payload.schemeCoverage || Object.fromEntries(
    payload.schemes.map((scheme) => [scheme, { displayName: scheme, availableMonths: payload.months }]),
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
    ? `${comparisonSchemes.size} of ${coverageEntries.length} ${payload.label || categoryLabel(currentCategory)} schemes compared · ${excluded.length} excluded because ${excluded.length === 1 ? "a prior or current factsheet is unavailable" : "prior or current factsheets are unavailable"}.`
    : `${comparisonSchemes.size} of ${coverageEntries.length} ${payload.label || categoryLabel(currentCategory)} schemes compared · All tracked category schemes have both factsheets.`;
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
  const payload = activePayload();
  if (!payload || !monthSelect.value) return [];
  const previousMonth = previousMonthKey(monthSelect.value);
  const trendMonths = [previousMonthKey(previousMonth), previousMonth, monthSelect.value];
  const selectedScheme = schemeFilter.value;

  return trendMonths.map((month) => {
    if (!payload.data[month]) return { month, value: null };
    const monthSchemes = payload.comparisonSchemes?.[month] || payload.schemes;
    if (selectedScheme !== "all" && !monthSchemes.includes(selectedScheme)) {
      return { month, value: null };
    }

    const monthlyStock = payload.data[month]?.find((item) => item.isin === stock.isin);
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
  const quote = marketData.securities?.[stock.isin];
  const hasLtp = Number.isFinite(quote?.ltp);
  const hasMarketCap = Number.isFinite(quote?.marketCapCr);
  const ticker = tickerFor(stock.isin);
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
        <div class="stock-name">${companyNameHtml(stock.name, stock.isin)}</div>
        <div class="stock-meta">
          <span>${escapeHtml(stock.industry)}</span>
          <span aria-hidden="true">·</span><span class="ticker" title="${escapeHtml(tickerDescription(stock.isin))}">${escapeHtml(ticker || "—")}</span>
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
        <span class="market-value${hasLtp ? "" : " unavailable"}">${hasLtp ? priceFormatter.format(quote.ltp) : "—"}</span>
        ${hasLtp ? "" : '<span class="visually-hidden">No matching EOD quote was available for this ISIN.</span>'}
      </td>
      <td class="market-value-cell" title="${escapeHtml(quoteTitle)}">
        <span class="mobile-label">Market cap</span>
        <span class="market-value${hasMarketCap ? "" : " unavailable"}">${hasMarketCap ? marketCapFormatter.format(quote.marketCapCr) : "—"}</span>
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
    const marketCap = marketData.securities?.[stock.isin]?.marketCapCr;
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
  const payload = activePayload();
  if (!payload) return;
  const stocks = filteredStocks();
  if (marketCapSortDirection) {
    stocks.sort((left, right) => {
      const leftCap = marketData.securities?.[left.isin]?.marketCapCr;
      const rightCap = marketData.securities?.[right.isin]?.marketCapCr;
      const leftAvailable = Number.isFinite(leftCap);
      const rightAvailable = Number.isFinite(rightCap);
      if (leftAvailable !== rightAvailable) return leftAvailable ? -1 : 1;
      if (!leftAvailable) return 0;
      return marketCapSortDirection === "ascending" ? leftCap - rightCap : rightCap - leftCap;
    });
  }
  renderSummary(stocks);
  renderActiveFilters();

  stocksBody.innerHTML = stocks.length
    ? stocks.map(makeRow).join("")
    : `<tr class="empty-state"><td colspan="7"><strong>No matching stocks</strong>Try a different search or filter.</td></tr>`;
}

function updateCategoryCopy(payload) {
  const copy = categoryCopy(currentCategory);
  document.title = `${copy.adjective} portfolio changes${monthSelect.value ? ` — ${monthFormatter.format(monthDate(monthSelect.value))}` : ""}`;
  if (pageTitle) pageTitle.textContent = copy.heading;
  if (pageDescription) pageDescription.textContent = copy.description;
  if (viewSwitcher) viewSwitcher.setAttribute("aria-label", `${copy.label} data views`);
  if (requestSchemeButton) {
    requestSchemeButton.href = `https://mail.google.com/mail/?view=cm&fs=1&to=ailearnings610%40gmail.com&su=${encodeURIComponent(`Request another ${copy.label} scheme`)}&body=${encodeURIComponent("Scheme name:\nAMC:\nWhy this scheme would be useful:\n")}`;
  }
  if (payload) {
    const label = payload.label || copy.label;
    if (pageTitle) pageTitle.textContent = `${label} portfolio changes`;
  }
}

function renderMonth() {
  const payload = activePayload();
  updateCategoryCopy(payload);
  const label = categoryLabel(currentCategory);
  if (!payload) {
    renderDataError(`${label} data is unavailable in the loaded dataset.`);
    scopeLine.textContent = `${label} data unavailable`;
    summaryStrip.textContent = "No category data is available";
    activeFilters.hidden = true;
    schemeFilter.disabled = true;
    schemeFilter.innerHTML = '<option value="all">All schemes (0)</option>';
    renderSchemeCoverage();
    stocksBody.innerHTML = `<tr class="empty-state"><td colspan="7"><strong>${escapeHtml(label)} data unavailable</strong>The loaded dataset does not contain this category. No data from another category is shown.</td></tr>`;
    renderHoldings();
    return;
  }
  if (!monthSelect.value) {
    renderDataError(`${label} has no adjacent-month comparison in the loaded dataset yet.`);
    scopeLine.textContent = `${label} comparisons unavailable`;
    summaryStrip.textContent = "No adjacent-month comparisons are available";
    activeFilters.hidden = true;
    schemeFilter.disabled = true;
    schemeFilter.innerHTML = '<option value="all">All schemes (0)</option>';
    renderSchemeCoverage();
    stocksBody.innerHTML = `<tr class="empty-state"><td colspan="7"><strong>No ${escapeHtml(label)} comparisons available</strong>Holdings history remains available, but no two adjacent months are ready for movement comparison.</td></tr>`;
    renderHoldings();
    return;
  }
  renderDataError("");
  const selectedMonth = monthSelect.value;
  const previousMonth = previousMonthKey(selectedMonth);
  const date = monthDate(selectedMonth);
  const preferredScheme = schemeFilter.value || "all";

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
  return marketData.symbols?.[isin]?.symbol || marketData.securities?.[isin]?.symbol || "";
}

function tickerDescription(isin) {
  const metadata = marketData.symbols?.[isin];
  if (!metadata) return tickerFor(isin) ? "Exchange ticker" : "No verified exchange ticker available";
  return metadata.historical
    ? "Historical exchange ticker; this instrument has no current EOD quote"
    : `Exchange ticker as of ${metadata.asOf}`;
}

function holdingsSchemesForCategory() {
  if (!holdingsData) return [];
  const categorySchemes = holdingsData.categories?.[currentCategory]?.schemes;
  if (Array.isArray(categorySchemes)) {
    return categorySchemes.filter((name) => holdingsData.schemes?.[name]);
  }
  return Object.entries(holdingsData.schemes || {})
    .filter(([, scheme]) => (scheme.category || "small_cap") === currentCategory)
    .map(([name]) => name);
}

function holdingsForSelectedScheme() {
  return holdingsData?.schemes?.[holdingsSchemeSelect.value] || null;
}

function rebuildHoldingsSchemeOptions(preferredScheme = holdingsSchemeSelect.value) {
  const schemeNames = holdingsSchemesForCategory();
  holdingsSchemeSelect.disabled = schemeNames.length === 0;
  if (schemeNames.length === 0) {
    holdingsSchemeSelect.innerHTML = '<option value="">Unavailable</option>';
    return;
  }
  holdingsSchemeSelect.innerHTML = schemeNames
    .map((name) => `<option value="${escapeHtml(name)}">${escapeHtml(holdingsData.schemes[name].displayName || name)}</option>`)
    .join("");
  holdingsSchemeSelect.value = schemeNames.includes(preferredScheme) ? preferredScheme : schemeNames[0];
}

function renderHoldingsMonthOptions(preferredMonth = monthSelect.value) {
  const scheme = holdingsForSelectedScheme();
  if (!scheme) {
    holdingsMonthSelect.innerHTML = "";
    holdingsMonthSelect.disabled = true;
    return;
  }
  holdingsMonthSelect.disabled = scheme.availableMonths.length === 0;
  const selected = scheme.availableMonths.includes(preferredMonth)
    ? preferredMonth
    : scheme.availableMonths.at(-1);
  holdingsMonthSelect.innerHTML = scheme.availableMonths
    .slice()
    .reverse()
    .map((month) => `<option value="${month}" ${month === selected ? "selected" : ""}>${monthFormatter.format(monthDate(month))}</option>`)
    .join("");
}

function categoryHoldingsMonths() {
  const months = new Set();
  holdingsSchemesForCategory().forEach((name) => {
    (holdingsData.schemes[name].availableMonths || []).forEach((month) => months.add(month));
  });
  return [...months].sort().reverse();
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
  const label = categoryLabel(currentCategory);
  if (holdingsLoadError) {
    holdingsSchemeName.textContent = `${label} holdings unavailable`;
    holdingsLatestMonth.textContent = "";
    holdingsCount.textContent = "—";
    holdingsHead.innerHTML = "";
    holdingsBody.innerHTML = `<tr class="empty-state"><td><strong>Holdings data could not be loaded</strong>${escapeHtml(holdingsLoadError)}</td></tr>`;
    return;
  }
  if (!holdingsData) {
    holdingsSchemeName.textContent = `${label} holdings`;
    holdingsLatestMonth.textContent = "Loading holdings history…";
    holdingsCount.textContent = "—";
    holdingsHead.innerHTML = "";
    holdingsBody.innerHTML = `<tr class="empty-state"><td><strong>Open this view to load holdings</strong></td></tr>`;
    return;
  }
  const scheme = holdingsForSelectedScheme();
  if (!scheme) {
    holdingsSchemeName.textContent = `${label} holdings unavailable`;
    holdingsLatestMonth.textContent = "The loaded holdings dataset does not contain this category.";
    holdingsCount.textContent = "—";
    holdingsHead.innerHTML = "";
    holdingsBody.innerHTML = `<tr class="empty-state"><td><strong>${escapeHtml(label)} holdings unavailable</strong>No data from another category is shown.</td></tr>`;
    return;
  }
  if (!scheme.availableMonths?.length) {
    holdingsSchemeName.textContent = `${scheme.displayName || label} holdings unavailable`;
    holdingsLatestMonth.textContent = "No supported disclosure months are available for this scheme.";
    holdingsCount.textContent = "—";
    holdingsHead.innerHTML = "";
    holdingsBody.innerHTML = `<tr class="empty-state"><td><strong>No holdings history available</strong>Unavailable months are never treated as zero holdings.</td></tr>`;
    return;
  }
  let selectedMonth = holdingsMonthSelect.value;
  if (!scheme.availableMonths.includes(selectedMonth)) {
    selectedMonth = scheme.availableMonths.at(-1);
    holdingsMonthSelect.value = selectedMonth;
  }
  const latestMonth = scheme.availableMonths.at(-1);
  const holdings = filteredHoldings();
  const displayMonths = categoryHoldingsMonths();
  const heldCount = scheme.holdings.filter((holding) => (holding.quantities[selectedMonth] || 0) > 0).length;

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
        <td><div class="stock-name">${companyNameHtml(holding.name, holding.isin)}</div></td>
        <td><span class="ticker-value${tickerFor(holding.isin) ? "" : " unavailable"}" title="${escapeHtml(tickerDescription(holding.isin))}">${escapeHtml(tickerFor(holding.isin) || "—")}</span></td>
        <td>${escapeHtml(holding.industry)}</td>
        <td class="holding-trend-cell">${makeHoldingTrendBars(holding, scheme)}</td>
        ${displayMonths.map((month) => {
          const quantity = holding.quantities[month];
          const unavailable = !scheme.availableMonths.includes(month) || quantity === null;
          return `<td class="holding-quantity${month === selectedMonth ? " selected-month" : ""}${unavailable ? " unavailable" : ""}">${unavailable ? "Unavailable" : quantityFormatter.format(quantity)}</td>`;
        }).join("")}
      </tr>
    `).join("")
    : `<tr class="empty-state"><td colspan="${4 + displayMonths.length}"><strong>No matching holdings</strong>Try another stock, ticker or industry.</td></tr>`;
}

async function loadHoldingsData() {
  if (holdingsData) return holdingsData;
  if (!holdingsLoadPromise) {
    holdingsLoadError = null;
    const dataRequest = window.location.protocol === "file:"
      ? new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = "scheme_holdings_data.js?v=20261227-categories";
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
        if (!data || typeof data !== "object" || !data.schemes || typeof data.schemes !== "object") {
          throw new Error("Holdings dataset is malformed.");
        }
        holdingsData = data;
        holdingsLoadError = null;
        rebuildHoldingsSchemeOptions();
        renderHoldingsMonthOptions();
        renderHoldings();
        return data;
      })
      .catch((error) => {
        holdingsLoadError = "Use the hosted site or a local web server, then try again.";
        holdingsLoadPromise = null;
        renderHoldings();
        throw error;
      });
  }
  return holdingsLoadPromise;
}

function showView(view, { updateUrl = false } = {}) {
  const showHoldings = view === "holdings";
  currentView = showHoldings ? "holdings" : "movement";
  movementView.hidden = showHoldings;
  holdingsView.hidden = !showHoldings;
  movementTab.classList.toggle("active", !showHoldings);
  holdingsTab.classList.toggle("active", showHoldings);
  movementTab.setAttribute("aria-selected", String(!showHoldings));
  holdingsTab.setAttribute("aria-selected", String(showHoldings));
  movementTab.tabIndex = showHoldings ? -1 : 0;
  holdingsTab.tabIndex = showHoldings ? 0 : -1;
  if (showHoldings) {
    if (holdingsData) {
      rebuildHoldingsSchemeOptions();
      renderHoldingsMonthOptions();
      renderHoldings();
    } else {
      renderHoldings();
      loadHoldingsData().catch(() => {});
    }
  }
  if (updateUrl) syncUrl({ push: true });
}

function refreshMonthOptions() {
  const payload = activePayload();
  const months = categoryMonths(payload);
  const previous = monthSelect.value;
  monthSelect.disabled = months.length === 0;
  monthSelect.innerHTML = months.map((month, index) => `
    <option value="${month}" ${month === previous ? "selected" : index === 0 ? "selected" : ""}>${monthFormatter.format(monthDate(month))}${index === 0 ? " — Latest" : ""}</option>
  `).join("");
  if (!months.length) monthSelect.value = "";
}

function renderCategoryNavigation() {
  if (!categoryNavigation) return;
  const available = new Set(dataCategories().filter((category) => activePayloadFor(category)));
  categoryNavigation.querySelectorAll("[data-category]").forEach((link) => {
    const category = link.dataset.category;
    const isActive = category === currentCategory;
    const isAvailable = available.has(category);
    link.href = `?category=${encodeURIComponent(category)}&view=${encodeURIComponent(currentView)}`;
    link.classList.toggle("active", isActive);
    link.classList.toggle("unavailable", !isAvailable);
    if (isActive) {
      link.setAttribute("aria-current", "page");
    } else {
      link.removeAttribute("aria-current");
    }
    if (isAvailable) {
      link.removeAttribute("aria-disabled");
    } else {
      link.setAttribute("aria-disabled", "true");
    }
    let badge = link.querySelector("small");
    if (!isAvailable) {
      if (!badge) {
        badge = document.createElement("small");
        link.append(badge);
      }
      badge.textContent = "Unavailable";
    } else if (badge) {
      badge.remove();
    }
  });
}

function activePayloadFor(category) {
  const payload = rawCategoryPayload(category);
  return isValidCategoryPayload(payload) ? payload : null;
}

function syncUrl({ push = false, category = currentCategory, view = currentView } = {}) {
  try {
    const url = new URL(window.location.href);
    if (category) url.searchParams.set("category", category);
    else url.searchParams.delete("category");
    if (view) url.searchParams.set("view", view);
    else url.searchParams.delete("view");
    const method = push ? "pushState" : "replaceState";
    window.history[method]({ category, view }, "", url);
  } catch {
    // Local file URLs may disallow history updates; in-memory state still works.
  }
}

function readUrlState() {
  const params = new URLSearchParams(window.location.search);
  const requestedCategory = params.get("category");
  const requestedView = params.get("view");
  let category = "small_cap";
  let resetRequired = false;
  if (requestedCategory !== null && requestedCategory !== "") {
    if (CATEGORY_ORDER.includes(requestedCategory)) {
      category = requestedCategory;
    } else {
      resetRequired = true;
    }
  }
  let view = "movement";
  if (requestedView !== null && requestedView !== "") {
    if (requestedView === "movement" || requestedView === "holdings") {
      view = requestedView;
    } else {
      resetRequired = true;
    }
  }
  return { category, view, resetRequired };
}

function activateState({ category, view, updateUrl = false, push = false } = {}) {
  const changedCategory = category !== currentCategory;
  currentCategory = category;
  if (changedCategory) {
    schemeFilter.value = "all";
    holdingsSearch.value = "";
    holdingsSchemeSelect.value = "";
  }
  refreshMonthOptions();
  renderCategoryNavigation();
  if (holdingsData) rebuildHoldingsSchemeOptions(holdingsSchemeSelect.value);
  showView(view, { updateUrl: false });
  renderMonth();
  if (updateUrl) syncUrl({ push, category: currentCategory, view: currentView });
}

function renderMarketDataNotes() {
  const { asOf } = MarketFreshness.evaluate(marketData.asOf);
  if (asOf) {
    const marketDate = releaseFormatter.format(new Date(`${asOf}T00:00:00Z`));
    priceAsOf.textContent = marketDate;
    marketDataNote.textContent = `Market data uses EOD prices as of ${marketDate}; market capitalisation is shown in INR crore.`;
  } else {
    priceAsOf.textContent = "unavailable";
    marketDataNote.textContent = "The daily market-data date is missing or invalid. Verify prices and market caps against official exchange data.";
  }
}

function initializeControls() {
  renderMarketDataNotes();
  updateStatusFilterLabel();
}

function handleCategoryClick(event) {
  const link = event.target.closest("[data-category]");
  if (!link) return;
  event.preventDefault();
  const category = link.dataset.category;
  if (!CATEGORY_ORDER.includes(category)) return;
  activateState({ category, view: currentView, updateUrl: true, push: true });
}

function initializeApp() {
  initializeControls();
  if (!isPlainObject(screener)) {
    setDataError("Portfolio movement data could not be loaded. Use the hosted site or a local web server, then try again.");
    scopeLine.textContent = "Portfolio movement data unavailable";
    summaryStrip.textContent = "No portfolio data is available";
    stocksBody.innerHTML = '<tr class="empty-state"><td colspan="7"><strong>Portfolio data unavailable</strong>The movement dataset could not be loaded.</td></tr>';
    renderHoldings();
    return;
  }
  marketDataError = isPlainObject(window.MARKET_DATA)
    ? ""
    : "Daily market data could not be loaded; prices and market caps are unavailable.";
  categoryNavigation?.addEventListener("click", handleCategoryClick);
  const initialState = readUrlState();
  activateState({ category: initialState.category, view: initialState.view });
  if (initialState.resetRequired) syncUrl({ push: false });
}

monthSelect.addEventListener("change", () => {
  const scheme = holdingsForSelectedScheme();
  if (scheme?.availableMonths.includes(monthSelect.value)) {
    holdingsMonthSelect.value = monthSelect.value;
  }
  renderMonth();
});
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
marketCapSortButtons.forEach((button) => button.addEventListener("click", () => {
  marketCapSortDirection = marketCapSortDirection === "descending" ? "ascending" : "descending";
  marketCapHeading.setAttribute("aria-sort", marketCapSortDirection);
  const nextOrder = marketCapSortDirection === "descending" ? "lowest to highest" : "highest to lowest";
  marketCapSortButtons.forEach((control) => {
    control.setAttribute("aria-label", `Sort market cap from ${nextOrder}`);
    control.title = `Market cap: ${marketCapSortDirection === "descending" ? "highest to lowest" : "lowest to highest"}. Click to reverse.`;
    control.querySelector("[data-sort-indicator]").textContent = marketCapSortDirection === "descending" ? "↓" : "↑";
  });
  renderRows();
}));
marketCapFilter.addEventListener("change", renderRows);
schemeFilter.addEventListener("change", renderRows);
stockSearch.addEventListener("input", renderRows);
movementTab.addEventListener("click", () => showView("movement", { updateUrl: true }));
holdingsTab.addEventListener("click", () => showView("holdings", { updateUrl: true }));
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
  showView(nextTab === holdingsTab ? "holdings" : "movement", { updateUrl: true });
  nextTab.focus();
}));

function openMethodologyFromHash() {
  if (window.location.hash !== "#methodology") return;
  methodologyDisclosure.open = true;
  window.requestAnimationFrame(() => methodologyDisclosure.querySelector("summary").focus());
}

window.addEventListener("hashchange", openMethodologyFromHash);
window.addEventListener("popstate", () => {
  const state = readUrlState();
  activateState({ category: state.category, view: state.view });
  if (state.resetRequired) syncUrl({ push: false });
});

try {
  initializeApp();
  openMethodologyFromHash();
} catch (error) {
  setDataError("The portfolio screener could not be initialized. Reload the page or try the hosted site.");
  scopeLine.textContent = "Portfolio data error";
  summaryStrip.textContent = "No portfolio data is available";
  stocksBody.innerHTML = '<tr class="empty-state"><td colspan="7"><strong>Portfolio data unavailable</strong>The loaded data could not be rendered.</td></tr>';
}
