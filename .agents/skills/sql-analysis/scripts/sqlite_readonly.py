"""Bounded read-only SQLite query runner for local databases and reviewed SQL."""
import argparse
import json
import sqlite3
import time
from pathlib import Path

MAX_LIMIT = 10_000
MAX_SECONDS = 60.0
MAX_SQL_BYTES = 1_048_576
BLOCKED_FUNCTIONS = frozenset({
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
ALLOWED_ACTIONS = frozenset({
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
})


def query(path, sql, params=(), limit=1000, seconds=5, allowed_root=None):
    """Execute a single read-only SQL query with row, time, and authorizer bounds."""
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f'Invalid row limit (1..{MAX_LIMIT})')
    if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) or not 0 < seconds <= MAX_SECONDS:
        raise ValueError(f'Invalid time limit (0..{MAX_SECONDS}]')
    if not isinstance(params, (list, tuple, dict)):
        raise TypeError('Parameters must be a JSON array or object')

    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError('Database path must be a regular file')
    if allowed_root is not None:
        root = Path(allowed_root).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError('Database path lies outside allowed root')

    db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=seconds)
    try:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        deadline = time.monotonic() + seconds
        db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)

        def auth(action, _a, fn_name, _c, _d):
            if action not in ALLOWED_ACTIONS:
                return sqlite3.SQLITE_DENY
            if action == sqlite3.SQLITE_FUNCTION and (fn_name or '').lower() in BLOCKED_FUNCTIONS:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        db.set_authorizer(auth)
        try:
            cur = db.execute(sql, params)
        except sqlite3.Warning as e:
            raise sqlite3.ProgrammingError(str(e)) from e
        if not cur.description:
            raise ValueError('Expected tabular query')
        rows = cur.fetchmany(limit + 1)
        return {
            'columns': [x[0] for x in cur.description],
            'rows': rows[:limit],
            'truncated': len(rows) > limit,
        }
    finally:
        db.close()


def _read_sql_file(path: Path) -> str:
    resolved_sql = path.resolve(strict=True)
    if not resolved_sql.is_file() or resolved_sql.stat().st_size > MAX_SQL_BYTES:
        raise ValueError(f'SQL file must be a regular file <= {MAX_SQL_BYTES} bytes')
    return resolved_sql.read_text(encoding='utf-8')


def main():
    p = argparse.ArgumentParser(description='Bounded read-only SQLite query for trusted local databases and reviewed SQL.')
    p.add_argument('database')
    p.add_argument('sql_file', type=Path)
    p.add_argument('--params', default='[]', help='JSON array or object of bind parameters')
    p.add_argument('--limit', type=int, default=1000)
    p.add_argument('--seconds', type=float, default=5)
    p.add_argument('--allowed-root', type=Path, default=None, help='Optional directory root to confine database path')
    a = p.parse_args()
    try:
        sql_text = _read_sql_file(a.sql_file)
        parsed_params = json.loads(a.params)
        result = query(a.database, sql_text, parsed_params, a.limit, a.seconds, a.allowed_root)
        print(json.dumps(result, indent=2, default=str))
    except (OSError, ValueError, sqlite3.Error, TypeError) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
