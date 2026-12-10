"""Bounded local CSV profiler with streaming/disk-backed distinct tracking up to full 1M+ rows."""
import argparse
import csv
import hashlib
import json
import random
import re
import sqlite3
import tempfile
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

MAX_LIMIT = 1_000_000
MAX_FULL_ROWS = 2_000_000
MAX_CELLS = 20_000_000
MAX_FIELD_SIZE = 1_048_576
MAX_DECIMAL_DIGITS = 1000
MAX_DECIMAL_EXPONENT = 1000
IN_MEM_ROW_CAP = 50_000
IN_MEM_COL_CAP = 10_000
MAX_CACHE_PER_COL = 4_096
MAX_NUMERIC_SAMPLE = 50_000
SPILL_BATCH_SIZE = 50_000
AUTO_ENCODINGS = ('utf-8-sig', 'cp1252', 'latin-1')
SNIFF_DELIMITERS = ',;\t|'
SENTINELS = frozenset({'na', 'n/a', 'null', 'none', 'nan', '#n/a', 'tbd', 'unknown', '-', '--', '-999', '-9999'})
BOOL_VALUES = frozenset({'true', 'false'})
INT_RE = re.compile(r'^[+-]?\d+$')
DEC_RE = re.compile(r'^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$')
DATE_ISO_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
LEADING_ZERO_RE = re.compile(r'^0\d+$')


def _digest8(value: str) -> bytes:
    return hashlib.blake2b(value.encode('utf-8', errors='surrogatepass'), digest_size=12).digest()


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


def _decimal_add(a: Decimal, b: Decimal) -> Decimal:
    min_exp = min(a.as_tuple().exponent, b.as_tuple().exponent)
    max_adjusted = max(a.adjusted(), b.adjusted())
    with localcontext() as ctx:
        ctx.prec = max(28, max_adjusted - min_exp + 3)
        return a + b


def _decimal_sub(a: Decimal, b: Decimal) -> Decimal:
    return _decimal_add(a, b.copy_negate())


