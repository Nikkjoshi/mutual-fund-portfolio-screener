"""Verify category scheme registry, source resolution, aliases and payload contracts.

Purpose: cover offline category onboarding without contacting AMC or exchange sites.
Input: synthetic workbooks/archives and the shared category contract fixture.
Output: unittest results.
Run: python3 -m unittest discover -s tests -p test_category_schemes.py -v
"""

import dataclasses
import hashlib
import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import openpyxl

import build_consolidated_holdings_workbook as bc
import read_portfolio_archive as archive_reader
import stage_category_scheme_expansion as category_stage
import stage_small_cap_scheme_expansion as small_stage


ROOT = Path(__file__).resolve().parents[1]
MONTH8 = "2026-08"
MONTH9 = "2026-09"


def _load_generator(filename, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "stocks-to-read-ui" / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(module)
    return module


MOVEMENT = _load_generator("generate_portfolio_movement_data.py", "category_test_movement")
HOLDINGS = _load_generator("generate_scheme_holdings_data.py", "category_test_holdings")


def add_scheme_sheet(
    workbook,
    sheet_name,
    title,
    month,
    *,
    count=20,
    delta=0,
    date_text=None,
):
    sheet = workbook.create_sheet(sheet_name)
    year, number = map(int, month.split("-"))
    month_name = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ][number - 1]
    sheet.cell(1, 1, title)
    sheet.cell(2, 1, date_text or f"Monthly portfolio as on 30 {month_name} {year}")
    sheet.cell(4, 1, "Name of Instrument")
    sheet.cell(4, 2, "ISIN")
    sheet.cell(4, 3, "Industry")
    sheet.cell(4, 4, "Quantity")
    sheet.cell(4, 5, "Market Value")
    sheet.cell(4, 6, "% to Net Assets")
    sheet.cell(5, 1, "Equity & Equity Related")
    for index in range(count):
        row = 6 + index
        sheet.cell(row, 1, f"Example Stock {index} Limited")
        sheet.cell(row, 2, f"INE{index:09d}")
        sheet.cell(row, 3, "Banks")
        sheet.cell(row, 4, 100 + index + delta)
        sheet.cell(row, 5, 1000 + index)
        sheet.cell(row, 6, 1.25)
    return sheet


def workbook_bytes(sheets, *, index_rows=None):
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    if index_rows is not None:
        index = workbook.create_sheet("Index")
        index.append(["Sheet", "Scheme Name"])
        for row in index_rows:
            index.append(row)
    for spec in sheets:
        add_scheme_sheet(workbook, **spec)
    from io import BytesIO
    output = BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()


