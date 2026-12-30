
import pytest

from autotoolkit.cli import main
from autotoolkit.commands import pdf_to_audio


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


def test_pdf2audio_never_overwrites_by_default(tmp_path):
    (tmp_path / "a.pdf").write_text("x")
    (tmp_path / "a.wav").write_text("mine")
    with pytest.raises(SystemExit, match="already exists"):
        main(["pdf2audio", str(tmp_path / "a.pdf"), "--output", str(tmp_path / "a.wav")])


def test_silent_audio_is_an_error(tmp_path, monkeypatch):
    def say_nothing(_text, path):
        with open(path, "wb") as f:
            f.write(b"RIFF" + b"\0" * 42)

    monkeypatch.setattr(pdf_to_audio, "_speak", say_nothing)
    monkeypatch.setattr(pdf_to_audio, "_speak_on_windows", say_nothing)
    with pytest.raises(RuntimeError, match="no audio"):
        pdf_to_audio.text_to_audio("hello", str(tmp_path / "a.wav"), "wav")
    assert not (tmp_path / "a.wav").exists()


def test_arabic_text_is_recognized():
    assert pdf_to_audio.is_arabic("مرحبا بكم في Auto")
    assert not pdf_to_audio.is_arabic("Hello مرحبا world")
    assert not pdf_to_audio.is_arabic("123")
