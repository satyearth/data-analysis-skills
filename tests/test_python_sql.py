"""Phase 4 tests for Python notebook auditing, DuckDB guard/fallback, CSV stats, and SQL static linting."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / '.agents' / 'skills'
SAMPLE = ROOT / 'examples' / 'sales.csv'
SALES_SQL = ROOT / 'examples' / 'sales.sql'

INSPECT_NB_PATH = SKILLS / 'python-analysis' / 'scripts' / 'inspect_notebook.py'
DUCKDB_PATH = SKILLS / 'python-analysis' / 'scripts' / 'duckdb_query.py'
ANALYZE_PATH = SKILLS / 'python-analysis' / 'scripts' / 'analyze_csv.py'
LINT_SQL_PATH = SKILLS / 'sql-analysis' / 'scripts' / 'lint_sql.py'


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


inspect_nb = _load('inspect_notebook_p4', INSPECT_NB_PATH)
duckdb_mod = _load('duckdb_query_p4', DUCKDB_PATH)
analyze_mod = _load('analyze_csv_p4', ANALYZE_PATH)
lint_sql_mod = _load('lint_sql_p4', LINT_SQL_PATH)


class PythonAndSQLTests(unittest.TestCase):
    def test_inspect_notebook_template_and_malicious_fixtures(self):
        tpl = SKILLS / 'python-analysis' / 'assets' / 'eda_template.ipynb'
        clean_res = inspect_nb.inspect_notebook(tpl)
        self.assertTrue(clean_res['passed_security_scan'], clean_res['risk_flags'])
        self.assertTrue(clean_res['execution_order_ok'])
        self.assertIn('csv', clean_res['imports'])

        with tempfile.TemporaryDirectory() as d:
            bad_nb = Path(d) / 'untrusted.ipynb'
            payload = {
                'nbformat': 4,
                'nbformat_minor': 5,
                'metadata': {},
                'cells': [
                    {
                        'cell_type': 'code',
                        'execution_count': 5,
                        'source': [
                            'import pickle, requests, yaml\n',
                            'api_key = "super_secret_token_123"\n',
                            'data = pickle.loads(b"x")\n',
                            'yaml.load("a: 1")\n',
                            'requests.get("https://example.com")\n',
                        ],
                        'outputs': [{'output_type': 'display_data', 'data': {'text/html': '<script>alert(1)</script>'}}],
                    },
                    {
                        'cell_type': 'code',
                        'execution_count': 2,
                        'source': ['eval("1+1")\n'],
                        'outputs': [],
                    },
                    {
                        'cell_type': 'code',
                        'execution_count': None,
                        'source': ['x = 1\n'],
                        'outputs': [{'output_type': 'stream', 'text': ['stale']}],
                    },
                ],
            }
            bad_nb.write_text(json.dumps(payload), encoding='utf-8')
            res = inspect_nb.inspect_notebook(bad_nb)
            self.assertFalse(res['passed_security_scan'])
            self.assertFalse(res['execution_order_ok'])
            flags = '\n'.join(res['risk_flags'])
            self.assertIn('hardcoded credential', flags)
            self.assertIn('pickle.loads', flags)
            self.assertIn('yaml.load', flags)
            self.assertIn('requests.get', flags)
            self.assertIn('eval', flags)
            self.assertIn('Untrusted script', flags)

            proc = subprocess.run(
                [sys.executable, str(INSPECT_NB_PATH), str(bad_nb), '--fail-on-risk'],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 2)

    def test_duckdb_query_validation_and_missing_dependency_graceful(self):
        with self.assertRaises(ValueError):
            duckdb_mod.query('DROP TABLE sales')
        with self.assertRaises(ValueError):
            duckdb_mod.query('SELECT 1; SELECT 2')

        with mock.patch.dict(sys.modules, {'duckdb': None}):
            with self.assertRaises(ImportError) as ctx:
                duckdb_mod.query('SELECT 1 AS ok')
            self.assertIn('duckdb', str(ctx.exception).lower())

    def test_analyze_csv_kpi_compare_and_correlation(self):
        kpi = analyze_mod.grouped_kpi(
            SAMPLE, group_by='region', metric='cost', denominator='revenue', distinct_col='order_id'
        )
        self.assertIsNone(kpi['groups']['East']['ratio'])
        self.assertEqual(kpi['groups']['North']['sum'], '150.00')
        self.assertEqual(kpi['groups']['North']['distinct_count'], 2)

        with tempfile.TemporaryDirectory() as d:
            ab_csv = Path(d) / 'ab.csv'
            ab_csv.write_text(
                'variant,spend,sessions\n'
                'A,10,1\nA,12,2\nA,11,3\n'
                'B,20,4\nB,22,5\nB,21,6\n',
                encoding='utf-8',
            )
            cmp_res = analyze_mod.compare_groups(ab_csv, group_col='variant', group_a='B', group_b='A', metric='spend')
            self.assertGreater(cmp_res['welch_t'], 5.0)
            self.assertGreater(cmp_res['cohens_d'], 1.0)
            self.assertEqual(cmp_res['mann_whitney_u_min'], 0.0)

            corr_res = analyze_mod.correlate(ab_csv, col_x='sessions', col_y='spend')
            self.assertAlmostEqual(corr_res['spearman_rho'], 0.885714, places=4)
            self.assertGreater(corr_res['pearson_r'], 0.7)

    def test_lint_sql_passes_baseline_and_catches_traps(self):
        base_res = lint_sql_mod.lint_sql(SALES_SQL.read_text(encoding='utf-8'))
        self.assertTrue(base_res['passed'], base_res['errors'])
        self.assertEqual(base_res['warnings'], [])

        tpl_sql = (SKILLS / 'sql-analysis' / 'assets' / 'kpi-reconciliation-template.sql').read_text(encoding='utf-8')
        tpl_res = lint_sql_mod.lint_sql(tpl_sql)
        self.assertTrue(tpl_res['passed'], tpl_res['errors'])
        self.assertEqual(tpl_res['warnings'], [])

        # Comments mentioning DELETE/DROP must NOT cause false positives
        comment_safe = lint_sql_mod.lint_sql('-- Never run DELETE or DROP here\nSELECT region FROM sales;')
        self.assertTrue(comment_safe['passed'])

        risky = (
            'SELECT * FROM orders WHERE YEAR(order_date) = 2026 '
            'AND customer_id NOT IN (SELECT customer_id FROM blocked); '
            'DELETE FROM orders WHERE id = {bad_id};'
        )
        bad_res = lint_sql_mod.lint_sql(risky)
        self.assertFalse(bad_res['passed'])
        errs = '\n'.join(bad_res['errors'])
        warns = '\n'.join(bad_res['warnings'])
        self.assertIn('Multiple SQL statements', errs)
        self.assertIn('DELETE', errs)
        self.assertIn('template placeholder', errs)
        self.assertIn('SELECT *', warns)
        self.assertIn('NOT IN', warns)
        self.assertIn('non-sargable', warns)

        bq = lint_sql_mod.lint_sql('SELECT SAFE_DIVIDE(rev, orders) AS aov FROM t QUALIFY ROW_NUMBER() OVER (ORDER BY aov) = 1')
        self.assertTrue(bq['passed'])
        self.assertIn('BigQuery', bq['detected_dialects'])
        self.assertIn('Analytical (Snowflake/DuckDB/BigQuery)', bq['detected_dialects'])

        proc = subprocess.run(
            [sys.executable, str(LINT_SQL_PATH), str(SALES_SQL), '--fail-on-error', '--strict'],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)


if __name__ == '__main__':
    unittest.main()
