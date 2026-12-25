# UI/UX polish handover

## Purpose

Polish the existing Mutual Fund Portfolio Movement Screener into a credible, production-quality financial research product without changing its core feature set or data pipeline.

The two success measures are:

1. The interface has clear hierarchy, low cognitive load, good data-scanning ergonomics, and the level of finish expected from a real market-research product.
2. The interface does not look like a generic AI-generated dashboard or landing-page template.

This is a UI, information-hierarchy, responsive-layout, copy, and accessibility pass. The underlying movement calculations, holdings data, filters, generated datasets, and static deployment model must remain intact.

Read `AGENTS.md` and `PROJECT_MANIFEST.yaml` before changing source files. Preserve existing user work and do not overwrite unrelated pipeline changes.

## Current implementation

The required product functionality already exists:

- Portfolio changes across adjacent factsheet months
- Scheme-specific movement filtering
- Multi-select movement statuses
- Search by stock name, ticker, ISIN, or industry
- Market-cap range filtering
- EOD price and market-cap data
- Scheme coverage and availability states
- Full scheme holdings histories, including unchanged holdings
- Missing-month handling that distinguishes unavailable data from zero holdings
- Static local-file and hosted-site data loading

The primary UI files are:

- `stocks-to-read-ui/index.html`
- `stocks-to-read-ui/portfolio_movement_screener.css`
- `stocks-to-read-ui/portfolio_movement_screener.js`

Generated data files must not be hand-edited.

## Product character

Design this as a focused research workspace, not a marketing homepage and not a decorative fintech dashboard.

The visual tone should be:

- Calm
- Dense enough for market users
- Precise
- Evidence-led
- Neutral and professional
- Easy to scan repeatedly

The data table and its controls are the product. They must be visually dominant.

## Non-negotiable scope constraints

Keep the existing features and structure at the product level. Do not add or require:

- A backend, database, authentication, API, or live-price service
- New fund categories or substituted portfolio data
- Buy/sell recommendations
- Portfolio actions
- AI summaries
- Charts merely for decoration
- Saved screens, alerts, exports, sorting, configurable columns, or other new product functionality unless separately authorised

Component presentation and responsive layout may change substantially as long as the same information and controls remain available.

## Required page hierarchy

The current page behaves like a marketing landing page above a data product. Replace that with a task-first application hierarchy.

Target desktop structure:

```text
[Fund activity]                              Methodology   Feedback

Small-cap portfolio changes                     [Nov 2026 ▾]
Comparing Nov vs Oct · 5 schemes · Prices as of 8 Dec 2026
Stocks held by tracked small-cap schemes—not only small-cap stocks

[Portfolio changes]  [Holdings history]

[Search stocks…                  ] [Status ▾] [Market-cap range ▾] [Scheme ▾]

177 stocks     127 added/increased · 37 reduced · 13 exited
Coverage: 5 of 6 schemes compared  [View details]

--------------------------------------------------------------------------
Stock                 Qty change      Net status    Price      Market cap
...
```

The exact counts, dates, months, and scheme totals must be derived from the loaded data rather than hardcoded.

### First-viewport requirement

On a typical laptop viewport around 1440 × 900, at least the table header and one real data row should be visible without scrolling. Search and all primary filters must also be reachable without scrolling.

## 1. Application header

Replace the current large category-navigation row with a compact application header.

Required behavior and content:

- Product identity on the left: `Fund activity` or `Fund activity screener`
- Low-priority links on the right, such as `Methodology` and `Feedback`
- Keep the header visually quiet and approximately 52–64px high
- Do not make the product mark compete with the page title

### Future categories

Do not show Mid Cap, Focused Funds, Long-term Holdings, and repeated `Coming soon` pills in primary navigation while only Small Cap works.

If future categories must remain visible, place them in a low-priority `Coverage and roadmap` disclosure or footer. They must not resemble active controls.

Move `Request a category` and `Request another scheme` to the Feedback or coverage-details area. The existing email fallback is acceptable until a real form URL is supplied.

## 2. Page header and global scope

Use the following content hierarchy:

- H1: `Small-cap portfolio changes`
- Supporting text: `Track month-on-month quantity changes in stocks held by selected small-cap mutual fund schemes.`
- Clarification: these are stocks held by small-cap schemes, not necessarily small-cap stocks
- Compact scope line showing comparison period, compared-scheme count, and market-price date

Recommended scope format:

> Comparing November 2026 vs October 2026 · 5 schemes · Prices as of 8 December 2026

### Month selector

