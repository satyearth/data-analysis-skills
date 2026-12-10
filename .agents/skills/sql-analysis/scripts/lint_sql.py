"""Static SQL safety, correctness, and dialect-portability linter (no database execution)."""
import argparse
import json
import re
from pathlib import Path

MAX_SQL_BYTES = 1024 * 1024
MUTATION_RE = re.compile(
    r'\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|MERGE|ATTACH|DETACH|PRAGMA|GRANT|REVOKE|COPY|CALL|LOAD|INSTALL|EXPORT|IMPORT|SET|USE)\b',
    re.IGNORECASE,
)
DYNAMIC_EXEC_RE = re.compile(r'\b(EXECUTE\s+IMMEDIATE|EXEC\s*\(|sp_executesql)\b', re.IGNORECASE)
FSTRING_SQL_RE = re.compile(r'\{[A-Za-z_][A-Za-z0-9_]*\}')
SELECT_STAR_RE = re.compile(r'\bSELECT\s+(?:DISTINCT\s+)?\*(?!\s*\))', re.IGNORECASE)
NOT_IN_SUBQUERY_RE = re.compile(r'\bNOT\s+IN\s*\(\s*SELECT\b', re.IGNORECASE)
UNION_PLAIN_RE = re.compile(r'\bUNION\b(?!\s+ALL\b)', re.IGNORECASE)
DIV_UNSAFE_RE = re.compile(r'(?<!\*)\b[A-Za-z_][A-Za-z0-9_\.]*\s*/\s*[A-Za-z_][A-Za-z0-9_\.]*\b')
NON_SARGABLE_WHERE_RE = re.compile(r'\bWHERE\b[^\n;]*\b(YEAR|MONTH|LOWER|UPPER|CAST|SUBSTR|SUBSTRING)\s*\(', re.IGNORECASE)
DOLLAR_QUOTE_RE = re.compile(r'\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$')

DIALECT_MARKERS = {
    'PostgreSQL/DuckDB': re.compile(r'\b(ILIKE|DISTINCT\s+ON|DATE_TRUNC|STRING_AGG|GENERATE_SERIES)\b', re.IGNORECASE),
    'SQL Server (T-SQL)': re.compile(r'\b(TOP\s+\d+|DATETRUNC|DATEADD|DATEDIFF|ISNULL|STRING_SPLIT)\b', re.IGNORECASE),
    'SQLite': re.compile(r'\b(strftime|TOTAL\s*\(|sqlite_master)\b', re.IGNORECASE),
    'BigQuery': re.compile(r'\b(SAFE_DIVIDE|UNNEST|FORMAT_DATE)\b', re.IGNORECASE),
    'Snowflake': re.compile(r'\b(IFF|FLATTEN|TRY_TO_NUMBER)\b', re.IGNORECASE),
    'Analytical (Snowflake/DuckDB/BigQuery)': re.compile(r'\bQUALIFY\b', re.IGNORECASE),
}


def _strip_sql_comments_and_strings(sql: str) -> tuple[str, list[str]]:
    """Strip SQL comments and string literals, returning cleaned SQL and extracted string tokens."""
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


def lint_sql(sql: str, *, allow_writes: bool = False) -> dict:
    """Lint SQL statically for mutation/injection risks, correctness traps, and dialect markers."""
    if not isinstance(sql, str):
        raise TypeError('SQL input must be a string')
    if not sql or not sql.strip():
        raise ValueError('SQL input is empty')
    if len(sql.encode('utf-8')) > MAX_SQL_BYTES:
        raise ValueError(f'SQL exceeds {MAX_SQL_BYTES} byte limit')

    cleaned, literals = _strip_sql_comments_and_strings(sql)
    stripped = cleaned.strip()
    if not stripped:
        raise ValueError('SQL contains only comments/whitespace')

    errors = []
    warnings = []

    statements = [s.strip() for s in stripped.split(';') if s.strip()]
    if len(statements) > 1:
        errors.append(f'Multiple SQL statements ({len(statements)}) found; execute one reviewed statement at a time')

    if not allow_writes:
        mutations = sorted({m.group(1).upper() for m in MUTATION_RE.finditer(cleaned)})
        if mutations:
            errors.append('Disallowed mutating/DDL/control keyword(s) in read-only lint: ' + ', '.join(mutations))

    if DYNAMIC_EXEC_RE.search(cleaned):
        errors.append('Dynamic SQL execution pattern detected; use static parameterized queries')

    if FSTRING_SQL_RE.search(cleaned):
        errors.append('Unbound "{name}" template placeholder detected in SQL; use engine bind parameters (?, $1, @p)')

    if any(lit.startswith("'%") for lit in literals):
        warnings.append("Leading wildcard LIKE '%...' disables standard B-tree index seek")

    if SELECT_STAR_RE.search(cleaned):
        warnings.append('SELECT * found; list explicit output columns to protect schema stability and performance')

    if NOT_IN_SUBQUERY_RE.search(cleaned):
        warnings.append('NOT IN (SELECT ...) returns empty set if subquery yields NULL; prefer NOT EXISTS')

    if UNION_PLAIN_RE.search(cleaned):
        warnings.append('UNION deduplicates via sort/hash; use UNION ALL when sets are disjoint or duplicates should remain')

    if DIV_UNSAFE_RE.search(cleaned) and 'NULLIF' not in cleaned.upper() and 'CASE' not in cleaned.upper() and 'SAFE_DIVIDE' not in cleaned.upper():
        warnings.append('Division "/" without NULLIF/CASE/SAFE_DIVIDE risks zero-division or integer truncation')

    if NON_SARGABLE_WHERE_RE.search(cleaned):
        warnings.append('Function wrapped around column in WHERE clause may prevent index/partition pruning (non-sargable)')

    detected_dialects = [name for name, pat in DIALECT_MARKERS.items() if pat.search(cleaned)]

    return {
        'passed': not errors,
        'errors': errors,
        'warnings': warnings,
        'detected_dialects': detected_dialects or ['No known dialect marker'],
        'note': 'Static SQL lint only; does not prove database schema compatibility or runtime execution.',
    }


def main():
    p = argparse.ArgumentParser(description='Static SQL safety, bug-pattern, and dialect-portability linter.')
    p.add_argument('sql_file', type=Path)
    p.add_argument('--allow-writes', action='store_true', help='Allow DDL/DML keywords when linting reviewed migration scripts')
    p.add_argument('--fail-on-error', action='store_true', help='Exit with status 2 if lint errors are found')
    p.add_argument('--strict', action='store_true', help='Also exit with status 2 on warnings when --fail-on-error is set')
    a = p.parse_args()
    try:
        sql_text = a.sql_file.resolve(strict=True).read_text(encoding='utf-8-sig')
        res = lint_sql(sql_text, allow_writes=a.allow_writes)
        print(json.dumps(res, indent=2))
        failed = (not res['passed']) or (a.strict and bool(res['warnings']))
        if a.fail_on_error and failed:
            raise SystemExit(2)
    except (OSError, ValueError) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
