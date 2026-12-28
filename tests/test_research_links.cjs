// Purpose: verify Screener.in company-link resolution against shipped metadata.
// Input: shipped link helper and MARKET_DATA identities. Output: Node test results.
// Run: node --test tests/test_research_links.cjs
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.join(__dirname, "..", "stocks-to-read-ui");
const context = vm.createContext({ window: {} });
vm.runInContext(fs.readFileSync(path.join(root, "evaluate_research_link.js"), "utf8"), context);
vm.runInContext(fs.readFileSync(path.join(root, "daily_eod_market_data.js"), "utf8"), context);
context.marketData = context.window.MARKET_DATA;
function resolve(isin) {
  context.isin = isin;
  context.result = vm.runInContext("ResearchLink.resolve(isin, marketData)", context);
  return context.result;
}

test("Bajaj Auto resolves to the exact Screener.in URL", () => {
  assert.equal(resolve("INE917I01010"), "https://www.screener.in/company/BAJAJ-AUTO/");
});

test("current NSE symbols, including non-EQ series, resolve once", () => {
  assert.equal(resolve("INE301A01014"), "https://www.screener.in/company/RAYMOND/");
  assert.equal(resolve("INE1G2W01011"), "https://www.screener.in/company/QLINE/");
});

test("URL-significant symbol characters are encoded without extra paths", () => {
  assert.equal(resolve("INE101A01026"), "https://www.screener.in/company/M%26M/");
  const synthetic = vm.runInContext(
    "ResearchLink.resolve('INE1', { symbols: { INE1: { symbol: 'A/B?#+', historical: false, source: 'NSE bhavcopy' } } })",
    context,
  );
  assert.equal(synthetic, "https://www.screener.in/company/A%2FB%3F%23%2B/");
  assert.doesNotMatch(synthetic, /consolidated/);
});

test("BSE-only, missing, historical and special instruments stay unlinked", () => {
  for (const isin of ["INE721I01024", "INE000000000", "INE934C01018", "INE572A01036", "INE494B04019", "INE294B20019"]) {
    assert.equal(resolve(isin), null, isin);
  }
});

test("untrusted metadata shapes and missing source cannot produce links", () => {
  const cases = [
    "null",
    "{ symbols: {} }",
    "{ symbols: { INE1: null } }",
    "{ symbols: { INE1: { symbol: '', historical: false, source: 'NSE bhavcopy' } } }",
    "{ symbols: { INE1: { symbol: 'TEST', historical: true, source: 'NSE bhavcopy' } } }",
    "{ symbols: { INE1: { symbol: 'TEST', historical: false, source: 'securityMaster' } } }",
    "{ symbols: { INE1: { symbol: 'TEST', historical: false, source: 'BSE bhavcopy' } } }",
  ];
  for (const expression of cases) {
    assert.equal(vm.runInContext(`ResearchLink.resolve('INE1', ${expression})`, context), null, expression);
  }
  assert.equal(vm.runInContext("ResearchLink.resolve(null, marketData)", context), null);
  assert.equal(vm.runInContext("ResearchLink.resolve('INE917I01010', null)", context), null);
});
