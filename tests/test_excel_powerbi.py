"""Phase 3 tests for Excel static inspection, schema-independent XLSX conversion, and PBIP/DAX/TMDL validation."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / '.agents' / 'skills'
SAMPLE = ROOT / 'examples' / 'sales.csv'
EDGE_SAMPLE = ROOT / 'examples' / 'orders_edge_cases.csv'

INSPECT_WB_PATH = SKILLS / 'excel-analysis' / 'scripts' / 'inspect_workbook.py'
CSV_TO_WB_PATH = SKILLS / 'excel-analysis' / 'scripts' / 'csv_to_workbook.py'
VALIDATE_PBIP_PATH = SKILLS / 'power-bi-analysis' / 'scripts' / 'validate_pbip.py'


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


inspect_wb = _load('inspect_workbook_p3', INSPECT_WB_PATH)
csv_to_wb = _load('csv_to_workbook_p3', CSV_TO_WB_PATH)
validate_pbip_mod = _load('validate_pbip_p3', VALIDATE_PBIP_PATH)


def _create_synthetic_xlsm(dest: Path):
    """Create a minimal valid OpenXML .xlsm-like zip with hidden sheet, external link, error cell, volatile formula, and vbaProject.bin."""
    wb_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<workbookPr date1904="1"/>'
        '<definedNames><definedName name="SecretRate" hidden="1">0.15</definedName></definedNames>'
        '<sheets>'
        '<sheet name="Main" sheetId="1" r:id="rId1"/>'
        '<sheet name="HiddenCalc" sheetId="2" state="veryHidden" r:id="rId2"/>'
        '</sheets></workbook>'
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>'
        '</Relationships>'
    )
    sh1_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetData>'
        '<row r="1"><c r="A1"><f>INDIRECT("A2")</f><v>0</v></c>'
        '<c r="B1" t="e"><v>#DIV/0!</v></c></row>'
        '<row r="2"><c r="A2"><f>[other.xlsx]Sheet1!A1</f><v>5</v></c></row>'
        '</sheetData></worksheet>'
    )
    sh2_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetData><row r="1"><c r="A1"><v>42</v></c></row></sheetData></worksheet>'
    )
    with zipfile.ZipFile(dest, 'w') as zf:
        zf.writestr('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        zf.writestr('xl/workbook.xml', wb_xml)
        zf.writestr('xl/_rels/workbook.xml.rels', rels_xml)
        zf.writestr('xl/worksheets/sheet1.xml', sh1_xml)
        zf.writestr('xl/worksheets/sheet2.xml', sh2_xml)
        zf.writestr('xl/externalLinks/externalLink1.xml', '<externalLink/>')
        zf.writestr('xl/vbaProject.bin', b'DUMMY_UNEXECUTED_MACRO_BYTES')


class ExcelAndPowerBITests(unittest.TestCase):
    def test_inspect_workbook_stdlib_detects_macros_errors_links_and_1904(self):
        with tempfile.TemporaryDirectory() as d:
            xlsm = Path(d) / 'audit_target.xlsm'
            _create_synthetic_xlsm(xlsm)
            res = inspect_wb.inspect_workbook(xlsm, engine='stdlib')
            self.assertEqual(res['engine'], 'stdlib')
            self.assertEqual(res['date_system'], '1904')
            self.assertTrue(res['has_vba_macros'])
            self.assertEqual(res['external_link_parts'], ['xl/externalLinks/externalLink1.xml'])
            self.assertEqual(res['hidden_sheets'], ['HiddenCalc'])
            self.assertEqual(res['total_volatile_formulas'], 1)
            self.assertEqual(res['total_error_cells_sampled'], 1)
            self.assertEqual(res['sheets'][0]['external_formula_refs'], 1)
            self.assertEqual(res['defined_names'][0]['name'], 'SecretRate')

    def test_inspect_workbook_blocks_xxe_and_path_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            xxe = Path(d) / 'xxe.xlsx'
            with zipfile.ZipFile(xxe, 'w') as zf:
                zf.writestr('xl/workbook.xml', '<!DOCTYPE foo [<!ENTITY xxe "boom">]><workbook/>')
            with self.assertRaises(ValueError):
                inspect_wb.inspect_workbook(xxe, engine='stdlib')

            trav = Path(d) / 'trav.xlsx'
            with zipfile.ZipFile(trav, 'w') as zf:
                zf.writestr('../evil.txt', 'nope')
            with self.assertRaises(ValueError):
                inspect_wb.inspect_workbook(trav, engine='stdlib')

    @unittest.skipUnless(
        importlib.util.find_spec('xlsxwriter') and importlib.util.find_spec('openpyxl'),
        'optional Excel libraries not installed',
    )
    def test_csv_to_workbook_and_inspect_roundtrip(self):
        import openpyxl

        with tempfile.TemporaryDirectory() as d:
            out_xlsx = Path(d) / 'edge.xlsx'
            res = csv_to_wb.convert_csv_to_xlsx(EDGE_SAMPLE, out_xlsx, table_name='EdgeOrders')
            self.assertEqual(res['rows'], 6)
            self.assertEqual(res['columns']['customer_id'], 'text')
            self.assertEqual(res['columns']['revenue'], 'decimal')
            self.assertEqual(res['columns']['date'], 'date')

            wb = openpyxl.load_workbook(out_xlsx)
            try:
                self.assertEqual(wb['Data']['D2'].data_type, 's')
                self.assertEqual(wb['Data']['D2'].value, '00412')
                self.assertEqual(wb['Summary']['A9'].value, 'revenue')
                self.assertEqual(wb['Summary']['D9'].value, '=SUM(EdgeOrders[revenue])')
            finally:
                wb.close()

            insp_op = inspect_wb.inspect_workbook(out_xlsx, engine='openpyxl')
            insp_st = inspect_wb.inspect_workbook(out_xlsx, engine='stdlib')
            self.assertEqual(insp_op['tables'][0]['name'], 'EdgeOrders')
            self.assertEqual(insp_st['total_error_cells_sampled'], 0)
            self.assertFalse(insp_op['has_vba_macros'])

            bad_csv = Path(d) / 'bad_hdr.csv'
            bad_csv.write_text('=CMD,b\n1,2\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                csv_to_wb.convert_csv_to_xlsx(bad_csv, Path(d) / 'bad.xlsx')

    def test_validate_pbip_assets_and_broken_fixtures(self):
        assets_dir = SKILLS / 'power-bi-analysis' / 'assets'
        theme_res = validate_pbip_mod.validate_pbip(assets_dir / 'report-theme.json')
        self.assertTrue(theme_res['passed'], theme_res['errors'])

        dax_res = validate_pbip_mod.validate_pbip(assets_dir / 'sales-measures.dax')
        self.assertTrue(dax_res['passed'], dax_res['errors'])
        self.assertEqual(dax_res['warnings'], [])

        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / 'SalesProject'
            sm = proj / 'Sales.SemanticModel' / 'definition' / 'tables'
            rep = proj / 'Sales.Report'
            sm.mkdir(parents=True)
            rep.mkdir(parents=True)
            (proj / 'Sales.pbip').write_text('{"version": "1.0", "artifacts": []}', encoding='utf-8')
            (rep / 'definition.pbir').write_text('{"version": "4.0", "datasetReference": {}}', encoding='utf-8')
            (rep / 'bad-theme.json').write_text('{"dataColors": ["not-a-hex"]}', encoding='utf-8')
            (sm / 'FactSales.tmdl').write_text(
                "table FactSales\n"
                "\tmeasure 'Bad Ratio' = DIVIDE(1, 2) + (SUM(FactSales[Revenue]) / COUNTROWS(FactSales))\n"
                "\tmeasure 'YTD Rev' = TOTALYTD([Bad Ratio], 'Order'[Date])\n"
                "\tmeasure 'Masked' = IFERROR(1, 0)\n"
                "\tmeasure 'Unbalanced' = SUM(FactSales[Revenue]\n",
                encoding='utf-8',
            )
            (sm / 'relationships.tmdl').write_text(
                "relationship r1\n"
                "\tfromColumn: FactSales.RegionID\n"
                "\ttoColumn: DimRegion.RegionID\n"
                "\tcrossFilteringBehavior: bothDirections\n"
                "relationship r2\n"
                "\tfromColumn: FactSales.AltRegionID\n"
                "\ttoColumn: DimRegion.RegionID\n",
                encoding='utf-8',
            )
            (proj / 'leak.pq').write_text('let key = "secret_value", api_key = "hardcoded_123" in key', encoding='utf-8')

            out = validate_pbip_mod.validate_pbip(proj)
            self.assertFalse(out['passed'])
            joined_err = '\n'.join(out['errors'])
            joined_warn = '\n'.join(out['warnings'])
            self.assertIn('Invalid hex color', joined_err)
            self.assertIn('Unclosed "("', joined_err)
            self.assertIn('Multiple active relationships', joined_err)
            self.assertIn('hardcoded credential', joined_err)
            self.assertIn('Raw "/" division', joined_warn)
            self.assertIn('IFERROR', joined_warn)
            self.assertIn('Bidirectional relationship', joined_warn)
            self.assertIn('Date/Calendar table', joined_warn)

            proc = subprocess.run(
                [sys.executable, str(VALIDATE_PBIP_PATH), str(proj), '--fail-on-error'],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 2)

            # Confirm json output is parseable
            parsed = json.loads(proc.stdout)
            self.assertFalse(parsed['passed'])

    def test_inspect_workbook_rejects_bad_extension(self):
        with self.assertRaises(ValueError):
            inspect_wb.inspect_workbook(SAMPLE)
        self.assertIsNotNone(ET)


if __name__ == '__main__':
    unittest.main()
