import os

import pytest

from autotoolkit.cli import main


@pytest.fixture
def images(tmp_path):
    pytest.importorskip("PIL")
    (tmp_path / "in").mkdir()
    return tmp_path / "in", tmp_path / "out"


def resize(images, size="100"):
    main(["resize-images", "--source", str(images[0]), "--output", str(images[1]), "--size", size])


def test_resize_keeps_phone_photos_upright(images):
    from PIL import Image

    exif = Image.Exif()
    exif[0x112] = 6
    Image.new("RGB", (400, 200)).save(images[0] / "p.jpg", exif=exif)
    resize(images)
    with Image.open(images[1] / "p.jpg") as im:
        assert im.size == (50, 100)


def test_resize_keeps_animation(images):
    from PIL import Image

    frames = [Image.new("RGB", (300, 300), c) for c in ("red", "blue", "green")]
    frames[0].save(images[0] / "a.gif", save_all=True, append_images=frames[1:], duration=[100, 200, 300], loop=0)
    resize(images)
    with Image.open(images[1] / "a.gif") as im:
        assert (im.n_frames, im.size) == (3, (100, 100))
        im.seek(1)
        assert im.info["duration"] == 200
        assert im.convert("RGB").getpixel((50, 50)) == (0, 0, 255)


def test_resize_survives_thin_and_broken_images(images):
    from PIL import Image

    (images[0] / "broken.png").write_text("not an image")
    Image.new("RGB", (3000, 1)).save(images[0] / "thin.png")
    Image.new("RGB", (50, 50)).save(images[0] / "small.jpg")
    resize(images)
    assert sorted(os.listdir(images[1])) == ["small.jpg", "thin.png"]
    assert (images[1] / "small.jpg").read_bytes() == (images[0] / "small.jpg").read_bytes()


def test_resize_refuses_to_overwrite_originals(images):
    with pytest.raises(SystemExit, match="must differ"):
        resize((images[0], images[0]))


def test_resize_keeps_existing_output_unless_told(images):
    from PIL import Image

    Image.new("RGB", (300, 300)).save(images[0] / "a.png")
    images[1].mkdir()
    (images[1] / "a.png").write_text("mine")
    resize(images)
    assert (images[1] / "a.png").read_text() == "mine"
    main(["resize-images", "--source", str(images[0]), "--output", str(images[1]), "--size", "100", "--overwrite"])
    with Image.open(images[1] / "a.png") as im:
        assert im.size == (100, 100)
