# Expanded market-data coverage and ISIN mapping

**Status:** Accepted on 2026-12-25

## Context

Adding seven schemes expands the portfolio-movement ISIN universe from 278 to
443 securities. The 2026-12-24 NSE/BSE snapshot priced 440 of 443. Three
securities remain unmatched with explicit explanations: a historical JB
Chemicals ISIN absent from current bhavcopies, an SML Mahindra rights
entitlement present in the security master but not traded, and Dr Agarwal's Eye
Hospital present in the security master but absent from recent bhavcopies. LIC
and DSP workbooks also record S.P. Apparels under source ISIN `INE212I01016`,
while current exchange files use `INE212I01024`.

## Decision

- Map the S.P. Apparels source ISIN to the current exchange ISIN through an
  explicit shared alias table in `build_daily_eod_market_data.py`, and publish
  that alias table in the generated market-data methodology.
- Keep unmatched securities in the payload with null price and market cap; never
  invent a price or market cap.
- Record each known unmatched ISIN explicitly and publish it in the coverage
  audit fields.
- Keep the 99% minimum price and market-cap coverage gates. Coverage regression
  checks count only explicitly known unmatched exceptions as accounted for; any
  newly unmatched or unexpected security still fails publication.
- Treat added known unmatched exceptions or ISIN aliases as code-reviewed data
  changes, not runtime overrides.

## Consequences

The expanded universe can publish with audited exceptions and a resolved S.P.
Apparels quote while still rejecting unexplained coverage loss or new unmatched
securities.
