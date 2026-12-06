"""Core regression suite for baseline skills, sample scripts, and installer."""
import csv
import importlib.util
import json
import re
import sqlite3
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / '.agents' / 'skills'
SAMPLE = ROOT / 'examples' / 'sales.csv'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


profile = load('profile', SKILLS / 'data-analysis/scripts/profile_csv.py')
summary = load('summary', SKILLS / 'python-analysis/scripts/sales_summary.py')
query = load('query', SKILLS / 'sql-analysis/scripts/sqlite_readonly.py')
installer = load('installer', ROOT / 'install.py')
excel = load('excel', SKILLS / 'excel-analysis/scripts/sales_workbook.py')


class Tests(unittest.TestCase):
    def test_manifests(self):
        dirs = list(SKILLS.iterdir())
        self.assertEqual(len(dirs), 5)
        for d in dirs:
            t = (d / 'SKILL.md').read_text(encoding='utf-8')
            front = t.split('---', 2)[1]
            self.assertIn('name: ' + d.name + '\n', front)
            desc = re.search(r'^description: (.+)$', front, re.MULTILINE).group(1)
            self.assertTrue(1 <= len(desc) <= 1024)
            self.assertRegex(d.name, r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
            self.assertLessEqual(len(t.splitlines()), 500)
            for p in re.findall(r'\]\((references/[^)]+)\)', t):
                self.assertTrue((d / p).is_file(), p)

    def test_profile(self):
        p = profile.profile(SAMPLE)
        self.assertEqual(p['rows_profiled'], 5)
        self.assertFalse(p['truncated'])
        self.assertEqual(p['duplicate_rows_in_sample'], 0)

    def test_profile_limit(self):
        self.assertTrue(profile.profile(SAMPLE, 2)['truncated'])

    def test_profile_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'bad.csv'
            p.write_text('a,a\n1,2\n', encoding='utf-8')
            self.assertRaises(ValueError, profile.profile, p)
            p.write_text('a,b\n1\n', encoding='utf-8')
            self.assertRaises(ValueError, profile.profile, p)

    def test_profile_blanks_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'data.csv'
            p.write_text('a,b\n1,\n1,\n', encoding='utf-8')
            result = profile.profile(p)
            self.assertEqual(result['duplicate_rows_in_sample'], 1)
            self.assertEqual(result['columns'][1]['blank'], 2)

    def test_summary(self):
        s = summary.summarize(SAMPLE)
        self.assertEqual(Decimal(s['overall']['revenue']), 430)
        self.assertEqual(Decimal(s['overall']['profit']), 172)
        self.assertEqual(s['overall']['orders'], 5)
        self.assertIsNone(s['by_region']['East']['margin'])

    def test_invalid_amount(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'bad.csv'
            p.write_text(SAMPLE.read_text(encoding='utf-8').replace('100.00', 'NaN'), encoding='utf-8')
            self.assertRaises(ValueError, summary.summarize, p)

    def test_sql(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'sales.db'
            db = sqlite3.connect(p)
            try:
                with db:
                    db.execute('CREATE TABLE sales(order_id TEXT, region TEXT, revenue_cents INT, cost_cents INT)')
                    with SAMPLE.open(encoding='utf-8') as f:
                        db.executemany(
                            'INSERT INTO sales VALUES (?,?,?,?)',
                            [
                                (
                                    r['order_id'],
                                    r['region'],
                                    int(Decimal(r['revenue']) * 100),
                                    int(Decimal(r['cost']) * 100),
                                )
                                for r in csv.DictReader(f)
                            ],
                        )
            finally:
                db.close()
            result = query.query(p, (ROOT / 'examples/sales.sql').read_text(encoding='utf-8'))
            self.assertEqual(sum(r[1] for r in result['rows']), 43000)
            self.assertEqual(sum(r[2] for r in result['rows']), 17200)
            self.assertTrue(query.query(p, 'SELECT * FROM sales', limit=1)['truncated'])
            self.assertEqual(query.query(p, 'SELECT count(*) FROM sales WHERE region=?', ['North'])['rows'], [(2,)])
            for sql in [
                'DELETE FROM sales',
                'ATTACH DATABASE ":memory:" AS x',
                'PRAGMA query_only=OFF',
                "SELECT load_extension('x')",
            ]:
                with self.assertRaises(sqlite3.Error):
                    query.query(p, sql)

    def test_installer(self):
        with tempfile.TemporaryDirectory() as d:
            names = installer.install(d)
            self.assertEqual(len(names), 5)
            self.assertTrue((Path(d) / '.agents/skills/data-analysis/SKILL.md').exists())
            self.assertRaises(FileExistsError, installer.install, d)

    def test_theme_json(self):
        d = json.loads((SKILLS / 'power-bi-analysis/assets/report-theme.json').read_text(encoding='utf-8'))
        self.assertEqual(len(d['dataColors']), 5)

    @unittest.skipUnless(
        importlib.util.find_spec('xlsxwriter') and importlib.util.find_spec('openpyxl'),
        'optional Excel libraries not installed',
    )
    def test_excel(self):
        import openpyxl

        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'sales.xlsx'
            excel.build(SAMPLE, p)
            w = openpyxl.load_workbook(p, data_only=True)
            self.assertEqual(w['Summary']['B3'].value, 430)
            self.assertEqual(w['Summary']['B5'].value, 172)
            w.close()
            w = openpyxl.load_workbook(p)
            self.assertEqual(w['Summary']['B3'].value, '=SUM(SalesData[revenue])')
            w.close()
            self.assertRaises(ValueError, excel.build, SAMPLE, p)

    @unittest.skipUnless(
        importlib.util.find_spec('xlsxwriter') and importlib.util.find_spec('openpyxl'),
        'optional Excel libraries not installed',
    )
    def test_excel_formula_injection(self):
        import openpyxl

        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'input.csv'
            src.write_text(SAMPLE.read_text(encoding='utf-8').replace('O001', '=1+1'), encoding='utf-8')
            dest = Path(d) / 'out.xlsx'
            excel.build(src, dest)
            w = openpyxl.load_workbook(dest)
            self.assertEqual(w['Sales']['A2'].data_type, 's')
            self.assertEqual(w['Sales']['A2'].value, '=1+1')
            w.close()


if __name__ == '__main__':
    unittest.main()