The factsheet month changes the whole page, including the comparison period, coverage, available schemes, summaries, and results. It is a global scope control, not a row filter.

- Move it to the page-header area, aligned with the H1 or scope line
- Express the adjacent comparison explicitly
- Preserve compatible search and filter choices when changing month where practical
- Never hardcode the example month or date

Remove the stale hardcoded October content from the initial HTML. Use a neutral loading state or populate all date-dependent text from the data.

## 3. Primary views

Keep two top-level views but change the visible labels to:

- `Portfolio changes`
- `Holdings history`

Do not use `Market movements`; the primary data represents mutual-fund portfolio movements, not price movements.

Place the view selector directly below the page header and above coverage details and working controls.

Use proper tab semantics:

- Container with `role="tablist"`
- Each control with `role="tab"`
- Each view with `role="tabpanel"`
- Correct `aria-selected`, `aria-controls`, and keyboard behavior

The tabs may be visually understated. Avoid a large rounded segmented-control treatment if simple underlined or bordered tabs provide clearer hierarchy.

## 4. Portfolio-change controls

Place search first and make it the widest control. Then show:

1. Status
2. Market-cap range
3. Scheme

The month selector must not appear in this filter row.

Requirements:

- Keep all current search and filter behavior
- Label the market-cap control `Market-cap range`
- Keep numeric rupee bands; do not imply that fixed rupee thresholds are official SEBI large-, mid-, or small-cap classifications
- Retain multi-select status filtering
- Keep a clear reset action inside the status popover
- Show applied filters clearly without adding decorative pills when no filters are active
- If active-filter chips are used, render them only when a filter is applied and provide `Clear all`

When the factsheet month changes, do not reset the user's query gratuitously. Preserve selections that are still valid for the new month and reset only values that are no longer available.

## 5. Summary and coverage

Replace the four equal summary cards with a compact result summary associated with the table.

Use accurate labels:

- `Stocks changed`
- `Added or increased`
- `Reduced`
- `Exited`

Do not use `Net additions` or `Net reductions` for counts of stocks. Those phrases imply aggregated quantities rather than status counts.

### Coverage default state

Coverage is essential for trust but secondary to the research task. Collapse the full scheme-coverage grid by default.

Recommended summary:

> 5 of 6 schemes compared · 1 excluded because no prior-month factsheet is available. View details

Inside the details view, use a compact table rather than three repeated badges on every scheme:

| Scheme | Current month | Previous month | Comparison |
|---|---|---|---|
| Example | Available | Unavailable | Excluded |

Requirements:

- Derive all states from the generated datasets
- Explain why a scheme is excluded
- Surface anomalies first
- Do not repeatedly label every normal scheme as `In workbook`, `Month available`, and `In comparison`
- Never present unavailable or pre-launch data as zero

## 6. Portfolio-change table

The table is the primary product surface.

### Visible column labels

Use:

- `Stock`
- `Quantity change`
- `Net status`
- `Price` with the EOD date in secondary text
- `Market cap (₹ cr)`
- `Scheme activity`

Do not use:

- `Scrip name`
- Bare `Status`
- `LTP` when the value is an EOD snapshot

### Alignment and density

- Left-align stock and scheme activity
- Right-align quantity change, price, market cap, and holdings quantities
- Use tabular numerals for all financial values
- Reduce excessive row height; target approximately 48–58px for normal rows where content permits
- Keep row hover subtle
- Use a sticky table header
- On horizontally scrolling layouts, keep the stock column sticky
- Add a table caption for assistive technology
- Display the market-cap unit in the header rather than repeating decorative text unnecessarily

### Scheme activity

Keep scheme-level activity visible, but reduce the current chip density.

Preferred presentation:

> Invesco **+8,69,318** · ITI **−1,20,400**

Requirements:

- Preserve the scheme name, direction, and exact quantity
- Use green/red plus explicit signs so colour is not the only signal
- Avoid a separate filled or outlined pill for every scheme unless only one or two are present
- Preserve exact values in accessible text if an abbreviated visual value is introduced

### Status treatment

- Use sentence case
- Reserve green for additions/increases and red for reductions
- Use a neutral or blue treatment for new positions
- Use a neutral treatment for exits unless there is a strong semantic reason otherwise
- Avoid uppercase micro-badges with heavy borders

### Missing market data

Do not rely on an em dash with a hover-only tooltip.

- Show a readable `Unavailable` or `N/A` state
- Provide accessible explanatory text
- Surface price-coverage completeness near the table, for example `Prices available for 166 of 177 results`
- Derive completeness from the currently visible dataset

## 7. Holdings-history view

