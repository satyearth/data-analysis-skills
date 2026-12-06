"""Reproducible local performance and peak-memory benchmark for 10K, 100K, and 1M rows."""
import csv
import importlib.util
import json
import platform
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / '.agents' / 'skills'


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


profile_mod = _load('profile_bench', SKILLS / 'data-analysis' / 'scripts' / 'profile_csv.py')
summary_mod = _load('summary_bench', SKILLS / 'python-analysis' / 'scripts' / 'sales_summary.py')
reconcile_mod = _load('reconcile_bench', SKILLS / 'data-analysis' / 'scripts' / 'reconcile.py')


def _generate_csv(path: Path, n_rows: int) -> None:
    regions = ('North', 'South', 'East', 'West')
    products = ('A', 'B', 'C', 'D')
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['order_id', 'date', 'region', 'product', 'revenue', 'cost'])
        for i in range(n_rows):
            w.writerow([
                f'O{i:07d}',
                '2026-01-15',
                regions[i & 3],
                products[(i >> 2) & 3],
                '125.50',
                '75.30',
            ])


def _measure(fn):
    tracemalloc.start()
    t0 = time.perf_counter()
    res = fn()
    elapsed = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {'seconds': round(elapsed, 4), 'peak_mib': round(peak / (1024 * 1024), 2)}, res


def measure_token_footprint() -> dict:
    skills = {}
    total_skill_bytes = 0
    total_ref_bytes = 0
    for d in sorted(p for p in SKILLS.iterdir() if p.is_dir()):
        sk_text = (d / 'SKILL.md').read_text(encoding='utf-8')
        sk_bytes = len(sk_text.encode('utf-8'))
        ref_bytes = sum(len(r.read_text(encoding='utf-8').encode('utf-8')) for r in (d / 'references').glob('*.md'))
        total_skill_bytes += sk_bytes
        total_ref_bytes += ref_bytes
        skills[d.name] = {
            'skill_md_lines': len(sk_text.splitlines()),
            'skill_md_bytes': sk_bytes,
            'skill_md_est_tokens_chars_div_4': round(len(sk_text) / 4),
            'references_bytes': ref_bytes,
            'references_est_tokens_chars_div_4': round(ref_bytes / 4),
        }
    return {
        'skills': skills,
        'total_skill_md_bytes': total_skill_bytes,
        'total_references_bytes': total_ref_bytes,
        'progressive_disclosure_startup_ratio': round(total_skill_bytes / max(1, total_skill_bytes + total_ref_bytes), 3),
    }


def run_benchmarks():
    results = {
        'environment': {'python': sys.version.split()[0], 'platform': platform.platform()},
        'token_footprint': measure_token_footprint(),
        'workloads': {},
    }
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        for n in (10_000, 100_000, 1_000_000):
            csv_path = tmp / f'sales_{n}.csv'
            _generate_csv(csv_path, n)
            entry = {}
            prof_limit = min(n, profile_mod.MAX_LIMIT)
            entry['profile_deep'], prof_out = _measure(
                lambda p=csv_path, lim=prof_limit: profile_mod.profile(p, limit=lim, deep=True)
            )
            entry['profile_deep']['rows_profiled'] = prof_out['rows_profiled']
            entry['profile_deep']['truncated'] = prof_out['truncated']

            entry['sales_summary'], sum_out = _measure(lambda p=csv_path: summary_mod.summarize(p))
            entry['sales_summary']['rows'] = sum_out['rows']

            if n <= reconcile_mod.MAX_ROWS:
                entry['reconcile_csv_to_csv'], rec_out = _measure(
                    lambda p=csv_path: reconcile_mod.reconcile(p, p, sum_cols=('revenue', 'cost'), key_cols=('order_id',))
                )
                entry['reconcile_csv_to_csv']['passed'] = rec_out['passed']
            else:
                entry['reconcile_csv_to_csv'] = {
                    'skipped_by_guard': f'Exceeds MAX_ROWS ({reconcile_mod.MAX_ROWS:,}); use DuckDB/SQLite for >=1M rows'
                }
            results['workloads'][f'{n}_rows'] = entry
            csv_path.unlink(missing_ok=True)
    return results


if __name__ == '__main__':
    print(json.dumps(run_benchmarks(), indent=2))
