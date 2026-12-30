"""One test per bug fixed in 1.0.1, mostly driven through the real CLI."""

import json
import os
import queue
import socket
import threading
from types import SimpleNamespace

import pytest

from autotoolkit import api_client, pdf_to_audio, port_scanner
from autotoolkit.bulk_renamer import apply_renames
from autotoolkit.cli import main


def files(folder):
    return {
        p.relative_to(folder).as_posix(): p.read_text()
        for p in folder.rglob("*")
        if p.is_file() and not p.name.startswith(".autotoolkit")
    }


def symlink(link, target):
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlinks not available")


# organize


def test_organize_never_overwrites(tmp_path):
    (tmp_path / "Images").mkdir()
    (tmp_path / "Images" / "p.jpg").write_text("old")
    (tmp_path / "p.jpg").write_text("new")
    main(["organize", str(tmp_path)])
    assert files(tmp_path) == {"Images/p.jpg": "old", "p.jpg": "new"}


def test_organize_undo_reverts_only_last_run(tmp_path):
    (tmp_path / "a.txt").write_text("1")
    main(["organize", str(tmp_path)])
    (tmp_path / "it's.txt").write_text("2")
    main(["organize", str(tmp_path)])
    main(["organize", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"Documents/a.txt": "1", "it's.txt": "2"}
    main(["organize", str(tmp_path), "--undo"])  # nothing left to undo
    assert files(tmp_path) == {"Documents/a.txt": "1", "it's.txt": "2"}


def test_organize_undo_never_overwrites_and_can_be_retried(tmp_path):
    (tmp_path / "a.txt").write_text("original")
    main(["organize", str(tmp_path)])
    (tmp_path / "a.txt").write_text("newer")
    main(["organize", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"Documents/a.txt": "original", "a.txt": "newer"}
    (tmp_path / "a.txt").unlink()
    main(["organize", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"a.txt": "original"}


def test_organize_continues_when_folder_name_is_a_file(tmp_path):
    (tmp_path / "Documents").write_text("a file")
    (tmp_path / "a.txt").write_text("1")
    (tmp_path / "p.jpg").write_text("2")
    main(["organize", str(tmp_path)])
    assert files(tmp_path) == {"Documents": "a file", "a.txt": "1", "Images/p.jpg": "2"}


@pytest.mark.parametrize("content", [None, "not json", '{"Docs": ".txt"}'])
def test_organize_stops_on_bad_config(tmp_path, content):
    folder = tmp_path / "d"
    folder.mkdir()
    (folder / "a.txt").write_text("1")
    config = tmp_path / "config.json"
    if content is not None:
        config.write_text(content)
    with pytest.raises(SystemExit):
        main(["organize", str(folder), "--config", str(config)])
    assert files(folder) == {"a.txt": "1"}


def test_organize_reads_arabic_config(tmp_path):
    folder = tmp_path / "d"
    folder.mkdir()
    (folder / "a.txt").write_text("1")
    config = tmp_path / "config.json"
    config.write_text('{"مستندات": [".TXT"]}', encoding="utf-8")
    main(["organize", str(folder), "--config", str(config)])
    assert files(folder) == {"مستندات/a.txt": "1"}


@pytest.mark.parametrize("answer, moved", [(None, False), ("n", False), ("y", True)])
def test_organize_asks_before_moving_sensitive_files(tmp_path, monkeypatch, answer, moved):
    folder = tmp_path / "d"
    folder.mkdir()
    (folder / "s.pem").write_text("k")
    config = tmp_path / "config.json"
    config.write_text('{"Keys": [".pem"]}')
    monkeypatch.setattr("builtins.input", lambda _prompt: answer)
    main(["organize", str(folder), "--config", str(config)] + (["--interactive"] if answer else []))
    assert (folder / "Keys" / "s.pem").exists() is moved


# rename


def test_rename_into_names_being_freed(tmp_path):
    (tmp_path / "a1.txt").write_text("1")
    (tmp_path / "a11.txt").write_text("11")
    main(["rename", str(tmp_path), "--pattern", "^a1", "--replace", "a11"])
    assert files(tmp_path) == {"a11.txt": "1", "a111.txt": "11"}
    main(["rename", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"a1.txt": "1", "a11.txt": "11"}


def test_rename_handles_cycles(tmp_path):
    for name in "abcde":
        (tmp_path / name).write_text(name)
    apply_renames(str(tmp_path), [("a", "b"), ("b", "a"), ("c", "d"), ("d", "e"), ("e", "c")])
    assert files(tmp_path) == {"b": "a", "a": "b", "d": "c", "e": "d", "c": "e"}


def test_rename_failure_midway_keeps_every_file(tmp_path, monkeypatch):
    for name in "abc":
        (tmp_path / name).write_text(name)
    real_rename = os.rename

    def flaky(src, dst):
        if os.path.basename(src) == "b" and os.path.basename(dst) == "c":
            raise PermissionError("locked")
        real_rename(src, dst)

    monkeypatch.setattr(os, "rename", flaky)
    apply_renames(str(tmp_path), [("a", "b"), ("b", "c"), ("c", "a")])
    assert sorted(files(tmp_path).values()) == ["a", "b", "c"]
    assert not list(tmp_path.glob(".autotoolkit_tmp*"))


def test_rename_collision_keeps_both(tmp_path, capsys):
    (tmp_path / "x1.txt").write_text("1")
    (tmp_path / "x2.txt").write_text("2")
    main(["rename", str(tmp_path), "--pattern", r"\d", "--dry-run"])
    assert "Skipping 'x2.txt'" in capsys.readouterr().err
    main(["rename", str(tmp_path), "--pattern", r"\d"])
    assert files(tmp_path) == {"x.txt": "1", "x2.txt": "2"}


def test_rename_leaves_its_log_alone(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.txt").write_text("1")
    main(["rename", ".", "--prefix", "x_", "--log-file", "log.json"])
    main(["rename", ".", "--prefix", "y_", "--log-file", "log.json"])
    main(["rename", "--undo", "--log-file", "log.json"])
    assert files(tmp_path) == {"x_a.txt": "1"}


def test_rename_invalid_name_does_not_lose_undo(tmp_path):
    (tmp_path / "a.txt").write_text("1")
    (tmp_path / "b.txt").write_text("2")
    main(["rename", str(tmp_path), "--pattern", "b", "--replace", "no/b", "--prefix", "z"])
    assert files(tmp_path) == {"za.txt": "1", "b.txt": "2"}
    main(["rename", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"a.txt": "1", "b.txt": "2"}


def test_rename_undo_never_overwrites(tmp_path):
    (tmp_path / "a.txt").write_text("original")
    main(["rename", str(tmp_path), "--prefix", "x"])
    (tmp_path / "a.txt").write_text("newer")
    main(["rename", str(tmp_path), "--undo"])
    assert files(tmp_path) == {"xa.txt": "original", "a.txt": "newer"}


def test_rename_case_only(tmp_path):
    (tmp_path / "IMG.jpg").write_text("1")
    main(["rename", str(tmp_path), "--pattern", "IMG", "--replace", "img"])
    assert os.listdir(tmp_path).count("img.jpg") == 1


def test_rename_bad_regex_is_a_clean_error(tmp_path):
    (tmp_path / "a.txt").write_text("1")
    with pytest.raises(SystemExit, match="Invalid --pattern"):
        main(["rename", str(tmp_path), "--pattern", "("])


# duplicates and disk-usage


def test_duplicates_never_deletes_a_symlinks_target(tmp_path):
    (tmp_path / "z.txt").write_text("data")
    symlink(tmp_path / "a.txt", "z.txt")
    main(["duplicates", str(tmp_path), "--delete"])
    assert (tmp_path / "z.txt").read_text() == "data"


def test_duplicates_ignores_empty_files_and_hard_links(tmp_path):
    (tmp_path / "e1").touch()
    (tmp_path / "e2").touch()
    (tmp_path / "h1").write_text("data")
    os.link(tmp_path / "h1", tmp_path / "h2")
    main(["duplicates", str(tmp_path), "--delete"])
    assert len(files(tmp_path)) == 4


def test_disk_usage_does_not_follow_symlinks(tmp_path):
    from autotoolkit.disk_usage import scan_directory

    (tmp_path / "big").write_bytes(b"x" * 5000)
    folder = tmp_path / "d"
    folder.mkdir()
    symlink(folder / "link", tmp_path / "big")
    assert scan_directory(str(folder))[0] < 5000


@pytest.mark.parametrize("command", ["organize", "rename", "duplicates", "disk-usage"])
def test_missing_directory_is_a_clean_error(tmp_path, command):
    with pytest.raises(SystemExit, match="Not a directory"):
        main([command, str(tmp_path / "nope")])


# portscan


def test_worker_never_blocks_on_an_empty_queue():
    class Racy(queue.Queue):
        def empty(self):  # what a thread sees just before another takes the last port
            return False

    thread = threading.Thread(target=port_scanner.worker, args=("h", Racy(), 1, [], False, 0), daemon=True)
    thread.start()
    thread.join(2)
    assert not thread.is_alive()


def test_portscan_unknown_host_is_an_error(monkeypatch):
    def fail(*_args, **_kwargs):
        raise socket.gaierror("unknown")

    monkeypatch.setattr(socket, "getaddrinfo", fail)
    with pytest.raises(SystemExit, match="Can't resolve"):
        main(["portscan", "nope.invalid", "1", "2"])


@pytest.mark.parametrize("name", ["r.json", "r.csv"])
def test_portscan_finds_port_and_saves_without_format(tmp_path, name):
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        main(["portscan", "127.0.0.1", str(port), str(port), "--output", str(tmp_path / name)])
    text = (tmp_path / name).read_text()
    if name.endswith("json"):
        assert json.loads(text) == {"host": "127.0.0.1", "open_ports": [port]}
    else:
        assert text.split() == ["Host,Open", "Port", f"127.0.0.1,{port}"]


# api


def response(content_type, content):
    return SimpleNamespace(
        headers={"Content-Type": content_type}, content=content, text=content.decode("latin-1"), json=lambda: json.loads(content)
    )


@pytest.mark.parametrize(
    "content_type, content, extension",
    [("image/png", b"\x89PNG\r\n\x00\xff", ".png"), ("application/json", b"", ".txt"), ("text/plain", b"a\r\nb", ".txt")],
)
def test_api_saves_body_byte_for_byte(tmp_path, content_type, content, extension):
    saved = api_client.save_response(response(content_type, content), str(tmp_path / "r"))
    assert saved.endswith(extension)
    with open(saved, "rb") as f:
        assert f.read() == content


def test_api_keeps_arabic_readable_and_does_not_overwrite(tmp_path):
    reply = response("application/problem+json; charset=utf-8", '{"k": "قهوة"}'.encode())
    first = api_client.save_response(reply, str(tmp_path / "r"))
    second = api_client.save_response(reply, str(tmp_path / "r"))
    assert first != second
    with open(first, encoding="utf-8") as f:
        assert "قهوة" in f.read()


def test_api_uses_a_timeout(monkeypatch):
    seen = {}
    monkeypatch.setitem(api_client.METHODS, "get", lambda url, **kwargs: seen.update(kwargs))
    api_client.send_request("http://x")
    assert seen["timeout"] > 0


@pytest.mark.parametrize("args", [["notaurl"], ["http://x", "--header", "bad"], ["http://x", "--data", "{"]])
def test_api_bad_input_is_a_clean_error(args):
    with pytest.raises(SystemExit, match="Request failed"):
        main(["api"] + args)


# resize-images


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


# pdf2audio


@pytest.mark.parametrize(
    "output, requested, expected", [("b.wav", None, "wav"), ("b", None, "mp3"), ("b.wav", "MP3", "mp3")]
)
def test_pdf2audio_format_follows_extension(output, requested, expected):
    assert pdf_to_audio.pick_format(output, requested) == expected


def test_pdf2audio_explains_pdf_without_text(tmp_path, monkeypatch):
    (tmp_path / "scan.pdf").write_text("x")
    monkeypatch.setattr(pdf_to_audio, "extract_pdf_text", lambda _path: "\n")
    with pytest.raises(SystemExit, match="scanned"):
        main(["pdf2audio", str(tmp_path / "scan.pdf"), "--output", str(tmp_path / "o.wav")])


def test_audio_dependencies_import():
    pytest.importorskip("pyttsx3")
    import pydub  # noqa: F401  (needs audioop-lts on Python 3.13+)


# cli


def test_help_names_the_subcommand(capsys):
    with pytest.raises(SystemExit):
        main(["rename", "--help"])
    assert "autotoolkit rename" in capsys.readouterr().out
