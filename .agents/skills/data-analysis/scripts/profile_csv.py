"""Bounded local CSV profiler returning schema, quality, and optional deep statistics."""
import argparse
import csv
import hashlib
import json
import re
from array import array
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

MAX_LIMIT = 100_000
MAX_CELLS = 2_000_000
MAX_FIELD_SIZE = 1_048_576
MAX_DISTINCT_TRACKED = 50_000
MAX_NUMERIC_SAMPLE = 50_000
AUTO_ENCODINGS = ('utf-8-sig', 'cp1252', 'latin-1')
SNIFF_DELIMITERS = ',;\t|'
SENTINELS = frozenset({'na', 'n/a', 'null', 'none', 'nan', '#n/a', 'tbd', 'unknown', '-', '--', '-999', '-9999'})
BOOL_VALUES = frozenset({'true', 'false'})
INT_RE = re.compile(r'^[+-]?\d+$')
DEC_RE = re.compile(r'^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$')
DATE_ISO_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
LEADING_ZERO_RE = re.compile(r'^0\d+$')


def _digest(value: str) -> bytes:
    return hashlib.blake2b(value.encode('utf-8', errors='surrogatepass'), digest_size=16).digest()


def _detect_encoding(path: Path) -> str:
    for enc in AUTO_ENCODINGS:
        try:
            with path.open(encoding=enc, newline='') as f:
                f.read(65_536)
        except UnicodeDecodeError:
            continue
        return enc
    raise ValueError('Unable to decode CSV using utf-8-sig, cp1252, or latin-1')


def _detect_delimiter(path: Path, encoding: str) -> str:
    with path.open(encoding=encoding, newline='') as f:
        sample = f.read(16_384)
    if not sample.strip():
        return ','
    try:
        return csv.Sniffer().sniff(sample, delimiters=SNIFF_DELIMITERS).delimiter
    except csv.Error:
        return ','


def _percentile(sorted_vals, pct: float) -> float:
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    pos = (n - 1) * pct
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac


def _classify_value(val: str):
    """Classify a stripped non-blank, non-sentinel token without leaking raw values."""
    low = val.lower()
    if low in BOOL_VALUES:
        return 'boolean', None, None
    if INT_RE.match(val):
        try:
            return 'integer', Decimal(val), None
        except InvalidOperation:
            return 'string', None, None
    if DEC_RE.match(val):
        try:
            d = Decimal(val)
            if d.is_finite():
                return 'decimal', d, None
        except InvalidOperation:
            pass
        return 'string', None, None
    if DATE_ISO_RE.match(val):
        try:
            date.fromisoformat(val)
        except ValueError:
            return 'string', None, None
        return 'date_iso', None, val
    return 'string', None, None


def _infer_column_type(type_counts: Counter) -> str:
    if not type_counts:
        return 'empty'
    kinds = set(type_counts)
    if kinds == {'integer', 'decimal'}:
        return 'decimal'
    if len(kinds) == 1:
        return next(iter(kinds))
    return 'mixed'


