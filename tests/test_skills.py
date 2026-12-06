"""Manifest spec compliance, link integrity, and script smoke tests."""
import csv
import importlib.util
import re
import sqlite3
import tempfile
import unittest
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
            csv_to_wb = _load('csv_to_workbook', SKILLS_DIR / 'excel-analysis' / 'scripts' / 'csv_to_workbook.py')
            sales_wb = _load('sales_workbook', SKILLS_DIR / 'excel-analysis' / 'scripts' / 'sales_workbook.py')
            inspect_wb = _load('inspect_workbook', SKILLS_DIR / 'excel-analysis' / 'scripts' / 'inspect_workbook.py')
            with tempfile.TemporaryDirectory() as d:
                out_csv = Path(d) / 'edge.xlsx'
                conv = csv_to_wb.convert_csv_to_xlsx(EDGE_SAMPLE, out_csv, table_name='EdgeOrders', chart=True)
                self.assertEqual(conv['columns']['customer_id'], 'text')
                insp = inspect_wb.inspect_workbook(out_csv)
                self.assertEqual(insp['total_error_cells_sampled'], 0)

                out_sales = Path(d) / 'sales.xlsx'
                sales_wb.build(SAMPLE, out_sales)
                self.assertTrue(out_sales.is_file())


if __name__ == '__main__':
    unittest.main()
