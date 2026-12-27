# Category identities and ticker-only holdings coverage

Status: Accepted on 2026-12-27

## Decision

Reuse existing combined AMC disclosures for 17 additional schemes: Large Cap
5, Mid Cap 6, and Multi Cap 6. Preserve all 13 Small Cap schemes. Stable scheme
keys/categories are separate from their shared AMC download identity. Resolve
original files deterministically within configured roots and verify manifest
hashes; present errors or conflicting copies block rather than silently falling
back. Keep unavailable history distinct from zero and block incomplete active
months. Large & Mid Cap and Bandhan are outside this release.

Price coverage remains the union of movement ISINs. A separate `symbols` map
also covers holdings-only identities using exact-ISIN quotes, then unambiguous
security-master records. Historical symbols are marked and never imply a
current quote. Do not guess a ticker from company-name similarity. Keep rows
and reported quantities when a quote/ticker is absent; display `—` for the
unavailable field, as approved by the user.

Extend the existing audited ISIN mapping with Bosch `INE323A01026` →
`INE323A01034`, effective 2026-12-23, following the official subdivision/ISIN
notices. Do not alter original holdings quantities or treat a current quote
as a historical holding valuation.

Keep TVS Motor preference shares `INE494B04019` as a known null-quote
exception, separate from ordinary TVS equity. The security master identifies
its historical ticker as `TVSMNCRPS`; the exchange suspended the instrument
from 2026-08-21 for maturity. Never substitute `TVSMOTOR` prices.

The earlier [market-data coverage decision](2026-12-25-expanded-market-data-coverage.md)
continues to apply: 99% minimum price and market-cap coverage, explicit known
exceptions, rejection of unexpected gaps, and reviewed alias changes.
Same-day publication compares identity/coverage hashes so an expanded universe
cannot be skipped just because its trading date matches the prior snapshot.

## Evidence and consequences

Offline source reconciliation covered all 5,105 added ISIN/quantity records
across 78 scheme-months. The candidate provides 61 adjacent comparisons.
The unchanged official 2026-12-24 exchange files map 701/701 ticker identities
and price 604/608 movement identities (99.34%), with four explicit unmatched
instruments and no unexpected gaps. Null quotes remain for JB Chemicals,
Dr Agarwal's Eye Hospital, SML Mahindra rights, and TVS preference shares.

Sources: [NSE Bosch notice, NSE/CML/78084](https://nsearchives.nseindia.com/content/circulars/CML78084.pdf),
[MSE Bosch old/new ISIN notice](https://www.msei.in/SX-Content/Circulars/2026/December/Circular-20305.pdf),
[NSE TVS preference-share suspension, NSE/CML/75827](https://nsearchives.nseindia.com/content/circulars/CML75827.pdf).
Exact ticker metadata and exchange-file SHA-256 values remain in the generated
market payload and `market-data/manifest.json` audit trail.
