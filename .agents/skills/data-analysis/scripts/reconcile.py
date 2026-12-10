"""Streaming local cross-tool reconciliation across CSV, JSON, SQLite, and optional XLSX."""
import argparse
import csv
import hashlib
import importlib.util
import json
import sqlite3
import stat
import tempfile
import time
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path, PurePosixPath
from xml.parsers import expat

DEFAULT_MAX_ROWS = 1_000_000
HARD_MAX_ROWS = 5_000_000
MAX_FIELD_SIZE = 1_048_576
MAX_SQL_BYTES = 1_048_576
MAX_MISMATCH_DETAILS = 50
MAX_ZIP_ENTRIES = 2_000
MAX_MEMBER_BYTES = 15 * 1024 * 1024
MAX_TOTAL_UNCOMPRESSED = 50 * 1024 * 1024
MAX_ZIP_RATIO = 200
IN_MEM_KEY_CAP = 50_000
SPILL_BATCH_SIZE = 50_000
BLOCKED_SQL_FUNCTIONS = frozenset({
    'load_extension',
    'writefile',
    'readfile',
    'fts3_tokenizer',
    'fts5',
    'fts5_source_id',
    'edit',
    'zeroblob',
    'randomblob',
    'sqlite_compileoption_get',
    'sqlite_compileoption_used',
})
ALLOWED_SQL_ACTIONS = frozenset({
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
})


def _decimal_add(a: Decimal, b: Decimal) -> Decimal:
    min_exp = min(a.as_tuple().exponent, b.as_tuple().exponent)
    max_adjusted = max(a.adjusted(), b.adjusted())
    with localcontext() as ctx:
        ctx.prec = max(28, max_adjusted - min_exp + 3)
        return a + b


def _decimal_sub(a: Decimal, b: Decimal) -> Decimal:
    return _decimal_add(a, b.copy_negate())


def _json_no_duplicates(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'Duplicate JSON key "{key}"')
        obj[key] = value
    return obj


def _reject_json_constant(value: str):
    raise ValueError(f'Invalid JSON numeric constant "{value}"')


def _load_json(path: Path):
    return json.loads(
        path.read_text(encoding='utf-8-sig'),
        parse_float=Decimal,
        parse_int=Decimal,
        parse_constant=_reject_json_constant,
        object_pairs_hook=_json_no_duplicates,
    )


def _infer_kind(path: Path, explicit: str | None) -> str:
    if explicit and explicit != 'auto':
        return explicit
    ext = path.suffix.lower()
    if ext in ('.csv', '.tsv'):
        return 'csv'
    if ext == '.json':
        return 'json'
    if ext in ('.db', '.sqlite', '.sqlite3'):
        return 'sqlite'
    if ext == '.xlsx':
        return 'xlsx'
    raise ValueError(f'Cannot infer source type for "{path.name}"; specify --type-a/--type-b')


def _norm_cell(val) -> str:
    if val is None:
        return ''
    return str(val).strip()


def _parse_decimal(raw, col: str, row_idx: int) -> Decimal:
    s = _norm_cell(raw)
    try:
        d = Decimal(s)
    except InvalidOperation as e:
        raise ValueError(f'Invalid decimal "{s}" in column "{col}" at row {row_idx}') from e
    if not d.is_finite():
        raise ValueError(f'Nonfinite number "{s}" in column "{col}" at row {row_idx}')
    return d


