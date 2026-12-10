"""Guarded local read-only DuckDB query runner (optional duckdb dependency)."""
import argparse
import json
import re
import threading
from decimal import Decimal
from pathlib import Path

MAX_LIMIT = 10_000
MAX_SQL_BYTES = 1_048_576
MAX_SECONDS = 60.0
MUTATION_RE = re.compile(
    r'\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|MERGE|ATTACH|DETACH|COPY|INSTALL|LOAD|EXPORT|IMPORT|CALL|PRAGMA|SET)\b',
    re.IGNORECASE,
)
REMOTE_URI_RE = re.compile(r'(?:https?|s3|gs|az|hf|ftp)://', re.IGNORECASE)
LEADING_KW_RE = re.compile(r'^(SELECT|WITH|FROM|VALUES|SUMMARIZE|DESCRIBE)\b', re.IGNORECASE)
DOLLAR_QUOTE_RE = re.compile(r'\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$')


def _strip_comments_and_strings(sql: str) -> tuple[str, list[str]]:
    out = []
    strings = []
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
            if end == -1:
                raise ValueError('Unclosed SQL block comment')
            i = end + 2
        elif ch == '#':
            nl = sql.find('\n', i)
            i = n if nl == -1 else nl
        elif ch == '$':
            match = DOLLAR_QUOTE_RE.match(sql, i)
            if match:
                tag = match.group(0)
                end = sql.find(tag, match.end())
                if end == -1:
                    raise ValueError('Unclosed SQL dollar-quoted string')
                strings.append(sql[i : end + len(tag)])
                out.append("''")
                i = end + len(tag)
            else:
                out.append(ch)
                i += 1
        elif ch == "'":
            start = i
            i += 1
            while i < n:
                if sql[i] == "'" and sql[i : i + 2] == "''":
                    i += 2
                elif sql[i] == "'":
                    i += 1
                    break
                else:
                    i += 1
            else:
                raise ValueError('Unclosed SQL string literal')
            strings.append(sql[start:i])
            out.append("''")
        elif ch == '"':
            i += 1
            while i < n:
                if sql[i] == '"' and i + 1 < n and sql[i + 1] == '"':
                    i += 2
                elif sql[i] == '"':
                    i += 1
                    break
                else:
                    i += 1
            else:
                raise ValueError('Unclosed double-quoted SQL identifier')
            out.append('""')
        elif ch == '[':
            i += 1
            while i < n:
                if sql[i] == ']' and i + 1 < n and sql[i + 1] == ']':
                    i += 2
                elif sql[i] == ']':
                    i += 1
                    break
                else:
                    i += 1
            else:
                raise ValueError('Unclosed bracketed SQL identifier')
            out.append('[]')
        elif ch == '`':
            i += 1
            while i < n:
                if sql[i] == '`' and i + 1 < n and sql[i + 1] == '`':
                    i += 2
                elif sql[i] == '`':
                    i += 1
                    break
                else:
                    i += 1
            else:
                raise ValueError('Unclosed backtick SQL identifier')
            out.append('``')
        else:
            out.append(ch)
            i += 1
    return ''.join(out), strings


def _validate_readonly_sql(sql: str) -> None:
    if not isinstance(sql, str):
        raise TypeError('SQL must be a string')
    if len(sql.encode('utf-8')) > MAX_SQL_BYTES:
        raise ValueError(f'SQL exceeds {MAX_SQL_BYTES} byte limit')
    cleaned, literals = _strip_comments_and_strings(sql)
    stripped = cleaned.strip().rstrip(';').strip()
    if not stripped:
        raise ValueError('Empty SQL query')
    if ';' in stripped:
        raise ValueError('Multiple SQL statements are not allowed')
    if not LEADING_KW_RE.match(stripped):
        raise ValueError('Query must begin with SELECT, WITH, FROM, VALUES, SUMMARIZE, or DESCRIBE')
    if MUTATION_RE.search(stripped):
        raise ValueError('Only read-only SELECT/WITH queries are allowed')
    for lit in literals:
        if REMOTE_URI_RE.search(lit):
            raise ValueError('Remote URL schemes are disallowed in local DuckDB queries')
        if '..' in lit:
            raise ValueError('Parent-directory traversal ("..") is disallowed in SQL file literals')


def _validate_output_value(value) -> None:
    if isinstance(value, float) and not (-float('inf') < value < float('inf')):
        raise ValueError('DuckDB result contains a nonfinite numeric value')
    if isinstance(value, Decimal) and not value.is_finite():
        raise ValueError('DuckDB result contains a nonfinite Decimal')
    if isinstance(value, list):
        for item in value:
            _validate_output_value(item)
    elif isinstance(value, dict):
        for item in value.values():
            _validate_output_value(item)