Preserve the complete monthly holdings history, including unchanged holdings.

Required UI:

- Scheme selector
- Search by stock name, ticker, or industry
- Selected scheme name
- Latest available factsheet month
- Count of stocks held in the selected month
- Full monthly quantity history
- Clear unavailable state for missing source months

### Month-control semantics

The current month control mainly highlights a column and changes the count while the table still shows all months. Make the control and behavior agree.

Choose one of these presentation approaches without changing the underlying data:

1. Rename the control to `Highlight month`, or
2. Keep `Portfolio month` but make the selected month the visually primary/fixed column while retaining access to the full history

Do not imply that the other months have been filtered away when they are still visible.

Clarify whether the table contains:

- Stocks held in the selected month, or
- Stocks appearing in any available factsheet

The visible copy and count must match the actual row population.

For horizontally scrolling histories, keep the stock name and selected month visible or sticky where practical.

## 8. Visual system

### Typography

- Use one professional sans-serif family throughout
- Recommended options: Inter, IBM Plex Sans, Source Sans 3, or the existing system stack
- H1: approximately 28–36px, semibold
- Section headings: approximately 18–24px
- Body: 14–16px
- Do not use text below 12px for meaningful information
- Avoid excessive uppercase and letter spacing
- Use tabular numerals for financial data

Remove the large Georgia editorial heading treatment. A serif may remain only if there is a deliberate brand system; do not mix it into data-section headings by default.

### Colour

- Use a neutral light canvas and white data surface
- Use a neutral or blue interaction accent
- Reserve green/red primarily for positive/negative financial meaning
- Maintain WCAG AA contrast for body text and controls
- Do not use pale grey text for essential dates, unavailable states, or labels

### Shape and elevation

- Container radius: approximately 6–10px
- Control radius: approximately 4–8px
- Pills only for true tags or categorical statuses
- Remove the large floating-card shadow
- Prefer borders and very subtle elevation
- Avoid cards inside cards unless grouping cannot be communicated through spacing and dividers

### Spacing and width

- Reduce the large top padding and 52px navigation-to-hero gap
- Use a wider desktop workspace, approximately 1280–1440px where viewport size permits
- Keep the table visually connected to its filters and summary
- Use asymmetrical widths based on importance; do not force all metadata into equal cards

## 9. Responsive behavior

The current 1080px-minimum table inside a 320px viewport is overflow handling, not a complete mobile experience.

### Tablet

- Allow horizontal table scrolling
- Keep the stock column sticky
- Keep the table header sticky
- Provide a subtle horizontal-scroll affordance when content extends offscreen
- Stack secondary controls only as needed

### Mobile

At approximately 640px and below, use a compact row/card presentation for portfolio changes:

- First line: stock name, net quantity change, net status
- Second line: ticker/industry, price, market cap
- Scheme activity behind an expandable `N schemes` control or a clearly separated final line
- Filters in a compact drawer, sheet, or vertically stacked control group
- Coverage collapsed by default

The same data and actions must remain available. Do not simply expose a 1080px table and require blind horizontal scrolling.

## 10. Accessibility and interaction quality

Required corrections:

- Proper tablist/tab/tabpanel semantics and keyboard behavior
- Visible focus states for all interactive controls
- Table captions and correct header associations
- Minimum practical touch target around 40–44px
- No essential information available only on hover
- No colour-only status communication
- Descriptive labels for search, filters, expandable coverage, and unavailable states
- Respect `prefers-reduced-motion`

Correct the global Escape behavior. Escape should return focus to the status button only when it closes an open status popover. Pressing Escape elsewhere on the page must not unexpectedly move focus.

## 11. Data trust and methodology

Add or preserve a compact trust layer containing:

- Portfolio factsheet period
- Adjacent comparison period
- Number of schemes compared
- Number of schemes available but excluded, with reason
- EOD market-data date
- Price-coverage completeness
- Definition of quantity change
- Methodology link or disclosure
- Data-source description
- Educational/not-investment-advice disclaimer

Do not invent official per-scheme publication dates. If a processing timestamp is shown, label it `Data processed` or `Data checked`, never `Published on`.

Avoid repeating the full disclaimer inside every view if a single global footer can communicate it clearly.

## 12. Copy requirements

Use plain, specific language. Avoid generic fintech marketing language.

Required replacements:

| Current | Replace with |
|---|---|
| Mutual Fund Portfolio Movement Screener | Small-cap portfolio changes |
| Market movements | Portfolio changes |
| Scheme holdings | Holdings history |
| Scrip name | Stock |
| Net quantity change | Quantity change |
| Status | Net status |
| LTP | Price / Close price |
| Market cap | Market cap (₹ cr) |
| Net additions | Added or increased |
| Net reductions | Reduced |
| Factsheet month inside filter row | Global month/comparison control |

