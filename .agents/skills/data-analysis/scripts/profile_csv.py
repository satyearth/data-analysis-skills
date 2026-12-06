import argparse, csv, json
from collections import Counter
from pathlib import Path

def profile(path, limit=10000):
    if limit < 1: raise ValueError('limit must be positive')
    with open(path, encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f, strict=True)
        headers = next(reader, None)
        if not headers or any(not h.strip() for h in headers) or len(set(headers)) != len(headers):
            raise ValueError('Missing, empty or duplicate headers')
        missing = Counter(); distinct = [set() for _ in headers]; duplicates = 0; seen = set(); count = 0; truncated = False
        for row in reader:
            if count >= limit:
                truncated = True; break
            if len(row) != len(headers): raise ValueError(f'Invalid row width near line {reader.line_num}')
            count += 1; key = tuple(row)
            if key in seen: duplicates += 1
            seen.add(key)
            for i, value in enumerate(row):
                if not value.strip(): missing[headers[i]] += 1
                else: distinct[i].add(value)
        return {'rows_profiled': count, 'truncated': truncated, 'duplicate_rows_in_sample': duplicates, 'columns': [{'name': h, 'blank': missing[h], 'distinct_nonblank': len(distinct[i])} for i,h in enumerate(headers)]}

def main():
    p=argparse.ArgumentParser(description='Local bounded CSV profile; no raw values returned.'); p.add_argument('csv', type=Path); p.add_argument('--limit',type=int,default=10000); a=p.parse_args()
    try: print(json.dumps(profile(a.csv,a.limit),indent=2))
    except (ValueError, OSError, csv.Error) as e: p.exit(1,f'Error: {e}\n')
if __name__=='__main__': main()
