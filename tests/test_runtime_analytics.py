"""Runtime verification tests for DuckDB, Polars, Pandas, NumPy, SciPy, spill-mode, PBIP, and Excel charts."""
import csv
import importlib.util
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / '.agents' / 'skills'
SAMPLE = ROOT / 'examples' / 'sales.csv'
CASE_CSV = ROOT / 'examples' / 'case_study_retail.csv'
PBIP_DIR = ROOT / 'examples' / 'pbip_sales'


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


duckdb_mod = _load('duckdb_rt', SKILLS / 'python-analysis' / 'scripts' / 'duckdb_query.py')
analyze_mod = _load('analyze_rt', SKILLS / 'python-analysis' / 'scripts' / 'analyze_csv.py')
profile_mod = _load('profile_rt', SKILLS / 'data-analysis' / 'scripts' / 'profile_csv.py')
reconcile_mod = _load('reconcile_rt', SKILLS / 'data-analysis' / 'scripts' / 'reconcile.py')
validate_pbip_mod = _load('pbip_rt', SKILLS / 'power-bi-analysis' / 'scripts' / 'validate_pbip.py')
csv_to_wb_mod = _load('csv_wb_rt', SKILLS / 'excel-analysis' / 'scripts' / 'csv_to_workbook.py')
inspect_wb_mod = _load('insp_wb_rt', SKILLS / 'excel-analysis' / 'scripts' / 'inspect_workbook.py')


