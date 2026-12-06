"""Schema-independent CSV-to-XLSX generator with formula-injection safety and QA summary."""
import argparse
import csv
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

MAX_ROWS = 100_000
MAX_FIELD_SIZE = 1_048_576
FORMULA_PREFIXES = ('=', '+', '-', '@', '\t', '\r')
LEADING_ZERO_RE = re.compile(r'^0\d+$')
INT_RE = re.compile(r'^[+-]?\d+$')
DEC_RE = re.compile(r'^[+-]?(?:\d+\.?\d*|\.\d+)$')
DATE_ISO_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def _safe_header(header: str, index: int) -> str:
    h = header.strip()
    if not h:
        raise ValueError(f'Empty header at column {index + 1}')
    if h.startswith(FORMULA_PREFIXES):
        raise ValueError(f'Unsafe formula-prefixed header "{h}"')
    return h


def _infer_column_kinds(headers: list[str], rows: list[list[str]]) -> list[str]:
    kinds = []
    for idx in range(len(headers)):
        observed = set()
        for row in rows:
            val = row[idx].strip()
            if not val:
                continue
            if LEADING_ZERO_RE.match(val):
                observed.add('text')
                break
            if DATE_ISO_RE.match(val):
                try:
                    dt = date.fromisoformat(val)
                    if dt.year >= 1900:
                        observed.add('date')
                        continue
                except ValueError:
                    pass
            if INT_RE.match(val):
                observed.add('int')
                continue
            if DEC_RE.match(val):
                try:
                    d = Decimal(val)
                    if d.is_finite() and abs(d) <= Decimal('999999999999.9999'):
                        observed.add('decimal')
                        continue
                except InvalidOperation:
                    pass
            observed.add('text')
            break

        if not observed or 'text' in observed or ('date' in observed and len(observed) > 1):
            kinds.append('text')
        elif observed == {'date'}:
            kinds.append('date')
        elif observed == {'int'}:
            kinds.append('int')
        else:
            kinds.append('decimal')
    return kinds


