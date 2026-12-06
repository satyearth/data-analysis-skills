"""Reproducible local performance and peak-memory benchmark for 10K, 100K, and 1M rows."""
import csv
import importlib.util
import json
import os
import platform
import subprocess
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


def _measure_wall_and_mem(fn, *, measure_tracemalloc: bool):
    if measure_tracemalloc:
        tracemalloc.start()
        t0 = time.perf_counter()
        res = fn()
        elapsed = time.perf_counter() - t0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        return {'seconds': round(elapsed, 4), 'peak_python_mib': round(peak / (1024 * 1024), 2)}, res

    t0 = time.perf_counter()
    res = fn()
    elapsed = time.perf_counter() - t0
    return {'seconds': round(elapsed, 4)}, res


def _measure_subprocess_rss_mib(script_path: Path, args: list[str]) -> dict:
    """Measure real CLI wall-clock seconds and actual worker OS peak RSS in a clean subprocess."""
    if os.name == 'nt':
        code = (
            "import ctypes, ctypes.wintypes as w, json, runpy, sys, time\n"
            "class PMC(ctypes.Structure):\n"
            "    _fields_=[('cb',w.DWORD),('PageFaultCount',w.DWORD),('PeakWorkingSetSize',ctypes.c_size_t),"
            "('WorkingSetSize',ctypes.c_size_t),('QuotaPeakPagedPoolUsage',ctypes.c_size_t),"
            "('QuotaPagedPoolUsage',ctypes.c_size_t),('QuotaPeakNonPagedPoolUsage',ctypes.c_size_t),"
            "('QuotaNonPagedPoolUsage',ctypes.c_size_t),('PagefileUsage',ctypes.c_size_t),('PeakPagefileUsage',ctypes.c_size_t)]\n"
            "k32=ctypes.windll.kernel32\n"
            "k32.GetCurrentProcess.restype=w.HANDLE\n"
            "k32.K32GetProcessMemoryInfo.argtypes=[w.HANDLE,ctypes.POINTER(PMC),w.DWORD]\n"
            "k32.K32GetProcessMemoryInfo.restype=w.BOOL\n"
            "script=sys.argv[1]; sys.argv=[script]+sys.argv[2:]\n"
            "t0=time.perf_counter()\n"
            "try:\n"
            "    runpy.run_path(script, run_name='__main__')\n"
            "    rc=0\n"
            "except SystemExit as e:\n"
            "    rc=int(e.code) if isinstance(e.code, int) else (1 if e.code else 0)\n"
            "dt=time.perf_counter()-t0\n"
            "pmc=PMC(); pmc.cb=ctypes.sizeof(PMC)\n"
            "k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(),ctypes.byref(pmc),pmc.cb)\n"
            "sys.stderr.write(json.dumps({'rc':rc,'seconds':round(dt,4),'peak_rss_mib':round(pmc.PeakWorkingSetSize/(1024*1024),2)})+'\\n')\n"
        )
    else:
        code = (
            "import json, resource, runpy, sys, time\n"
            "script=sys.argv[1]; sys.argv=[script]+sys.argv[2:]\n"
            "t0=time.perf_counter()\n"
            "try:\n"
            "    runpy.run_path(script, run_name='__main__')\n"
            "    rc=0\n"
            "except SystemExit as e:\n"
            "    rc=int(e.code) if isinstance(e.code, int) else (1 if e.code else 0)\n"
            "dt=time.perf_counter()-t0\n"
            "rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss\n"
            "mib=(rss/(1024*1024)) if sys.platform=='darwin' else (rss/1024)\n"
            "sys.stderr.write(json.dumps({'rc':rc,'seconds':round(dt,4),'peak_rss_mib':round(mib,2)})+'\\n')\n"
        )
    proc = subprocess.run([sys.executable, '-c', code, str(script_path), *args], capture_output=True, text=True, check=True)
    return json.loads(proc.stderr.strip().splitlines()[-1])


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
    prof_cli = SKILLS / 'data-analysis' / 'scripts' / 'profile_csv.py'
    sum_cli = SKILLS / 'python-analysis' / 'scripts' / 'sales_summary.py'
    rec_cli = SKILLS / 'data-analysis' / 'scripts' / 'reconcile.py'

    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        for n in (10_000, 100_000, 1_000_000):
            csv_path = tmp / f'sales_{n}.csv'
            _generate_csv(csv_path, n)
            entry = {}

            entry['profile_deep_full'] = _measure_subprocess_rss_mib(prof_cli, [str(csv_path), '--deep', '--full'])
            entry['sales_summary'] = _measure_subprocess_rss_mib(sum_cli, [str(csv_path)])
            entry['reconcile_csv_to_csv'] = _measure_subprocess_rss_mib(
                rec_cli, [str(csv_path), str(csv_path), '--sum-cols', 'revenue,cost', '--key-cols', 'order_id']
            )
            results['workloads'][f'{n}_rows'] = entry
            csv_path.unlink(missing_ok=True)
    return results


if __name__ == '__main__':
    print(json.dumps(run_benchmarks(), indent=2))
