import csv
import gzip
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import build_daily_eod_market_data as gm


BHAVCOPY_HEADER = [
    "TradDt", "BizDt", "Sgmt", "Src", "FinInstrmTp", "FinInstrmId", "ISIN",
    "TckrSymb", "SctySrs", "ClsPric", "LastPric", "TtlTradgVol",
]


def csv_bytes(header, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=header)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def nse_zip(rows):
    target = io.BytesIO()
    with zipfile.ZipFile(target, "w") as archive:
        archive.writestr("nse.csv", csv_bytes(BHAVCOPY_HEADER, rows))
    return target.getvalue()


def downloads(nse_rows, bse_rows, security_rows):
    security = csv_bytes(["ISIN", "IssdCptl"], security_rows)
    return [
        gm.Download("nseBhavcopy", "nse.zip", "https://nse.test", nse_zip(nse_rows)),
        gm.Download("bseBhavcopy", "bse.csv", "https://bse.test", csv_bytes(BHAVCOPY_HEADER, bse_rows)),
        gm.Download("securityMaster", "security.csv.gz", "https://master.test", gzip.compress(security)),
    ]


def quote(isin, exchange, symbol, close, last, volume=100, series="EQ"):
    return {
        "TradDt": "2026-12-08",
        "BizDt": "2026-12-08",
        "Sgmt": "CM",
        "Src": exchange,
        "FinInstrmTp": "STK",
        "FinInstrmId": "1",
        "ISIN": isin,
        "TckrSymb": symbol,
        "SctySrs": series,
        "ClsPric": close,
        "LastPric": last,
        "TtlTradgVol": volume,
    }


def coverage(
    requested,
    priced,
    market_cap,
    unmatched=None,
):
    unmatched = unmatched or []
    return {
        "requested": requested,
        "priced": priced,
        "marketCap": market_cap,
        "unmatchedCount": len(unmatched),
        "unmatched": unmatched,
    }


def publication_payload(as_of, snapshot_coverage):
    return {"asOf": as_of, "coverage": snapshot_coverage}


def previous_manifest(as_of, snapshot_coverage):
    return {"asOf": as_of, "coverage": snapshot_coverage}