def _iter_csv(path: Path, encoding='utf-8-sig', delimiter=None, max_rows=DEFAULT_MAX_ROWS):
    default_delimiter = '\t' if path.suffix.lower() == '.tsv' else ','
    if delimiter is None:
        delim = default_delimiter
    elif delimiter in ('\\t', 'tab'):
        delim = '\t'
    elif delimiter == 'auto':
        with path.open(encoding=encoding, newline='') as f:
            sample = f.read(16_384)
        try:
            delim = csv.Sniffer().sniff(sample, delimiters=',;\t|').delimiter if sample.strip() else default_delimiter
        except csv.Error:
            delim = default_delimiter
    else:
        delim = delimiter

    prev_limit = csv.field_size_limit()
    csv.field_size_limit(MAX_FIELD_SIZE)
    try:
        with path.open(encoding=encoding, newline='') as f:
            reader = csv.DictReader(f, delimiter=delim, strict=True)
            if not reader.fieldnames or any(not h.strip() for h in reader.fieldnames):
                raise ValueError(f'Missing or duplicate headers in {path.name}')
            normalized = [h.strip() for h in reader.fieldnames]
            if len(set(normalized)) != len(normalized):
                raise ValueError(f'Missing or duplicate headers in {path.name}')
            reader.fieldnames = normalized
            cols = normalized

            def _gen():
                for n, row in enumerate(reader, 1):
                    if None in row or any(v is None for v in row.values()):
                        raise ValueError(f'Invalid column count near line {reader.line_num} in {path.name}')
                    if n > max_rows:
                        raise ValueError(f'Source "{path.name}" exceeds max_rows ({max_rows:,})')
                    yield row

            yield cols, _gen()
    finally:
        csv.field_size_limit(prev_limit)


def _iter_json(path: Path, max_rows=DEFAULT_MAX_ROWS):
    data = _load_json(path)
    if isinstance(data, dict) and 'columns' in data and 'rows' in data:
        raw_cols = data['columns']
        raw_rows = data['rows']
        if not isinstance(raw_cols, list) or not isinstance(raw_rows, list):
            raise ValueError(f'JSON columns/rows in "{path.name}" must be lists')
        if not raw_cols or any(not isinstance(c, str) or not c.strip() for c in raw_cols):
            raise ValueError(f'Missing or invalid column names in "{path.name}"')
        cols = [c.strip() for c in raw_cols]
        if len(set(cols)) != len(cols):
            raise ValueError(f'Duplicate column names in "{path.name}"')
        if len(raw_rows) > max_rows:
            raise ValueError(f'Source "{path.name}" exceeds max_rows ({max_rows:,})')
        if any(not isinstance(r, list) or len(r) != len(cols) for r in raw_rows):
            raise ValueError(f'JSON row width mismatch in "{path.name}"')
        yield cols, (dict(zip(cols, r, strict=True)) for r in raw_rows)
        return
    if isinstance(data, list):
        if len(data) > max_rows:
            raise ValueError(f'Source "{path.name}" exceeds max_rows ({max_rows:,})')
        if not data:
            raise ValueError(f'JSON list in "{path.name}" is empty')
        if not all(isinstance(r, dict) for r in data):
            raise ValueError(f'JSON list in "{path.name}" must contain objects')
        cols = list(data[0].keys())
        if not cols or any(not c.strip() for c in cols):
            raise ValueError(f'Missing or invalid column names in "{path.name}"')
        if any(set(r.keys()) != set(cols) for r in data):
            raise ValueError(f'Inconsistent JSON object schemas in "{path.name}"')
        yield cols, iter(data)
        return
    raise ValueError(f'Unsupported JSON structure in "{path.name}"')