def _reject_json_constant(value: str):
    raise ValueError(f'Invalid JSON constant "{value}"')


def query(
    sql: str,
    *,
    database: str = ':memory:',
    limit: int = 1000,
    params=(),
    allow_local_files: bool = False,
    allowed_paths=(),
    seconds: float = 5,
) -> dict:
    """Run reviewed read-only SQL, with external access disabled except approved local files.

    Local file reads require allow_local_files=True and explicit allowed_paths.
    This is a guard for trusted local workflows, not an untrusted SQL sandbox.
    """
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f'limit must be between 1 and {MAX_LIMIT}')
    if not isinstance(params, (list, tuple)):
        raise TypeError('params must be a sequence')
    if not isinstance(allow_local_files, bool):
        raise TypeError('allow_local_files must be a boolean')
    if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) or not 0 < seconds <= MAX_SECONDS:
        raise ValueError(f'seconds must be between 0 and {MAX_SECONDS}')
    _validate_readonly_sql(sql)
    if not isinstance(allowed_paths, (list, tuple)):
        raise TypeError('allowed_paths must be a list or tuple of local file paths')
    if allow_local_files != bool(allowed_paths):
        raise ValueError('Local file access requires allow_local_files=True and explicit allowed_paths')
    approved = []
    for item in allowed_paths:
        raw = str(item)
        if '://' in raw or raw.startswith(('//', chr(92) * 2)):
            raise ValueError('Remote and network paths are not supported')
        resolved = Path(item).resolve(strict=True)
        if not resolved.is_file() or str(resolved).startswith(('//', chr(92) * 2)):
            raise ValueError('Approved paths must be regular local files')
        approved.append(resolved.as_posix())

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

    timer = None
    try:
        con.execute("SET allow_community_extensions = false")
        con.execute("SET autoinstall_known_extensions = false")
        con.execute("SET autoload_known_extensions = false")
        con.execute("SET memory_limit = '512MB'")
        con.execute("SET threads = 2")
        if approved:
            # SQL string literals, not interpolated unescaped path expressions.
            literals = ', '.join("'" + p.replace("'", "''") + "'" for p in approved)
            con.execute('SET allowed_paths = [' + literals + ']')
        con.execute('SET enable_external_access = false')
        con.execute('SET lock_configuration = true')
        timer = threading.Timer(seconds, con.interrupt)
        timer.daemon = True
        timer.start()
        cur = con.execute(sql, list(params))
        cols = [d[0] for d in (cur.description or [])]
        rows = cur.fetchmany(limit + 1)
        output_rows = [list(r) for r in rows[:limit]]
        for row in output_rows:
            _validate_output_value(row)
        return {'columns': cols, 'rows': output_rows, 'truncated': len(rows) > limit}
    except duckdb.Error as e:
        raise ValueError(f'DuckDB query failed: {e}') from e
    finally:
        if timer is not None:
            timer.cancel()
            timer.join()
        con.close()


def _read_sql_file(path: Path) -> str:
    resolved_sql = path.resolve(strict=True)
    if not resolved_sql.is_file() or resolved_sql.stat().st_size > MAX_SQL_BYTES:
        raise ValueError(f'SQL file must be a regular file <= {MAX_SQL_BYTES} bytes')
    return resolved_sql.read_text(encoding='utf-8')


def main():
    p = argparse.ArgumentParser(description='Guarded local read-only DuckDB runner (requires optional duckdb).')
    p.add_argument('sql_file', type=Path)
    p.add_argument('--database', default=':memory:', help='Optional DuckDB file path or :memory:')
    p.add_argument('--params', default='[]', help='JSON array of bind parameters')
    p.add_argument('--limit', type=int, default=1000)
    p.add_argument('--allow-local-files', action='store_true', help='Permit explicitly approved local files in reviewed SQL')
    p.add_argument('--allow-path', action='append', default=[], help='Approved local file path; repeat for each file')
    p.add_argument('--seconds', type=float, default=5)
    a = p.parse_args()
    try:
        sql_text = _read_sql_file(a.sql_file)
        parsed_params = json.loads(
            a.params,
            parse_float=Decimal,
            parse_int=Decimal,
            parse_constant=_reject_json_constant,
        )
        res = query(
            sql_text,
            database=a.database,
            limit=a.limit,
            params=parsed_params,
            allow_local_files=a.allow_local_files,
            allowed_paths=a.allow_path,
            seconds=a.seconds,
        )
        print(json.dumps(res, indent=2, default=str, allow_nan=False))
    except (OSError, ValueError, TypeError, ImportError) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
