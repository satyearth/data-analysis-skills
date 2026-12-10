"""Schema-independent CSV-to-XLSX generator with formula-injection safety, optional chart, and QA summary."""
import argparse
import csv
import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

MAX_ROWS = 100_000
MAX_COLUMNS = 16_384
MAX_FIELD_SIZE = 1_048_576
MAX_TEXT_CHARS = 32_767
MAX_HEADER_CHARS = 255
FORMULA_PREFIXES = ('=', '+', '-', '@', '\t', '\r')
LEADING_ZERO_RE = re.compile(r'^0\d+$')
INT_RE = re.compile(r'^[+-]?\d+$')
DEC_RE = re.compile(r'^[+-]?(?:\d+\.?\d*|\.\d+)$')
DATE_ISO_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
CELL_REF_RE = re.compile(r'^(?:[A-Za-z]{1,3}\d+|R\d*C\d*|[RC])$', re.IGNORECASE)


def _safe_header(header: str, index: int) -> str:
    h = header.strip()
    if not h:
        raise ValueError(f'Empty header at column {index + 1}')
    if h.startswith(FORMULA_PREFIXES):
        raise ValueError(f'Unsafe formula-prefixed header "{h}"')
    if len(h) > MAX_HEADER_CHARS:
        raise ValueError(f'Header at column {index + 1} exceeds {MAX_HEADER_CHARS} characters')
    return h


def _check_write(result, context: str) -> None:
    if isinstance(result, int) and result < 0:
        raise OSError(f'XlsxWriter failed while {context} (code {result})')


def _excel_safe_decimal(value: Decimal) -> bool:
    # Keep nonzero values outside Excel's normal numeric range as text.
    return (
        value.is_finite()
        and len(value.as_tuple().digits) <= 15
        and (value == 0 or Decimal('2.2250738585072e-308') <= value.copy_abs() <= Decimal('9.99999999999999e307'))
    )


def _escape_structured_col(col: str) -> str:
    """Escape Excel structured-reference special characters inside Table[col]."""
    out = col.replace("'", "''")
    for ch in ('[', ']', '#'):
        out = out.replace(ch, f"'{ch}")
    return out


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
                try:
                    d = Decimal(val)
                    observed.add('int' if _excel_safe_decimal(d) else 'text')
                except InvalidOperation:
                    observed.add('text')
                continue
            if DEC_RE.match(val):
                try:
                    d = Decimal(val)
                    if _excel_safe_decimal(d) and abs(d) <= Decimal('999999999999.9999'):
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