def convert_csv_to_xlsx(source, destination, *, table_name='InputData', encoding='utf-8-sig', delimiter=','):
    """Convert an arbitrary CSV into a formatted Data + Summary + QA XLSX workbook (requires XlsxWriter)."""
    import xlsxwriter

    src = Path(source).resolve(strict=True)
    if not src.is_file():
        raise ValueError('Source CSV must be a regular file')
    dest_raw = Path(destination)
    if dest_raw.is_symlink():
        raise ValueError('Destination must not be a symlink')
    dest = dest_raw.resolve()
    if dest.suffix.lower() != '.xlsx' or dest.exists() or src == dest:
        raise ValueError('Choose a new .xlsx destination')
    if not dest.parent.is_dir():
        raise ValueError('Destination directory does not exist')
    if not re.match(r'^[A-Za-z_][A-Za-z0-9_]{0,60}$', table_name):
        raise ValueError('table_name must be alphanumeric/underscore starting with a letter')

    delim = '\t' if delimiter in ('\\t', 'tab') else delimiter
    prev_limit = csv.field_size_limit()
    csv.field_size_limit(MAX_FIELD_SIZE)
    try:
        with src.open(encoding=encoding, newline='') as f:
            reader = csv.reader(f, delimiter=delim, strict=True)
            raw_headers = next(reader, None)
            if not raw_headers:
                raise ValueError('CSV has no header row')
            headers = [_safe_header(h, i) for i, h in enumerate(raw_headers)]
            if len(set(headers)) != len(headers):
                raise ValueError('Duplicate column headers are not allowed')
            rows = []
            for row in reader:
                if len(row) != len(headers):
                    raise ValueError(f'Invalid column count near line {reader.line_num}')
                rows.append(row)
                if len(rows) > MAX_ROWS:
                    raise ValueError(f'Converter supports up to {MAX_ROWS:,} rows')
    finally:
        csv.field_size_limit(prev_limit)

    if not rows:
        raise ValueError('CSV contains no data rows')

    kinds = _infer_column_kinds(headers, rows)
    n_rows = len(rows)
    n_cols = len(headers)

    with dest.open('xb') as stream:
        try:
            with xlsxwriter.Workbook(stream, {'strings_to_formulas': False, 'strings_to_urls': False}) as wb:
                ws_data = wb.add_worksheet('Data')
                ws_sum = wb.add_worksheet('Summary')
                ws_qa = wb.add_worksheet('QA')

                fmt_title = wb.add_format({'bold': True, 'font_size': 15, 'font_color': '#16697A'})
                fmt_hdr = wb.add_format({'bold': True, 'bg_color': '#E8EEF2', 'border': 1})
                fmt_int = wb.add_format({'num_format': '#,##0'})
                fmt_dec = wb.add_format({'num_format': '#,##0.00;[Red](#,##0.00);0.00'})
                fmt_date = wb.add_format({'num_format': 'yyyy-mm-dd'})

                ws_data.add_table(
                    0,
                    0,
                    n_rows,
                    n_cols - 1,
                    {'name': table_name, 'columns': [{'header': h} for h in headers], 'style': 'Table Style Medium 2'},
                )
                for r_idx, row in enumerate(rows, 1):
                    for c_idx, raw in enumerate(row):
                        val = raw.strip()
                        kind = kinds[c_idx]
                        if not val:
                            ws_data.write_blank(r_idx, c_idx, None)
                        elif kind == 'int':
                            ws_data.write_number(r_idx, c_idx, int(val), fmt_int)
                        elif kind == 'decimal':
                            ws_data.write_number(r_idx, c_idx, float(Decimal(val)), fmt_dec)
                        elif kind == 'date':
                            dt = date.fromisoformat(val)
                            ws_data.write_datetime(r_idx, c_idx, datetime.combine(dt, datetime.min.time()), fmt_date)
                        else:
                            ws_data.write_string(r_idx, c_idx, raw)
                ws_data.freeze_panes(1, 0)
                ws_data.set_column(0, n_cols - 1, 16)

                ws_sum.write('A1', f'Dataset summary ({src.name})', fmt_title)
                ws_sum.write_row('A3', ['Column', 'Inferred type', 'Non-blank count', 'Sum', 'Average', 'Min', 'Max'], fmt_hdr)
                ws_sum.set_column(0, 6, 18)
                for i, (col, kind) in enumerate(zip(headers, kinds, strict=True), 4):
                    col_ref = f'{table_name}[{col}]'
                    ws_sum.write_string(i - 1, 0, col)
                    ws_sum.write_string(i - 1, 1, kind)
                    ws_sum.write_formula(i - 1, 2, f'=COUNTA({col_ref})')
                    if kind in ('int', 'decimal'):
                        fmt = fmt_int if kind == 'int' else fmt_dec
                        ws_sum.write_formula(i - 1, 3, f'=SUM({col_ref})', fmt)
                        ws_sum.write_formula(i - 1, 4, f'=IF(COUNT({col_ref})=0,NA(),AVERAGE({col_ref}))', fmt)
                        ws_sum.write_formula(i - 1, 5, f'=IF(COUNT({col_ref})=0,NA(),MIN({col_ref}))', fmt)
                        ws_sum.write_formula(i - 1, 6, f'=IF(COUNT({col_ref})=0,NA(),MAX({col_ref}))', fmt)
                    elif kind == 'date':
                        ws_sum.write_string(i - 1, 3, 'N/A')
                        ws_sum.write_string(i - 1, 4, 'N/A')
                        ws_sum.write_formula(i - 1, 5, f'=IF(COUNT({col_ref})=0,NA(),MIN({col_ref}))', fmt_date)
                        ws_sum.write_formula(i - 1, 6, f'=IF(COUNT({col_ref})=0,NA(),MAX({col_ref}))', fmt_date)
                    else:
                        for c in range(3, 7):
                            ws_sum.write_string(i - 1, c, 'N/A')

                ws_qa.write('A1', 'Workbook QA checks', fmt_title)
                ws_qa.write_row('A3', ['Check', 'Result / Formula'], fmt_hdr)
                ws_qa.write_string('A4', 'Source rows imported')
                ws_qa.write_number('B4', n_rows, fmt_int)
                ws_qa.write_string('A5', 'Table rows (recalculate in Excel)')
                ws_qa.write_formula('B5', f'=ROWS({table_name})', fmt_int)
                ws_qa.write_string('A6', 'Note')
                ws_qa.write_string('B6', 'Open in Excel Desktop to recalculate live formulas; strings written safely.')
                ws_qa.set_column(0, 1, 38)
        except Exception:
            stream.close()
            dest.unlink(missing_ok=True)
            raise

    return {'rows': n_rows, 'columns': dict(zip(headers, kinds, strict=True)), 'output': str(dest)}


def main():
    p = argparse.ArgumentParser(description='Convert any CSV into a formatted multi-sheet XLSX workbook (requires XlsxWriter).')
    p.add_argument('csv', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--table-name', default='InputData')
    p.add_argument('--encoding', default='utf-8-sig')
    p.add_argument('--delimiter', default=',')
    a = p.parse_args()
    try:
        import json

        print(json.dumps(convert_csv_to_xlsx(a.csv, a.output, table_name=a.table_name, encoding=a.encoding, delimiter=a.delimiter), indent=2))
    except (OSError, ValueError, ImportError, InvalidOperation, csv.Error) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
