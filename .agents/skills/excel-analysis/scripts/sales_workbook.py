"""Create an illustrative XLSX workbook from the documented sales CSV schema."""
import argparse
import csv
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

MAX_ROWS = 100_000
MAX_FIELD_SIZE = 1_048_576
MAX_TEXT_CHARS = 32_767
MAX_AMOUNT = Decimal('999999999999.99')
MAX_TOTAL = Decimal('9999999999999.99')
CENT = Decimal('0.01')
FORMULA_PREFIXES = ('=', '+', '-', '@', '\t', '\r')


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
        ctx.prec = 50
        return a / b


def _check_write(result, context: str) -> None:
    if isinstance(result, int) and result < 0:
        raise OSError(f'XlsxWriter failed while {context} (code {result})')


def _parse_amount(raw: str) -> Decimal:
    value = Decimal(raw)
    if not value.is_finite() or value.copy_abs() > MAX_AMOUNT:
        raise ValueError('Amounts must be finite, cent-precision and within supported range')
    # Normalize exact cent amounts before summation, including zero with a large exponent.
    with localcontext() as ctx:
        ctx.prec = 28
        normalized = value.quantize(CENT)
    if value != normalized:
        raise ValueError('Amounts must be finite, cent-precision and within supported range')
    return normalized


def _validate_headers(cols):
    for h in cols:
        if h.startswith(FORMULA_PREFIXES):
            raise ValueError(f'Unsafe formula-prefixed header: {h}')


def build(source, destination):
    """Build a formatted two-sheet XLSX workbook using XlsxWriter without evaluating formulas."""
    import xlsxwriter

    source = Path(source).resolve(strict=True)
    if not source.is_file():
        raise ValueError('Source CSV must be a regular file')
    dest_raw = Path(destination)
    if dest_raw.is_symlink():
        raise ValueError('Destination must not be a symlink')
    destination = dest_raw.resolve()
    if destination.suffix.lower() != '.xlsx' or destination.exists() or source == destination:
        raise ValueError('Choose a new .xlsx destination')
    if not destination.parent.is_dir():
        raise ValueError('Destination directory does not exist')

    cols = ['order_id', 'date', 'region', 'product', 'revenue', 'cost']
    _validate_headers(cols)
    rows = []
    prev_limit = csv.field_size_limit()
    csv.field_size_limit(MAX_FIELD_SIZE)
    try:
        with source.open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f, strict=True)
            if (
                not reader.fieldnames
                or any(not h.strip() for h in reader.fieldnames)
                or not set(cols).issubset(reader.fieldnames)
                or len(set(reader.fieldnames)) != len(reader.fieldnames)
            ):
                raise ValueError('Invalid header')
            for r in reader:
                if None in r or any(v is None for v in r.values()) or any(r[k] is None or not r[k].strip() for k in cols):
                    raise ValueError(f'Invalid row {reader.line_num}')
                amounts = [_parse_amount(r[k]) for k in cols[-2:]]
                dt = date.fromisoformat(r['date'])
                if dt.year < 1900:
                    raise ValueError('Date predates Excel date range')
                rows.append((r['order_id'], dt, r['region'], r['product'], *amounts))
                if len(rows) > MAX_ROWS:
                    raise ValueError(f'Sample helper supports up to {MAX_ROWS:,} rows')
    finally:
        csv.field_size_limit(prev_limit)

    if not rows:
        raise ValueError('No records')
    rev = Decimal(0)
    cost = Decimal(0)
    for row in rows:
        rev = _decimal_add(rev, row[4])
        cost = _decimal_add(cost, row[5])
    profit = _decimal_sub(rev, cost)
    # Cached monetary values must fit Excel's 15-significant-digit cent budget.
    if any(value.copy_abs() > MAX_TOTAL for value in (rev, cost, profit)):
        raise ValueError('Sales totals exceed supported Excel cent-precision range')

    # Exclusive creation prevents accidental overwrite; remove partial output on failure.
    with destination.open('xb') as stream:
        try:
            with xlsxwriter.Workbook(stream, {'strings_to_formulas': False, 'strings_to_urls': False}) as w:
                data = w.add_worksheet('Sales')
                overview = w.add_worksheet('Summary')
                money = w.add_format({'num_format': '#,##0.00;[Red](#,##0.00);–'})
                dates = w.add_format({'num_format': 'yyyy-mm-dd'})
                pct = w.add_format({'num_format': '0.0%'})
                title = w.add_format({'bold': True, 'font_size': 16, 'font_color': '#16697A'})
                _check_write(data.add_table(0, 0, len(rows), 5, {'name': 'SalesData', 'columns': [{'header': c} for c in cols], 'style': 'Table Style Medium 2'}), 'adding Sales table')
                for i, r in enumerate(rows, 1):
                    if len(r[0]) > MAX_TEXT_CHARS or len(r[2]) > MAX_TEXT_CHARS or len(r[3]) > MAX_TEXT_CHARS:
                        raise ValueError(f'Cell text exceeds Excel limit ({MAX_TEXT_CHARS:,})')
                    _check_write(data.write_string(i, 0, r[0]), 'writing order ID')
                    _check_write(data.write_datetime(i, 1, datetime.combine(r[1], datetime.min.time()), dates), 'writing order date')
                    _check_write(data.write_string(i, 2, r[2]), 'writing region')
                    _check_write(data.write_string(i, 3, r[3]), 'writing product')
                    _check_write(data.write_number(i, 4, float(r[4]), money), 'writing revenue')
                    _check_write(data.write_number(i, 5, float(r[5]), money), 'writing cost')
                _check_write(data.set_column(0, 3, 17), 'setting Sales text columns')
                _check_write(data.set_column(4, 5, 16), 'setting Sales amount columns')
                _check_write(data.freeze_panes(1, 0), 'freezing Sales panes')
                _check_write(overview.write('A1', 'Sales summary', title), 'writing Summary title')
                _check_write(overview.set_column('A:A', 22), 'setting Summary label column')
                _check_write(overview.set_column('B:B', 18), 'setting Summary value column')
                for i, (label, formula, value, fmt) in enumerate([
                    ('Net revenue', '=SUM(SalesData[revenue])', float(rev), money),
                    ('Cost', '=SUM(SalesData[cost])', float(cost), money),
                    ('Gross profit', '=B3-B4', float(profit), money),
                    ('Gross margin', '=IF(B3=0,NA(),B5/B3)', float(_decimal_div(profit, rev)) if rev else '#N/A', pct),
                ], 2):
                    _check_write(overview.write(i, 0, label), f'writing {label} label')
                    _check_write(overview.write_formula(i, 1, formula, fmt, value), f'writing {label} formula')
                _check_write(overview.write('A8', 'Signed amounts; returns included.'), 'writing Summary note')
                _check_write(overview.write('A9', 'Currency not specified by input.'), 'writing Summary currency note')
        except Exception:
            stream.close()
            destination.unlink(missing_ok=True)
            raise


def main():
    p = argparse.ArgumentParser(description='Create an illustrative XLSX from the documented sales CSV schema (requires XlsxWriter).')
    p.add_argument('csv')
    p.add_argument('output')
    a = p.parse_args()
    try:
        build(a.csv, a.output)
    except (ValueError, OSError, ImportError, InvalidOperation, csv.Error) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