def convert_csv_to_xlsx(source, destination, *, table_name='InputData', encoding='utf-8-sig', delimiter=',', chart=False):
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
    if not re.match(r'^[A-Za-z_][A-Za-z0-9_]{0,60}$', table_name) or CELL_REF_RE.match(table_name):
        raise ValueError('table_name must be a valid Excel Table identifier (not a cell reference)')

    delim = '\t' if delimiter in ('\\t', 'tab') else delimiter
    prev_limit = csv.field_size_limit()
    csv.field_size_limit(MAX_FIELD_SIZE)
    try:
        with src.open(encoding=encoding, newline='') as f:
            reader = csv.reader(f, delimiter=delim, strict=True)
            raw_headers = next(reader, None)
            if not raw_headers:
                raise ValueError('CSV has no header row')
            if len(raw_headers) > MAX_COLUMNS:
                raise ValueError(f'CSV exceeds Excel worksheet column limit ({MAX_COLUMNS:,})')
            headers = [_safe_header(h, i) for i, h in enumerate(raw_headers)]
            if len(set(headers)) != len(headers) or len({h.casefold() for h in headers}) != len(headers):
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

                _check_write(ws_data.add_table(
                    0,
                    0,
                    n_rows,
                    n_cols - 1,
                    {'name': table_name, 'columns': [{'header': h} for h in headers], 'style': 'Table Style Medium 2'},
                ), 'adding the Data table')
                for r_idx, row in enumerate(rows, 1):
                    for c_idx, raw in enumerate(row):
                        val = raw.strip()
                        kind = kinds[c_idx]
                        if not val:
                            _check_write(ws_data.write_blank(r_idx, c_idx, None), f'writing blank cell {r_idx + 1},{c_idx + 1}')
                        elif kind == 'int':
                            _check_write(ws_data.write_number(r_idx, c_idx, int(val), fmt_int), f'writing integer cell {r_idx + 1},{c_idx + 1}')
                        elif kind == 'decimal':
                            _check_write(ws_data.write_number(r_idx, c_idx, float(Decimal(val)), fmt_dec), f'writing decimal cell {r_idx + 1},{c_idx + 1}')
                        elif kind == 'date':
                            dt = date.fromisoformat(val)
                            _check_write(ws_data.write_datetime(r_idx, c_idx, datetime.combine(dt, datetime.min.time()), fmt_date), f'writing date cell {r_idx + 1},{c_idx + 1}')
                        else:
                            if len(raw) > MAX_TEXT_CHARS:
                                raise ValueError(f'Cell text exceeds Excel limit ({MAX_TEXT_CHARS:,})')
                            _check_write(ws_data.write_string(r_idx, c_idx, raw), f'writing text cell {r_idx + 1},{c_idx + 1}')
                _check_write(ws_data.freeze_panes(1, 0), 'freezing Data panes')
                _check_write(ws_data.set_column(0, n_cols - 1, 16), 'setting Data columns')

                _check_write(ws_sum.write('A1', f'Dataset summary ({src.name})', fmt_title), 'writing Summary title')
                _check_write(ws_sum.write_row('A3', ['Column', 'Inferred type', 'Non-blank count', 'Sum', 'Average', 'Min', 'Max'], fmt_hdr), 'writing Summary headers')
                _check_write(ws_sum.set_column(0, 6, 18), 'setting Summary columns')
                numeric_summary_rows = []
                for i, (col, kind) in enumerate(zip(headers, kinds, strict=True), 4):
                    col_ref = f'{table_name}[{_escape_structured_col(col)}]'
                    _check_write(ws_sum.write_string(i - 1, 0, col), f'writing summary column {col}')
                    _check_write(ws_sum.write_string(i - 1, 1, kind), f'writing summary type {col}')
                    _check_write(ws_sum.write_formula(i - 1, 2, f'=COUNTA({col_ref})'), f'writing summary count {col}')
                    if kind in ('int', 'decimal'):
                        numeric_summary_rows.append(i)
                        fmt = fmt_int if kind == 'int' else fmt_dec
                        _check_write(ws_sum.write_formula(i - 1, 3, f'=SUM({col_ref})', fmt), f'writing summary sum {col}')
                        _check_write(ws_sum.write_formula(i - 1, 4, f'=IF(COUNT({col_ref})=0,NA(),AVERAGE({col_ref}))', fmt), f'writing summary average {col}')
                        _check_write(ws_sum.write_formula(i - 1, 5, f'=IF(COUNT({col_ref})=0,NA(),MIN({col_ref}))', fmt), f'writing summary min {col}')
                        _check_write(ws_sum.write_formula(i - 1, 6, f'=IF(COUNT({col_ref})=0,NA(),MAX({col_ref}))', fmt), f'writing summary max {col}')
                    elif kind == 'date':
                        _check_write(ws_sum.write_string(i - 1, 3, 'N/A'), f'writing summary date {col}')
                        _check_write(ws_sum.write_string(i - 1, 4, 'N/A'), f'writing summary date {col}')
                        _check_write(ws_sum.write_formula(i - 1, 5, f'=IF(COUNT({col_ref})=0,NA(),MIN({col_ref}))', fmt_date), f'writing summary date min {col}')
                        _check_write(ws_sum.write_formula(i - 1, 6, f'=IF(COUNT({col_ref})=0,NA(),MAX({col_ref}))', fmt_date), f'writing summary date max {col}')
                    else:
                        for c in range(3, 7):
                            _check_write(ws_sum.write_string(i - 1, c, 'N/A'), f'writing summary text {col}')

                if chart and numeric_summary_rows:
                    col_chart = wb.add_chart({'type': 'column'})
                    col_chart.show_hidden_data()
                    helper_start = 3
                    for chart_row, summary_row in enumerate(numeric_summary_rows, helper_start):
                        col_name = headers[summary_row - 4]
                        _check_write(ws_sum.write_string(chart_row, 7, col_name), f'writing chart category {col_name}')
                        _check_write(ws_sum.write_formula(chart_row, 8, f'=D{summary_row}', fmt_dec), f'writing chart value {col_name}')
                    helper_end = helper_start + len(numeric_summary_rows) - 1
                    _check_write(ws_sum.set_column(7, 8, None, None, {'hidden': True}), 'hiding chart helper columns')
                    _check_write(col_chart.add_series({
                        'name': 'Sum',
                        'categories': ['Summary', helper_start, 7, helper_end, 7],
                        'values': ['Summary', helper_start, 8, helper_end, 8],
                        'fill': {'color': '#16697A'},
                    }), 'adding chart series')
                    _check_write(col_chart.set_title({'name': f'{src.name} Numeric Column Sums'}), 'setting chart title')
                    _check_write(col_chart.set_y_axis({'name': 'Total'}), 'setting chart y-axis')
                    _check_write(col_chart.set_legend({'none': True}), 'setting chart legend')
                    _check_write(ws_sum.insert_chart(f'A{len(headers) + 6}', col_chart, {'x_scale': 1.25, 'y_scale': 1.15}), 'inserting chart')

                _check_write(ws_qa.write('A1', 'Workbook QA checks', fmt_title), 'writing QA title')
                _check_write(ws_qa.write_row('A3', ['Check', 'Result / Formula'], fmt_hdr), 'writing QA headers')
                _check_write(ws_qa.write_string('A4', 'Source rows imported'), 'writing QA source rows')
                _check_write(ws_qa.write_number('B4', n_rows, fmt_int), 'writing QA source row count')
                _check_write(ws_qa.write_string('A5', 'Table rows (recalculate in Excel)'), 'writing QA table rows')
                first_col_ref = f'{table_name}[{_escape_structured_col(headers[0])}]'
                _check_write(ws_qa.write_formula('B5', f'=ROWS({first_col_ref})', fmt_int), 'writing QA table formula')
                _check_write(ws_qa.write_string('A6', 'Row reconciliation'), 'writing QA reconciliation')
                _check_write(ws_qa.write_formula('B6', '=IF(B4=B5,"MATCH","MISMATCH")'), 'writing QA reconciliation formula')
                _check_write(ws_qa.write_string('A7', 'Note'), 'writing QA note')
                _check_write(ws_qa.write_string('B7', 'Open in Excel Desktop to recalculate live formulas; strings written safely.'), 'writing QA note text')
                _check_write(ws_qa.set_column(0, 1, 38), 'setting QA columns')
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
    p.add_argument('--chart', action='store_true', help='Insert a column chart of numeric sums on the Summary tab')
    a = p.parse_args()
    try:
        print(
            json.dumps(
                convert_csv_to_xlsx(
                    a.csv,
                    a.output,
                    table_name=a.table_name,
                    encoding=a.encoding,
                    delimiter=a.delimiter,
                    chart=a.chart,
                ),
                indent=2,
            )
        )
    except (OSError, ValueError, ImportError, InvalidOperation, csv.Error) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
