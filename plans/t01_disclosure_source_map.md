# Consolidated small-cap disclosure source map

Last updated: 2026-12-25

This is the index of official AMC sources and implementation state for the
small-cap expansion. Detailed evidence lives in `data/amc_disclosure_sources.json`,
the monthly manifests under `downloads/YYYY-MM/manifest.json`, and the T01 notes
in this folder.

## Supported on the integration branch (2026-08 through 2026-11)

| Key | Scheme | Official landing page | Discovery method | Workbook selection | Launch month |
| --- | --- | --- | --- | --- | --- |
| `lic` | LIC MF Small Cap Fund | https://www.licmf.com/downloads/monthly-portfolio | Official form-POST monthly portfolio lookup | Single-sheet workbook, sheet `LEESCF` | 2017-06 |
| `boi` | Bank of India Small Cap Fund | https://www.boimf.in/investor-corner#t2 | Official Sitefinity `GetDocuments` catalogue API | Combined workbook, sheet `YB34` | 2018-12 |
| `union` | Union Small Cap Fund | https://www.unionmf.com/about-us/downloads | Official OData downloads catalogue | Single-sheet workbook, sheet `Small Cap` | 2014-06 |
| `absl` | Aditya Birla Sun Life Small Cap Fund | https://mutualfund.adityabirlacapital.com/forms-and-downloads/portfolio | Monthly Portfolio accordion API discovered from landing page | Monthly ZIP containing legacy `.xls`; sheet `BSLTA1` via Index map | 2007-05 |
| `dsp` | DSP Small Cap Fund | https://www.dspim.com/mandatory-disclosures/portfolio-disclosures | Server-rendered month-end disclosure anchors | Monthly ZIP; select equity workbook by content; sheet `SMALLCAP` | 2007-06 |
| `pgim` | PGIM India Small Cap Fund | https://www.pgimindia.com/mutual-funds/disclosures/Portfolios/Monthly-Portfolio | Official public disclosure catalogue API | Official XLSX; sheet `Small Cap` | 2021-07 |
| `mahindra` | Mahindra Manulife Small Cap Fund | https://www.mahindramanulife.com/downloads | Official encrypted downloads catalogue API | Combined workbook, sheet `MMF21` by title lookup | 2022-12 |

All seven schemes are established funds whose canonical coverage begins at
`2026-08` for the validated onboarding window. Earlier months remain
unavailable (`None`), not zero holdings, and `launch_month` is not rewritten to
the coverage start.

## Existing supported schemes

Invesco India Smallcap Fund, ITI Small Cap Fund, TRUSTMF Small Cap Fund, Helios
Small Cap Fund, Abakkus Small Cap Fund, and Carnelian Small Cap Fund remain
unchanged in the canonical history and website datasets.

## Blocked

| Key | Scheme | Source | Current evidence |
| --- | --- | --- | --- |
| `bandhan` | Bandhan Small Cap Fund | https://bandhanmutual.com/downloads/portfolio-summary/monthly | Official dated CMS posts return HTTP 200 for 2026-08..2026-11 with expected titles but expose no public workbook anchors; the encrypted attachment service is unresolved after two attempts. Excluded from supported datasets; tracker `Blocked`. |

See `docs/decisions/2026-12-25-defer-bandhan-small-cap.md`.

## Detailed research notes

- `plans/t01_boi_lic.md` — Bank of India and LIC.
- `plans/t01_absl_dsp.md` — Aditya Birla Sun Life and DSP.
- `plans/t01_union_mahindra.md` — Union and Mahindra (research dated before the
  recurring Mahindra API implementation; current Mahindra implementation is
  recorded in `plans/t01_pgim_bandhan.md`).
- `plans/t01_pgim_bandhan.md` — PGIM, Mahindra, and Bandhan implementation and
  blocker record.
