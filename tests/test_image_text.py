import os
import shutil
import subprocess

import pytest

from autotoolkit.cli import main
from autotoolkit.commands import image_text

Image = pytest.importorskip("PIL.Image")


def test_joins_pages_and_never_overwrites(tmp_path, monkeypatch):
    engine = "_recognize_on_windows" if os.name == "nt" else "_recognize_with_tesseract"
    monkeypatch.setattr(image_text, engine, lambda image, language: f" {language} {image.width}\n")
    Image.new("RGB", (100, 50)).save(tmp_path / "a.png")
    main(["read-text", str(tmp_path / "a.png"), "--language", "ar", "--output", str(tmp_path / "a.txt")])
    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "ar 200"  # small images are doubled first
    with pytest.raises(SystemExit, match="already exists"):
        main(["read-text", str(tmp_path / "a.png"), "--output", str(tmp_path / "a.txt")])


@pytest.mark.skipif(os.name == "nt" or not shutil.which("tesseract"), reason="needs Tesseract")
def test_reads_real_text(tmp_path, capsys):
    from PIL import ImageDraw, ImageFont, features

    if not features.check("freetype2"):
        pytest.skip("needs scalable fonts")
    if "eng" not in subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split():
        pytest.skip("needs English data")
    image = Image.new("RGB", (900, 200), "white")
    ImageDraw.Draw(image).text((40, 50), "Invoice total 2750", fill="black", font=ImageFont.load_default(72))
    image.save(tmp_path / "a.png")
    main(["read-text", str(tmp_path / "a.png")])
    assert "2750" in capsys.readouterr().out
