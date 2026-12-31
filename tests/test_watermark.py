import pytest

from autotoolkit.cli import main

Image = pytest.importorskip("PIL.Image")


def test_logo_lands_in_the_corner_and_is_not_marked_itself(tmp_path):
    Image.new("RGBA", (50, 50), "red").save(tmp_path / "logo.png")
    Image.new("RGB", (400, 400), "white").save(tmp_path / "a.png")
    main(["watermark", str(tmp_path), "--logo", str(tmp_path / "logo.png"), "--opacity", "100", "--position", "top-left"])
    out = tmp_path / "Watermarked"
    assert [p.name for p in out.iterdir()] == ["a.png"]
    with Image.open(out / "a.png") as image:
        assert image.getpixel((40, 40)) == (255, 0, 0) and image.getpixel((390, 390)) == (255, 255, 255)
    with Image.open(tmp_path / "a.png") as image:
        assert image.getpixel((40, 40)) == (255, 255, 255)


@pytest.mark.parametrize("size", [(2000, 20), (20, 2000), (1, 1)])
@pytest.mark.parametrize("position", ["bottom-right", "center"])
def test_logo_fits_any_shape(tmp_path, size, position):
    from autotoolkit.commands.watermark import add_logo

    result = add_logo(Image.new("RGB", size), Image.new("RGBA", (30, 300), "red"), position, 100)
    assert result.size == size


def test_compressing_never_makes_a_file_bigger(tmp_path):
    Image.effect_noise((300, 300), 90).save(tmp_path / "small.jpg", quality=5)
    Image.effect_noise((300, 300), 90).save(tmp_path / "large.jpg", quality=100)
    main(["watermark", str(tmp_path)])
    out = tmp_path / "Watermarked"
    assert (out / "small.jpg").stat().st_size == (tmp_path / "small.jpg").stat().st_size
    assert (out / "large.jpg").stat().st_size < (tmp_path / "large.jpg").stat().st_size