def write_manifest(root, month, entries):
    folder = root / month
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / "manifest.json"
    manifest.write_text(
        json.dumps({"results": entries}, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def manifest_entry(root, month, folder, filename, data, fund, *, sha=None, include_sha=True):
    target_dir = root / month / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / filename
    target.write_bytes(data)
    entry = {
        "fund": fund,
        "status": "downloaded",
        "path": str(target),
        "source_page": "offline fixture",
    }
    if include_sha:
        entry["sha256"] = sha if sha is not None else hashlib.sha256(data).hexdigest()
    return target, entry


class RegistryAndMappingTests(unittest.TestCase):
    def test_first_release_category_registry_counts_and_identifiers(self):
        new_schemes = [s for s in bc.SCHEMES if s.category != "small_cap"]
        by_category = {}
        for scheme in new_schemes:
            by_category.setdefault(scheme.category, []).append(scheme)
        self.assertEqual(
            {category: len(items) for category, items in by_category.items()},
            {"large_cap": 5, "mid_cap": 6, "multi_cap": 6},
        )
        self.assertEqual(len(bc.OUTPUT_SCHEME_NAMES), 30)
        self.assertEqual(len(set(bc.OUTPUT_SCHEME_NAMES.values())), 30)
        for name in bc.OUTPUT_SCHEME_NAMES.values():
            self.assertLessEqual(len(name), 31)
            self.assertIsNone(__import__("re").search(r"[\\/?*\[\]:]", name))
        self.assertEqual(len({scheme.key for scheme in bc.SCHEMES}), len(bc.SCHEMES))
        self.assertNotIn("tmflrmcf", {scheme.sheet for scheme in bc.SCHEMES})

    def test_source_file_is_shared_while_scheme_identities_remain_distinct(self):
        iti = [bc.scheme_for_key(key) for key in ("iti", "iti_large_cap", "iti_mid_cap", "iti_multi_cap")]
        self.assertEqual({scheme.source_name() for scheme in iti}, {"ITI Small Cap Fund"})
        self.assertEqual(
            {scheme.key for scheme in iti},
            {"iti", "iti_large_cap", "iti_mid_cap", "iti_multi_cap"},
        )
        self.assertEqual({scheme.category for scheme in iti}, {"small_cap", "large_cap", "mid_cap", "multi_cap"})
        self.assertTrue(
            all(scheme.coverage_start_month == "2026-06" for scheme in iti if scheme.key != "iti")
        )

    def test_dsp_month_scoped_sheet_and_title_aliases(self):
        multi = bc.scheme_for_key("dsp_multi_cap")
        self.assertEqual(multi.sheet_for_month("2026-08"), "Multicap Fund")
        self.assertEqual(multi.sheet_for_month("2026-09"), "MULTICAP")
        bc.validate_source_identity(
            [("DSP Multi Cap Fund (Ex DSP Multi Cap Fund)", "31 August 2026")],
            multi,
            "2026-08",
        )
        with self.assertRaisesRegex(ValueError, "identify"):
            bc.validate_source_identity(
                [("DSP Multi Cap Fund (Ex DSP Multi Cap Fund)", "30 September 2026")],
                multi,
                "2026-09",
            )
        with self.assertRaisesRegex(ValueError, "identify"):
            bc.validate_source_identity(
                [("DSP Multi Cap Fund (Ex DSP Flexi Cap Fund)", "31 August 2026")],
                multi,
                "2026-08",
            )
        with self.assertRaisesRegex(ValueError, "statement date"):
            bc.validate_source_identity(
                [("DSP Multi Cap Fund (Ex DSP Multi Cap Fund)", "30 September 2026")],
                multi,
                "2026-08",
            )
        large = bc.scheme_for_key("dsp_large_cap")
        self.assertEqual(large.sheet_for_month("2026-08"), "Large Cap")
        self.assertEqual(large.sheet_for_month("2026-09"), "LARGE")

    def test_dsp_archive_selection_uses_alias_for_august_and_rejects_other_titles(self):
        multi = bc.scheme_for_key("dsp_multi_cap")
        right = workbook_bytes([
            {"sheet_name": "Multicap Fund", "title": "DSP Multi Cap Fund (Ex DSP Multi Cap Fund)", "month": MONTH8}
        ])
        wrong = workbook_bytes([
            {"sheet_name": "Multicap Fund", "title": "DSP Flexi Cap Fund", "month": MONTH8}
        ])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dsp.zip"
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("wrong.xlsx", wrong)
                archive.writestr("equity.xlsx", right)
            data, member = archive_reader.read_workbook_bytes(
                path,
                multi.key,
                multi.sheet_for_month("2026-08"),
                expected_titles=multi.titles_for_month("2026-08"),
            )
            self.assertEqual(member, "equity.xlsx")
            self.assertEqual(data, right)

            wrong_only = Path(folder) / "wrong.zip"
            with zipfile.ZipFile(wrong_only, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("wrong.xlsx", wrong)
            with self.assertRaisesRegex(archive_reader.ArchiveError, "found 0"):
                archive_reader.read_workbook_bytes(
                    wrong_only,
                    multi.key,
                    multi.sheet_for_month("2026-08"),
                    expected_titles=multi.titles_for_month("2026-08"),
                )

    def test_iti_wrong_sheet_and_wrong_month_are_rejected(self):
        scheme = bc.scheme_for_key("iti_mid_cap")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "iti.xlsx"
            path.write_bytes(workbook_bytes([
                {"sheet_name": "ITILCF", "title": "ITI Large Cap Fund", "month": MONTH8},
            ]))
            with self.assertRaisesRegex(ValueError, "ITIMID"):
                bc.read_scheme_rows(path, scheme, MONTH8)
        with self.assertRaisesRegex(ValueError, "statement date"):
            bc.validate_source_identity(
                [("ITI Mid Cap Fund", "31 July 2026")], scheme, MONTH8
            )
        with self.assertRaisesRegex(ValueError, "identify"):
            bc.validate_source_identity(
                [("ITI Large Cap Fund", "31 August 2026")], scheme, MONTH8
            )

    def test_boi_index_lookup_is_generalized_and_rejects_tax_or_ambiguous_sheets(self):
        mid = bc.scheme_for_key("boi_mid_cap")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "boi.xlsx"
            path.write_bytes(workbook_bytes(
                [{"sheet_name": "YB43", "title": "Bank of India Mid Cap Fund", "month": MONTH8}],
                index_rows=[("YB43", "Bank of India Mid Cap Fund")],
            ))
            lookup_scheme = dataclasses.replace(mid, sheet="WrongConfiguredSheet")
            # read_scheme_rows ignores the wrong configured sheet only because
            # the scheme's shared BOI Index explicitly maps the open-ended fund.
            rows, sheet_name, _ = bc.read_scheme_rows(path, lookup_scheme, MONTH8)
            self.assertEqual(sheet_name, "YB43")
            self.assertTrue(len(rows) >= 25)
            extracted = bc.extract_scheme_file(path, lookup_scheme, MONTH8, "fixture", Path(folder))
            self.assertEqual(len(extracted), 20)
            self.assertEqual(extracted[0]["source_sheet"], "YB43")

            ambiguous = Path(folder) / "ambiguous.xlsx"
            ambiguous.write_bytes(workbook_bytes(
                [
                    {"sheet_name": "YB43", "title": "Bank of India Mid Cap Fund", "month": MONTH8},
                    {"sheet_name": "YB44", "title": "Bank of India Mid Cap Fund", "month": MONTH8},
                ],
                index_rows=[
                    ("YB43", "Bank of India Mid Cap Fund"),
                    ("YB44", "Bank of India Mid Cap Fund"),
                ],
            ))
            with self.assertRaisesRegex(ValueError, "exactly one"):
                bc.read_scheme_rows(ambiguous, mid, MONTH8)

            tax_index = Path(folder) / "tax.xlsx"
            tax_index.write_bytes(workbook_bytes(
                [{"sheet_name": "YB31", "title": "Bank of India Mid Cap Tax Fund", "month": MONTH8}],
                index_rows=[("YB31", "Bank of India Mid Cap Tax Fund")],
            ))
            with self.assertRaisesRegex(ValueError, "exactly one"):
                bc.extract_scheme_file(tax_index, mid, MONTH8, "fixture", Path(folder))

            mislabeled = Path(folder) / "mislabeled.xlsx"
            mislabeled.write_bytes(workbook_bytes(
                [{"sheet_name": "YB31", "title": "Bank of India Mid Cap Tax Fund", "month": MONTH8}],
                index_rows=[("YB31", "Bank of India Mid Cap Fund")],
            ))
            with self.assertRaisesRegex(ValueError, "identify"):
                bc.extract_scheme_file(mislabeled, mid, MONTH8, "fixture", Path(folder))


class SourceResolutionTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.data = workbook_bytes([
            {"sheet_name": "ITILCF", "title": "ITI Large Cap Fund", "month": MONTH8}
        ])
        self.other_data = workbook_bytes([
            {"sheet_name": "ITILCF", "title": "ITI Large Cap Fund", "month": MONTH8, "delta": 3}
        ])
        self.fund = "ITI Small Cap Fund"
        self.folder_name = "iti"

    def tearDown(self):
        self.folder.cleanup()

    def _resolution(self, roots, choices=None):
        return bc.resolve_source_file(
            roots,
            MONTH8,
            self.folder_name,
            self.fund,
            explicit_choices=choices,
        )

    def test_missing_root_falls_back_and_manifests_are_not_rewritten(self):
        root1 = self.root / "downloads"
        root2 = self.root / "expansion"
        root1.mkdir()
        target, entry = manifest_entry(root2, MONTH8, self.folder_name, "iti.xlsx", self.data, self.fund)
        manifest = write_manifest(root2, MONTH8, [entry])
        manifest_before = manifest.read_bytes()
        resolution = self._resolution([root1, root2])
        self.assertEqual(resolution["status"], "selected")
        self.assertTrue(resolution["fallback"])
        self.assertEqual(resolution["selectedRoot"], str(root2))
        self.assertEqual(resolution["selectedPath"], str(target.resolve()))
        self.assertEqual(manifest.read_bytes(), manifest_before)
        self.assertTrue(resolution["missingLocations"])
        second = self._resolution([root1, root2])
        self.assertEqual(resolution["selectedSha256"], second["selectedSha256"])

    def test_unpublished_disclosure_and_source_error_keep_distinct_states(self):
        root = self.root / "downloads"
        scheme = bc.scheme_for_key("iti_large_cap")
        for state, expected_parse in (("not_published", "Not applicable"), ("source_error", "Source error")):
            with self.subTest(state=state):
                write_manifest(root, MONTH8, [{"fund": self.fund, "status": state, "error": state}])
                rows, coverage = bc.extract_months(root, [MONTH8], self.root, schemes=[scheme])
                self.assertFalse(rows)
                self.assertEqual(coverage[0]["source_status"], state)
                self.assertEqual(coverage[0]["parse_status"], expected_parse)
                self.assertIsNone(coverage[0]["holdings"])
                with self.assertRaises(RuntimeError):
                    bc.validate_supported_coverage(coverage, [MONTH8], [scheme])

    def test_identical_copies_select_first_root_and_record_duplicates(self):
        root1 = self.root / "downloads"
        root2 = self.root / "expansion"
        target1, entry1 = manifest_entry(root1, MONTH8, self.folder_name, "iti.xlsx", self.data, self.fund)
        target2, entry2 = manifest_entry(root2, MONTH8, self.folder_name, "iti.xlsx", self.data, self.fund)
        write_manifest(root1, MONTH8, [entry1])
        write_manifest(root2, MONTH8, [entry2])
        resolution = self._resolution([root1, root2])
        self.assertEqual(resolution["status"], "selected")
        self.assertFalse(resolution["fallback"])
        self.assertEqual(resolution["selectedRoot"], str(root1))
        self.assertEqual(resolution["selectedPath"], str(target1.resolve()))
        self.assertEqual({item["root"] for item in resolution["duplicates"]}, {str(root1), str(root2)})
        self.assertEqual(len(resolution["duplicates"]), 2)

    def test_conflicting_verified_copies_require_explicit_selection(self):
        root1 = self.root / "downloads"
        root2 = self.root / "expansion"
        _, entry1 = manifest_entry(root1, MONTH8, self.folder_name, "iti.xlsx", self.data, self.fund)
        target2, entry2 = manifest_entry(root2, MONTH8, self.folder_name, "iti.xlsx", self.other_data, self.fund)
        write_manifest(root1, MONTH8, [entry1])
        write_manifest(root2, MONTH8, [entry2])
        blocked = self._resolution([root1, root2])
        self.assertEqual(blocked["status"], "blocked")
        self.assertIn("Conflicting verified copies", blocked["error"])
        self.assertEqual(len(blocked["conflictingHashes"]), 2)

        key = f"{MONTH8}|{self.folder_name}|{self.fund}"
        sha2 = hashlib.sha256(self.other_data).hexdigest()
        selected = self._resolution(
            [root1, root2],
            {key: {"sha256": sha2, "reason": "select verified expansion copy"}},
        )
        self.assertEqual(selected["status"], "selected")
        self.assertEqual(selected["selectedRoot"], str(root2))
        self.assertEqual(selected["selectedPath"], str(target2.resolve()))
        self.assertEqual(selected["selectedSha256"], sha2)
        self.assertEqual(selected["selectionReason"], "select verified expansion copy")

        wrong = self._resolution([root1, root2], {key: {"sha256": "0" * 64, "reason": "bad"}})
        self.assertEqual(wrong["status"], "blocked")
        self.assertIn("does not match exactly one", wrong["error"])

    def test_present_checksum_or_corruption_errors_block_instead_of_falling_back(self):
        root1 = self.root / "downloads"
        root2 = self.root / "expansion"
        bad_target, bad_entry = manifest_entry(
            root1, MONTH8, self.folder_name, "iti.xlsx", self.data, self.fund, sha="0" * 64
        )
        _, good_entry = manifest_entry(root2, MONTH8, self.folder_name, "iti.xlsx", self.other_data, self.fund)
        manifest1 = write_manifest(root1, MONTH8, [bad_entry])
        write_manifest(root2, MONTH8, [good_entry])
        resolution = self._resolution([root1, root2])
        self.assertEqual(resolution["status"], "blocked")
        self.assertIn("checksum does not match", resolution["error"])
        self.assertTrue(bad_target.exists())

        corrupt = b"not a workbook at all"
        corrupt_target, corrupt_entry = manifest_entry(
            root1, MONTH8, self.folder_name, "iti.xlsx", corrupt, self.fund
        )
        write_manifest(root1, MONTH8, [corrupt_entry])
        resolution = self._resolution([root1, root2])
        self.assertEqual(resolution["status"], "blocked")
        self.assertIn("not a valid Excel workbook", resolution["error"])
        self.assertTrue(corrupt_target.exists())
        self.assertTrue(manifest1.exists())

    def test_missing_checksum_and_outside_root_symlink_block(self):
        root1 = self.root / "downloads"
        root2 = self.root / "expansion"
        _, no_sha = manifest_entry(
            root1, MONTH8, self.folder_name, "iti.xlsx", self.data, self.fund, include_sha=False
        )
        _, good = manifest_entry(root2, MONTH8, self.folder_name, "iti.xlsx", self.other_data, self.fund)
        write_manifest(root1, MONTH8, [no_sha])
        write_manifest(root2, MONTH8, [good])
        blocked = self._resolution([root1, root2])
        self.assertEqual(blocked["status"], "blocked")
        self.assertIn("checksum is missing", blocked["error"])

        outside = self.root / "outside.xlsx"
        outside.write_bytes(self.data)
        folder = root1 / MONTH8 / self.folder_name
        for path in folder.iterdir():
            path.unlink()
        link = folder / "iti.xlsx"
        link.symlink_to(outside)
        entry = {
            "fund": self.fund,
            "status": "downloaded",
            "path": str(link),
            "sha256": hashlib.sha256(self.data).hexdigest(),
            "source_page": "fixture",
        }
        write_manifest(root1, MONTH8, [entry])
        blocked = self._resolution([root1, root2])
        self.assertEqual(blocked["status"], "blocked")
        self.assertIn("outside its configured root", blocked["error"])

    def test_shared_iti_file_resolves_once_and_blocks_missing_active_month(self):
        root = self.root / "downloads"
        schemes = [bc.scheme_for_key(key) for key in ("iti_large_cap", "iti_mid_cap", "iti_multi_cap")]
        data8 = workbook_bytes([
            {"sheet_name": "ITILCF", "title": "ITI Large Cap Fund", "month": MONTH8},
            {"sheet_name": "ITIMID", "title": "ITI Mid Cap Fund", "month": MONTH8},
            {"sheet_name": "ITIMCF", "title": "ITI Multi Cap Fund", "month": MONTH8},
        ])
        data9 = workbook_bytes([
            {"sheet_name": "ITILCF", "title": "ITI Large Cap Fund", "month": MONTH9, "delta": 4},
            {"sheet_name": "ITIMID", "title": "ITI Mid Cap Fund", "month": MONTH9, "delta": 4},
            {"sheet_name": "ITIMCF", "title": "ITI Multi Cap Fund", "month": MONTH9, "delta": 4},
        ])
        for month, data in ((MONTH8, data8), (MONTH9, data9)):
            _, entry = manifest_entry(root, month, "iti", "iti.xlsx", data, "ITI Small Cap Fund")
            write_manifest(root, month, [entry])
        resolutions_report = []
        with tempfile.TemporaryDirectory() as temp:
            records, coverage = bc.extract_months(
                root,
                [MONTH8, MONTH9],
                Path(temp),
                schemes=schemes,
                resolution_report=resolutions_report,
            )
        self.assertEqual(len(resolutions_report), 2)
        self.assertTrue(all(sorted(item["schemeKeys"]) == ["iti_large_cap", "iti_mid_cap", "iti_multi_cap"] for item in resolutions_report))
        self.assertEqual(len(records), 3 * 2 * 20)
        self.assertTrue(all(entry["parse_status"] == "Parsed" for entry in coverage))
        bc.validate_supported_coverage(coverage, [MONTH8, MONTH9], schemes)
        model = bc.build_model(records, coverage, [MONTH8, MONTH9], schemes)
        self.assertEqual({item["category"] for item in model["scheme_definitions"]}, {"large_cap", "mid_cap", "multi_cap"})

        # Remove one active month from the shared source and verify blocking.
        (root / MONTH9 / "manifest.json").unlink()
        with tempfile.TemporaryDirectory() as temp:
            _, missing_coverage = bc.extract_months(root, [MONTH8, MONTH9], Path(temp), schemes=schemes)
        with self.assertRaisesRegex(RuntimeError, "ITI Large Cap Fund 2026-09"):
            bc.validate_supported_coverage(missing_coverage, [MONTH8, MONTH9], schemes)

    def test_generated_iti_categories_have_no_cross_category_totals_or_first_month_buys(self):
        root = self.root / "downloads"
        schemes = [bc.scheme_for_key(key) for key in ("iti_large_cap", "iti_mid_cap", "iti_multi_cap")]
        data8 = workbook_bytes([
            {"sheet_name": "ITILCF", "title": "ITI Large Cap Fund", "month": MONTH8},
            {"sheet_name": "ITIMID", "title": "ITI Mid Cap Fund", "month": MONTH8},
            {"sheet_name": "ITIMCF", "title": "ITI Multi Cap Fund", "month": MONTH8},
        ])
        data9 = workbook_bytes([
            {"sheet_name": "ITILCF", "title": "ITI Large Cap Fund", "month": MONTH9, "delta": 7},
            {"sheet_name": "ITIMID", "title": "ITI Mid Cap Fund", "month": MONTH9, "delta": 11},
            {"sheet_name": "ITIMCF", "title": "ITI Multi Cap Fund", "month": MONTH9, "delta": 13},
        ])
        for month, data in ((MONTH8, data8), (MONTH9, data9)):
            _, entry = manifest_entry(root, month, "iti", "iti.xlsx", data, "ITI Small Cap Fund")
            write_manifest(root, month, [entry])
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            records, coverage = bc.extract_months(root, [MONTH8, MONTH9], temp_path, schemes=schemes)
            model = bc.build_model(records, coverage, [MONTH8, MONTH9], schemes)
            normalized_path = temp_path / "normalized.json"
            normalized_path.write_text(json.dumps(model), encoding="utf-8")
            movement = MOVEMENT.build_dataset(normalized_path)
            history = HOLDINGS.build_dataset(normalized_path)
        self.assertEqual(movement["categoryOrder"], ["large_cap", "mid_cap", "multi_cap"])
        expected_net = {"large_cap": 7, "mid_cap": 11, "multi_cap": 13}
        for category, net in expected_net.items():
            payload = movement["categories"][category]
            self.assertEqual(payload["months"], [MONTH9])
            self.assertNotIn(MONTH8, payload["data"])
            self.assertNotIn(MONTH8, payload["comparisonSchemes"])
            self.assertEqual(len(payload["schemes"]), 1)
            self.assertEqual(payload["data"][MONTH9][0]["net"], net)
            self.assertEqual(payload["data"][MONTH9][0]["status"], "increased")
        self.assertEqual(history["categoryOrder"], ["large_cap", "mid_cap", "multi_cap"])
        for category, output_names in history["categories"].items():
            self.assertEqual(len(output_names["schemes"]), 1)
            name = output_names["schemes"][0]
            self.assertEqual(history["schemes"][name]["category"], category)
            self.assertTrue(history["schemes"][name]["schemeKey"].startswith("iti_"))


class OfflineStageTests(unittest.TestCase):
    def test_iti_stage_writes_only_outputs_and_preserves_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            base_path = root / "base.json"
            base_records = []
            for month in (MONTH8, MONTH9):
                base_records.append({
                    "month": month,
                    "scheme_key": "iti",
                    "scheme": "ITI Small Cap Fund",
                    "security": "Example Stock 0 Limited",
                    "isin": "INE000000000",
                    "industry": "Banks",
                    "quantity": 100,
                    "market_value_lakh": 10,
                    "portfolio_pct": 1.0,
                    "source_file": "base.xlsx",
                    "source_sheet": "ITISCF",
                    "source_member": "base.xlsx",
                    "source_sha256": "0" * 64,
                    "source_row": 6,
                    "source_page": "fixture",
                })
            base = {
                "source": "base.xlsx",
                "scheme_definitions": [
                    {
                        "key": "iti",
                        "output_name": "ITI",
                        "display_name": "ITI Small Cap Fund",
                        "category": "small_cap",
                        "launch_month": None,
                        "coverage_start_month": None,
                    }
                ],
                "months": [MONTH8, MONTH9],
                "coverage": [
                    {
                        "month": month,
                        "scheme_key": "iti",
                        "scheme": "ITI Small Cap Fund",
                        "source_status": "downloaded",
                        "parse_status": "Parsed",
                        "holdings": 1,
                        "detail": "",
                    }
                    for month in (MONTH8, MONTH9)
                ],
                "normalized": base_records,
                "matrix": [],
            }
            base_path.write_text(json.dumps(base), encoding="utf-8")
            roots = [root / "downloads", root / "expansion"]
            roots[0].mkdir()
            for month in (MONTH8, MONTH9):
                data = workbook_bytes([
                    {"sheet_name": "ITILCF", "title": "ITI Large Cap Fund", "month": month},
                    {"sheet_name": "ITIMID", "title": "ITI Mid Cap Fund", "month": month},
                    {"sheet_name": "ITIMCF", "title": "ITI Multi Cap Fund", "month": month},
                ])
                _, entry = manifest_entry(
                    roots[0], month, "iti", "iti.xlsx", data, "ITI Small Cap Fund"
                )
                write_manifest(roots[0], month, [entry])
            manifest_before = (roots[0] / MONTH8 / "manifest.json").read_bytes()
            data_before = (roots[0] / MONTH8 / "iti" / "iti.xlsx").read_bytes()
            base_before = base_path.read_bytes()
            output = root / "output"
            with mock.patch("urllib.request.urlopen", side_effect=AssertionError("network used")):
                report = category_stage.stage(
                    base_path=base_path,
                    output=output,
                    roots=roots,
                    selected_keys=["iti_large_cap", "iti_mid_cap", "iti_multi_cap"],
                )
            self.assertEqual(report["status"], "staged")
            self.assertEqual(report["schemeCount"], 4)
            self.assertEqual(report["newSchemeMonths"], 6)
            self.assertEqual(report["newAdjacentComparisons"], 3)
            self.assertEqual(base_path.read_bytes(), base_before)
            self.assertEqual((roots[0] / MONTH8 / "manifest.json").read_bytes(), manifest_before)
            self.assertEqual((roots[0] / MONTH8 / "iti" / "iti.xlsx").read_bytes(), data_before)
            self.assertTrue((output / "normalized_holdings.json").is_file())
            self.assertTrue((output / "category_expansion_report.json").is_file())
            self.assertTrue((output / "category_contract_fixture.json").is_file())
            for name in (
                "index.html",
                "evaluate_research_link.js",
                "portfolio_movement_screener.js",
                "portfolio_movement_screener.css",
                "portfolio_movement_data.js",
                "scheme_holdings_data.json",
                "scheme_holdings_data.js",
            ):
                self.assertTrue((output / "site" / name).is_file(), name)
            movement_text = (output / "site" / "portfolio_movement_data.js").read_text(encoding="utf-8").strip()
            movement = json.loads(movement_text[len("window.SCREENER_DATA = "):-1])
            holdings_text = (output / "site" / "scheme_holdings_data.js").read_text(encoding="utf-8").strip()
            holdings = json.loads(holdings_text[len("window.SCHEME_HOLDINGS_DATA = "):-1])
            self.assertEqual(movement["categoryOrder"], ["small_cap", "large_cap", "mid_cap", "multi_cap"])
            self.assertEqual(holdings["categoryOrder"], ["small_cap", "large_cap", "mid_cap", "multi_cap"])
            self.assertEqual(movement["categories"]["large_cap"]["schemes"], ["ITI Large Cap"])
            self.assertEqual(holdings["categories"]["multi_cap"]["schemes"], ["ITI Multi Cap"])

    def test_legacy_small_cap_stage_refuses_implicit_downloads(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaisesRegex(ValueError, "Refusing to download"):
                small_stage.stage(
                    root / "base.json",
                    root / "output",
                    root / "downloads",
                    ["iti_large_cap"],
                )


class PayloadContractTests(unittest.TestCase):
    def test_contract_fixture_covers_four_scoped_categories(self):
        fixture = category_stage.build_contract_fixture()
        self.assertEqual(
            fixture["categories"],
            ["small_cap", "large_cap", "mid_cap", "multi_cap"],
        )
        self.assertEqual(
            fixture["schemeKeys"],
            {
                "small_cap": ["iti"],
                "large_cap": ["iti_large_cap"],
                "mid_cap": ["iti_mid_cap"],
                "multi_cap": ["iti_multi_cap"],
            },
        )
        for category in fixture["categories"]:
            movement = fixture["movement"]["categories"][category]
            holdings = fixture["holdings"]["categories"][category]
            self.assertEqual(movement["category"], category)
            self.assertEqual(len(movement["schemes"]), 1)
            self.assertEqual(len(holdings["schemes"]), 1)
            self.assertEqual(holdings["category"], category)
            self.assertTrue(all(
                entry["category"] == category
                for entry in movement["schemeDefinitions"]
            ))
            for scheme_name, coverage in movement["schemeCoverage"].items():
                self.assertEqual(coverage["category"], category)
                self.assertEqual(scheme_name, movement["schemes"][0])

    def test_normalized_payload_scopes_sums_status_and_coverage_to_category(self):
        normalized = {
            "source": "fixture.json",
            "months": ["2026-09", "2026-10"],
            "scheme_definitions": [
                {"key": "small_a", "output_name": "Small A", "display_name": "Small A Fund", "category": "small_cap"},
                {"key": "small_new", "output_name": "Small New", "display_name": "Small New Fund", "category": "small_cap"},
                {"key": "large_a", "output_name": "Large A", "display_name": "Large A Fund", "category": "large_cap"},
                {"key": "mid_a", "output_name": "Mid A", "display_name": "Mid A Fund", "category": "mid_cap"},
                {"key": "multi_a", "output_name": "Multi A", "display_name": "Multi A Fund", "category": "multi_cap"},
            ],
            "matrix": [
                {"scheme_key": "small_a", "scheme": "Small A Fund", "security": "Shared Limited", "isin": "INE000000001", "industry": "Banks", "quantities": {"2026-09": 100, "2026-10": 120}},
                {"scheme_key": "small_a", "scheme": "Small A Fund", "security": "Exited Limited", "isin": "INE000000002", "industry": "Finance", "quantities": {"2026-09": 50, "2026-10": 0}},
                {"scheme_key": "small_new", "scheme": "Small New Fund", "security": "New Limited", "isin": "INE000000003", "industry": "Auto", "quantities": {"2026-09": None, "2026-10": 40}},
                {"scheme_key": "large_a", "scheme": "Large A Fund", "security": "Shared Limited", "isin": "INE000000001", "industry": "Banks", "quantities": {"2026-09": 200, "2026-10": 260}},
                {"scheme_key": "mid_a", "scheme": "Mid A Fund", "security": "Mid Limited", "isin": "INE000000004", "industry": "IT", "quantities": {"2026-09": 10, "2026-10": 4}},
                {"scheme_key": "multi_a", "scheme": "Multi A Fund", "security": "Multi Limited", "isin": "INE000000005", "industry": "FMCG", "quantities": {"2026-09": 0, "2026-10": 30}},
            ],
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "normalized.json"
            path.write_text(json.dumps(normalized), encoding="utf-8")
            movement = MOVEMENT.build_dataset(path)
            holdings = HOLDINGS.build_dataset(path)
        self.assertEqual(movement["categoryOrder"], ["small_cap", "large_cap", "mid_cap", "multi_cap"])
        small = movement["categories"]["small_cap"]
        large = movement["categories"]["large_cap"]
        self.assertEqual(small["schemes"], ["Small A", "Small New"])
        self.assertEqual(small["comparisonSchemes"]["2026-10"], ["Small A"])
        self.assertNotIn("Small New", small["comparisonSchemes"]["2026-10"])
        self.assertEqual(small["schemeCoverage"]["Small New"]["availableMonths"], ["2026-10"])
        small_changes = {item["isin"]: item for item in small["data"]["2026-10"]}
        self.assertEqual(small_changes["INE000000001"]["net"], 20)
        self.assertEqual(small_changes["INE000000002"]["status"], "exited")
        # The new scheme's first month is absent from comparisons, never a buy.
        self.assertNotIn("INE000000003", small_changes)
        large_changes = {item["isin"]: item for item in large["data"]["2026-10"]}
        self.assertEqual(large_changes["INE000000001"]["net"], 60)
        self.assertEqual(large_changes["INE000000001"]["schemes"][0]["scheme"], "Large A")
        self.assertEqual(large["summary"]["2026-10"]["increased"], 1)
        self.assertEqual(len(large_changes["INE000000001"]["schemes"]), 1)
        mid_changes = movement["categories"]["mid_cap"]["data"]["2026-10"]
        multi_changes = movement["categories"]["multi_cap"]["data"]["2026-10"]
        self.assertEqual(mid_changes[0]["summary"] if "summary" in mid_changes[0] else mid_changes[0]["status"], "reduced")
        self.assertEqual(multi_changes[0]["status"], "new")
        self.assertEqual(midi := movement["categories"]["mid_cap"]["summary"]["2026-10"]["reduced"], 1)
        # Legacy top-level compatibility remains scoped to Small Cap only.
        self.assertEqual(movement["schemes"], small["schemes"])
        self.assertEqual(movement["data"], small["data"])

        self.assertEqual(holdings["categoryOrder"], ["small_cap", "large_cap", "mid_cap", "multi_cap"])
        self.assertEqual(holdings["categories"]["small_cap"]["schemes"], ["Small A", "Small New"])
        self.assertEqual(holdings["categories"]["large_cap"]["schemes"], ["Large A"])
        self.assertEqual(holdings["schemes"]["Small A"]["category"], "small_cap")
        self.assertEqual(holdings["schemes"]["Large A"]["category"], "large_cap")
        self.assertEqual(holdings["schemes"]["Small New"]["availableMonths"], ["2026-10"])

    def test_workbook_input_carries_category_metadata(self):
        workbook = openpyxl.Workbook()
        workbook.remove(workbook.active)
        sheet = workbook.create_sheet("Large A")
        sheet.cell(1, 1, "large_cap")
        sheet.cell(1, 2, "large_a")
        sheet.cell(2, 1, "Large A Fund")
        sheet.cell(5, 1, "Security")
        sheet.cell(5, 2, "ISIN")
        sheet.cell(5, 3, "Industry")
        import datetime as dt
        sheet.cell(5, 4, dt.datetime(2026, 9, 1))
        sheet.cell(5, 5, dt.datetime(2026, 10, 1))
        sheet.append(["Shared Limited", "INE000000001", "Banks", 100, 120])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "holdings.xlsx"
            workbook.save(path)
            movement = MOVEMENT.build_dataset(path)
            holdings = HOLDINGS.build_dataset(path)
        self.assertEqual(movement["categoryOrder"], ["large_cap"])
        self.assertEqual(movement["categories"]["large_cap"]["schemes"], ["Large A"])
        self.assertEqual(movement["categories"]["large_cap"]["data"]["2026-10"][0]["net"], 20)
        self.assertEqual(holdings["categoryOrder"], ["large_cap"])
        self.assertEqual(holdings["schemes"]["Large A"]["category"], "large_cap")
        self.assertEqual(holdings["schemes"]["Large A"]["schemeKey"], "large_a")


if __name__ == "__main__":
    unittest.main()
