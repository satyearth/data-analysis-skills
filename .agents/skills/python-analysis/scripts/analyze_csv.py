"""Schema-independent stdlib statistical, grouped KPI, and correlation analyzer for local CSVs."""
import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from decimal import Decimal, DecimalException, InvalidOperation, localcontext
from pathlib import Path

MAX_ROWS = 200_000
MAX_FIELD_SIZE = 1_048_576
MAX_DECIMAL_DIGITS = 1000
MAX_DECIMAL_EXPONENT = 1000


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
    return _decimal_add(a, b.copy_negate())


def _decimal_div(a: Decimal, b: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = max(50, len(a.as_tuple().digits) + len(b.as_tuple().digits) + 10,
                       a.adjusted() - b.adjusted() + 20)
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
    cleaned = val.strip()
    if len(cleaned) > 4096:
        raise ValueError(f'Numeric input in column "{col}" exceeds length limit')
    try:
        d = Decimal(cleaned)
    except InvalidOperation as e:
        raise ValueError(f'Non-numeric value "{val}" in column "{col}"') from e
    if not d.is_finite():
        raise ValueError(f'Nonfinite value "{val}" in column "{col}"')
    if len(d.as_tuple().digits) > MAX_DECIMAL_DIGITS or abs(d.as_tuple().exponent) > MAX_DECIMAL_EXPONENT:
        raise ValueError(f'Numeric precision or exponent in column "{col}" exceeds supported limit')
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
    dx = [_decimal_sub(x, xs[0]) for x in xs]
    dy = [_decimal_sub(y, ys[0]) for y in ys]
    sx = max(x.copy_abs() for x in dx)
    sy = max(y.copy_abs() for y in dy)
    if sx == 0 or sy == 0:
        return None
    with localcontext() as ctx:
        ctx.prec = 50
        nx = [x / sx for x in dx]
        ny = [y / sy for y in dy]
        mx = sum(nx, Decimal(0)) / n
        my = sum(ny, Decimal(0)) / n
        centered_x = [x - mx for x in nx]
        centered_y = [y - my for y in ny]
        ssx = sum((x * x for x in centered_x), Decimal(0))
        ssy = sum((y * y for y in centered_y), Decimal(0))
        if ssx == 0 or ssy == 0:
            return None
        cov = sum((x * y for x, y in zip(centered_x, centered_y, strict=True)), Decimal(0))
        r = cov / (ssx * ssy).sqrt()
        return max(Decimal(-1), min(Decimal(1), r))


def grouped_kpi(path, *, group_by: str, metric: str, denominator: str | None = None, distinct_col: str | None = None) -> dict:
    """Compute grouped metrics; ratio is null if any numerator or denominator is missing."""
    headers, rows = _load_rows(Path(path))
    for col in [c for c in (group_by, metric, denominator, distinct_col) if c]:
        if col not in headers:
            raise ValueError(f'Column "{col}" not found')

    buckets = defaultdict(lambda: {'vals': [], 'denoms': [], 'distinct': set(), 'row_count': 0})
    raw_groups = {(row[group_by] or '').strip() for row in rows}
    if '' in raw_groups and '(blank)' in raw_groups:
        raise ValueError('Ambiguous group labels: empty group and literal (blank); rename the literal before analysis')
    for row in rows:
        g = (row[group_by] or '').strip() or '(blank)'
        data = buckets[g]
        data['row_count'] += 1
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
                if len(vals) == len(data['denoms']) == data['row_count'] and denom_sum != 0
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

    if group_a == group_b:
        raise ValueError('Comparison groups must be different')
    xa, xb = [], []
    for row in rows:
        g = (row[group_col] or '').strip()
        raw = (row[metric] or '').strip()
        if not raw or g not in (group_a, group_b):
            continue
        val = _to_decimal(raw, metric)
        (xa if g == group_a else xb).append(val)

    if len(xa) < 2 or len(xb) < 2:
        raise ValueError('Each group needs at least 2 numeric observations')

    na, nb = len(xa), len(xb)
    combined = xa + xb
    # Enough precision to retain the full decimal span plus guard digits.
    span = max(x.adjusted() for x in combined) - min(x.as_tuple().exponent for x in combined)
    with localcontext() as ctx:
        ctx.prec = max(50, span + 50)
        ma, mb = statistics.mean(xa), statistics.mean(xb)
        va, vb = statistics.variance(xa), statistics.variance(xb)
        mean_diff = _decimal_sub(ma, mb)
        se = (va / na + vb / nb).sqrt()
        welch_t = mean_diff / se if se else None
        pooled_sd = (((na - 1) * va + (nb - 1) * vb) / (na + nb - 2)).sqrt()
        cohens_d = mean_diff / pooled_sd if pooled_sd else None
        sd_a, sd_b = va.sqrt(), vb.sqrt()

    ranks = _ranks(combined)
    r1 = _decimal_sum(ranks[:na])
    u1 = _decimal_sub(r1, _decimal_div(Decimal(na * (na + 1)), Decimal(2)))
    u2 = _decimal_sub(Decimal(na * nb), u1)
    median_a, median_b = _decimal_median(xa), _decimal_median(xb)

    def report_number(value):
        return round(_finite_float(value, metric), 4) if value is not None else None

    return {
        'metric': metric,
        'group_a': {
            'name': group_a,
            'n': na,
            'mean': report_number(ma),
            'sd': report_number(sd_a),
            'median': report_number(median_a),
            'median_exact': str(median_a),
        },
        'group_b': {
            'name': group_b,
            'n': nb,
            'mean': report_number(mb),
            'sd': report_number(sd_b),
            'median': report_number(median_b),
            'median_exact': str(median_b),
        },
        'mean_diff_a_minus_b': report_number(mean_diff),
        'welch_t': report_number(welch_t),
        'cohens_d': report_number(cohens_d),
        'mann_whitney_u_min': report_number(min(u1, u2)),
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
        print(json.dumps(res, indent=2, allow_nan=False))
    except (OSError, ValueError, DecimalException, csv.Error) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