Do not tell users to add a stock to a portfolio or present fund activity as a recommendation.

## 13. Anti-template checklist

The finished page should not contain the following combination of generic AI-dashboard signals:

- Giant editorial hero above the working interface
- Soft gradient canvas plus a large floating white card
- Rounded pills for navigation, metadata, filters, coverage, and statuses simultaneously
- Repeated `Coming soon` roadmap items in the primary header
- Three or four equal-width metric cards used only to fill a row
- Excessive uppercase microcopy and letter spacing
- Large decorative shadows
- Generic copy such as `a starting point for independent research` when more specific language is available
- Every section enclosed in its own rounded card

The interface may still be visually refined; the goal is deliberate restraint rather than removing all character.

## Data integrity requirements

These existing rules remain mandatory:

- Do not convert missing scheme data into a zero holding
- `0` means the scheme genuinely held zero quantity in an available monthly portfolio
- `null` or unavailable means the scheme had no source data for that month
- Do not publish an incomplete month as though every tracked scheme were available
- Retain ISIN internally as the stable join key
- Show exchange ticker in the normal visible metadata when available
- Treat market prices as EOD data, never live data
- Read all dates and coverage states from generated data
- Do not hand-edit generated JavaScript or JSON datasets

## Implementation order

Complete the UI pass in this order:

1. Page hierarchy and application header
2. Global month/comparison scope
3. View labels and tab semantics
4. Compact coverage and summary treatment
5. Filter layout and filter-preservation behavior
6. Table density, alignment, labels, and sticky behavior
7. Holdings-view semantics
8. Visual-system cleanup
9. Tablet and mobile presentation
10. Accessibility and focus behavior
11. Final copy, methodology, and disclaimer pass

Verify each stage before continuing.

## Acceptance criteria

### Product comprehension

- Within five seconds, a first-time user can identify the fund category, comparison months, number of compared schemes, and price date
- The interface clearly communicates that it tracks stocks held by small-cap schemes, not exclusively small-cap stocks
- `Portfolio changes` cannot be mistaken for live market-price movement

### Hierarchy and efficiency

- On a 1440 × 900 viewport, the table header and at least one real row are visible without scrolling
- Search and primary filters are available without scrolling
- The data table is the dominant visual surface
- Full coverage details do not interrupt the primary workflow

### Visual quality

- No giant marketing hero remains
- Coming-soon categories are removed from primary navigation
- Pills are reserved for genuine tags/statuses
- Numeric columns align consistently
- Shadows, radii, colour, and spacing follow one restrained system
- The page no longer resembles a generic SaaS/AI dashboard template

### Functional preservation

- Existing portfolio-change search and filters continue to work
- Scheme filtering continues to use scheme-specific quantities and statuses
- Multi-select status filtering continues to work
- Holdings history continues to include unchanged holdings
- Missing source months remain unavailable and never become zero
- ISIN remains an internal join/search key and ticker remains the visible identifier
- Dates, counts, and coverage remain data-driven

### Responsive and accessible behavior

- Desktop, tablet, and mobile layouts are intentionally designed
- Mobile users are not forced to navigate a blind 1080px-wide table
- Tabs work with keyboard and assistive technology
- Focus does not jump unexpectedly when Escape is pressed
- Essential explanations work on touch devices and do not depend on hover
- Text, status colours, controls, and focus indicators meet WCAG AA expectations

### Research usability test

In a five-user test with people familiar with markets, at least four users should be able to do each of the following within 30 seconds:

- Identify the comparison period
- Find the stock with the largest quantity addition
- Identify which scheme or schemes contributed to that movement
- Filter to reductions or exits
- Understand why a scheme was excluded from a comparison

Ask users to rate these statements from 1 to 5:

- `This feels like a production-ready research product` — target average at least 4
- `The data and its freshness are easy to understand` — target average at least 4
- `This looks generic or template-generated` — target average below 2

## Completion requirements

- Preserve the static hosting model
- Run all relevant existing validation/tests
- Test both views with the latest and an older factsheet month
- Test a scheme-specific movement view
- Test a month where a scheme is unavailable or excluded
- Test missing EOD price states
- Test at representative desktop, tablet, and mobile widths
- Update `PROJECT_MANIFEST.yaml` only if files are created, removed, renamed, or their pipeline responsibilities change
- Do not overwrite unrelated uncommitted changes
