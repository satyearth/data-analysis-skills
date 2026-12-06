"""Local cross-tool reconciliation across CSV, JSON, SQLite, and optional XLSX."""
import argparse
import csv
import hashlib
import importlib.util
import json
import sqlite3
import time
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

MAX_ROWS = 200_000
MAX_FIELD_SIZE = 1_048_576
MAX_MISMATCH_DETAILS = 50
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


def _infer_kind(path: Path, explicit: str | None) -> str:
    if explicit and explicit != 'auto':
        return explicit
    ext = path.suffix.lower()
    if ext == '.csv':
        return 'csv'
    if ext == '.tsv':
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


def _load_csv(path: Path, encoding='utf-8-sig', delimiter=',', max_rows=MAX_ROWS):
    if delimiter in ('\\t', 'tab'):
        delim = '\t'
    elif delimiter == 'auto':
        with path.open(encoding=encoding, newline='') as f:
            sample = f.read(16_384)
        try:
            delim = csv.Sniffer().sniff(sample, delimiters=',;\t|').delimiter if sample.strip() else ','
        except csv.Error:
            delim = ','
    else:
        delim = delimiter

    prev_limit = csv.field_size_limit()
    csv.field_size_limit(MAX_FIELD_SIZE)
    try:
        with path.open(encoding=encoding, newline='') as f:
            reader = csv.DictReader(f, delimiter=delim, strict=True)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError(f'Missing or duplicate headers in {path.name}')
            rows = []
            for row in reader:
                if None in row:
                    raise ValueError(f'Invalid column count near line {reader.line_num} in {path.name}')
                rows.append(row)
                if len(rows) > max_rows:
                    raise ValueError(f'Source "{path.name}" exceeds max_rows ({max_rows:,})')
            return list(reader.fieldnames), rows
    finally:
        csv.field_size_limit(prev_limit)


def _load_json(path: Path, max_rows=MAX_ROWS):
    data = json.loads(path.read_text(encoding='utf-8'))
    if isinstance(data, dict) and 'columns' in data and 'rows' in data:
        cols = [str(c) for c in data['columns']]
        raw_rows = data['rows']
        if len(raw_rows) > max_rows:
            raise ValueError(f'Source "{path.name}" exceeds max_rows ({max_rows:,})')
        rows = [dict(zip(cols, r, strict=True)) for r in raw_rows]
        return cols, rows
    if isinstance(data, list):
        if len(data) > max_rows:
            raise ValueError(f'Source "{path.name}" exceeds max_rows ({max_rows:,})')
        if not data:
            return [], []
        if not all(isinstance(r, dict) for r in data):
            raise ValueError(f'JSON list in "{path.name}" must contain objects')
        cols = list(data[0].keys())
        return cols, data
    raise ValueError(f'Unsupported JSON structure in "{path.name}"')


def _load_sqlite(path: Path, sql: str, max_rows=MAX_ROWS, seconds=5.0):
    if not sql or not sql.strip():
        raise ValueError(f'SQL query is required for SQLite source "{path.name}"')
    db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=seconds)
    try:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        deadline = time.monotonic() + seconds
        db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)

        def auth(action, a, b, c, d):
            if action not in ALLOWED_SQL_ACTIONS:
                return sqlite3.SQLITE_DENY
            if action == sqlite3.SQLITE_FUNCTION and (b or '').lower() in BLOCKED_SQL_FUNCTIONS:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        db.set_authorizer(auth)
        cur = db.execute(sql)
        if not cur.description:
            raise ValueError('SQLite query must return tabular rows')
        cols = [d[0] for d in cur.description]
        fetched = cur.fetchmany(max_rows + 1)
        if len(fetched) > max_rows:
            raise ValueError(f'SQLite result exceeds max_rows ({max_rows:,})')
        return cols, [dict(zip(cols, r, strict=True)) for r in fetched]
    finally:
        db.close()


def _load_xlsx(path: Path, sheet: str | None = None, max_rows=MAX_ROWS):
    if not importlib.util.find_spec('openpyxl'):
        raise ImportError('openpyxl is required to read .xlsx files')
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb[sheet] if sheet else wb.active
        it = ws.iter_rows(values_only=True)
        header_row = next(it, None)
        if not header_row:
            raise ValueError(f'Empty worksheet in "{path.name}"')
        cols = [str(c).strip() if c is not None else '' for c in header_row]
        if any(not c for c in cols) or len(set(cols)) != len(cols):
            raise ValueError(f'Missing or duplicate headers in "{path.name}"')
        rows = []
        for values in it:
            if all(v is None for v in values):
                continue
            padded = list(values) + [None] * max(0, len(cols) - len(values))
            rows.append(dict(zip(cols, padded[: len(cols)], strict=True)))
            if len(rows) > max_rows:
                raise ValueError(f'Worksheet in "{path.name}" exceeds max_rows ({max_rows:,})')
        return cols, rows
    finally:
        wb.close()


def _load_source(
    path,
    *,
    kind: str | None = None,
    sql: str | None = None,
    sheet: str | None = None,
    encoding: str = 'utf-8-sig',
    delimiter: str = ',',
    max_rows: int = MAX_ROWS,
):
    resolved = Path(path).resolve(strict=True)
    if not resolved.is_file():
        raise ValueError(f'Source must be a regular file: {resolved}')
    src_kind = _infer_kind(resolved, kind)
    if src_kind == 'csv':
        return _load_csv(resolved, encoding=encoding, delimiter=delimiter, max_rows=max_rows)
    if src_kind == 'json':
        return _load_json(resolved, max_rows=max_rows)
    if src_kind == 'sqlite':
        return _load_sqlite(resolved, sql=sql or '', max_rows=max_rows)
    if src_kind == 'xlsx':
        return _load_xlsx(resolved, sheet=sheet, max_rows=max_rows)
    raise ValueError(f'Unsupported source type: {src_kind}')


