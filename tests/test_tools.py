"""Tests for Phase 2 deep CSV profiling and cross-tool reconciliation."""
import csv
import importlib.util
import json
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / '.agents' / 'skills'
SAMPLE = ROOT / 'examples' / 'sales.csv'
EDGE_SAMPLE = ROOT / 'examples' / 'orders_edge_cases.csv'
RECONCILE_PATH = SKILLS / 'data-analysis' / 'scripts' / 'reconcile.py'


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


profile_mod = _load('profile_csv_p2', SKILLS / 'data-analysis' / 'scripts' / 'profile_csv.py')
reconcile_mod = _load('reconcile_p2', RECONCILE_PATH)
excel_mod = _load('sales_workbook_p2', SKILLS / 'excel-analysis' / 'scripts' / 'sales_workbook.py')


def _build_sales_db(db_path: Path, csv_path: Path):
    db = sqlite3.connect(db_path)
    try:
        with db:
            db.execute('CREATE TABLE sales(order_id TEXT, date TEXT, region TEXT, product TEXT, revenue TEXT, cost TEXT)')
            with csv_path.open(encoding='utf-8') as f:
                db.executemany(
                    'INSERT INTO sales VALUES (?,?,?,?,?,?)',
                    [(r['order_id'], r['date'], r['region'], r['product'], r['revenue'], r['cost']) for r in csv.DictReader(f)],
                )
    finally:
        db.close()


class Phase2ToolTests(unittest.TestCase):
    def test_profile_deep_edge_cases(self):
        res = profile_mod.profile(EDGE_SAMPLE, deep=True)
        self.assertEqual(res['rows_profiled'], 6)
        self.assertEqual(res['duplicate_rows_in_sample'], 1)
        by_col = {c['name']: c for c in res['columns']}

        self.assertEqual(by_col['customer_id']['leading_zero_ids'], 4)
        self.assertEqual(by_col['customer_id']['sentinel_count'], 2)
        self.assertFalse(by_col['customer_id']['candidate_unique_key'])
        self.assertFalse(by_col['order_id']['candidate_unique_key'])
        self.assertEqual(by_col['date']['inferred_type'], 'date_iso')
        self.assertEqual(by_col['date']['date_range'], {'min': '2026-01-05', 'max': '2026-01-12'})
        self.assertEqual(by_col['revenue']['inferred_type'], 'decimal')
        self.assertEqual(by_col['revenue']['numeric']['negatives'], 1)
        self.assertEqual(by_col['revenue']['numeric']['zeros'], 1)
        self.assertEqual(by_col['revenue']['numeric']['min'], '-30.00')
        self.assertEqual(by_col['revenue']['numeric']['max'], '250.00')
        self.assertEqual(by_col['cost']['blank'], 2)

    def test_profile_deep_50k_performance_and_outliers(self):
        with tempfile.TemporaryDirectory() as d:
            big = Path(d) / 'big.csv'
            with big.open('w', encoding='utf-8', newline='') as f:
                w = csv.writer(f)
                w.writerow(['id', 'date', 'region', 'amount'])
                for i in range(49_999):
                    w.writerow([f'{i:06d}', '2026-01-01', 'North' if i % 2 == 0 else 'South', f'{(i % 100) + 10}.00'])
                w.writerow(['050000', '2026-01-01', 'North', '999999.00'])

            t0 = time.perf_counter()
            res = profile_mod.profile(big, limit=50_000, deep=True)
            elapsed = time.perf_counter() - t0
            self.assertLess(elapsed, 2.0)
            self.assertEqual(res['rows_profiled'], 50_000)
            self.assertFalse(res['truncated'])
            by_col = {c['name']: c for c in res['columns']}
            self.assertTrue(by_col['id']['candidate_unique_key'])
            self.assertEqual(by_col['id']['leading_zero_ids'], 50_000)
            self.assertGreaterEqual(by_col['amount']['numeric']['tukey_outlier_count'], 1)

    def test_reconcile_matching_csv_sqlite_json_and_xlsx(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            db_path = tmp / 'sales.db'
            _build_sales_db(db_path, SAMPLE)

            json_path = tmp / 'sales.json'
            with SAMPLE.open(encoding='utf-8') as f:
                json_path.write_text(json.dumps(list(csv.DictReader(f))), encoding='utf-8')

            sql_res = reconcile_mod.reconcile(
                SAMPLE,
                db_path,
                sql_b='SELECT order_id, date, region, product, revenue, cost FROM sales',
                sum_cols=('revenue', 'cost'),
                key_cols=('order_id',),
                group_by=('region',),
            )
            self.assertTrue(sql_res['passed'], sql_res['mismatches'])
            self.assertEqual(sql_res['sums']['revenue']['source_a'], '430.00')
            self.assertEqual(sql_res['keys']['matched_keys'], 5)

            json_res = reconcile_mod.reconcile(
                SAMPLE,
                json_path,
                sum_cols=('revenue', 'cost'),
                key_cols=('order_id',),
            )
            self.assertTrue(json_res['passed'])

            if importlib.util.find_spec('xlsxwriter') and importlib.util.find_spec('openpyxl'):
                xlsx_path = tmp / 'sales.xlsx'
                excel_mod.build(SAMPLE, xlsx_path)
                xlsx_res = reconcile_mod.reconcile(
                    SAMPLE,
                    xlsx_path,
                    sheet_b='Sales',
                    sum_cols=('revenue', 'cost'),
                    key_cols=('order_id',),
                )
                self.assertTrue(xlsx_res['passed'], xlsx_res['mismatches'])

    def test_reconcile_detects_mismatches_leading_zeros_and_blocks_writes(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            a = tmp / 'a.csv'
            b = tmp / 'b.csv'
            a.write_text(
                'id,region,amount\n00412,North,100.00\n00891,South,-20.00\n',
                encoding='utf-8',
            )
            # Leading zero stripped (412 != 00412), duplicate key (join amplification), sign flip (+20.00)
            b.write_text(
                'id,region,amount\n412,North,100.00\n00891,South,20.00\n00891,South,20.00\n',
                encoding='utf-8',
            )
            res = reconcile_mod.reconcile(
                a, b, sum_cols=('amount',), key_cols=('id',), group_by=('region',)
            )
            self.assertFalse(res['passed'])
            self.assertEqual(res['keys']['only_in_a'], 1)
            self.assertEqual(res['keys']['only_in_b'], 1)
            self.assertEqual(res['keys']['duplicates_b'], 1)
            self.assertFalse(res['sums']['amount']['matched'])
            self.assertEqual(res['groups']['mismatched_group_count'], 1)

            db_path = tmp / 'sales.db'
            _build_sales_db(db_path, SAMPLE)
            with self.assertRaises(sqlite3.Error):
                reconcile_mod.reconcile(SAMPLE, db_path, sql_b='DELETE FROM sales')

            proc_fail = subprocess.run(
                [sys.executable, str(RECONCILE_PATH), str(a), str(b), '--sum-cols', 'amount', '--fail-on-mismatch'],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_fail.returncode, 2)

            proc_ok = subprocess.run(
                [sys.executable, str(RECONCILE_PATH), str(SAMPLE), str(SAMPLE), '--sum-cols', 'revenue', '--fail-on-mismatch'],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_ok.returncode, 0)


if __name__ == '__main__':
    unittest.main()
