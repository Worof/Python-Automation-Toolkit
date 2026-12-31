"""Combine Excel and CSV files with matching columns into one table."""

from __future__ import annotations

import argparse
import csv
import os
from datetime import date, datetime
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

from .._common import atomic_path, is_off_limits, require_directory, warn

EXCEL = (".xlsx", ".xlsm")
TEXT = (".csv", ".tsv")
SOURCE_COLUMN = "Source"
EXCEL_ROWS = 1_048_576


def list_tables(folder: str) -> List[str]:
    return [
        name for name in sorted(os.listdir(folder)) if name.lower().endswith(EXCEL + TEXT + (".xls",)) and not is_off_limits(name)
    ]


def read_text_table(path: str) -> List[list]:
    """Read a CSV or TSV, working out its encoding and separator."""
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1256", errors="replace")  # older Arabic Windows; same as cp1252 for plain English
    if path.lower().endswith(".tsv"):
        separator = "\t"
    else:
        first_line = text.split("\n", 1)[0]
        separator = max(",;\t|", key=first_line.count)
    # Values stay as text on purpose: turning them into numbers would drop
    # the leading zero from phone numbers and codes.
    return list(csv.reader(text.splitlines(keepends=True), delimiter=separator))


def read_tables(path: str) -> Iterator[Tuple[str, List[list]]]:
    """Yield (sheet name, rows) for every sheet. Text files have one, named ""."""
    if path.lower().endswith(TEXT):
        yield "", read_text_table(path)
        return
    if not path.lower().endswith(EXCEL):
        raise ValueError("this is the old .xls format. Save it as .xlsx in Excel first")
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    try:
        for sheet in book.worksheets:
            yield sheet.title, [list(row) for row in sheet.iter_rows(values_only=True)]
    finally:
        book.close()


def _clean(rows: Sequence[list]) -> List[list]:
    return [list(row) for row in rows if any(value not in (None, "") for value in row)]


def _headers(row: Sequence[object]) -> List[str]:
    """Give every column a unique name, even if the file didn't."""
    names: List[str] = []
    for number, value in enumerate(row, start=1):
        base = str(value).strip() if value not in (None, "") else f"Column {number}"
        name, copy = base, 2
        while name in names:
            name, copy = f"{base} ({copy})", copy + 1
        names.append(name)
    return names


def merge_tables(folder: str, output: str) -> Tuple[int, int]:
    """Combine every table in folder. Returns (files used, rows written).

    Columns are matched by name, whatever their order, and a Source column
    says which file each row came from.
    """
    columns: Dict[str, str] = {}  # lowercase name -> name as first written
    records: List[Tuple[str, Dict[str, object]]] = []
    used = 0
    for filename in list_tables(folder):
        try:
            tables = list(read_tables(os.path.join(folder, filename)))
        except ModuleNotFoundError:
            raise
        except Exception as e:  # damaged or locked workbooks fail in many ways
            warn(f"Skipping '{filename}': {e}")
            continue
        found = [(sheet, rows) for sheet, rows in ((sheet, _clean(rows)) for sheet, rows in tables) if len(rows) > 1]
        if not found:
            warn(f"Skipping '{filename}': it has no rows under its headings.")
            continue
        used += 1
        for sheet, rows in found:
            source = f"{filename} / {sheet}" if len(found) > 1 else filename
            headers = _headers(rows[0])
            width = max(len(row) for row in rows)
            headers = _headers(list(rows[0]) + [None] * (width - len(headers)))
            for header in headers:
                columns.setdefault(header.lower(), header)
            for row in rows[1:]:
                records.append((source, {header.lower(): value for header, value in zip(headers, row)}))
    if not records:
        raise ValueError("no tables with rows were found in this folder")

    header = [SOURCE_COLUMN, *columns.values()]
    table = ([source, *(record.get(key) for key in columns)] for source, record in records)
    if output.lower().endswith(".csv"):
        _write_csv(output, header, table)
    else:
        if len(records) >= EXCEL_ROWS:
            raise ValueError(f"{len(records):,} rows don't fit in one Excel sheet. Save as .csv instead")
        _write_excel(output, header, table)
    return used, len(records)


def _write_csv(output: str, header: List[str], table: Iterator[list]) -> None:
    with atomic_path(output) as temporary:
        with open(temporary, "w", newline="", encoding="utf-8-sig") as f:  # -sig so Excel shows Arabic correctly
            writer = csv.writer(f)
            writer.writerow(header)
            for row in table:
                writer.writerow([value.isoformat() if isinstance(value, (date, datetime)) else value for value in row])


def _write_excel(output: str, header: List[str], table: Iterator[list]) -> None:
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from openpyxl.styles import Font

    book = Workbook(write_only=True)
    sheet = book.create_sheet("Merged")
    sheet.freeze_panes = "A2"

    def cell(value: object, bold: bool = False):
        if isinstance(value, str):
            value = ILLEGAL_CHARACTERS_RE.sub("", value)
        made = WriteOnlyCell(sheet, value=value)
        if isinstance(value, str):
            made.data_type = "s"  # text starting with "=" must never turn into a live formula
        if bold:
            made.font = Font(bold=True)
        return made

    sheet.append([cell(name, bold=True) for name in header])
    for row in table:
        sheet.append([cell(value) for value in row])
    with atomic_path(output) as temporary:
        book.save(temporary)


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Combine Excel and CSV files into one table.")
    parser.add_argument("folder", nargs="?", default=".", help="Folder of .xlsx, .xlsm, .csv and .tsv files (default: cwd)")
    parser.add_argument("--output", help="Result, ending in .xlsx or .csv (default: Merged/merged.xlsx in the folder)")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    require_directory(args.folder)
    output = args.output or os.path.join(args.folder, "Merged", "merged.xlsx")
    if not output.lower().endswith((".xlsx", ".csv")):
        raise SystemExit("--output must end in .xlsx or .csv.")
    if os.path.exists(output):
        raise SystemExit(f"{output} already exists. Choose another name with --output.")
    try:
        os.makedirs(os.path.dirname(os.path.abspath(output)), exist_ok=True)
        used, rows = merge_tables(args.folder, output)
    except ModuleNotFoundError as e:
        raise SystemExit(f"merge-tables is missing '{e.name}'. Install it with: pip install openpyxl")
    except ValueError as e:
        raise SystemExit(f"Can't merge: {e}")
    print(f"Combined {rows} row(s) from {used} file(s) into {output}")


if __name__ == "__main__":
    main()
