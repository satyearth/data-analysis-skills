"""Manifest spec compliance, link integrity, and script smoke tests."""
import csv
import importlib.util
import re
import sqlite3
import tempfile
import unittest
import zipfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / '.agents' / 'skills'
EXAMPLES = ROOT / 'examples'
SAMPLE = EXAMPLES / 'sales.csv'
EDGE_SAMPLE = EXAMPLES / 'orders_edge_cases.csv'
SALES_SQL = EXAMPLES / 'sales.sql'
PBIP_SAMPLE = EXAMPLES / 'pbip_sales'

NAME_RE = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
REL_LINK_RE = re.compile(r'\]\(((?:references|scripts|assets)/[^)#\s]+)\)')
SIBLING_LINK_RE = re.compile(r'\]\((\.\./[a-z0-9-]+/SKILL\.md)\)')
ALLOWED_FRONTMATTER_KEYS = {'name', 'description', 'license', 'compatibility', 'metadata', 'allowed-tools'}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parse_frontmatter(text: str):
    if not text.startswith(('---\n', '---\r\n')):
        raise AssertionError('SKILL.md must start with YAML frontmatter "---"')
    parts = text.split('---', 2)
    if len(parts) < 3:
        raise AssertionError('SKILL.md frontmatter closing "---" not found')
    front_raw, body = parts[1], parts[2]
    if importlib.util.find_spec('yaml'):
        import yaml

        data = yaml.safe_load(front_raw)
        if not isinstance(data, dict):
            raise AssertionError('Frontmatter must deserialize to a mapping')
        return data, body
    data = {}
    for line in front_raw.splitlines():
        if ':' in line and not line.startswith(' '):
            k, v = line.split(':', 1)
            data[k.strip()] = v.strip().strip('"').strip("'")
    return data, body


class ManifestAndLinksTests(unittest.TestCase):
    def test_all_skills_conform_to_agent_skills_spec(self):
        skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir())
        self.assertEqual(
            [p.name for p in skill_dirs],
            ['data-analysis', 'excel-analysis', 'power-bi-analysis', 'python-analysis', 'sql-analysis'],
        )
        for skill_dir in skill_dirs:
            skill_md = skill_dir / 'SKILL.md'
            self.assertTrue(skill_md.is_file(), f'Missing SKILL.md in {skill_dir}')
            text = skill_md.read_text(encoding='utf-8')
            self.assertLessEqual(len(text.splitlines()), 150, f'{skill_dir.name} exceeds 150-line budget')

            fm, body = _parse_frontmatter(text)
            self.assertTrue(set(fm).issubset(ALLOWED_FRONTMATTER_KEYS), f'Unexpected frontmatter in {skill_dir.name}')
            self.assertEqual(fm.get('license'), 'MIT')
            self.assertEqual(fm.get('name'), skill_dir.name)
            self.assertRegex(fm.get('name', ''), NAME_RE)
            self.assertTrue(1 <= len(fm.get('description', '')) <= 1024)
            if 'compatibility' in fm:
                self.assertTrue(1 <= len(fm['compatibility']) <= 500)
            for rel in REL_LINK_RE.findall(body):
                self.assertTrue((skill_dir / rel).is_file(), f'{skill_dir.name} broken link: {rel}')
            for sib in SIBLING_LINK_RE.findall(body):
                self.assertTrue((skill_dir / sib).resolve().is_file(), f'{skill_dir.name} broken sibling link: {sib}')

            refs = list((skill_dir / 'references').glob('*.md'))
            self.assertGreaterEqual(len(refs), 2)
            for ref in refs:
                self.assertLessEqual(len(ref.read_text(encoding='utf-8').splitlines()), 150)

    def test_markdown_links_and_portability(self):
        md_link_re = re.compile(r'\[[^\]]*\]\(([^)]+)\)')
        code_block_re = re.compile(r'```[\s\S]*?```')
        for md_path in sorted(ROOT.rglob('*.md')):
            if any(part in {'.git', '.venv'} for part in md_path.parts):
                continue
            text = md_path.read_text(encoding='utf-8')
            self.assertNotIn('file://', text, f'Absolute file:// URI found in {md_path}')
            self.assertNotIn('C:\\Users\\Satya', text, f'Personal path leaked in {md_path}')
            stripped = code_block_re.sub('', text)
            for match in md_link_re.finditer(stripped):
                target = match.group(1).strip()
                if target.startswith(('http://', 'https://', 'mailto:', '#')):
                    continue
                rel_target = target.split('#', 1)[0]
                if rel_target:
                    self.assertTrue((md_path.parent / rel_target).resolve().exists(), f'Broken link "{target}" in {md_path}')