def _summarize_side(cols, rows, sum_cols, key_cols, null_cols, group_by):
    required = set(sum_cols) | set(key_cols) | set(null_cols) | set(group_by)
    missing_cols = sorted(c for c in required if c not in cols)
    if missing_cols:
        raise ValueError('Missing expected columns: ' + ', '.join(missing_cols))

    sums = {c: Decimal(0) for c in sum_cols}
    nulls = Counter()
    key_counts = Counter()
    group_rows = Counter()
    group_sums = defaultdict(lambda: {c: Decimal(0) for c in sum_cols})

    for idx, row in enumerate(rows, 1):
        for c in set(null_cols) | set(sum_cols):
            if _norm_cell(row.get(c)) == '':
                nulls[c] += 1
        for c in sum_cols:
            if _norm_cell(row.get(c)) != '':
                sums[c] += _parse_decimal(row.get(c), c, idx)
        if key_cols:
            key_token = '\x1f'.join(_norm_cell(row.get(c)) for c in key_cols)
            key_digest = hashlib.blake2b(key_token.encode('utf-8'), digest_size=16).hexdigest()
            key_counts[key_digest] += 1
        if group_by:
            g_key = tuple(_norm_cell(row.get(c)) for c in group_by)
            group_rows[g_key] += 1
            for c in sum_cols:
                if _norm_cell(row.get(c)) != '':
                    group_sums[g_key][c] += _parse_decimal(row.get(c), c, idx)

    return {
        'row_count': len(rows),
        'sums': sums,
        'nulls': nulls,
        'key_counts': key_counts,
        'group_rows': group_rows,
        'group_sums': group_sums,
    }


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
    delimiter=',',
    max_rows=MAX_ROWS,
):
    """Compare row counts, Decimal sums, key uniqueness/overlap, nulls, and groups."""
    tol = Decimal(tolerance)
    if not tol.is_finite() or tol < 0:
        raise ValueError('tolerance must be finite and non-negative')

    cols_a, rows_a = _load_source(
        source_a, kind=type_a, sql=sql_a, sheet=sheet_a, encoding=encoding, delimiter=delimiter, max_rows=max_rows
    )
    cols_b, rows_b = _load_source(
        source_b, kind=type_b, sql=sql_b, sheet=sheet_b, encoding=encoding, delimiter=delimiter, max_rows=max_rows
    )

    sum_cols = list(sum_cols)
    key_cols = list(key_cols)
    null_cols = list(null_cols)
    group_by = list(group_by)

    a = _summarize_side(cols_a, rows_a, sum_cols, key_cols, null_cols, group_by)
    b = _summarize_side(cols_b, rows_b, sum_cols, key_cols, null_cols, group_by)

    mismatches = []
    if a['row_count'] != b['row_count']:
        mismatches.append(f"Row count mismatch: {a['row_count']} vs {b['row_count']}")

    sums_report = {}
    for c in sum_cols:
        diff = a['sums'][c] - b['sums'][c]
        matched = abs(diff) <= tol
        sums_report[c] = {
            'source_a': str(a['sums'][c]),
            'source_b': str(b['sums'][c]),
            'diff': str(diff),
            'matched': matched,
        }
        if not matched:
            mismatches.append(f"Sum mismatch on '{c}': {a['sums'][c]} vs {b['sums'][c]} (diff {diff})")

    keys_report = None
    if key_cols:
        dup_a = sum(cnt - 1 for cnt in a['key_counts'].values() if cnt > 1)
        dup_b = sum(cnt - 1 for cnt in b['key_counts'].values() if cnt > 1)
        set_a = set(a['key_counts'])
        set_b = set(b['key_counts'])
        only_a = len(set_a - set_b)
        only_b = len(set_b - set_a)
        keys_report = {
            'key_cols': key_cols,
            'unique_a': len(set_a),
            'unique_b': len(set_b),
            'duplicates_a': dup_a,
            'duplicates_b': dup_b,
            'matched_keys': len(set_a & set_b),
            'only_in_a': only_a,
            'only_in_b': only_b,
        }
        if dup_a or dup_b:
            mismatches.append(f'Duplicate keys detected: A={dup_a}, B={dup_b}')
        if only_a or only_b:
            mismatches.append(f'Key set mismatch: only_in_a={only_a}, only_in_b={only_b}')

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
                if abs(da - db_val) > tol:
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


def _split_csv_arg(val: str) -> list[str]:
    return [x.strip() for x in val.split(',') if x.strip()] if val else []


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
    p.add_argument('--delimiter', default=',', help='CSV delimiter or "auto"')
    p.add_argument('--fail-on-mismatch', action='store_true', help='Exit with status 2 if mismatches are found')
    a = p.parse_args()

    try:
        sql_a = a.sql_file_a.resolve(strict=True).read_text(encoding='utf-8') if a.sql_file_a else None
        sql_b = a.sql_file_b.resolve(strict=True).read_text(encoding='utf-8') if a.sql_file_b else None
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
        )
        print(json.dumps(report, indent=2))
        if a.fail_on_mismatch and not report['passed']:
            raise SystemExit(2)
    except (OSError, ValueError, ImportError, InvalidOperation, sqlite3.Error, csv.Error) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
