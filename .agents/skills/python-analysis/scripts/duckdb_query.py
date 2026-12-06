"""Guarded local read-only DuckDB query runner (optional duckdb dependency)."""
import argparse
import json
import re
from pathlib import Path

MAX_LIMIT = 10_000
MUTATION_RE = re.compile(
    r'\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|MERGE|ATTACH|DETACH|COPY|INSTALL|LOAD|EXPORT|IMPORT|CALL|PRAGMA|SET)\b',
    re.IGNORECASE,
)


def _strip_comments_and_strings(sql: str) -> str:
    out = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        nxt = sql[i : i + 2]
        if nxt == '--':
            nl = sql.find('\n', i)
            i = n if nl == -1 else nl
        elif nxt == '/*':
            end = sql.find('*/', i + 2)
            i = n if end == -1 else end + 2
        elif ch == "'":
            i += 1
            while i < n:
                if sql[i] == "'" and sql[i : i + 2] == "''":
                    i += 2
                elif sql[i] == "'":
                    i += 1
                    break
                else:
                    i += 1
            out.append("''")
        else:
            out.append(ch)
            i += 1
    return ''.join(out)


def _validate_readonly_sql(sql: str) -> None:
    cleaned = _strip_comments_and_strings(sql).strip().rstrip(';').strip()
    if not cleaned:
        raise ValueError('Empty SQL query')
    if ';' in cleaned:
        raise ValueError('Multiple SQL statements are not allowed')
    if MUTATION_RE.search(cleaned):
        raise ValueError('Only read-only SELECT/WITH queries are allowed')


def query(sql: str, *, database: str = ':memory:', limit: int = 1000, params=(), allow_local_files: bool = False) -> dict:
    """Execute a read-only SELECT/WITH query via local DuckDB when installed."""
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f'limit must be between 1 and {MAX_LIMIT}')
    if not isinstance(params, (list, tuple)):
        raise TypeError('params must be a sequence')
    _validate_readonly_sql(sql)

    try:
        import duckdb
    except ImportError as e:
        raise ImportError(
            "Optional package 'duckdb' is not installed; install it in an isolated environment or use Python stdlib / sqlite_readonly.py."
        ) from e

    if database != ':memory:':
        db_path = Path(database).resolve(strict=True)
        if not db_path.is_file():
            raise ValueError('Database path must be a regular file')
        con = duckdb.connect(str(db_path), read_only=True)
    else:
        con = duckdb.connect(':memory:')

    try:
        if not allow_local_files:
            con.execute('SET enable_external_access = false')
        cur = con.execute(sql, list(params))
        cols = [d[0] for d in (cur.description or [])]
        rows = cur.fetchmany(limit + 1)
        return {'columns': cols, 'rows': [list(r) for r in rows[:limit]], 'truncated': len(rows) > limit}
    finally:
        con.close()


def main():
    p = argparse.ArgumentParser(description='Guarded local read-only DuckDB runner (requires optional duckdb).')
    p.add_argument('sql_file', type=Path)
    p.add_argument('--database', default=':memory:', help='Optional DuckDB file path or :memory:')
    p.add_argument('--params', default='[]', help='JSON array of bind parameters')
    p.add_argument('--limit', type=int, default=1000)
    p.add_argument('--allow-local-files', action='store_true', help='Permit read_csv/read_parquet in reviewed local SQL')
    a = p.parse_args()
    try:
        sql_text = a.sql_file.resolve(strict=True).read_text(encoding='utf-8')
        parsed_params = json.loads(a.params)
        res = query(
            sql_text,
            database=a.database,
            limit=a.limit,
            params=parsed_params,
            allow_local_files=a.allow_local_files,
        )
        print(json.dumps(res, indent=2, default=str))
    except (OSError, ValueError, TypeError, ImportError) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