def _iter_sqlite(path: Path, sql: str, max_rows=DEFAULT_MAX_ROWS, seconds=30.0):
    if not sql or not sql.strip():
        raise ValueError(f'SQL query is required for SQLite source "{path.name}"')
    if not isinstance(sql, str) or len(sql.encode('utf-8')) > MAX_SQL_BYTES:
        raise ValueError(f'SQL exceeds {MAX_SQL_BYTES} byte limit')
    db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=seconds)
    try:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA temp_store=FILE')
        db.execute('PRAGMA cache_size=-16384')
        db.execute('PRAGMA mmap_size=0')
        # This SQLite limit is process-wide; only set it in the standalone CLI.
        if __name__ == '__main__':
            db.execute('PRAGMA hard_heap_limit=268435456')
        deadline = time.monotonic() + seconds
        db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)

        def auth(action, _a, fn_name, _c, _d):
            if action not in ALLOWED_SQL_ACTIONS:
                return sqlite3.SQLITE_DENY
            if action == sqlite3.SQLITE_FUNCTION and (fn_name or '').lower() in BLOCKED_SQL_FUNCTIONS:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        db.set_authorizer(auth)
        try:
            cur = db.execute(sql)
        except sqlite3.Warning as e:
            raise sqlite3.ProgrammingError(str(e)) from e
        if not cur.description:
            raise ValueError('SQLite query must return tabular rows')
        cols = [d[0] for d in cur.description]
        if any(not c for c in cols) or len({c.casefold() for c in cols}) != len(cols):
            raise ValueError('SQLite query returned missing or duplicate column names')

        def _gen():
            n = 0
            while True:
                chunk = cur.fetchmany(5000)
                if not chunk:
                    break
                for r in chunk:
                    n += 1
                    if n > max_rows:
                        raise ValueError(f'SQLite result exceeds max_rows ({max_rows:,})')
                    yield dict(zip(cols, r, strict=True))

        yield cols, _gen()
    finally:
        db.close()


def _iter_xlsx(path: Path, sheet: str | None = None, max_rows=DEFAULT_MAX_ROWS):
    if not importlib.util.find_spec('openpyxl'):
        raise ImportError('openpyxl is required to read .xlsx files')
    import openpyxl

    _validate_xlsx_archive(path)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet and sheet not in wb.sheetnames:
            raise ValueError(f'Worksheet "{sheet}" not found in "{path.name}"')
        ws = wb[sheet] if sheet else wb.active
        it = ws.iter_rows(values_only=True)
        header_row = next(it, None)
        if not header_row:
            raise ValueError(f'Empty worksheet in "{path.name}"')
        cols = [str(c).strip() if c is not None else '' for c in header_row]
        if any(not c for c in cols) or len({c.casefold() for c in cols}) != len(cols):
            raise ValueError(f'Missing or duplicate headers in "{path.name}"')

        def _gen():
            n = 0
            for values in it:
                if all(v is None for v in values):
                    continue
                n += 1
                if n > max_rows:
                    raise ValueError(f'Worksheet in "{path.name}" exceeds max_rows ({max_rows:,})')
                if len(values) > len(cols) and any(v is not None for v in values[len(cols) :]):
                    raise ValueError(f'Worksheet in "{path.name}" has extra populated columns')
                padded = list(values) + [None] * max(0, len(cols) - len(values))
                yield dict(zip(cols, padded[: len(cols)], strict=True))

        yield cols, _gen()
    finally:
        wb.close()


def _reject_xml_doctype(*_args):
    raise ValueError('Unsafe XML DTD declaration in workbook archive')


def _validate_xlsx_archive(path: Path) -> None:
    """Apply bounded ZIP/XML safety checks before openpyxl parses an XLSX."""
    with zipfile.ZipFile(path, 'r') as zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            raise ValueError(f'Archive entry count exceeds {MAX_ZIP_ENTRIES}')
        names = set()
        total = 0
        for info in infos:
            name = info.filename
            if not name or name in names:
                raise ValueError(f'Duplicate archive member: {name}')
            names.add(name)
            normalized = name.replace('\\', '/')
            pure = PurePosixPath(normalized)
            if normalized.startswith('/') or '..' in pure.parts or any(':' in part for part in pure.parts):
                raise ValueError(f'Unsafe archive member path: {name}')
            if stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError(f'Archive symlink is not allowed: {name}')
            if info.file_size > MAX_MEMBER_BYTES:
                raise ValueError(f'Archive member "{name}" exceeds {MAX_MEMBER_BYTES} byte limit')
            if info.compress_size > 0 and info.file_size / info.compress_size > MAX_ZIP_RATIO:
                raise ValueError(f'Suspicious zip compression ratio on "{name}"')
            parser = None
            if name.lower().endswith(('.xml', '.rels')):
                parser = expat.ParserCreate()
                parser.StartDoctypeDeclHandler = _reject_xml_doctype
                parser.ExternalEntityRefHandler = lambda *_args: 0
            try:
                with zf.open(info, 'r') as src:
                    member_total = 0
                    while True:
                        chunk = src.read(65_536)
                        if not chunk:
                            break
                        member_total += len(chunk)
                        total += len(chunk)
                        if member_total > MAX_MEMBER_BYTES or total > MAX_TOTAL_UNCOMPRESSED:
                            raise ValueError('Archive size exceeds bounded read limit')
                        if parser is not None:
                            parser.Parse(chunk, False)
                    if parser is not None:
                        parser.Parse(b'', True)
            except expat.ExpatError as exc:
                raise ValueError(f'Invalid XML in "{name}": {exc}') from exc


