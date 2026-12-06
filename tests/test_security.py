"""Security, resource-limit, and input-validation tests for Phase 1 scripts."""
import csv
import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / '.agents' / 'skills'
SAMPLE = ROOT / 'examples' / 'sales.csv'


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


profile_mod = _load('profile_csv_sec', SKILLS / 'data-analysis' / 'scripts' / 'profile_csv.py')
sqlite_mod = _load('sqlite_readonly_sec', SKILLS / 'sql-analysis' / 'scripts' / 'sqlite_readonly.py')
summary_mod = _load('sales_summary_sec', SKILLS / 'python-analysis' / 'scripts' / 'sales_summary.py')
excel_mod = _load('sales_workbook_sec', SKILLS / 'excel-analysis' / 'scripts' / 'sales_workbook.py')


class SecurityAndValidationTests(unittest.TestCase):
    def test_sqlite_blocks_memory_dos_functions_and_bad_params(self):
        with tempfile.TemporaryDirectory() as d:
            db_path = Path(d) / 'test.db'
            db = sqlite3.connect(db_path)
            try:
                with db:
                    db.execute('CREATE TABLE t(x INT)')
                    db.execute('INSERT INTO t VALUES (1)')
            finally:
                db.close()

            for fn_sql in ('SELECT zeroblob(1000)', 'SELECT randomblob(1000)', 'SELECT fts3_tokenizer("x")'):
                with self.assertRaises(sqlite3.Error):
                    sqlite_mod.query(db_path, fn_sql)

            with self.assertRaises(TypeError):
                sqlite_mod.query(db_path, 'SELECT * FROM t', params='not-a-sequence')
            with self.assertRaises(TypeError):
                sqlite_mod.query(db_path, 'SELECT * FROM t', params=123)
            with self.assertRaises(ValueError):
                sqlite_mod.query(d, 'SELECT 1')

            other_dir = Path(d) / 'sub'
            other_dir.mkdir()
            with self.assertRaises(ValueError):
                sqlite_mod.query(db_path, 'SELECT * FROM t', allowed_root=other_dir)
            self.assertEqual(sqlite_mod.query(db_path, 'SELECT * FROM t', allowed_root=d)['rows'], [(1,)])

    def test_profile_csv_bounds_encodings_and_delimiters(self):
        with self.assertRaises(ValueError):
            profile_mod.profile(SAMPLE, limit=0)
        with self.assertRaises(ValueError):
            profile_mod.profile(SAMPLE, limit=profile_mod.MAX_LIMIT + 1)
        with self.assertRaises(ValueError):
            profile_mod.profile(SAMPLE.parent)

        with tempfile.TemporaryDirectory() as d:
            semi = Path(d) / 'semi.csv'
            semi.write_bytes('col_a;col_b\r\n1;caf\xe9\r\n2;caf\xe9\r\n'.encode('cp1252'))
            res = profile_mod.profile(semi, encoding='auto', delimiter='auto')
            self.assertEqual(res['rows_profiled'], 2)
            self.assertEqual(res['columns'][1]['distinct_nonblank'], 1)

            giant = Path(d) / 'giant.csv'
            giant.write_text('a,b\n1,' + ('x' * (profile_mod.MAX_FIELD_SIZE + 50)) + '\n', encoding='utf-8')
            with self.assertRaises(csv.Error):
                profile_mod.profile(giant)

    def test_sales_summary_bounds(self):
        with self.assertRaises(ValueError):
            summary_mod.summarize(SAMPLE.parent)
        with self.assertRaises(ValueError):
            summary_mod.summarize(SAMPLE, max_rows=2)

    def test_excel_header_formula_guard_and_symlink_safety(self):
        for bad_header in ('=1+1', '+SUM(A1)', '-1', '@cmd', '\tfoo', '\rbar'):
            with self.assertRaises(ValueError):
                excel_mod._validate_headers([bad_header])

        if importlib.util.find_spec('xlsxwriter'):
            with tempfile.TemporaryDirectory() as d:
                missing_dir_dest = Path(d) / 'no_such_dir' / 'out.xlsx'
                with self.assertRaises(ValueError):
                    excel_mod.build(SAMPLE, missing_dir_dest)


if __name__ == '__main__':
    unittest.main()
