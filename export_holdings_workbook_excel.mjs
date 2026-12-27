// Internal helper: turn normalized holdings JSON into the formatted Excel workbook.
// Called by build_consolidated_holdings_workbook.py; it is not normally run directly.
import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const [dataPath, outputPath] = process.argv.slice(2);
if (!dataPath || !outputPath) {
  throw new Error("usage: export_holdings_workbook_excel.mjs DATA_JSON OUTPUT_XLSX");
}

const data = JSON.parse(await fs.readFile(dataPath, "utf8"));
const workbook = Workbook.create();

const funds = data.scheme_definitions.map((scheme) => ({
  key: scheme.key,
  tab: scheme.output_name,
  title: scheme.display_name,
  category: scheme.category || "small_cap",
}));
const tabs = new Set();
for (const fund of funds) {
  if (!fund.tab || fund.tab.length > 31 || /[\\/?*[\]:]/.test(fund.tab)) {
    throw new Error(`Invalid Excel tab name: ${fund.tab}`);
  }
  if (tabs.has(fund.tab)) throw new Error(`Duplicate Excel tab name: ${fund.tab}`);
  tabs.add(fund.tab);
}

const darkBlue = "#17365D";
const bodyFont = "Arial";
const quantityFormat = "#,##0;(#,##0);-";

function columnName(index) {
  let value = index + 1;
  let result = "";
  while (value > 0) {
    const remainder = (value - 1) % 26;
    result = String.fromCharCode(65 + remainder) + result;
    value = Math.floor((value - 1) / 26);
  }
  return result;
}

function monthDate(month) {
  const [year, number] = month.split("-").map(Number);
  return new Date(Date.UTC(year, number - 1, 1));
}

function styleHeader(range) {
  range.format = {
    fill: darkBlue,
    font: { name: bodyFont, size: 10, bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
    borders: { preset: "all", style: "thin", color: "#FFFFFF" },
  };
}

const headerRow = 5;
const dataStartRow = headerRow + 1;
const baseHeaders = ["Security", "ISIN", "Industry"];
const headers = [
  ...baseHeaders,
  ...data.months.map(monthDate),
];
const monthStartColumn = baseHeaders.length;
const lastColumn = headers.length - 1;

for (const fund of funds) {
  const sheet = workbook.worksheets.add(fund.tab);
  const holdings = data.matrix.filter((item) => item.scheme_key === fund.key);

  sheet.showGridLines = false;
  sheet.tabColor = darkBlue;
  sheet.getRange("A1").values = [[fund.category]];
  sheet.getRange("B1").values = [[fund.key]];
  sheet.getRange("A1:B1").format.font = { name: bodyFont, size: 9, color: "#7F7F7F" };
  sheet.getRange("A2").values = [[fund.title]];
  sheet.getRange("A2").format.font = { name: bodyFont, size: 14, bold: true, color: darkBlue };
  sheet.getRange("A3").values = [[
    "Raw monthly equity quantities from the original portfolio disclosures. A dash means no holding in a published month; a blank means the month is outside available scheme coverage.",
  ]];
  sheet.getRange("A3").format.font = { name: bodyFont, size: 10, italic: true, color: "#595959" };

  sheet.getRangeByIndexes(headerRow - 1, 0, 1, headers.length).values = [headers];
  styleHeader(sheet.getRangeByIndexes(headerRow - 1, 0, 1, headers.length));
  sheet.getRangeByIndexes(headerRow - 1, monthStartColumn, 1, data.months.length).format.numberFormat = "mmm-yy";

  const rows = holdings.map((item) => [
    item.security,
    item.isin,
    item.industry,
    ...data.months.map((month) => item.quantities[month] ?? null),
  ]);

  if (rows.length) {
    sheet.getRangeByIndexes(dataStartRow - 1, 0, rows.length, headers.length).values = rows;
    sheet.getRangeByIndexes(dataStartRow - 1, monthStartColumn, rows.length, data.months.length).format.numberFormat = quantityFormat;
    sheet.getRangeByIndexes(dataStartRow - 1, 0, rows.length, headers.length).format.font = {
      name: bodyFont,
      size: 10,
      color: "#1F1F1F",
    };
  }

  sheet.freezePanes.freezeRows(headerRow);
  sheet.freezePanes.freezeColumns(1);
  sheet.getRange("A:A").format.columnWidth = 38;
  sheet.getRange("B:B").format.columnWidth = 18;
  sheet.getRange("C:C").format.columnWidth = 28;
  for (let index = 0; index < data.months.length; index += 1) {
    sheet.getRange(`${columnName(monthStartColumn + index)}:${columnName(monthStartColumn + index)}`).format.columnWidth = 15;
  }
}

workbook.recalculate();

for (const fund of funds) {
  const check = await workbook.inspect({
    kind: "table",
    sheetId: fund.tab,
    range: `A1:${columnName(lastColumn)}10`,
    include: "values,formulas",
    tableMaxRows: 10,
    tableMaxCols: headers.length,
    maxChars: 4000,
  });
  console.log(check.ndjson);
}

const errorCheck = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
  options: { useRegex: true, maxResults: 100 },
  summary: "final formula error scan",
});
console.log(errorCheck.ndjson);

const previewDir = "/private/tmp/mf-smallcap-previews";
await fs.mkdir(previewDir, { recursive: true });
for (const fund of funds) {
  const preview = await workbook.render({ sheetName: fund.tab, autoCrop: "all", scale: 1, format: "png" });
  await fs.writeFile(`${previewDir}/${fund.tab}.png`, new Uint8Array(await preview.arrayBuffer()));
}

await fs.mkdir(path.dirname(outputPath), { recursive: true });
const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(`Saved ${outputPath}`);
