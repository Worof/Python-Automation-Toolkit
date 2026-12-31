import pytest

from autotoolkit.cli import main

Image = pytest.importorskip("PIL.Image")


def test_converts_heic_transparency_and_rotation(tmp_path):
    heif = pytest.importorskip("pillow_heif")
    heif.from_pillow(Image.new("RGB", (64, 48), "red")).save(tmp_path / "phone.heic")
    Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(tmp_path / "clear.png")
    exif = Image.Exif()
    exif[0x112] = 6
    Image.new("RGB", (40, 20)).save(tmp_path / "side.webp", exif=exif)
    (tmp_path / "broken.png").write_text("x")
    main(["convert-images", str(tmp_path), "--to", "jpg"])
    out = tmp_path / "Converted"
    assert sorted(p.name for p in out.iterdir()) == ["clear.jpg", "phone.jpg", "side.jpg"]
    with Image.open(out / "clear.jpg") as image:
        assert image.getpixel((5, 5)) == (255, 255, 255)
    with Image.open(out / "side.jpg") as image:
        assert image.size == (20, 40)


def test_same_name_different_type_keeps_both(tmp_path):
    for name in ("a.png", "a.bmp"):
        Image.new("RGB", (5, 5)).save(tmp_path / name)
    main(["convert-images", str(tmp_path), "--to", "webp"])
    assert sorted(p.name for p in (tmp_path / "Converted").iterdir()) == ["a (2).webp", "a.webp"]


def test_images_to_one_pdf(tmp_path):
    pypdf = pytest.importorskip("pypdf")
    for name in ("b.png", "a.jpg"):
        Image.new("RGB", (100, 50)).save(tmp_path / name)
    main(["convert-images", str(tmp_path), "--to", "pdf"])
    assert len(pypdf.PdfReader(str(tmp_path / "Converted" / "images.pdf")).pages) == 2
