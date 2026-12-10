"""Summarize signed sales CSV rows using exact Decimal arithmetic."""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

MAX_ROWS = 2_000_000
MAX_FIELD_SIZE = 1_048_576
MAX_DECIMAL_DIGITS = 1000
MAX_DECIMAL_EXPONENT = 1000


def _decimal_add(a: Decimal, b: Decimal) -> Decimal:
    min_exp = min(a.as_tuple().exponent, b.as_tuple().exponent)
    max_adjusted = max(a.adjusted(), b.adjusted())
    with localcontext() as ctx:
        ctx.prec = max(28, max_adjusted - min_exp + 3)
        return a + b


def _decimal_sub(a: Decimal, b: Decimal) -> Decimal:
    return _decimal_add(a, b.copy_negate())


def _decimal_div(a: Decimal, b: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = max(50, len(a.as_tuple().digits) + len(b.as_tuple().digits) + 10)
        return a / b


def _validate_amount(value: Decimal) -> None:
    if not value.is_finite():
        raise ValueError('Nonfinite amount')
    if (len(value.as_tuple().digits) > MAX_DECIMAL_DIGITS
            or abs(value.as_tuple().exponent) > MAX_DECIMAL_EXPONENT):
        raise ValueError('Amount precision or exponent exceeds supported limit')


def _id_digest(order_id: str) -> bytes:
    return hashlib.blake2b(order_id.encode('utf-8'), digest_size=12).digest()


def summarize(path, max_rows=MAX_ROWS):
    """Aggregate revenue, cost, profit, distinct orders, and zero-safe margin by region."""
    if not isinstance(max_rows, int) or isinstance(max_rows, bool) or max_rows < 1:
        raise ValueError('max_rows must be a positive integer')
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError('CSV path must be a regular file')

    totals = defaultdict(lambda: [Decimal(0), Decimal(0), set()])
    orders = set()
    revenue = cost = Decimal(0)
    count = 0

    prev_limit = csv.field_size_limit()
    csv.field_size_limit(MAX_FIELD_SIZE)
    try:
        with path.open(encoding='utf-8-sig', newline='') as f:
            r = csv.DictReader(f, strict=True)
            required = {'order_id', 'date', 'region', 'product', 'revenue', 'cost'}
            if (
                not r.fieldnames
                or any(not h.strip() for h in r.fieldnames)
                or not required.issubset(r.fieldnames)
                or len(set(r.fieldnames)) != len(r.fieldnames)
            ):
                raise ValueError('Missing or duplicate columns')
            for row in r:
                if count >= max_rows:
                    raise ValueError(f'Row limit exceeded ({max_rows:,})')
                if None in row or any(v is None for v in row.values()) or any(row[k] is None or not row[k].strip() for k in required):
                    raise ValueError(f'Invalid row {r.line_num}')
                date.fromisoformat(row['date'])
                if any(len(row[k].strip()) > 4096 for k in ('revenue', 'cost')):
                    raise ValueError('Amount exceeds supported input length')
                rev = Decimal(row['revenue'])
                c = Decimal(row['cost'])
                _validate_amount(rev)
                _validate_amount(c)
                count += 1
                revenue = _decimal_add(revenue, rev)
                cost = _decimal_add(cost, c)
                oid = _id_digest(row['order_id'])
                orders.add(oid)
                group = totals[row['region']]
                group[0] = _decimal_add(group[0], rev)
                group[1] = _decimal_add(group[1], c)
                group[2].add(oid)
    finally:
        csv.field_size_limit(prev_limit)

    def metrics(r_val, c_val, o_set):
        profit = _decimal_sub(r_val, c_val)
        return {
            'revenue': str(r_val),
            'cost': str(c_val),
            'profit': str(profit),
            'orders': len(o_set),
            'margin': str(_decimal_div(profit, r_val)) if r_val else None,
        }

    return {
        'rows': count,
        'overall': metrics(revenue, cost, orders),
        'by_region': {k: metrics(*v) for k, v in sorted(totals.items())},
    }


def main():
    p = argparse.ArgumentParser(description='Summarize signed sales lines using Decimal amounts.')
    p.add_argument('csv')
    a = p.parse_args()
    try:
        print(json.dumps(summarize(a.csv), indent=2))
    except (OSError, ValueError, InvalidOperation, csv.Error) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
