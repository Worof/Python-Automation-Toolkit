import zipfile

import pytest

from autotoolkit.commands.text_search import search, simplify


def test_spelling_differences_are_ignored():
    assert simplify("Café") == simplify("CAFE")
    assert simplify("مُحَمَّد أحمد") == simplify("محمد احمد")
    assert simplify("فاتورة") == simplify("فاتوره")
    assert simplify("ﻓﺎﺗﻮﺭﺓ") == simplify("فاتورة")  # the letter shapes some PDFs use


def make_office(path, name, xml):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(name, xml)


def test_finds_words_in_every_kind_of_file(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "note.txt").write_text("the Invoice\nnumber", encoding="utf-8")
    make_office(tmp_path / "a.docx", "word/document.xml", '<d xmlns:w="w"><w:p><w:t>my in</w:t><w:t>voice</w:t></w:p></d>')
    make_office(tmp_path / "b.pptx", "ppt/slides/slide12.xml", '<d xmlns:a="a"><a:p><a:t>invoice</a:t></a:p></d>')
    book = openpyxl.Workbook()
    book.active.title = "Sales"
    book.active.append(["Invoice", 5])
    book.save(tmp_path / "c.xlsx")
    (tmp_path / "bad.docx").write_text("x")
    (tmp_path / "photo.jpg").write_text("invoice")
    matches, read = search(str(tmp_path), "INVOICE")
    assert [match.place for match in matches] == ["", "slide 12", "sheet Sales", ""]
    assert matches[0].snippet == "my invoice"
    assert read == 4


def test_phrase_across_two_lines(tmp_path):
    (tmp_path / "a.txt").write_text("send the invoice\nnumber today")
    assert len(search(str(tmp_path), "invoice number")[0]) == 1


def test_finds_words_in_a_pdf(tmp_path):
    pytest.importorskip("pypdfium2")
    pytest.importorskip("tkinter")
    pytest.importorskip("customtkinter")
    from autotoolkit.app.selftest import PDF

    (tmp_path / "a.pdf").write_bytes(PDF)
    matches, _read = search(str(tmp_path), "auto toolkit")
    assert [(match.place, match.snippet) for match in matches] == [("page 1", "Hello from Auto Toolkit")]


def test_empty_search_is_refused(tmp_path):
    with pytest.raises(ValueError):
        search(str(tmp_path), "  ")