def _decimal_mul(a: Decimal, b: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = max(28, len(a.as_tuple().digits) + len(b.as_tuple().digits) + 2)
        return a * b


def _decimal_div(a: Decimal, b: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = max(50, len(a.as_tuple().digits) + len(b.as_tuple().digits) + 10,
                       a.adjusted() - b.adjusted() + 20)
        return a / b


def _decimal_quantize(value: Decimal, quantum: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = max(28, value.adjusted() - quantum.as_tuple().exponent + 3)
        return value.quantize(quantum)


def _percentile(sorted_vals, pct: Decimal) -> Decimal:
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    pos = _decimal_mul(Decimal(n - 1), pct)
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    frac = _decimal_sub(pos, Decimal(lo))
    return _decimal_add(sorted_vals[lo], _decimal_mul(_decimal_sub(sorted_vals[hi], sorted_vals[lo]), frac))


def _bounded_decimal(val: str) -> Decimal:
    if len(val) > 4096:
        raise ValueError('Numeric input exceeds supported length for deep profiling')
    d = Decimal(val)
    if (not d.is_finite() or len(d.as_tuple().digits) > MAX_DECIMAL_DIGITS
            or abs(d.as_tuple().exponent) > MAX_DECIMAL_EXPONENT):
        raise ValueError('Numeric precision or exponent exceeds supported limit for deep profiling')
    return d


def _classify_value(val: str):
    """Classify a stripped non-blank, non-sentinel token without leaking raw values."""
    low = val.lower()
    if low in BOOL_VALUES:
        return 'boolean', None, None
    if INT_RE.match(val):
        try:
            return 'integer', _bounded_decimal(val), None
        except InvalidOperation:
            return 'string', None, None
    if DEC_RE.match(val):
        try:
            d = _bounded_decimal(val)
            if d.is_finite():
                return 'decimal', d, None
        except InvalidOperation:
            return 'string', None, None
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


class _DistinctTracker:
    """Tracks exact row duplicates and column distinct counts, spilling only high-cardinality sets to SQLite."""

    def __init__(self, n_cols: int):
        self.n_cols = n_cols
        self.row_hashes: set[bytes] = set()
        self.row_spilled = False
        self.col_hashes: list[set[bytes]] = [set() for _ in range(n_cols)]
        self.col_spilled: list[bool] = [False] * n_cols
        self.tmp_dir = None
        self.db: sqlite3.Connection | None = None
        self.batch: list[tuple[int, bytes]] = []
        self.duplicates = 0
        self.total_rows = 0

    def _ensure_db(self):
        if self.db is None:
            self.tmp_dir = tempfile.TemporaryDirectory(prefix='profile_spill_')
            db_path = Path(self.tmp_dir.name) / 'hashes.db'
            self.db = sqlite3.connect(db_path)
            self.db.execute('PRAGMA journal_mode=OFF')
            self.db.execute('PRAGMA synchronous=OFF')
            self.db.execute('PRAGMA temp_store=FILE')
            self.db.execute('PRAGMA cache_size=-16384')
            self.db.execute('CREATE TABLE hashes(col_idx INT NOT NULL, h BLOB NOT NULL)')

    def _spill_rows(self):
        self._ensure_db()
        self.batch.extend((-1, h) for h in self.row_hashes)
        self.row_hashes.clear()
        self.row_spilled = True

    def _spill_col(self, ci: int):
        self._ensure_db()
        self.batch.extend((ci, h) for h in self.col_hashes[ci])
        self.col_hashes[ci].clear()
        self.col_spilled[ci] = True

    def add_row(self, row_hash: bytes, col_hash_pairs: list[tuple[int, bytes]]) -> None:
        self.total_rows += 1
        if not self.row_spilled:
            if len(self.row_hashes) >= IN_MEM_ROW_CAP:
                self._spill_rows()
                self.batch.append((-1, row_hash))
            elif row_hash in self.row_hashes:
                self.duplicates += 1
            else:
                self.row_hashes.add(row_hash)
        else:
            self.batch.append((-1, row_hash))

        for ci, ch in col_hash_pairs:
            if not self.col_spilled[ci]:
                cs = self.col_hashes[ci]
                if len(cs) >= IN_MEM_COL_CAP:
                    self._spill_col(ci)
                    self.batch.append((ci, ch))
                else:
                    cs.add(ch)
            else:
                self.batch.append((ci, ch))

        if len(self.batch) >= SPILL_BATCH_SIZE:
            self._flush_batch()

    def _flush_batch(self):
        if self.db is not None and self.batch:
            with self.db:
                self.db.executemany('INSERT INTO hashes(col_idx, h) VALUES (?, ?)', self.batch)
            self.batch.clear()

    def counts(self) -> tuple[int, list[int]]:
        by_col: dict[int, int] = {}
        if self.db is not None:
            self._flush_batch()
            cur = self.db.execute('SELECT col_idx, COUNT(DISTINCT h) FROM hashes GROUP BY col_idx')
            by_col = dict(cur.fetchall())

        duplicates = max(0, self.total_rows - by_col.get(-1, 0)) if self.row_spilled else self.duplicates
        col_counts = [
            by_col.get(i, 0) if self.col_spilled[i] else len(self.col_hashes[i])
            for i in range(self.n_cols)
        ]
        return duplicates, col_counts

    def close(self):
        if self.db is not None:
            try:
                self.db.close()
            finally:
                self.db = None
        if self.tmp_dir is not None:
            self.tmp_dir.cleanup()
            self.tmp_dir = None


def profile(path, limit=10000, encoding='utf-8-sig', delimiter=',', deep=False, full=False):
    """Profile CSV rows (bounded sample by default, or full dataset with `full=True`)."""
    if full:
        effective_req = MAX_FULL_ROWS
    else:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_LIMIT:
            raise ValueError(f'limit must be between 1 and {MAX_LIMIT}')
        effective_req = limit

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
    tracker = None
    try:
        with path.open(encoding=resolved_encoding, newline='') as f:
            reader = csv.reader(f, delimiter=resolved_delimiter, strict=True)
            headers = next(reader, None)
            if not headers or any(not h.strip() for h in headers):
                raise ValueError('Missing, empty or duplicate headers')
            normalized = [h.strip() for h in headers]
            if len(set(normalized)) != len(normalized):
                raise ValueError('Missing, empty or duplicate headers')
            headers = normalized
            n_cols = len(headers)
            if n_cols > MAX_CELLS:
                raise ValueError('CSV column count exceeds profiling cell budget')
            missing = Counter()
            tracker = _DistinctTracker(n_cols)
            count = 0
            truncated = False
            max_rows_by_cells = max(1, MAX_CELLS // n_cols)
            effective_limit = min(effective_req, max_rows_by_cells)
            hash_caches: list[dict[str, bytes]] = [{} for _ in range(n_cols)]

            if deep:
                sentinels = [0] * n_cols
                leading_zeros = [0] * n_cols
                type_counts = [Counter() for _ in range(n_cols)]
                num_samples = [[] for _ in range(n_cols)]
                num_stats = [None] * n_cols
                date_bounds = [None] * n_cols
                class_caches: list[dict[str, tuple]] = [{} for _ in range(n_cols)]
                rng = random.Random(0)

            for row in reader:
                if count >= effective_limit:
                    truncated = True
                    break
                if len(row) != n_cols:
                    raise ValueError(f'Invalid row width near line {reader.line_num}')
                count += 1
                row_hash = _digest8(json.dumps(row, ensure_ascii=True, separators=(',', ':')))
                col_hash_pairs = []

                for i, value in enumerate(row):
                    stripped = value.strip()
                    if not stripped:
                        missing[headers[i]] += 1
                        continue
                    hc = hash_caches[i]
                    vh = hc.get(value)
                    if vh is None:
                        vh = _digest8(value)
                        if len(hc) < MAX_CACHE_PER_COL:
                            hc[value] = vh
                    col_hash_pairs.append((i, vh))

                    if not deep:
                        continue

                    cc = class_caches[i]
                    cached = cc.get(stripped)
                    if cached is None:
                        is_sent = stripped.lower() in SENTINELS
                        is_lz = bool(LEADING_ZERO_RE.match(stripped)) if not is_sent else False
                        kind, num_val, iso_val = ('sentinel', None, None) if is_sent else _classify_value(stripped)
                        cached = (is_sent, is_lz, kind, num_val, iso_val)
                        if len(cc) < MAX_CACHE_PER_COL:
                            cc[stripped] = cached
                    is_sent, is_lz, kind, num_val, iso_val = cached

                    if is_sent:
                        sentinels[i] += 1
                        continue
                    if is_lz:
                        leading_zeros[i] += 1
                    type_counts[i][kind] += 1
                    if num_val is not None:
                        st = num_stats[i]
                        if st is None:
                            num_stats[i] = [1, num_val, num_val, num_val, int(num_val == 0), int(num_val < 0)]
                            n_seen = 1
                        else:
                            st[0] += 1
                            st[1] = _decimal_add(st[1], num_val)
                            st[2] = min(st[2], num_val)
                            st[3] = max(st[3], num_val)
                            if num_val == 0:
                                st[4] += 1
                            elif num_val < 0:
                                st[5] += 1
                            n_seen = st[0]
                        samp = num_samples[i]
                        if len(samp) < MAX_NUMERIC_SAMPLE:
                            samp.append(num_val)
                        else:
                            j = rng.randrange(n_seen)
                            if j < MAX_NUMERIC_SAMPLE:
                                samp[j] = num_val
                    elif iso_val is not None:
                        db = date_bounds[i]
                        if db is None:
                            date_bounds[i] = [iso_val, iso_val]
                        else:
                            db[0] = min(db[0], iso_val)
                            db[1] = max(db[1], iso_val)

                tracker.add_row(row_hash, col_hash_pairs)

            duplicates, col_distinct = tracker.counts()
            columns = []
            for i, h in enumerate(headers):
                col = {'name': h, 'blank': missing[h], 'distinct_nonblank': col_distinct[i]}
                if deep:
                    inferred = _infer_column_type(type_counts[i])
                    col['inferred_type'] = inferred
                    col['sentinel_count'] = sentinels[i]
                    col['leading_zero_ids'] = leading_zeros[i]
                    col['candidate_unique_key'] = (
                        count > 0
                        and missing[h] == 0
                        and sentinels[i] == 0
                        and col_distinct[i] == count
                    )
                    if len(type_counts[i]) > 1:
                        col['type_breakdown'] = dict(sorted(type_counts[i].items()))
                    if inferred in ('integer', 'decimal') and num_stats[i] is not None:
                        n_num, sum_d, min_d, max_d, zeros, negatives = num_stats[i]
                        s_vals = sorted(num_samples[i])
                        q1 = _percentile(s_vals, Decimal('0.25'))
                        med = _percentile(s_vals, Decimal('0.50'))
                        q3 = _percentile(s_vals, Decimal('0.75'))
                        iqr = _decimal_sub(q3, q1)
                        lo_fence = _decimal_sub(q1, _decimal_mul(Decimal('1.5'), iqr))
                        hi_fence = _decimal_add(q3, _decimal_mul(Decimal('1.5'), iqr))
                        outliers = sum(1 for v in s_vals if v < lo_fence or v > hi_fence)
                        col['numeric'] = {
                            'count': n_num,
                            'min': str(min_d),
                            'max': str(max_d),
                            'mean': str(_decimal_quantize(_decimal_div(sum_d, Decimal(n_num)), Decimal('0.0001'))),
                            'median': str(med),
                            'q1': str(q1),
                            'q3': str(q3),
                            'iqr': str(iqr),
                            'zeros': zeros,
                            'negatives': negatives,
                            'tukey_outlier_count': outliers,
                            'quantiles_sampled': n_num > MAX_NUMERIC_SAMPLE,
                        }
                    elif inferred == 'date_iso' and date_bounds[i] is not None:
                        col['date_range'] = {'min': date_bounds[i][0], 'max': date_bounds[i][1]}
                columns.append(col)

            return {
                'rows_profiled': count,
                'truncated': truncated,
                'scope': 'sampled' if truncated else 'full',
                'duplicate_rows_in_sample': duplicates,
                'columns': columns,
            }
    finally:
        csv.field_size_limit(prev_limit)
        if tracker is not None:
            tracker.close()


def main():
    p = argparse.ArgumentParser(description='Local bounded CSV profile; no raw values returned.')
    p.add_argument('csv', type=Path)
    p.add_argument('--limit', type=int, default=10000, help=f'Max rows to profile (1..{MAX_LIMIT})')
    p.add_argument('--full', action='store_true', help=f'Profile full dataset (up to {MAX_FULL_ROWS:,} rows using disk-backed hash spill)')
    p.add_argument('--encoding', default='utf-8-sig', help='File encoding or "auto"')
    p.add_argument('--delimiter', default=',', help='Single delimiter char, "tab", or "auto"')
    p.add_argument('--deep', action='store_true', help='Include type inference, sentinels, ID warnings, and quantiles')
    a = p.parse_args()
    try:
        print(json.dumps(profile(a.csv, a.limit, a.encoding, a.delimiter, deep=a.deep, full=a.full), indent=2))
    except (ValueError, OSError, UnicodeDecodeError, csv.Error) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
