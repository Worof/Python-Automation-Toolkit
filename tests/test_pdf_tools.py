import pytest

from autotoolkit.cli import main
from autotoolkit.commands.pdf_tools import parse_pages

pypdf = pytest.importorskip("pypdf")


def make_pdf(path, *widths, password=None):
    """Each page gets its own width, so tests can tell them apart."""
    writer = pypdf.PdfWriter()
    for width in widths:
        writer.add_blank_page(width, 50)
    if password is not None:
        writer.encrypt(password, algorithm="RC4-128")
    writer.write(path)
    return str(path)


def widths(path):
    return [int(page.mediabox.width) for page in pypdf.PdfReader(str(path)).pages]


@pytest.mark.parametrize(
    "text, expected", [("1", [0]), ("3, 1", [2, 0]), ("2-4", [1, 2, 3]), ("4-2", [3, 2, 1]), ("1،2", [0, 1]), ("1,1,", [0, 0])]
)
def test_parse_pages(text, expected):
    assert parse_pages(text, 4) == expected


@pytest.mark.parametrize("text", ["", ",", "0", "5", "1-9", "a", "1-", "-3", "1.5"])
def test_parse_pages_rejects_nonsense(text):
    with pytest.raises(ValueError):
        parse_pages(text, 4)


def test_merge_keeps_the_order_given(tmp_path):
    a, b = make_pdf(tmp_path / "a.pdf", 100, 110), make_pdf(tmp_path / "b.pdf", 200)
    main(["pdf", "merge", b, a, "--output", str(tmp_path / "out.pdf")])
    assert widths(tmp_path / "out.pdf") == [200, 100, 110]


def test_split_names_sort_correctly(tmp_path):
    main(["pdf", "split", make_pdf(tmp_path / "a.pdf", *range(100, 112))])
    names = sorted(p.name for p in (tmp_path / "a pages").iterdir())
    assert names[0] == "page 01.pdf" and names[-1] == "page 12.pdf"
    assert widths(tmp_path / "a pages" / "page 02.pdf") == [101]


def test_reorder_and_rotate(tmp_path):
    source = make_pdf(tmp_path / "a.pdf", 100, 200, 300)
    main(["pdf", "pages", source, "3,1", "--output", str(tmp_path / "p.pdf")])
    assert widths(tmp_path / "p.pdf") == [300, 100]
    main(["pdf", "rotate", source, "--pages", "2", "--output", str(tmp_path / "r.pdf")])
    assert [page.rotation for page in pypdf.PdfReader(str(tmp_path / "r.pdf")).pages] == [0, 90, 0]
    assert [page.rotation for page in pypdf.PdfReader(source).pages] == [0, 0, 0]


def test_never_overwrites_and_explains_problems(tmp_path):
    a = make_pdf(tmp_path / "a.pdf", 100)
    with pytest.raises(SystemExit, match="already exists"):
        main(["pdf", "pages", a, "1", "--output", a])
    locked = make_pdf(tmp_path / "locked.pdf", 100, password="secret")
    with pytest.raises(SystemExit, match="needs a password"):
        main(["pdf", "merge", a, locked, "--output", str(tmp_path / "x.pdf")])
    (tmp_path / "bad.pdf").write_text("not a pdf")
    with pytest.raises(SystemExit, match="Can't do that"):
        main(["pdf", "split", str(tmp_path / "bad.pdf")])
    assert not (tmp_path / "x.pdf").exists()


def test_opens_pdfs_locked_with_an_empty_password(tmp_path):
    a = make_pdf(tmp_path / "a.pdf", 100, password="")
    main(["pdf", "merge", a, a, "--output", str(tmp_path / "x.pdf")])
    assert widths(tmp_path / "x.pdf") == [100, 100]