class RuntimeAnalyticsTests(unittest.TestCase):
    def test_pbip_sample_project_passes_strict_validation(self):
        res = validate_pbip_mod.validate_pbip(PBIP_DIR)
        self.assertTrue(res['passed'], res['errors'])
        self.assertEqual(res['warnings'], [], res['warnings'])
        self.assertEqual(res['summary']['tables'], 3)
        self.assertEqual(res['summary']['measures'], 7)
        self.assertEqual(res['summary']['relationships'], 2)
        self.assertTrue(res['summary']['has_date_table'])

    def test_profile_and_reconcile_sqlite_spill_exceeding_in_memory_cap(self):
        n_rows = 55_000
        with tempfile.TemporaryDirectory() as d:
            p1 = Path(d) / 'spill_a.csv'
            p2 = Path(d) / 'spill_b.csv'
            with p1.open('w', encoding='utf-8', newline='') as f1, p2.open('w', encoding='utf-8', newline='') as f2:
                w1, w2 = csv.writer(f1), csv.writer(f2)
                w1.writerow(['id', 'grp', 'amt'])
                w2.writerow(['id', 'grp', 'amt'])
                for i in range(n_rows):
                    row = [f'{i:06d}', 'G1' if i % 2 == 0 else 'G2', '1.00']
                    w1.writerow(row)
                    w2.writerow(row)

            prof = profile_mod.profile(p1, full=True, deep=True)
            self.assertEqual(prof['rows_profiled'], n_rows)
            self.assertEqual(prof['scope'], 'full')
            self.assertFalse(prof['truncated'])
            by_col = {c['name']: c for c in prof['columns']}
            self.assertEqual(by_col['id']['distinct_nonblank'], n_rows)
            self.assertTrue(by_col['id']['candidate_unique_key'])
            self.assertTrue(by_col['amt']['numeric']['quantiles_sampled'])

            rec = reconcile_mod.reconcile(p1, p2, sum_cols=('amt',), key_cols=('id',), group_by=('grp',))
            self.assertTrue(rec['passed'], rec['mismatches'])
            self.assertEqual(rec['keys']['unique_a'], n_rows)
            self.assertEqual(rec['keys']['matched_keys'], n_rows)
            self.assertEqual(rec['sums']['amt']['source_a'], '55000.00')

    @unittest.skipUnless(importlib.util.find_spec('duckdb'), 'optional duckdb not installed')
    def test_real_duckdb_execution_and_security_guards(self):
        sql_path = CASE_CSV.as_posix()
        res = duckdb_mod.query(
            f"SELECT region, SUM(CAST(units AS BIGINT) * CAST(unit_price AS DECIMAL(10,2)) - CAST(discount AS DECIMAL(10,2))) AS net_rev "
            f"FROM read_csv('{sql_path}', types={{'customer_id': 'VARCHAR'}}) GROUP BY region ORDER BY region",
            allow_local_files=True,
        )
        by_reg = {r[0]: Decimal(str(r[1])) for r in res['rows']}
        self.assertEqual(by_reg['East'], Decimal('0.00'))
        self.assertEqual(by_reg['North'], Decimal('625.00'))
        self.assertEqual(by_reg['South'], Decimal('0.00'))

        # Remote URLs, traversal, and configuration unlocks must still be blocked
        for evil_sql in (
            "SELECT * FROM read_csv('https://example.com/data.csv')",
            "SELECT * FROM read_csv('../secrets.csv')",
            "SET enable_external_access = true",
            "SELECT 1; DROP TABLE x",
        ):
            with self.assertRaises(ValueError):
                duckdb_mod.query(evil_sql, allow_local_files=True)

    @unittest.skipUnless(
        all(importlib.util.find_spec(m) for m in ('polars', 'pandas', 'numpy', 'scipy')),
        'optional analytics libraries not installed',
    )
    def test_real_polars_pandas_numpy_scipy_cross_validation(self):
        import numpy as np
        import pandas as pd
        import polars as pl
        from scipy import stats

        # Cross-validate Polars, Pandas, and DuckDB/stdlib on retail case study preserving leading zeros
        pl_df = pl.read_csv(CASE_CSV, schema_overrides={'customer_id': pl.String})
        self.assertEqual(pl_df['customer_id'][0], '00101')
        pl_net = float((pl_df['units'] * pl_df['unit_price'] - pl_df['discount']).sum())
        self.assertAlmostEqual(pl_net, 625.0)

        pd_df = pd.read_csv(CASE_CSV, dtype={'customer_id': 'string'})
        self.assertEqual(pd_df['customer_id'].iloc[0], '00101')
        pd_net = float((pd_df['units'] * pd_df['unit_price'] - pd_df['discount']).sum())
        self.assertAlmostEqual(pd_net, 625.0)

        # Cross-validate analyze_csv Welch t-test and correlations against SciPy/NumPy
        with tempfile.TemporaryDirectory() as d:
            ab = Path(d) / 'ab.csv'
            ab.write_text(
                'grp,x,y\nA,10,1\nA,12,2\nA,11,3\nA,13,4\nB,20,5\nB,22,6\nB,21,7\nB,23,8\n',
                encoding='utf-8',
            )
            cmp_res = analyze_mod.compare_groups(ab, group_col='grp', group_a='B', group_b='A', metric='x')
            corr_res = analyze_mod.correlate(ab, col_x='y', col_y='x')

            df_ab = pd.read_csv(ab)
            xa = df_ab.loc[df_ab['grp'] == 'A', 'x'].to_numpy()
            xb = df_ab.loc[df_ab['grp'] == 'B', 'x'].to_numpy()
            t_stat, _ = stats.ttest_ind(xb, xa, equal_var=False)
            u_stat, _ = stats.mannwhitneyu(xb, xa, alternative='two-sided')
            r_val, _ = stats.pearsonr(df_ab['y'], df_ab['x'])
            rho_val, _ = stats.spearmanr(df_ab['y'], df_ab['x'])

            self.assertAlmostEqual(cmp_res['welch_t'], float(t_stat), places=3)
            self.assertAlmostEqual(cmp_res['mann_whitney_u_min'], min(float(u_stat), len(xa) * len(xb) - float(u_stat)), places=3)
            self.assertAlmostEqual(corr_res['pearson_r'], float(r_val), places=5)
            self.assertAlmostEqual(corr_res['spearman_rho'], float(rho_val), places=5)
            self.assertGreater(np.std(xb, ddof=1), 0)

    @unittest.skipUnless(
        importlib.util.find_spec('xlsxwriter') and importlib.util.find_spec('openpyxl'),
        'optional Excel libraries not installed',
    )
    def test_csv_to_workbook_chart_and_structured_col_escaping(self):
        import openpyxl

        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'weird.csv'
            src.write_text('item id,gross [usd]\n001,100.00\n002,200.00\n', encoding='utf-8')
            out = Path(d) / 'chart_out.xlsx'
            res = csv_to_wb_mod.convert_csv_to_xlsx(src, out, table_name='SalesTbl', chart=True)
            self.assertEqual(res['rows'], 2)

            wb = openpyxl.load_workbook(out)
            try:
                self.assertEqual(len(wb['Summary']._charts), 1)
                self.assertEqual(wb['Summary']['D5'].value, "=SUM(SalesTbl[gross '[usd']])")
                self.assertEqual(wb['Data']['A2'].value, '001')
            finally:
                wb.close()

            with self.assertRaises(ValueError):
                csv_to_wb_mod.convert_csv_to_xlsx(src, Path(d) / 'bad.xlsx', table_name='A1')

            insp = inspect_wb_mod.inspect_workbook(out, engine='stdlib')
            self.assertEqual(insp['tables'][0]['name'], 'SalesTbl')


if __name__ == '__main__':
    unittest.main()