class _KeyReconciler:
    """Counts key uniqueness and set overlap in memory up to IN_MEM_KEY_CAP, then spills sequentially to SQLite."""

    def __init__(self):
        self.counts_a: Counter[bytes] = Counter()
        self.counts_b: Counter[bytes] = Counter()
        self.spilled = False
        self.tmp_dir = None
        self.db: sqlite3.Connection | None = None
        self.batch: list[tuple[bytes, int, int]] = []

    def _spill(self):
        self.tmp_dir = tempfile.TemporaryDirectory(prefix='reconcile_keys_')
        self.db = sqlite3.connect(Path(self.tmp_dir.name) / 'keys.db')
        self.db.execute('PRAGMA journal_mode=OFF')
        self.db.execute('PRAGMA synchronous=OFF')
        self.db.execute('PRAGMA temp_store=FILE')
        self.db.execute('PRAGMA cache_size=-16384')
        self.db.execute('CREATE TABLE keys_raw(k BLOB NOT NULL, ca INT NOT NULL, cb INT NOT NULL)')
        seed = [(k, v, 0) for k, v in self.counts_a.items()]
        seed.extend((k, 0, v) for k, v in self.counts_b.items())
        if seed:
            with self.db:
                self.db.executemany('INSERT INTO keys_raw(k, ca, cb) VALUES (?, ?, ?)', seed)
        self.counts_a.clear()
        self.counts_b.clear()
        self.spilled = True

    def add(self, side: str, digest: bytes) -> None:
        if not self.spilled:
            target = self.counts_a if side == 'a' else self.counts_b
            target[digest] += 1
            if len(self.counts_a) + len(self.counts_b) > IN_MEM_KEY_CAP:
                self._spill()
            return
        self.batch.append((digest, 1, 0) if side == 'a' else (digest, 0, 1))
        if len(self.batch) >= SPILL_BATCH_SIZE:
            self._flush()

    def _flush(self):
        if self.db is not None and self.batch:
            with self.db:
                self.db.executemany('INSERT INTO keys_raw(k, ca, cb) VALUES (?, ?, ?)', self.batch)
            self.batch.clear()

    def summary(self, key_cols: list[str]) -> dict:
        if not self.spilled:
            set_a = set(self.counts_a)
            set_b = set(self.counts_b)
            return {
                'key_cols': key_cols,
                'unique_a': len(set_a),
                'unique_b': len(set_b),
                'duplicates_a': sum(v - 1 for v in self.counts_a.values() if v > 1),
                'duplicates_b': sum(v - 1 for v in self.counts_b.values() if v > 1),
                'matched_keys': len(set_a & set_b),
                'only_in_a': len(set_a - set_b),
                'only_in_b': len(set_b - set_a),
            }
        self._flush()
        row = self.db.execute(
            'SELECT '
            'SUM(CASE WHEN a > 0 THEN 1 ELSE 0 END), '
            'SUM(CASE WHEN b > 0 THEN 1 ELSE 0 END), '
            'COALESCE(SUM(CASE WHEN a > 1 THEN a - 1 ELSE 0 END), 0), '
            'COALESCE(SUM(CASE WHEN b > 1 THEN b - 1 ELSE 0 END), 0), '
            'SUM(CASE WHEN a > 0 AND b > 0 THEN 1 ELSE 0 END), '
            'SUM(CASE WHEN a > 0 AND b = 0 THEN 1 ELSE 0 END), '
            'SUM(CASE WHEN a = 0 AND b > 0 THEN 1 ELSE 0 END) '
            'FROM (SELECT SUM(ca) AS a, SUM(cb) AS b FROM keys_raw GROUP BY k)'
        ).fetchone()
        return {
            'key_cols': key_cols,
            'unique_a': row[0] or 0,
            'unique_b': row[1] or 0,
            'duplicates_a': row[2] or 0,
            'duplicates_b': row[3] or 0,
            'matched_keys': row[4] or 0,
            'only_in_a': row[5] or 0,
            'only_in_b': row[6] or 0,
        }

    def close(self):
        if self.db is not None:
            try:
                self.db.close()
            finally:
                self.db = None
        if self.tmp_dir is not None:
            self.tmp_dir.cleanup()
            self.tmp_dir = None


