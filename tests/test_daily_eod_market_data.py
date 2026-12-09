import csv
import gzip
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