def profile(path, limit=10000, encoding='utf-8-sig', delimiter=',', deep=False):
    """Profile up to `limit` rows of a CSV file without returning raw cell values."""
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f'limit must be between 1 and {MAX_LIMIT}')
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError('CSV path must be a regular file')

    resolved_encoding = _detect_encoding(path) if encoding == 'auto' else encoding
    if delimiter in ('\\t', 'tab'):
        resolved_delimiter = '\t'
    elif delimiter == 'auto':
        resolved_delimiter = _detect_delimiter(path, resolved_encoding)
    else:
        resolved_delimiter = delimiter
    if len(resolved_delimiter) != 1:
        raise ValueError('Delimiter must be a single character, "tab", or "auto"')

    prev_limit = csv.field_size_limit()
    csv.field_size_limit(MAX_FIELD_SIZE)
    try:
        with path.open(encoding=resolved_encoding, newline='') as f:
            reader = csv.reader(f, delimiter=resolved_delimiter, strict=True)
            headers = next(reader, None)
            if not headers or any(not h.strip() for h in headers) or len(set(headers)) != len(headers):
                raise ValueError('Missing, empty or duplicate headers')
            n_cols = len(headers)
            missing = Counter()
            distinct = [set() for _ in range(n_cols)]
            distinct_capped = [False for _ in range(n_cols)]
            seen = set()
            duplicates = 0
            count = 0
            truncated = False
            max_rows_by_cells = max(1, MAX_CELLS // n_cols)
            effective_limit = min(limit, max_rows_by_cells)

            if deep:
                sentinels = [0] * n_cols
                leading_zeros = [0] * n_cols
                type_counts = [Counter() for _ in range(n_cols)]
                num_samples = [array('d') for _ in range(n_cols)]
                num_stats = [None] * n_cols  # [count, sum_dec, min_dec, max_dec, zeros, negatives]
                date_bounds = [None] * n_cols  # [min_iso, max_iso]

            for row in reader:
                if count >= effective_limit:
                    truncated = True
                    break
                if len(row) != n_cols:
                    raise ValueError(f'Invalid row width near line {reader.line_num}')
                count += 1
                row_hash = _digest('\x1f'.join(row))
                if row_hash in seen:
                    duplicates += 1
                else:
                    seen.add(row_hash)

                for i, value in enumerate(row):
                    stripped = value.strip()
                    if not stripped:
                        missing[headers[i]] += 1
                        continue
                    if not distinct_capped[i]:
                        if len(distinct[i]) >= MAX_DISTINCT_TRACKED:
                            distinct_capped[i] = True
                        else:
                            distinct[i].add(_digest(value))
                    if not deep:
                        continue
                    if stripped.lower() in SENTINELS:
                        sentinels[i] += 1
                        continue
                    if LEADING_ZERO_RE.match(stripped):
                        leading_zeros[i] += 1
                    kind, num_val, iso_val = _classify_value(stripped)
                    type_counts[i][kind] += 1
                    if num_val is not None:
                        st = num_stats[i]
                        if st is None:
                            num_stats[i] = [1, num_val, num_val, num_val, int(num_val == 0), int(num_val < 0)]
                        else:
                            st[0] += 1
                            st[1] += num_val
                            if num_val < st[2]:
                                st[2] = num_val
                            if num_val > st[3]:
                                st[3] = num_val
                            if num_val == 0:
                                st[4] += 1
                            elif num_val < 0:
                                st[5] += 1
                        if len(num_samples[i]) < MAX_NUMERIC_SAMPLE:
                            num_samples[i].append(float(num_val))
                    elif iso_val is not None:
                        db = date_bounds[i]
                        if db is None:
                            date_bounds[i] = [iso_val, iso_val]
                        else:
                            if iso_val < db[0]:
                                db[0] = iso_val
                            if iso_val > db[1]:
                                db[1] = iso_val

            columns = []
            for i, h in enumerate(headers):
                col = {'name': h, 'blank': missing[h], 'distinct_nonblank': len(distinct[i])}
                if distinct_capped[i]:
                    col['distinct_capped'] = True
                if deep:
                    inferred = _infer_column_type(type_counts[i])
                    col['inferred_type'] = inferred
                    col['sentinel_count'] = sentinels[i]
                    col['leading_zero_ids'] = leading_zeros[i]
                    col['candidate_unique_key'] = (
                        count > 0
                        and missing[h] == 0
                        and sentinels[i] == 0
                        and not distinct_capped[i]
                        and len(distinct[i]) == count
                    )
                    if len(type_counts[i]) > 1:
                        col['type_breakdown'] = dict(sorted(type_counts[i].items()))
                    if inferred in ('integer', 'decimal') and num_stats[i] is not None:
                        n_num, sum_d, min_d, max_d, zeros, negatives = num_stats[i]
                        s_vals = sorted(num_samples[i])
                        q1 = _percentile(s_vals, 0.25)
                        med = _percentile(s_vals, 0.50)
                        q3 = _percentile(s_vals, 0.75)
                        iqr = q3 - q1
                        lo_fence = q1 - 1.5 * iqr
                        hi_fence = q3 + 1.5 * iqr
                        outliers = sum(1 for v in s_vals if v < lo_fence or v > hi_fence)
                        col['numeric'] = {
                            'count': n_num,
                            'min': str(min_d),
                            'max': str(max_d),
                            'mean': str((sum_d / n_num).quantize(Decimal('0.0001'))),
                            'median': round(med, 4),
                            'q1': round(q1, 4),
                            'q3': round(q3, 4),
                            'iqr': round(iqr, 4),
                            'zeros': zeros,
                            'negatives': negatives,
                            'tukey_outlier_count': outliers,
                        }
                    elif inferred == 'date_iso' and date_bounds[i] is not None:
                        col['date_range'] = {'min': date_bounds[i][0], 'max': date_bounds[i][1]}
                columns.append(col)

            return {
                'rows_profiled': count,
                'truncated': truncated,
                'duplicate_rows_in_sample': duplicates,
                'columns': columns,
            }
    finally:
        csv.field_size_limit(prev_limit)


def main():
    p = argparse.ArgumentParser(description='Local bounded CSV profile; no raw values returned.')
    p.add_argument('csv', type=Path)
    p.add_argument('--limit', type=int, default=10000, help=f'Max rows to profile (1..{MAX_LIMIT})')
    p.add_argument('--encoding', default='utf-8-sig', help='File encoding or "auto"')
    p.add_argument('--delimiter', default=',', help='Single delimiter char, "tab", or "auto"')
    p.add_argument('--deep', action='store_true', help='Include type inference, sentinels, ID warnings, and quantiles')
    a = p.parse_args()
    try:
        print(json.dumps(profile(a.csv, a.limit, a.encoding, a.delimiter, deep=a.deep), indent=2))
    except (ValueError, OSError, UnicodeDecodeError, csv.Error) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