def _stream_source(
    path,
    *,
    kind: str | None = None,
    sql: str | None = None,
    sheet: str | None = None,
    encoding: str = 'utf-8-sig',
    delimiter: str | None = None,
    max_rows: int = DEFAULT_MAX_ROWS,
):
    resolved = Path(path).resolve(strict=True)
    if not resolved.is_file():
        raise ValueError(f'Source must be a regular file: {resolved}')
    src_kind = _infer_kind(resolved, kind)
    if src_kind == 'csv':
        return _iter_csv(resolved, encoding=encoding, delimiter=delimiter, max_rows=max_rows)
    if src_kind == 'json':
        return _iter_json(resolved, max_rows=max_rows)
    if src_kind == 'sqlite':
        return _iter_sqlite(resolved, sql=sql or '', max_rows=max_rows)
    if src_kind == 'xlsx':
        return _iter_xlsx(resolved, sheet=sheet, max_rows=max_rows)
    raise ValueError(f'Unsupported source type: {src_kind}')


def _consume_side(side: str, cols, row_iter, sum_cols, key_cols, null_cols, group_by, key_rec: _KeyReconciler | None):
    required = set(sum_cols) | set(key_cols) | set(null_cols) | set(group_by)
    missing_cols = sorted(c for c in required if c not in cols)
    if missing_cols:
        raise ValueError('Missing expected columns: ' + ', '.join(missing_cols))

    sums = {c: Decimal(0) for c in sum_cols}
    nulls = Counter()
    group_rows = Counter()
    group_sums = defaultdict(lambda: {c: Decimal(0) for c in sum_cols})
    row_count = 0
    null_check_cols = sorted(set(null_cols) | set(sum_cols))

    for idx, row in enumerate(row_iter, 1):
        row_count += 1
        for c in null_check_cols:
            if _norm_cell(row.get(c)) == '':
                nulls[c] += 1
        row_decimals = {}
        for c in sum_cols:
            if _norm_cell(row.get(c)) != '':
                d = _parse_decimal(row.get(c), c, idx)
                sums[c] = _decimal_add(sums[c], d)
                row_decimals[c] = d
        if key_rec is not None:
            key_token = json.dumps(
                [_norm_cell(row.get(c)) for c in key_cols],
                ensure_ascii=True,
                separators=(',', ':'),
            )
            digest = hashlib.blake2b(key_token.encode('utf-8'), digest_size=12).digest()
            key_rec.add(side, digest)
        if group_by:
            g_key = tuple(_norm_cell(row.get(c)) for c in group_by)
            group_rows[g_key] += 1
            for c, d in row_decimals.items():
                group_sums[g_key][c] = _decimal_add(group_sums[g_key][c], d)

    return {'row_count': row_count, 'sums': sums, 'nulls': nulls, 'group_rows': group_rows, 'group_sums': group_sums}