class MarketDataTests(unittest.TestCase):
    def test_load_screener_universe_deduplicates_isins(self):
        payload = {"data": {"2026-09": [{"isin": "INE1", "name": "One"}], "2026-10": [
            {"isin": "INE1", "name": "One Ltd"}, {"isin": "INE2", "name": "Two"}
        ]}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.js"
            path.write_text(f"window.SCREENER_DATA = {json.dumps(payload)};\n")
            self.assertEqual(gm.load_screener_universe(path), {"INE1": "One", "INE2": "Two"})

    def test_nse_is_primary_and_bse_is_fallback(self):
        files = downloads(
            [quote("INE1", "NSE", "ONE", "100", "101")],
            [
                quote("INE1", "BSE", "ONEB", "99", "98", series="A"),
                quote("INE2", "BSE", "TWO", "200", "201", series="A"),
            ],
            [{"ISIN": "INE1", "IssdCptl": "10000000"}, {"ISIN": "INE2", "IssdCptl": "20000000"}],
        )
        payload = gm.build_payload(
            {"INE1": "One", "INE2": "Two"},
            gm.dt.date(2026, 12, 8),
            files,
            gm.dt.datetime(2026, 12, 8, 18, 0, tzinfo=gm.INDIA_TZ),
        )
        self.assertEqual(payload["securities"]["INE1"]["exchange"], "NSE")
        self.assertEqual(payload["securities"]["INE1"]["ltp"], 101)
        self.assertEqual(payload["securities"]["INE2"]["exchange"], "BSE")
        self.assertEqual(payload["coverage"]["bseFallback"], 1)

    def test_market_cap_uses_close_not_last_price(self):
        files = downloads(
            [quote("INE1", "NSE", "ONE", "100", "110")],
            [],
            [{"ISIN": "INE1", "IssdCptl": "20000000"}],
        )
        payload = gm.build_payload(
            {"INE1": "One"}, gm.dt.date(2026, 12, 8), files,
            gm.dt.datetime(2026, 12, 8, 18, 0, tzinfo=gm.INDIA_TZ),
        )
        self.assertEqual(payload["securities"]["INE1"]["ltp"], 110)
        self.assertEqual(payload["securities"]["INE1"]["marketCapCr"], 200)

    def test_unmatched_security_is_retained_with_null_price(self):
        files = downloads([], [], [{"ISIN": "INE1", "IssdCptl": "100"}])
        payload = gm.build_payload(
            {"INE1": "One"}, gm.dt.date(2026, 12, 8), files,
            gm.dt.datetime(2026, 12, 8, 18, 0, tzinfo=gm.INDIA_TZ),
        )
        self.assertIsNone(payload["securities"]["INE1"]["ltp"])
        self.assertEqual(payload["coverage"]["unmatched"], [{"isin": "INE1", "name": "One"}])

    def test_known_jb_chemicals_mismatch_is_reported_separately(self):
        isin = "INE572A01036"
        files = downloads([], [], [{"ISIN": isin, "IssdCptl": "100"}])
        payload = gm.build_payload(
            {isin: "JB Chemicals & Pharmaceuticals Limited"},
            gm.dt.date(2026, 12, 8),
            files,
            gm.dt.datetime(2026, 12, 8, 18, 0, tzinfo=gm.INDIA_TZ),
        )
        self.assertEqual(payload["coverage"]["knownUnmatchedCount"], 1)
        self.assertEqual(payload["coverage"]["knownUnmatched"][0]["isin"], isin)
        self.assertEqual(payload["coverage"]["unexpectedUnmatchedCount"], 0)

    def test_source_isin_alias_uses_current_exchange_isin(self):
        source_isin = "INE212I01016"
        exchange_isin = "INE212I01024"
        files = downloads(
            [quote(exchange_isin, "NSE", "SPAL", "230.15", "230.15")],
            [],
            [{"ISIN": exchange_isin, "IssdCptl": "125694415"}],
        )
        payload = gm.build_payload(
            {source_isin: "SP Apparels Ltd."},
            gm.dt.date(2026, 12, 8),
            files,
            gm.dt.datetime(2026, 12, 8, 18, 0, tzinfo=gm.INDIA_TZ),
        )
        self.assertEqual(payload["coverage"]["priced"], 1)
        security = payload["securities"][source_isin]
        self.assertEqual(security["symbol"], "SPAL")
        self.assertEqual(security["exchange"], "NSE")
        self.assertEqual(security["marketCapCr"], round(230.15 * 125694415 / 10_000_000, 2))
        self.assertEqual(
            payload["methodology"]["isinAliases"][source_isin], exchange_isin
        )

    def test_latest_complete_day_falls_back_after_source_failure(self):
        start = gm.dt.date(2026, 12, 9)
        expected_downloads = downloads([], [], [])
        attempts = []

        def fake_download_day(http, candidate):
            attempts.append(candidate)
            if candidate == start:
                raise gm.SourceError("not published")
            return expected_downloads

        with mock.patch.object(gm, "download_day", side_effect=fake_download_day):
            trade_date, actual_downloads, failures = gm.latest_complete_day(
                mock.sentinel.http, start, 3
            )

        self.assertEqual(trade_date, gm.dt.date(2026, 12, 8))
        self.assertIs(actual_downloads, expected_downloads)
        self.assertEqual(attempts, [start, gm.dt.date(2026, 12, 8)])
        self.assertIn("2026-12-09: not published", failures)

    def test_malformed_bhavcopy_schema_is_rejected(self):
        malformed_header = [column for column in BHAVCOPY_HEADER if column != "ClsPric"]
        malformed = io.BytesIO()
        with zipfile.ZipFile(malformed, "w") as archive:
            archive.writestr("nse.csv", csv_bytes(malformed_header, []))
        files = downloads([], [], [])
        files[0] = gm.Download("nseBhavcopy", "nse.zip", "https://nse.test", malformed.getvalue())

        with self.assertRaisesRegex(gm.SourceError, "missing required columns: ClsPric"):
            gm.build_payload({"INE1": "One"}, gm.dt.date(2026, 12, 8), files)

    def test_malformed_security_master_schema_is_rejected(self):
        files = downloads([], [], [])
        malformed = csv_bytes(["ISIN", "IssuedCapital"], [])
        files[2] = gm.Download(
            "securityMaster",
            "security.csv.gz",
            "https://master.test",
            gzip.compress(malformed),
        )

        with self.assertRaisesRegex(gm.SourceError, "missing required columns: IssdCptl"):
            gm.build_payload({"INE1": "One"}, gm.dt.date(2026, 12, 8), files)

    def test_duplicate_date_returns_no_changes_before_coverage_checks(self):
        candidate = publication_payload(
            "2026-12-08", coverage(1, 0, 0, [{"isin": "INE1", "name": "One"}])
        )
        previous = previous_manifest("2026-12-08", coverage(100, 100, 100))
        self.assertEqual(gm.validate_publication(candidate, previous), "no_changes")

    def test_older_candidate_is_rejected(self):
        candidate = publication_payload("2026-12-07", coverage(100, 100, 100))
        previous = previous_manifest("2026-12-08", coverage(100, 100, 100))
        with self.assertRaisesRegex(gm.SourceError, "Refusing to replace newer market data"):
            gm.validate_publication(candidate, previous)

    def test_price_and_market_cap_coverage_must_both_reach_99_percent(self):
        low_price = publication_payload("2026-12-09", coverage(100, 98, 100))
        with self.assertRaisesRegex(gm.SourceError, "Price coverage 98.00%"):
            gm.validate_publication(low_price, None)

        low_market_cap = publication_payload("2026-12-09", coverage(100, 100, 98))
        with self.assertRaisesRegex(gm.SourceError, "Market-cap coverage 98.00%"):
            gm.validate_publication(low_market_cap, None)

    def test_coverage_regression_is_rejected_even_above_minimum(self):
        candidate = publication_payload("2026-12-09", coverage(100, 99, 99))
        previous = previous_manifest("2026-12-08", coverage(100, 100, 100))
        with self.assertRaisesRegex(gm.SourceError, "Price coverage regressed"):
            gm.validate_publication(candidate, previous)

    def test_known_unmatched_exceptions_allow_expanded_universe(self):
        known = [
            {"isin": "INE572A01036", "name": "JB Chemicals"},
            {"isin": "INE294B20019", "name": "SML Mahindra rights"},
            {"isin": "INE934C01018", "name": "Dr Agarwal's Eye Hospital"},
        ]
        candidate = publication_payload(
            "2026-12-24", coverage(443, 440, 440, known)
        )
        previous = previous_manifest(
            "2026-12-08", coverage(278, 277, 277, known[:1])
        )
        self.assertEqual(gm.validate_publication(candidate, previous), "publish")

    def test_new_unmatched_isin_is_rejected(self):
        known = {"isin": "INE572A01036", "name": "JB Chemicals"}
        unexpected = {"isin": "INE999", "name": "Unexpected"}
        candidate = publication_payload(
            "2026-12-09", coverage(1000, 998, 998, [known, unexpected])
        )
        previous = previous_manifest("2026-12-08", coverage(500, 499, 499, [known]))
        with self.assertRaisesRegex(gm.SourceError, "newly unmatched ISINs: INE999"):
            gm.validate_publication(candidate, previous)

    def test_main_duplicate_date_does_not_write_outputs_or_raw_files(self):
        files = downloads(
            [quote("INE1", "NSE", "ONE", "100", "101")],
            [],
            [{"ISIN": "INE1", "IssdCptl": "10000000"}],
        )
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            screener = root / "portfolio.js"
            output = root / "market.js"
            manifest = root / "manifest.json"
            raw_dir = root / "raw"
            screener.write_text(
                'window.SCREENER_DATA = {"data":{"2026-12":[{"isin":"INE1","name":"One"}]}};\n'
            )
            output.write_text("last-good-output\n")
            manifest.write_text(
                json.dumps(previous_manifest("2026-12-08", coverage(1, 1, 1)))
            )

            with (
                mock.patch.object(
                    gm,
                    "latest_complete_day",
                    return_value=(gm.dt.date(2026, 12, 8), files, []),
                ),
                mock.patch.object(gm, "write_outputs") as write_outputs,
                mock.patch.object(gm, "preserve_downloads") as preserve_downloads,
            ):
                result = gm.main(
                    [
                        "--screener-data", str(screener),
                        "--output", str(output),
                        "--manifest", str(manifest),
                        "--raw-dir", str(raw_dir),
                    ]
                )

            self.assertEqual(result, 0)
            self.assertEqual(output.read_text(), "last-good-output\n")
            write_outputs.assert_not_called()
            preserve_downloads.assert_not_called()
            self.assertFalse(raw_dir.exists())

    def test_atomic_output_failure_restores_both_last_good_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "market.js"
            manifest = root / "manifest.json"
            output.write_bytes(b"old market")
            manifest.write_bytes(b"old manifest")
            original_replace = Path.replace

            def fail_second_install(path, target):
                target = Path(target)
                if path.name.endswith(".next") and target == manifest:
                    raise OSError("simulated manifest install failure")
                return original_replace(path, target)

            with mock.patch.object(Path, "replace", autospec=True, side_effect=fail_second_install):
                with self.assertRaisesRegex(gm.SourceError, "Could not atomically publish"):
                    gm.atomic_write_outputs(
                        [(output, b"new market"), (manifest, b"new manifest")]
                    )

            self.assertEqual(output.read_bytes(), b"old market")
            self.assertEqual(manifest.read_bytes(), b"old manifest")
            self.assertEqual(sorted(path.name for path in root.iterdir()), ["manifest.json", "market.js"])


if __name__ == "__main__":
    unittest.main()
