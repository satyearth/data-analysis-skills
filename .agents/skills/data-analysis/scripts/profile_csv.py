"""Bounded local CSV profiler returning schema, blank, and distinct counts."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

MAX_LIMIT = 100_000
MAX_CELLS = 2_000_000
MAX_FIELD_SIZE = 1_048_576
MAX_DISTINCT_TRACKED = 50_000
AUTO_ENCODINGS = ('utf-8-sig', 'cp1252', 'latin-1')
SNIFF_DELIMITERS = ',;\t|'


def _digest(value: str) -> bytes:
    return hashlib.blake2b(value.encode('utf-8', errors='surrogatepass'), digest_size=16).digest()


def _detect_encoding(path: Path) -> str:
    for enc in AUTO_ENCODINGS:
        try:
            with path.open(encoding=enc, newline='') as f:
                f.read(65_536)
            return enc
        except UnicodeDecodeError:
            continue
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


def profile(path, limit=10000, encoding='utf-8-sig', delimiter=','):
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
            missing = Counter()
            distinct = [set() for _ in headers]
            distinct_capped = [False for _ in headers]
            seen = set()
            duplicates = 0
            count = 0
            truncated = False
            max_rows_by_cells = max(1, MAX_CELLS // len(headers))
            effective_limit = min(limit, max_rows_by_cells)
            for row in reader:
                if count >= effective_limit:
                    truncated = True
                    break
                if len(row) != len(headers):
                    raise ValueError(f'Invalid row width near line {reader.line_num}')
                count += 1
                row_hash = _digest('\x1f'.join(row))
                if row_hash in seen:
                    duplicates += 1
                else:
                    seen.add(row_hash)
                for i, value in enumerate(row):
                    if not value.strip():
                        missing[headers[i]] += 1
                    elif not distinct_capped[i]:
                        if len(distinct[i]) >= MAX_DISTINCT_TRACKED:
                            distinct_capped[i] = True
                        else:
                            distinct[i].add(_digest(value))
            columns = []
            for i, h in enumerate(headers):
                col = {'name': h, 'blank': missing[h], 'distinct_nonblank': len(distinct[i])}
                if distinct_capped[i]:
                    col['distinct_capped'] = True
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
    a = p.parse_args()
    try:
        print(json.dumps(profile(a.csv, a.limit, a.encoding, a.delimiter), indent=2))
    except (ValueError, OSError, UnicodeDecodeError, csv.Error) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