class SkillScriptSmokeTests(unittest.TestCase):
    def test_numerical_and_reconciliation_regressions(self):
        analyze_mod = _load('analyze_csv_regression', SKILLS_DIR / 'python-analysis' / 'scripts' / 'analyze_csv.py')
        reconcile_mod = _load('reconcile_regression', SKILLS_DIR / 'data-analysis' / 'scripts' / 'reconcile.py')

        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            kpi = tmp / 'kpi.csv'
            kpi.write_text('g,m,d\nA,10,5\nB,,5\nD,,\n', encoding='utf-8')
            res = analyze_mod.grouped_kpi(kpi, group_by='g', metric='m', denominator='d')
            self.assertIsNone(res['groups']['B']['ratio'])
            self.assertIn('D', res['groups'])
            compare = tmp / 'compare.csv'
            compare.write_text('g,m\nA,10\nA,20\nB,5\nB,7\n', encoding='utf-8')
            comparison = analyze_mod.compare_groups(compare, group_col='g', group_a='A', group_b='B', metric='m')
            self.assertEqual(comparison['mann_whitney_u_min'], 0)
            self.assertEqual(comparison['group_a']['median_exact'], '15')

            corr = tmp / 'corr.csv'
            corr.write_text(
                'x,y\n1e308,1e308\n2e308,2e308\n',
                encoding='utf-8',
            )
            corr_res = analyze_mod.correlate(corr, col_x='x', col_y='y')
            self.assertEqual(corr_res['pearson_r'], 1.0)
            self.assertEqual(corr_res['spearman_rho'], 1.0)

            precise = tmp / 'precise.csv'
            precise.write_text('x,y\n1.000000000000000001,1\n1.000000000000000002,2\n', encoding='utf-8')
            self.assertEqual(analyze_mod.correlate(precise, col_x='x', col_y='y')['spearman_rho'], 1.0)

            j = tmp / 'money.json'
            c = tmp / 'money.csv'
            j.write_text('[{"id":"1","v":0.123456789012345678901}]', encoding='utf-8')
            c.write_text('id,v\n1,0.123456789012345678901\n', encoding='utf-8')
            self.assertTrue(reconcile_mod.reconcile(j, c, sum_cols=('v',))['passed'])

            duplicate_json = tmp / 'duplicate.json'
            duplicate_json.write_text('[{"id":"1","v":1,"v":2}]', encoding='utf-8')
            with self.assertRaises(ValueError):
                reconcile_mod.reconcile(duplicate_json, duplicate_json, sum_cols=('v',))

            inconsistent_json = tmp / 'inconsistent.json'
            inconsistent_json.write_text(
                '[{"id":"1","v":1},{"id":"2","v":2,"extra":3}]',
                encoding='utf-8',
            )
            with self.assertRaises(ValueError):
                reconcile_mod.reconcile(inconsistent_json, inconsistent_json, sum_cols=('v',))

            sep = '\x1f'
            a = tmp / 'a.csv'
            b = tmp / 'b.csv'
            a.write_text(f'x,y\na,b{sep}c\n', encoding='utf-8')
            b.write_text(f'x,y\na{sep}b,c\n', encoding='utf-8')
            collision = reconcile_mod.reconcile(a, b, key_cols=('x', 'y'))
            self.assertEqual(collision['keys']['matched_keys'], 0)

            malformed = tmp / 'malformed.csv'
            malformed.write_text('id,v\n1\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                reconcile_mod.reconcile(malformed, malformed, sum_cols=('v',))

            tsv_a = tmp / 'a.tsv'
            tsv_b = tmp / 'b.tsv'
            tsv_a.write_text('id\tv\n1\t1\n', encoding='utf-8')
            tsv_b.write_text('id\tv\n1\t1\n', encoding='utf-8')
            self.assertTrue(reconcile_mod.reconcile(tsv_a, tsv_b, delimiter='tab', sum_cols=('v',))['passed'])

    def test_data_analysis_profile_and_reconcile(self):
        profile_mod = _load('profile_csv', SKILLS_DIR / 'data-analysis' / 'scripts' / 'profile_csv.py')
        reconcile_mod = _load('reconcile', SKILLS_DIR / 'data-analysis' / 'scripts' / 'reconcile.py')

        prof = profile_mod.profile(EDGE_SAMPLE, deep=True)
        self.assertEqual(prof['rows_profiled'], 6)
        self.assertEqual(prof['duplicate_rows_in_sample'], 1)
        by_col = {c['name']: c for c in prof['columns']}
        self.assertEqual(by_col['customer_id']['leading_zero_ids'], 4)
        self.assertEqual(by_col['customer_id']['sentinel_count'], 2)
        self.assertEqual(by_col['cost']['blank'], 2)

        with tempfile.TemporaryDirectory() as d:
            db_path = Path(d) / 'sales.db'
            db = sqlite3.connect(db_path)
            try:
                with db:
                    db.execute('CREATE TABLE sales(order_id TEXT, date TEXT, region TEXT, product TEXT, revenue TEXT, cost TEXT)')
                    with SAMPLE.open(encoding='utf-8', newline='') as f:
                        db.executemany(
                            'INSERT INTO sales VALUES (?,?,?,?,?,?)',
                            [(r['order_id'], r['date'], r['region'], r['product'], r['revenue'], r['cost']) for r in csv.DictReader(f)],
                        )
            finally:
                db.close()

            res = reconcile_mod.reconcile(
                SAMPLE,
                db_path,
                sql_b='SELECT order_id, date, region, product, revenue, cost FROM sales',
                sum_cols=('revenue', 'cost'),
                key_cols=('order_id',),
                group_by=('region',),
            )
            self.assertTrue(res['passed'], res['mismatches'])
            self.assertEqual(res['sums']['revenue']['source_a'], '430.00')

    def test_python_and_sql_scripts(self):
        summary_mod = _load('sales_summary', SKILLS_DIR / 'python-analysis' / 'scripts' / 'sales_summary.py')
        analyze_mod = _load('analyze_csv', SKILLS_DIR / 'python-analysis' / 'scripts' / 'analyze_csv.py')
        inspect_nb = _load('inspect_notebook', SKILLS_DIR / 'python-analysis' / 'scripts' / 'inspect_notebook.py')
        sqlite_mod = _load('sqlite_readonly', SKILLS_DIR / 'sql-analysis' / 'scripts' / 'sqlite_readonly.py')
        lint_sql_mod = _load('lint_sql', SKILLS_DIR / 'sql-analysis' / 'scripts' / 'lint_sql.py')

        summary = summary_mod.summarize(SAMPLE)
        self.assertEqual(summary['overall']['revenue'], '430.00')
        self.assertIsNone(summary['by_region']['East']['margin'])

        kpi = analyze_mod.grouped_kpi(SAMPLE, group_by='region', metric='cost', denominator='revenue', distinct_col='order_id')
        self.assertIsNone(kpi['groups']['East']['ratio'])
        self.assertEqual(kpi['groups']['North']['sum'], '150.00')

        nb_res = inspect_nb.inspect_notebook(SKILLS_DIR / 'python-analysis' / 'assets' / 'eda_template.ipynb')
        self.assertTrue(nb_res['passed_security_scan'])

        sql_res = lint_sql_mod.lint_sql(SALES_SQL.read_text(encoding='utf-8'))
        self.assertTrue(sql_res['passed'])

        with tempfile.TemporaryDirectory() as d:
            db_path = Path(d) / 'sales_cents.db'
            db = sqlite3.connect(db_path)
            try:
                with db:
                    db.execute('CREATE TABLE sales(order_id TEXT, region TEXT, revenue_cents INT, cost_cents INT)')
                    with SAMPLE.open(encoding='utf-8', newline='') as f:
                        db.executemany(
                            'INSERT INTO sales VALUES (?,?,?,?)',
                            [(r['order_id'], r['region'], int(Decimal(r['revenue']) * 100), int(Decimal(r['cost']) * 100)) for r in csv.DictReader(f)],
                        )
            finally:
                db.close()
            out = sqlite_mod.query(db_path, SALES_SQL.read_text(encoding='utf-8'))
            self.assertEqual(out['rows'], [('East', 0, 0, 1), ('North', 25000, 10000, 2), ('South', 18000, 7200, 2)])

    def test_power_bi_and_excel_scripts(self):
        validate_pbip = _load('validate_pbip', SKILLS_DIR / 'power-bi-analysis' / 'scripts' / 'validate_pbip.py')
        res = validate_pbip.validate_pbip(PBIP_SAMPLE)
        self.assertTrue(res['passed'], res['errors'])
        self.assertTrue(validate_pbip.validate_pbip(SKILLS_DIR / 'power-bi-analysis' / 'assets' / 'sales-measures.dax')['passed'])
        self.assertTrue(validate_pbip.validate_pbip(SKILLS_DIR / 'power-bi-analysis' / 'assets' / 'report-theme.json')['passed'])

        if importlib.util.find_spec('xlsxwriter') and importlib.util.find_spec('openpyxl'):
            import openpyxl

            csv_to_wb = _load('csv_to_workbook', SKILLS_DIR / 'excel-analysis' / 'scripts' / 'csv_to_workbook.py')
            sales_wb = _load('sales_workbook', SKILLS_DIR / 'excel-analysis' / 'scripts' / 'sales_workbook.py')
            inspect_wb = _load('inspect_workbook', SKILLS_DIR / 'excel-analysis' / 'scripts' / 'inspect_workbook.py')
            with tempfile.TemporaryDirectory() as d:
                out_csv = Path(d) / 'edge.xlsx'
                conv = csv_to_wb.convert_csv_to_xlsx(EDGE_SAMPLE, out_csv, table_name='EdgeOrders', chart=True)
                self.assertEqual(conv['columns']['customer_id'], 'text')
                insp = inspect_wb.inspect_workbook(out_csv)
                self.assertEqual(insp['total_error_cells_sampled'], 0)
                self.assertEqual(insp['total_error_cells'], 0)
                self.assertTrue(insp['error_count_complete'])

                out_sales = Path(d) / 'sales.xlsx'
                sales_wb.build(SAMPLE, out_sales)
                self.assertTrue(out_sales.is_file())
                wb = openpyxl.load_workbook(out_sales, data_only=False)
                try:
                    self.assertEqual(wb['Summary']['B5'].value, '=B3-B4')
                    self.assertEqual(wb['Summary']['B6'].value, '=IF(B3=0,NA(),B5/B3)')
                finally:
                    wb.close()

                large_csv = Path(d) / 'large.csv'
                large_xlsx = Path(d) / 'large.xlsx'
                large_csv.write_text('id,v\n123456789012345678,1\n', encoding='utf-8')
                csv_to_wb.convert_csv_to_xlsx(large_csv, large_xlsx)
                wb = openpyxl.load_workbook(large_xlsx, data_only=False)
                try:
                    self.assertEqual(wb['Data']['A2'].value, '123456789012345678')
                    self.assertEqual(wb['Data']['A2'].data_type, 's')
                finally:
                    wb.close()

                too_long = Path(d) / 'too_long.csv'
                too_long.write_text('v\n' + ('x' * 32768) + '\n', encoding='utf-8')
                with self.assertRaises(ValueError):
                    csv_to_wb.convert_csv_to_xlsx(too_long, Path(d) / 'too_long.xlsx')

                chart_csv = Path(d) / 'chart.csv'
                chart_xlsx = Path(d) / 'chart.xlsx'
                chart_csv.write_text('n1,t,n2\n1,x,2\n', encoding='utf-8')
                csv_to_wb.convert_csv_to_xlsx(chart_csv, chart_xlsx, chart=True)
                with zipfile.ZipFile(chart_xlsx) as zf:
                    chart_xml = zf.read('xl/charts/chart1.xml').decode('utf-8')
                self.assertIn('Summary!$H$4:$H$5', chart_xml)
                self.assertIn('Summary!$I$4:$I$5', chart_xml)

                mixed = Path(d) / 'mixed.xlsx'
                wb = openpyxl.Workbook()
                ws = wb.active
                ws['A1'] = '=1+1'
                ws['A1'].data_type = 's'
                ws['A2'] = '#N/A'
                ws['A2'].data_type = 'e'
                ws['A3'] = '#N/A'
                ws['A3'].data_type = 's'
                wb.save(mixed)
                wb.close()
                for engine in ('stdlib', 'openpyxl'):
                    inspected = inspect_wb.inspect_workbook(mixed, engine=engine)
                    sheet = inspected['sheets'][0]
                    self.assertEqual(sheet['formula_count'], 0)
                    self.assertEqual(sheet['error_cell_count'], 1)
                    self.assertEqual(len(sheet['error_cells']), 1)
                self.assertEqual(inspect_wb.inspect_workbook(mixed, engine='stdlib')['total_error_cells'], 1)

                inline = Path(d) / 'inline.xlsx'
                wb = openpyxl.Workbook(write_only=True)
                ws = wb.create_sheet()
                ws.append(['inline'])
                wb.save(inline)
                wb.close()
                inline_res = inspect_wb.inspect_workbook(inline, engine='stdlib')
                self.assertEqual(inline_res['sheets'][0]['nonempty_cells'], 1)


class PatchRegressionTests(unittest.TestCase):
    def test_reconcile_large_decimals_and_mixed_delimiters(self):
        mod = _load('reconcile_patch', SKILLS_DIR / 'data-analysis' / 'scripts' / 'reconcile.py')
        n = 123456789012345678901234567890
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / 'a.csv', Path(d) / 'b.tsv'
            a.write_text(f'id,v\n1,{n}\n', encoding='utf-8')
            b.write_text(f'id\tv\n1\t{n}\n', encoding='utf-8')
            opts = {'sum_cols': ('v',), 'group_by': ('id',)}
            self.assertTrue(mod.reconcile(a, b, **opts)['passed'])
            b.write_text(f'id\tv\n1\t{n+1}\n', encoding='utf-8')
            result = mod.reconcile(a, b, **opts)
            self.assertFalse(result['passed'])
            self.assertEqual(Decimal(result['sums']['v']['diff']), -1)
            self.assertTrue(mod.reconcile(a, b, tolerance=1, **opts)['passed'])

    def test_profile_precision_and_row_identity(self):
        mod = _load('profile_patch', SKILLS_DIR / 'data-analysis' / 'scripts' / 'profile_csv.py')
        n = 123456789012345678901234567890123456789012345678901234567890
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'data.csv'
            p.write_text(f'v\n{n}\n{n+4}\n', encoding='utf-8')
            stats = mod.profile(p, deep=True)['columns'][0]['numeric']
            for key, expected in [('mean', n+2), ('median', n+2), ('q1', n+1), ('q3', n+3), ('iqr', 2)]:
                self.assertEqual(Decimal(stats[key]), Decimal(expected), key)
            p.write_text('x,y\na,b\x1fc\na\x1fb,c\na,b\x1fc\n', encoding='utf-8')
            self.assertEqual(mod.profile(p)['duplicate_rows_in_sample'], 1)
            mod.IN_MEM_ROW_CAP = 1
            self.assertEqual(mod.profile(p)['duplicate_rows_in_sample'], 1)
            p.write_text('v\n1e1001\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                mod.profile(p, deep=True)

    def test_group_statistics_and_missing_kpi(self):
        mod = _load('analyze_patch', SKILLS_DIR / 'python-analysis' / 'scripts' / 'analyze_csv.py')
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'data.csv'
            n = 9007199254740992
            p.write_text(f'g,m\nA,{n}\nA,{n+1}\nB,{n+2}\nB,{n+3}\n', encoding='utf-8')
            result = mod.compare_groups(p, group_col='g', group_a='A', group_b='B', metric='m')
            self.assertEqual(result['mean_diff_a_minus_b'], -2)
            self.assertEqual(result['mann_whitney_u_min'], 0)
            self.assertAlmostEqual(result['welch_t'], -2.8284, places=4)
            self.assertEqual(result['group_a']['median_exact'], '9007199254740992.5')
            n = 10**60
            p.write_text(f'x,y\n{n},1\n{n+1},2\n{n+2},3\n', encoding='utf-8')
            result = mod.correlate(p, col_x='x', col_y='y')
            self.assertEqual(result['pearson_r'], 1.0)
            self.assertEqual(result['spearman_rho'], 1.0)
            p.write_text('g,m,d\nA,10,5\nA,,5\nB,10,5\n', encoding='utf-8')
            groups = mod.grouped_kpi(p, group_by='g', metric='m', denominator='d')['groups']
            self.assertIsNone(groups['A']['ratio'])
            self.assertEqual(Decimal(groups['B']['ratio']), 2)
            p.write_text('g,m\n,1\n(blank),2\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                mod.grouped_kpi(p, group_by='g', metric='m')

    def test_sales_summary_exact_profit(self):
        mod = _load('sales_summary_patch', SKILLS_DIR / 'python-analysis' / 'scripts' / 'sales_summary.py')
        n = 123456789012345678901234567890123456789012345678901234567890
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'sales.csv'
            p.write_text('order_id,date,region,product,revenue,cost\n'
                         f'001,2026-01-01,North,A,{n},{n-1}\n'
                         '001,2026-01-02,North,A,-5,-3\n'
                         '002,2026-01-02,South,A,0,2\n', encoding='utf-8')
            result = mod.summarize(p)
            self.assertEqual(Decimal(result['overall']['profit']), -3)
            self.assertEqual(result['overall']['orders'], 2)
            self.assertIsNone(result['by_region']['South']['margin'])

    @unittest.skipUnless(importlib.util.find_spec('xlsxwriter') and importlib.util.find_spec('openpyxl'),
                         'Optional Excel packages not installed')
    def test_excel_cached_kpis_and_hidden_chart_data(self):
        from xml.etree import ElementTree as ET

        import openpyxl

        sales = _load('sales_workbook_patch', SKILLS_DIR / 'excel-analysis' / 'scripts' / 'sales_workbook.py')
        conv = _load('csv_to_workbook_patch', SKILLS_DIR / 'excel-analysis' / 'scripts' / 'csv_to_workbook.py')
        with tempfile.TemporaryDirectory() as d:
            p, out = Path(d) / 'input.csv', Path(d) / 'sales.xlsx'
            p.write_text('order_id,date,region,product,revenue,cost\n'
                         '001,2026-01-01,North,A,100.01,40\n'
                         '002,2026-01-02,North,A,-10.01,-5\n', encoding='utf-8')
            sales.build(p, out)
            wb = openpyxl.load_workbook(out, data_only=True)
            try:
                self.assertEqual(wb['Summary']['B5'].value, 55)
                self.assertAlmostEqual(wb['Summary']['B6'].value, 55/90)
            finally:
                wb.close()
            tiny = '0.' + '0' * 399 + '1'
            p.write_text(f'id,tiny,n\n001,{tiny},12.34\n002,0,5.67\n', encoding='utf-8')
            out = Path(d) / 'chart.xlsx'
            report = conv.convert_csv_to_xlsx(p, out, chart=True)
            self.assertEqual(report['columns']['tiny'], 'text')
            with zipfile.ZipFile(out) as zf:
                chart = ET.fromstring(zf.read('xl/charts/chart1.xml'))
            visible = chart.find('.//{http://schemas.openxmlformats.org/drawingml/2006/chart}plotVisOnly')
            self.assertTrue(visible is None or visible.get('val') in ('0', 'false'))
            wb = openpyxl.load_workbook(out)
            try:
                self.assertEqual(wb['Data']['B2'].value, tiny)
                self.assertEqual(wb['Data']['A2'].value, '001')
            finally:
                wb.close()


if __name__ == '__main__':
    unittest.main()