def reconcile(
    source_a,
    source_b,
    *,
    type_a=None,
    type_b=None,
    sql_a=None,
    sql_b=None,
    sheet_a=None,
    sheet_b=None,
    sum_cols=(),
    key_cols=(),
    null_cols=(),
    group_by=(),
    tolerance=Decimal(0),
    encoding='utf-8-sig',
    delimiter=None,
    max_rows=DEFAULT_MAX_ROWS,
):
    """Compare row counts, Decimal sums, key uniqueness/overlap, nulls, and groups via bounded streaming."""
    if not isinstance(max_rows, int) or isinstance(max_rows, bool) or not 1 <= max_rows <= HARD_MAX_ROWS:
        raise ValueError(f'max_rows must be between 1 and {HARD_MAX_ROWS:,}')
    tol = Decimal(str(tolerance))
    if not tol.is_finite() or tol < 0:
        raise ValueError('tolerance must be finite and non-negative')

    sum_cols = list(sum_cols)
    key_cols = list(key_cols)
    null_cols = list(null_cols)
    group_by = list(group_by)

    key_rec = _KeyReconciler() if key_cols else None
    try:
        with_a = _stream_source(
            source_a, kind=type_a, sql=sql_a, sheet=sheet_a, encoding=encoding, delimiter=delimiter, max_rows=max_rows
        )
        cols_a, iter_a = next(with_a)
        try:
            a = _consume_side('a', cols_a, iter_a, sum_cols, key_cols, null_cols, group_by, key_rec)
        finally:
            with_a.close()

        with_b = _stream_source(
            source_b, kind=type_b, sql=sql_b, sheet=sheet_b, encoding=encoding, delimiter=delimiter, max_rows=max_rows
        )
        cols_b, iter_b = next(with_b)
        try:
            b = _consume_side('b', cols_b, iter_b, sum_cols, key_cols, null_cols, group_by, key_rec)
        finally:
            with_b.close()

        mismatches = []
        if a['row_count'] != b['row_count']:
            mismatches.append(f"Row count mismatch: {a['row_count']} vs {b['row_count']}")

        sums_report = {}
        for c in sum_cols:
            diff = _decimal_sub(a['sums'][c], b['sums'][c])
            matched = diff.copy_abs() <= tol
            sums_report[c] = {
                'source_a': str(a['sums'][c]),
                'source_b': str(b['sums'][c]),
                'diff': str(diff),
                'matched': matched,
            }
            if not matched:
                mismatches.append(f"Sum mismatch on '{c}': {a['sums'][c]} vs {b['sums'][c]} (diff {diff})")

        keys_report = None
        if key_rec is not None:
            keys_report = key_rec.summary(key_cols)
            if keys_report['duplicates_a'] or keys_report['duplicates_b']:
                mismatches.append(f"Duplicate keys detected: A={keys_report['duplicates_a']}, B={keys_report['duplicates_b']}")
            if keys_report['only_in_a'] or keys_report['only_in_b']:
                mismatches.append(f"Key set mismatch: only_in_a={keys_report['only_in_a']}, only_in_b={keys_report['only_in_b']}")

        nulls_report = {}
        for c in sorted(set(null_cols) | set(sum_cols)):
            na, nb = a['nulls'][c], b['nulls'][c]
            nulls_report[c] = {'source_a': na, 'source_b': nb, 'matched': na == nb}
            if na != nb:
                mismatches.append(f"Null/blank mismatch on '{c}': {na} vs {nb}")

        groups_report = None
        if group_by:
            all_groups = sorted(set(a['group_rows']) | set(b['group_rows']))
            diffs = []
            for g in all_groups:
                ra, rb = a['group_rows'][g], b['group_rows'][g]
                sum_diffs = {}
                for c in sum_cols:
                    da = a['group_sums'][g][c]
                    db_val = b['group_sums'][g][c]
                    if _decimal_sub(da, db_val).copy_abs() > tol:
                        sum_diffs[c] = {'source_a': str(da), 'source_b': str(db_val)}
                if ra != rb or sum_diffs:
                    diffs.append({'group': list(g), 'rows_a': ra, 'rows_b': rb, 'sum_mismatches': sum_diffs})
            groups_report = {
                'group_by': group_by,
                'total_groups': len(all_groups),
                'mismatched_group_count': len(diffs),
                'mismatched_groups': diffs[:MAX_MISMATCH_DETAILS],
            }
            if diffs:
                mismatches.append(f'Group reconciliation mismatches: {len(diffs)} group(s)')

        return {
            'passed': not mismatches,
            'mismatches': mismatches,
            'row_counts': {'source_a': a['row_count'], 'source_b': b['row_count'], 'matched': a['row_count'] == b['row_count']},
            'sums': sums_report,
            'keys': keys_report,
            'nulls': nulls_report,
            'groups': groups_report,
        }
    finally:
        if key_rec is not None:
            key_rec.close()


