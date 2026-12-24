from io import BytesIO
from pathlib import Path
import stat
import tempfile
import unittest
from unittest import mock
import zipfile

import openpyxl

import read_portfolio_archive as archive_reader


def workbook_bytes(sheet="SMALLCAP", title="DSP Small Cap Fund"):
    workbook = openpyxl.Workbook()
    workbook.active.title = sheet
    workbook.active["B1"] = title
    workbook.active.append(["ISIN", "Quantity"])
    output = BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()


def archive_bytes(members):
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in members:
            archive.writestr(name, data)
    return output.getvalue()


class ArchiveTests(unittest.TestCase):
    def read(self, data, name="source.zip", key="dsp", sheet="SMALLCAP"):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / name
            path.write_bytes(data)
            original = path.read_bytes()
            result = archive_reader.read_workbook_bytes(path, key, sheet)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(folder).iterdir()), [path])
            return result

    def test_real_xlsx_is_returned_unchanged(self):
        data = workbook_bytes()
        self.assertEqual(self.read(data, name="source.xlsx"), (data, "source.xlsx"))

    def test_selects_workbook_by_sheet_and_title_despite_filename_drift(self):
        right = workbook_bytes()
        wrong = workbook_bytes(sheet="DEBT", title="DSP Debt Fund")
        for member in ["DSP EquityFOF August.xlsx", "some-folder/DSP Equity FOF September.xlsx", "renamed/DSP Equity November.xlsx"]:
            data = archive_bytes([("debt.xlsx", wrong), (member, right)])
            with self.subTest(member=member):
                self.assertEqual(self.read(data), (right, member))

    def test_rejects_wrong_scheme_title_even_with_matching_sheet(self):
        data = archive_bytes([("equity.xlsx", workbook_bytes(title="DSP Smallcap 250 Index Fund"))])
        with self.assertRaisesRegex(archive_reader.ArchiveError, "found 0"):
            self.read(data)

    def test_rejects_duplicate_matching_workbooks(self):
        data = archive_bytes([("one.xlsx", workbook_bytes()), ("two.xlsx", workbook_bytes())])
        with self.assertRaisesRegex(archive_reader.ArchiveError, "found 2"):
            self.read(data)

    def test_generic_zip_is_not_mistaken_for_xlsx(self):
        data = archive_bytes([("hello.txt", b"hi")])
        with self.assertRaisesRegex(archive_reader.ArchiveError, "no Excel"):
            self.read(data, name="pretend.xlsx")

    def test_html_masquerading_as_workbook_fails(self):
        for data in [b"<!doctype html><title>Error</title>", archive_bytes([("equity.xlsx", b"<html>Error</html>")])]:
            with self.subTest(data=data[:12]), self.assertRaises(archive_reader.ArchiveError):
                self.read(data)

    def test_corrupt_workbook_fails(self):
        broken = archive_bytes([("[Content_Types].xml", b"wrong"), ("xl/workbook.xml", b"wrong")])
        with self.assertRaises(archive_reader.ArchiveError):
            self.read(archive_bytes([("broken.xlsx", broken)]))

    def test_archive_paths_are_never_extracted_and_unsafe_paths_fail(self):
        for path in ["../escape.xlsx", "/absolute.xlsx", "C:/drive.xlsx", "windows\\escape.xlsx"]:
            with self.subTest(path=path), self.assertRaisesRegex(archive_reader.ArchiveError, "Unsafe"):
                self.read(archive_bytes([(path, workbook_bytes())]))

    def test_symlink_member_is_rejected(self):
        link = zipfile.ZipInfo("link.xlsx")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaisesRegex(archive_reader.ArchiveError, "symlink"):
            self.read(archive_bytes([(link, b"target")]))

    def test_member_size_is_bounded(self):
        data = archive_bytes([("equity.xlsx", workbook_bytes())])
        with mock.patch.object(archive_reader, "MAX_MEMBER_BYTES", 2):
            with self.assertRaisesRegex(archive_reader.ArchiveError, "limit"):
                self.read(data)

    def test_unknown_scheme_uses_unique_real_workbook(self):
        data = workbook_bytes()
        self.assertEqual(self.read(archive_bytes([("only.xlsx", data)]), key="other", sheet=None), (data, "only.xlsx"))


if __name__ == "__main__":
    unittest.main()
