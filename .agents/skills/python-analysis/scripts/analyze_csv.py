"""Schema-independent stdlib statistical, grouped KPI, and correlation analyzer for local CSVs."""
import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

MAX_ROWS = 200_000
MAX_FIELD_SIZE = 1_048_576


def _decimal_add(a: Decimal, b: Decimal) -> Decimal:
    """Add two finite Decimals without the default 28-digit context rounding."""
    min_exp = min(a.as_tuple().exponent, b.as_tuple().exponent)
    max_adjusted = max(a.adjusted(), b.adjusted())
    with localcontext() as ctx:
        ctx.prec = max(28, max_adjusted - min_exp + 3)
        return a + b


def _decimal_sum(values) -> Decimal:
    total = Decimal(0)
    for value in values:
        total = _decimal_add(total, value)
    return total


def _decimal_sub(a: Decimal, b: Decimal) -> Decimal:
    return _decimal_add(a, -b)


def _decimal_mul(a: Decimal, b: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = max(28, len(a.as_tuple().digits) + len(b.as_tuple().digits) + 2)
        return a * b


def _decimal_div(a: Decimal, b: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 50
        return a / b


def _decimal_quantize(value: Decimal, quantum: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = max(28, value.adjusted() - quantum.as_tuple().exponent + 3)
        return value.quantize(quantum)


def _decimal_median(vals: list[Decimal]) -> Decimal:
    ordered = sorted(vals)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return _decimal_div(_decimal_add(ordered[mid - 1], ordered[mid]), Decimal(2))


def _finite_float(value: Decimal, col: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f'Value in column "{col}" exceeds the supported floating-point range')
    return result


def _load_rows(path: Path, encoding='utf-8-sig', delimiter=','):
    resolved = Path(path).resolve(strict=True)
    if not resolved.is_file():
        raise ValueError('CSV path must be a regular file')
    delim = '\t' if delimiter in ('\\t', 'tab') else delimiter
    prev = csv.field_size_limit()
    csv.field_size_limit(MAX_FIELD_SIZE)
    try:
        with resolved.open(encoding=encoding, newline='') as f:
            reader = csv.DictReader(f, delimiter=delim, strict=True)
            if not reader.fieldnames or any(not h.strip() for h in reader.fieldnames):
                raise ValueError('Missing or duplicate CSV headers')
            if len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError('Missing or duplicate CSV headers')
            rows = []
            for row in reader:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError(f'Invalid column count near line {reader.line_num}')
                rows.append(row)
                if len(rows) > MAX_ROWS:
                    raise ValueError(f'Input exceeds {MAX_ROWS:,} row limit')
            return list(reader.fieldnames), rows
    finally:
        csv.field_size_limit(prev)


def _to_decimal(val: str, col: str) -> Decimal:
    try:
        d = Decimal(val.strip())
    except InvalidOperation as e:
        raise ValueError(f'Non-numeric value "{val}" in column "{col}"') from e
    if not d.is_finite():
        raise ValueError(f'Nonfinite value "{val}" in column "{col}"')
    return d


def _ranks(vals: list[Decimal]) -> list[Decimal]:
    indexed = sorted(enumerate(vals), key=lambda x: x[1])
    ranks = [Decimal(0)] * len(vals)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = _decimal_div(Decimal(i + j), Decimal(2)) + Decimal(1)
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def _pearson(xs: list[Decimal], ys: list[Decimal]) -> Decimal | None:
    n = len(xs)
    if n < 2:
        return None
    sx = max(abs(x) for x in xs)
    sy = max(abs(y) for y in ys)
    if sx == 0 or sy == 0:
        return None
    nx = [_decimal_div(x, sx) for x in xs]
    ny = [_decimal_div(y, sy) for y in ys]
    mx = _decimal_div(_decimal_sum(nx), Decimal(n))
    my = _decimal_div(_decimal_sum(ny), Decimal(n))
    dx = [_decimal_sub(x, mx) for x in nx]
    dy = [_decimal_sub(y, my) for y in ny]
    ssx = _decimal_sum(_decimal_mul(x, x) for x in dx)
    ssy = _decimal_sum(_decimal_mul(y, y) for y in dy)
    if ssx == 0 or ssy == 0:
        return None
    cov = _decimal_sum(_decimal_mul(x, y) for x, y in zip(dx, dy, strict=True))
    with localcontext() as ctx:
        ctx.prec = 50
        return cov / (ssx * ssy).sqrt()


def grouped_kpi(path, *, group_by: str, metric: str, denominator: str | None = None, distinct_col: str | None = None) -> dict:
    """Compute Decimal sum, count, mean, median, and zero-safe ratio by group."""
    headers, rows = _load_rows(Path(path))
    for col in [c for c in (group_by, metric, denominator, distinct_col) if c]:
        if col not in headers:
            raise ValueError(f'Column "{col}" not found')

    buckets = defaultdict(lambda: {'vals': [], 'denoms': [], 'distinct': set()})
    for row in rows:
        g = (row[group_by] or '').strip() or '(blank)'
        data = buckets[g]
        raw_m = (row[metric] or '').strip()
        if raw_m:
            data['vals'].append(_to_decimal(raw_m, metric))
        if denominator:
            raw_d = (row[denominator] or '').strip()
            if raw_d:
                data['denoms'].append(_to_decimal(raw_d, denominator))
        if distinct_col:
            raw_k = (row[distinct_col] or '').strip()
            if raw_k:
                data['distinct'].add(raw_k)

    out = {}
    for g, data in sorted(buckets.items()):
        vals = data['vals']
        total = _decimal_sum(vals)
        entry = {
            'count': len(vals),
            'sum': str(total),
            'mean': str(_decimal_quantize(_decimal_div(total, Decimal(len(vals))), Decimal('0.0001'))) if vals else None,
            'median': str(_decimal_median(vals)) if vals else None,
        }
        if denominator:
            denom_sum = _decimal_sum(data['denoms'])
            entry['denominator_sum'] = str(denom_sum)
            entry['ratio'] = (
                str(_decimal_quantize(_decimal_div(total, denom_sum), Decimal('0.000001')))
                if vals and denom_sum != 0
                else None
            )
        if distinct_col:
            entry['distinct_count'] = len(data['distinct'])
        out[g] = entry
    return {'group_by': group_by, 'metric': metric, 'denominator': denominator, 'groups': out}


def compare_groups(path, *, group_col: str, group_a: str, group_b: str, metric: str) -> dict:
    """Compare two independent groups using Welch's t-statistic, Cohen's d, and Mann-Whitney U."""
    headers, rows = _load_rows(Path(path))
    for col in (group_col, metric):
        if col not in headers:
            raise ValueError(f'Column "{col}" not found')

    xa, xb, xa_dec, xb_dec = [], [], [], []
    for row in rows:
        g = (row[group_col] or '').strip()
        raw = (row[metric] or '').strip()
        if not raw:
            continue
        val_dec = _to_decimal(raw, metric)
        val = _finite_float(val_dec, metric)
        if g == group_a:
            xa.append(val)
            xa_dec.append(val_dec)
        elif g == group_b:
            xb.append(val)
            xb_dec.append(val_dec)

    if len(xa) < 2 or len(xb) < 2:
        raise ValueError('Each group needs at least 2 numeric observations')

    ma, mb = statistics.mean(xa), statistics.mean(xb)
    va, vb = statistics.variance(xa), statistics.variance(xb)
    na, nb = len(xa), len(xb)
    se = math.sqrt((va / na) + (vb / nb))
    welch_t = (ma - mb) / se if se > 0 else None
    pooled_sd = math.sqrt(((na - 1) * va + (nb - 1) * vb) / (na + nb - 2))
    cohens_d = (ma - mb) / pooled_sd if pooled_sd > 0 else None

    combined = xa + xb
    ranks = _ranks(combined)
    r1 = _decimal_sum(ranks[:na])
    u1 = _decimal_sub(r1, _decimal_div(Decimal(na * (na + 1)), Decimal(2)))
    u2 = _decimal_sub(Decimal(na * nb), u1)

    return {
        'metric': metric,
        'group_a': {
            'name': group_a,
            'n': na,
            'mean': round(ma, 4),
            'sd': round(math.sqrt(va), 4),
            'median': round(statistics.median(xa), 4),
            'median_exact': str(_decimal_median(xa_dec)),
        },
        'group_b': {
            'name': group_b,
            'n': nb,
            'mean': round(mb, 4),
            'sd': round(math.sqrt(vb), 4),
            'median': round(statistics.median(xb), 4),
            'median_exact': str(_decimal_median(xb_dec)),
        },
        'mean_diff_a_minus_b': round(ma - mb, 4),
        'welch_t': round(welch_t, 4) if welch_t is not None else None,
        'cohens_d': round(cohens_d, 4) if cohens_d is not None else None,
        'mann_whitney_u_min': round(float(min(u1, u2)), 4),
    }


def correlate(path, *, col_x: str, col_y: str) -> dict:
    """Compute Pearson r and Spearman rho across paired non-blank numeric rows."""
    headers, rows = _load_rows(Path(path))
    for col in (col_x, col_y):
        if col not in headers:
            raise ValueError(f'Column "{col}" not found')
    xs, ys = [], []
    for row in rows:
        rx, ry = (row[col_x] or '').strip(), (row[col_y] or '').strip()
        if rx and ry:
            xs.append(_to_decimal(rx, col_x))
            ys.append(_to_decimal(ry, col_y))
    if len(xs) < 2:
        raise ValueError('At least 2 paired numeric rows required')
    r = _pearson(xs, ys)
    rho = _pearson(_ranks(xs), _ranks(ys))
    return {
        'n_pairs': len(xs),
        'col_x': col_x,
        'col_y': col_y,
        'pearson_r': round(float(r), 6) if r is not None else None,
        'spearman_rho': round(float(rho), 6) if rho is not None else None,
    }


def main():
    p = argparse.ArgumentParser(description='Schema-independent local CSV KPI, comparison, and correlation analyzer.')
    sub = p.add_subparsers(dest='cmd', required=True)

    pk = sub.add_parser('kpi', help='Grouped sums, means, medians, distinct counts, and zero-safe ratios')
    pk.add_argument('csv', type=Path)
    pk.add_argument('--group-by', required=True)
    pk.add_argument('--metric', required=True)
    pk.add_argument('--denominator', default=None)
    pk.add_argument('--distinct-col', default=None)

    pc = sub.add_parser('compare', help='Compare two groups (Welch t, Cohen d, Mann-Whitney U)')
    pc.add_argument('csv', type=Path)
    pc.add_argument('--group-col', required=True)
    pc.add_argument('--group-a', required=True)
    pc.add_argument('--group-b', required=True)
    pc.add_argument('--metric', required=True)

    pr = sub.add_parser('corr', help='Pearson and Spearman correlations between two columns')
    pr.add_argument('csv', type=Path)
    pr.add_argument('--x', required=True)
    pr.add_argument('--y', required=True)

    a = p.parse_args()
    try:
        if a.cmd == 'kpi':
            res = grouped_kpi(a.csv, group_by=a.group_by, metric=a.metric, denominator=a.denominator, distinct_col=a.distinct_col)
        elif a.cmd == 'compare':
            res = compare_groups(a.csv, group_col=a.group_col, group_a=a.group_a, group_b=a.group_b, metric=a.metric)
        else:
            res = correlate(a.csv, col_x=a.x, col_y=a.y)
        print(json.dumps(res, indent=2))
    except (OSError, ValueError, csv.Error) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
