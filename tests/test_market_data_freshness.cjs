// Purpose: verify the agreed >3 India-calendar-day EOD warning, without a browser.
// Input: shipped freshness helper and deterministic clocks. Output: Node test results.
// Run: node --test tests/test_market_data_freshness.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const context = vm.createContext({});
vm.runInContext(fs.readFileSync(path.join(__dirname, '../stocks-to-read-ui/evaluate_market_freshness.js'), 'utf8'), context);
function evaluate(asOf, now) {
  context.asOf = asOf;
  context.instant = now;
  return JSON.parse(vm.runInContext('JSON.stringify(MarketFreshness.evaluate(asOf, new Date(instant)))', context));
}

test('exactly three calendar days old is not stale; four is stale', () => {
  assert.equal(evaluate('2026-12-24', '2026-12-27T18:29:59Z').status, 'recent');
  const result = evaluate('2026-12-24', '2026-12-27T18:30:00Z');
  assert.equal(result.status, 'stale');
  assert.equal(result.ageDays, 4);
  assert.match(result.label, /Prices may be stale/);
});
test('calendar age uses India midnight rather than elapsed 72 hours or client timezone', () => {
  assert.equal(evaluate('2026-12-24', '2026-12-24T18:29:59Z').ageDays, 0);
  assert.equal(evaluate('2026-12-24', '2026-12-24T18:30:00Z').ageDays, 1);
  assert.equal(evaluate('2026-12-24', '2026-12-24T23:59:00-08:00').ageDays, 1);
});
test('weekends and holidays count, without claiming quotes are live', () => {
  const result = evaluate('2026-12-24', '2026-12-27T10:00:00Z');
  assert.equal(result.ageDays, 3);
  assert.equal(result.status, 'recent');
  assert.match(result.explanation, /Not live quotes/);
  assert.match(result.explanation, /weekends and holidays count/);
});
test('month, year and leap-day boundaries use real calendar dates', () => {
  assert.equal(evaluate('2026-12-31', '2027-01-04T00:00:00Z').ageDays, 4);
  assert.equal(evaluate('2028-02-29', '2028-03-03T00:00:00Z').ageDays, 3);
  assert.equal(evaluate('2028-02-29', '2028-03-04T00:00:00Z').status, 'stale');
});
test('missing, malformed and impossible dates cannot appear recent or throw', () => {
  for (const value of [null, undefined, '', '2026-02-30', '2026-13-01', '2026-12-32',
    '2026-2-01', '2026-12-24T00:00:00Z', '<script>', 20261224, {}]) {
    const result = evaluate(value, '2026-12-27T00:00:00Z');
    assert.equal(result.status, 'unavailable');
    assert.equal(result.asOf, null);
    assert.equal(result.ageDays, null);
  }
});
test('future EOD dates remain visible but need review, never recent', () => {
  const result = evaluate('2026-12-28', '2026-12-27T10:00:00Z');
  assert.equal(result.status, 'unavailable');
  assert.equal(result.asOf, '2026-12-28');
  assert.equal(result.ageDays, -1);
  assert.match(result.explanation, /future/);
});
test('invalid current clock cannot mark a snapshot recent', () => {
  const result = evaluate('2026-12-24', 'not a date');
  assert.equal(result.status, 'unavailable');
  assert.equal(result.ageDays, null);
  assert.equal(result.asOf, '2026-12-24');
});
test('the agreed threshold stays three days', () => {
  assert.equal(vm.runInContext('MarketFreshness.warningAfterDays', context), 3);
});
