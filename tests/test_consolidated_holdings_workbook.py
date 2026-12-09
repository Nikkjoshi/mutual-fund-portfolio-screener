import unittest

import build_consolidated_holdings_workbook as bc


class ConsolidatedTests(unittest.TestCase):
    def test_normalize_security_name(self):
        self.assertEqual(
            bc.normalize_security_name("Bansal Wire Industries Ltd."),
            bc.normalize_security_name("Bansal Wire Industries Limited"),
        )

    def test_classify(self):
        self.assertEqual(bc.classify(0, 100, ""), "New")
        self.assertEqual(bc.classify(100, 0, ""), "Exited")
        self.assertEqual(bc.classify(100, 120, ""), "Increased")
        self.assertEqual(bc.classify(100, 80, ""), "Reduced")
        self.assertEqual(bc.classify(100, 100, ""), "Unchanged")
        self.assertEqual(bc.classify(100, 500, "ISIN changed"), "Corporate action review")

    def test_resolve_sheet_name_tolerates_spacing_and_case(self):
        self.assertEqual(
            bc.resolve_sheet_name("Smallcap", ["Small cap", "ISCF"]),
            "Small cap",
        )
        self.assertEqual(bc.resolve_sheet_name("ITISCF", ["itiscf"]), "itiscf")

    def test_build_model_merges_isin_change_by_name(self):
        records = [
            {
                "month": "2026-09", "scheme_key": "invesco", "scheme": "Invesco India Smallcap Fund",
                "security": "Bansal Wire Industries Limited", "isin": "INE0B9K01025", "industry": "Industrial Products",
                "quantity": 100, "source_row": 10,
            },
            {
                "month": "2026-10", "scheme_key": "invesco", "scheme": "Invesco India Smallcap Fund",
                "security": "Bansal Wire Industries Limited", "isin": "INE0B9K01033", "industry": "Industrial Products",
                "quantity": 500, "source_row": 12,
            },
        ]
        model = bc.build_model(records, [], ["2026-09", "2026-10"])
        row = next(item for item in model["matrix"] if item["scheme_key"] == "invesco")
        self.assertEqual(row["change_type"], "Corporate action review")
        self.assertEqual(row["previous_isin"], "INE0B9K01025")
        self.assertEqual(len([item for item in model["matrix"] if item["scheme_key"] == "invesco"]), 1)


if __name__ == "__main__":
    unittest.main()
