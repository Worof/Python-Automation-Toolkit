import csv
from datetime import datetime

import pytest

from autotoolkit.cli import main

openpyxl = pytest.importorskip("openpyxl")


def save_book(path, **sheets):
    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    book.save(path)


def merged(folder):
    sheet = openpyxl.load_workbook(folder / "Merged" / "merged.xlsx").active
    return [list(row) for row in sheet.iter_rows(values_only=True)]


def test_matches_columns_by_name_and_keeps_leading_zeros(tmp_path):
    (tmp_path / "a.csv").write_text("Name,Phone\nMona,0100\n", encoding="utf-8")
    (tmp_path / "b.csv").write_text("phone;City;name\n0111;Tanta;Omar\n", encoding="utf-8")
    main(["merge-tables", str(tmp_path)])
    assert merged(tmp_path) == [
        ["Source", "Name", "Phone", "City"],
        ["a.csv", "Mona", "0100", None],
        ["b.csv", "Omar", "0111", "Tanta"],
    ]


def test_reads_every_sheet_and_keeps_dates(tmp_path):
    day = datetime(2026, 12, 31)
    save_book(tmp_path / "a.xlsx", Jan=[["When", "Total"], [day, 5]], Feb=[[None, None], ["Total", "When"], [7, day]], Empty=[])
    main(["merge-tables", str(tmp_path)])
    assert merged(tmp_path)[1:] == [["a.xlsx / Jan", day, 5], ["a.xlsx / Feb", day, 7]]


def test_old_arabic_windows_files(tmp_path):
    (tmp_path / "a.csv").write_bytes("الاسم,المدينة\nمنى,دسوق\n".encode("cp1256"))
    main(["merge-tables", str(tmp_path), "--output", str(tmp_path / "out.csv")])
    with open(tmp_path / "out.csv", encoding="utf-8-sig", newline="") as f:
        assert list(csv.reader(f)) == [["Source", "الاسم", "المدينة"], ["a.csv", "منى", "دسوق"]]


def test_text_never_becomes_a_formula(tmp_path):
    (tmp_path / "a.csv").write_text('Note\n"=1+1"\n', encoding="utf-8")
    main(["merge-tables", str(tmp_path)])
    cell = openpyxl.load_workbook(tmp_path / "Merged" / "merged.xlsx").active["B2"]
    assert (cell.value, cell.data_type) == ("=1+1", "s")


def test_messy_headings_and_unusable_files(tmp_path, capsys):
    (tmp_path / "a.csv").write_text("Total,Total,\n1,2,3\n", encoding="utf-8")
    (tmp_path / "old.xls").write_text("x")
    (tmp_path / "bad.xlsx").write_text("x")
    main(["merge-tables", str(tmp_path)])
    assert merged(tmp_path) == [["Source", "Total", "Total (2)", "Column 3"], ["a.csv", "1", "2", "3"]]
    warnings = capsys.readouterr().err
    assert "Save it as .xlsx" in warnings and "bad.xlsx" in warnings


def test_empty_folder(tmp_path):
    with pytest.raises(SystemExit, match="no tables"):
        main(["merge-tables", str(tmp_path)])
