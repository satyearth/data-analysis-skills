"""End-to-end cross-tool integration tests and progressive-disclosure token checks."""
import csv
import importlib.util
import json
import sqlite3
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / '.agents' / 'skills'
CASE_CSV = ROOT / 'examples' / 'case_study_retail.csv'
CASE_GOLDEN = ROOT / 'examples' / 'case_study_golden.json'


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


profile_mod = _load('profile_int', SKILLS / 'data-analysis' / 'scripts' / 'profile_csv.py')
reconcile_mod = _load('reconcile_int', SKILLS / 'data-analysis' / 'scripts' / 'reconcile.py')
sqlite_mod = _load('sqlite_int', SKILLS / 'sql-analysis' / 'scripts' / 'sqlite_readonly.py')
lint_sql_mod = _load('lint_sql_int', SKILLS / 'sql-analysis' / 'scripts' / 'lint_sql.py')
csv_to_wb_mod = _load('csv_to_wb_int', SKILLS / 'excel-analysis' / 'scripts' / 'csv_to_workbook.py')
inspect_wb_mod = _load('inspect_wb_int', SKILLS / 'excel-analysis' / 'scripts' / 'inspect_workbook.py')


class CrossToolIntegrationTests(unittest.TestCase):
    def test_retail_case_study_cross_tool_golden_reconciliation(self):
        golden = json.loads(CASE_GOLDEN.read_text(encoding='utf-8'))['expected']

        # 1. Bounded deep profile preserves leading-zero customer_id
        prof = profile_mod.profile(CASE_CSV, deep=True)
        self.assertEqual(prof['rows_profiled'], golden['rows'])
        by_col = {c['name']: c for c in prof['columns']}
        self.assertEqual(by_col['customer_id']['leading_zero_ids'], golden['leading_zero_customer_ids'])
        self.assertTrue(by_col['order_id']['candidate_unique_key'])

        # 2. Load derived net_revenue CSV & SQLite and verify exact golden metrics across Python & SQL
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            derived_csv = tmp / 'retail_net.csv'
            db_path = tmp / 'retail.db'

            with CASE_CSV.open(encoding='utf-8', newline='') as f:
                raw_rows = list(csv.DictReader(f))

            computed = []
            for r in raw_rows:
                net_rev = Decimal(r['units']) * Decimal(r['unit_price']) - Decimal(r['discount'])
                computed.append({
                    'order_id': r['order_id'],
                    'order_date': r['order_date'],
                    'customer_id': r['customer_id'],
                    'region': r['region'],
                    'net_revenue': f'{net_rev:.2f}',
                    'cost': r['cost'],
                })

            with derived_csv.open('w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(f, fieldnames=['order_id', 'order_date', 'customer_id', 'region', 'net_revenue', 'cost'])
                w.writeheader()
                w.writerows(computed)

            db = sqlite3.connect(db_path)
            try:
                with db:
                    db.execute(
                        'CREATE TABLE retail(order_id TEXT, order_date TEXT, customer_id TEXT, region TEXT, net_revenue TEXT, cost TEXT)'
                    )
                    db.executemany(
                        'INSERT INTO retail VALUES (?,?,?,?,?,?)',
                        [tuple(x.values()) for x in computed],
                    )
            finally:
                db.close()

            sql_query = (
                'SELECT region, SUM(CAST(net_revenue AS NUMERIC)) AS net_revenue, '
                'SUM(CAST(net_revenue AS NUMERIC) - CAST(cost AS NUMERIC)) AS gross_profit, '
                '1.0 * SUM(CAST(net_revenue AS NUMERIC) - CAST(cost AS NUMERIC)) / NULLIF(SUM(CAST(net_revenue AS NUMERIC)), 0) AS gross_margin '
                'FROM retail GROUP BY region ORDER BY region'
            )
            self.assertTrue(lint_sql_mod.lint_sql(sql_query)['passed'])
            sql_res = sqlite_mod.query(db_path, sql_query)
            by_reg = {row[0]: row for row in sql_res['rows']}
            self.assertIsNone(by_reg['East'][3])
            self.assertIsNone(by_reg['South'][3])
            self.assertAlmostEqual(by_reg['North'][3], float(golden['by_region']['North']['gross_margin']), places=4)

            # 3. Cross-tool reconciliation CSV <-> SQLite
            rec_sql = reconcile_mod.reconcile(
                derived_csv,
                db_path,
                sql_b='SELECT order_id, order_date, customer_id, region, net_revenue, cost FROM retail',
                sum_cols=('net_revenue', 'cost'),
                key_cols=('order_id', 'customer_id'),
                group_by=('region',),
            )
            self.assertTrue(rec_sql['passed'], rec_sql['mismatches'])
            self.assertEqual(rec_sql['sums']['net_revenue']['source_a'], golden['overall']['net_revenue'])
            self.assertEqual(rec_sql['sums']['cost']['source_a'], golden['overall']['total_cost'])

            # 4. Cross-tool reconciliation CSV <-> XLSX (when optional Excel libs are present)
            if importlib.util.find_spec('xlsxwriter') and importlib.util.find_spec('openpyxl'):
                xlsx_path = tmp / 'retail.xlsx'
                csv_to_wb_mod.convert_csv_to_xlsx(derived_csv, xlsx_path, table_name='RetailOrders')
                insp = inspect_wb_mod.inspect_workbook(xlsx_path)
                self.assertEqual(insp['total_error_cells_sampled'], 0)
                rec_xlsx = reconcile_mod.reconcile(
                    derived_csv,
                    xlsx_path,
                    sheet_b='Data',
                    sum_cols=('net_revenue', 'cost'),
                    key_cols=('order_id', 'customer_id'),
                )
                self.assertTrue(rec_xlsx['passed'], rec_xlsx['mismatches'])

    def test_progressive_disclosure_token_footprint(self):
        # Measure SKILL.md activation footprint vs deep reference payload
        skill_bytes = 0
        ref_bytes = 0
        for skill_dir in SKILLS.iterdir():
            if not skill_dir.is_dir():
                continue
            skill_md = skill_dir / 'SKILL.md'
            text = skill_md.read_text(encoding='utf-8')
            self.assertLessEqual(len(text.splitlines()), 45, f'{skill_dir.name}/SKILL.md exceeded compact 45-line budget')
            skill_bytes += len(text.encode('utf-8'))
            for ref in (skill_dir / 'references').glob('*.md'):
                ref_bytes += len(ref.read_text(encoding='utf-8').encode('utf-8'))
        # Startup SKILL.md metadata + workflows remain a compact fraction of full reference corpus
        self.assertLess(skill_bytes, 14_000)
        self.assertGreater(ref_bytes, skill_bytes)


if __name__ == '__main__':
    unittest.main()