def _split_csv_arg(val: str) -> list[str]:
    return [x.strip() for x in val.split(',') if x.strip()] if val else []


def _read_sql_file(path: Path) -> str:
    resolved = path.resolve(strict=True)
    if not resolved.is_file():
        raise ValueError('SQL path must be a regular file')
    if resolved.stat().st_size > MAX_SQL_BYTES:
        raise ValueError(f'SQL file exceeds {MAX_SQL_BYTES} byte limit')
    return resolved.read_text(encoding='utf-8')


def main():
    p = argparse.ArgumentParser(description='Reconcile row counts, keys, Decimal sums, nulls, and groups across local sources.')
    p.add_argument('source_a', type=Path)
    p.add_argument('source_b', type=Path)
    p.add_argument('--type-a', choices=('auto', 'csv', 'json', 'sqlite', 'xlsx'), default='auto')
    p.add_argument('--type-b', choices=('auto', 'csv', 'json', 'sqlite', 'xlsx'), default='auto')
    p.add_argument('--sql-file-a', type=Path, default=None, help='Reviewed SQL file for SQLite source A')
    p.add_argument('--sql-file-b', type=Path, default=None, help='Reviewed SQL file for SQLite source B')
    p.add_argument('--sheet-a', default=None, help='Worksheet name for XLSX source A')
    p.add_argument('--sheet-b', default=None, help='Worksheet name for XLSX source B')
    p.add_argument('--sum-cols', default='', help='Comma-separated numeric columns to sum with Decimal')
    p.add_argument('--key-cols', default='', help='Comma-separated key columns to check uniqueness and overlap')
    p.add_argument('--null-cols', default='', help='Comma-separated columns to compare blank/null counts')
    p.add_argument('--group-by', default='', help='Comma-separated grouping columns')
    p.add_argument('--tolerance', default='0', help='Decimal tolerance for sum comparisons')
    p.add_argument('--encoding', default='utf-8-sig', help='CSV encoding')
    p.add_argument('--delimiter', default=None, help='Delimiter (default: comma for CSV, tab for TSV) or "auto"')
    p.add_argument('--max-rows', type=int, default=DEFAULT_MAX_ROWS, help=f'Row cap (1..{HARD_MAX_ROWS:,})')
    p.add_argument('--fail-on-mismatch', action='store_true', help='Exit with status 2 if mismatches are found')
    a = p.parse_args()

    try:
        sql_a = _read_sql_file(a.sql_file_a) if a.sql_file_a else None
        sql_b = _read_sql_file(a.sql_file_b) if a.sql_file_b else None
        report = reconcile(
            a.source_a,
            a.source_b,
            type_a=a.type_a,
            type_b=a.type_b,
            sql_a=sql_a,
            sql_b=sql_b,
            sheet_a=a.sheet_a,
            sheet_b=a.sheet_b,
            sum_cols=_split_csv_arg(a.sum_cols),
            key_cols=_split_csv_arg(a.key_cols),
            null_cols=_split_csv_arg(a.null_cols),
            group_by=_split_csv_arg(a.group_by),
            tolerance=Decimal(a.tolerance),
            encoding=a.encoding,
            delimiter=a.delimiter,
            max_rows=a.max_rows,
        )
        print(json.dumps(report, indent=2))
        if a.fail_on_mismatch and not report['passed']:
            raise SystemExit(2)
    except (OSError, ValueError, ImportError, InvalidOperation, sqlite3.Error, csv.Error, zipfile.BadZipFile) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
