# P0 automation board

The objective is a low-maintenance pipeline with short feedback loops. A failed
or incomplete month must stop before the public website changes.

## Flow

`AMC files → normalized holdings → website datasets → review PR → main → Cloudflare`

Excel is an optional review export from normalized holdings. Supabase is for
durable raw-file storage and later query access; it is not required for the
first GitHub feedback loop.

## Done

| Item | Owner | Evidence |
| --- | --- | --- |
| P0-01 Safe monthly controller | Code | Stages outputs, validates the target month, runs tests, and writes `refresh_report.json`. |
| P0-02 Completeness gate | Code | Missing supported scheme data fails before publishing; missing data is never treated as zero. |
| P0-03 Normalized machine layer | Code | JSON now feeds both website generators and optional Excel export. |
| P0-04 Cloud-safe mode | Code | `--skip-workbook` removes the desktop spreadsheet dependency. |
| P0-05 Incremental history | Code | A new month can replace/extend the versioned normalized history. |
| P0-06 Manual GitHub workflow | Code | A manually selected month is validated and proposed through a pull request. |
| P0-07 Manual EOD workflow | Code | A manually dispatched workflow stages and validates official NSE/BSE data, retains 30-day audit evidence, and proposes only the two tracked market-data outputs through a review pull request. |
| P0-08 First live EOD refresh | Operations | [Run 51561623711](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51561623711) validated official 2026-12-23 data; [PR #4](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/4) merged it, production deployment passed, and [run 51562517682](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51562517682) proved a duplicate is a clean no-op with no PR. |

## In verification

| ID | Item | Status | Evidence / feedback loop |
| --- | --- | --- | --- |
| D06 | Enable the weekday EOD schedule | `VERIFY` | Weekday schedule at 9:45 PM IST (16:15 UTC), Monday-Friday, with manual dispatch retained, default scheduled lookback handling, and a guard that keeps at most one open `automation/eod-*` pull request. Review the first five scheduled runs, including a holiday or duplicate no-op, before marking done. |

## Ready next

| Item | Background work | Human input | Dependency | Feedback loop |
| --- | --- | --- | --- | --- |
| Run the first GitHub refresh | GitHub downloads, validates, regenerates, and opens a PR | Select a published month and click **Run workflow** | Current code pushed to GitHub | A PR appears, or an audit artifact explains the failure. |
| Add Supabase raw archive | Upload each original AMC file plus its manifest and checksum | Create/select a Supabase project and add service credentials as GitHub secrets | First manual workflow proven | Confirm one month can be uploaded and downloaded with matching hashes. |
| Add monthly schedule | Re-run publication checks until the month is complete | Choose the check date/time and notification preference | Manual GitHub run stable | Scheduled run either opens one PR or reports no change. |
| Show EOD freshness clearly | Display the market-data date and a stale-data warning without converting missing prices to zero | Confirm the stale-age threshold | First live EOD refresh proven | Verify the date and warning behavior on desktop and mobile. |

## Human-only decisions

- Create or choose the Supabase project.
- Store `SUPABASE_URL` and a server-side service credential in GitHub Actions
  secrets; never put them in repository files or website JavaScript.
- Review and merge generated pull requests.
- Decide when automation is trusted enough to add schedules.

## Failure rules

- Do not publish when a supported scheme/month is missing or cannot be parsed.
- Do not convert missing source data to a zero holding.
- Keep the last good website live when any stage fails.
- Preserve original AMC downloads and verify stored-file checksums.
