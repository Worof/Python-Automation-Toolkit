"""Convert the text of a PDF into an audio file."""

from __future__ import annotations

import argparse
import os
import shutil
import tempfile
from typing import Optional

from .._common import atomic_path

# Formats whose ffmpeg name differs from the usual file extension.
FFMPEG_FORMATS = {"m4a": "ipod", "aac": "adts", "wma": "asf"}


def pick_format(output_file: str, requested: Optional[str] = None) -> str:
    """Use the requested format, else the output file's extension, else mp3."""
    extension = os.path.splitext(output_file)[1].lstrip(".")
    return (requested or extension or "mp3").lower()


def extract_pdf_text(pdf_path: str) -> str:
    import pdfplumber
    from tqdm import tqdm

    with pdfplumber.open(pdf_path) as pdf:
        chunks = []
        for page in tqdm(pdf.pages, desc="Reading pages"):
            text = page.extract_text()
            if text:
                chunks.append(text)
    return "\n".join(chunks)


def text_to_audio(text: str, output_file: str, audio_format: str = "mp3", bitrate: str = "192k") -> None:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        temp_wav = tmp.name

    try:
        if os.name == "nt":
            _speak_on_windows(text, temp_wav)
        else:
            _speak(text, temp_wav)
        # A file with only a header means the voice said nothing.
        if os.path.getsize(temp_wav) < 1000:
            raise RuntimeError("the text-to-speech engine produced no audio")

        with open(temp_wav, "rb") as f:
            is_wav = f.read(4) == b"RIFF"
        if audio_format == "wav" and is_wav:  # already what was asked for; no ffmpeg needed
            with atomic_path(output_file) as temporary:
                shutil.copyfile(temp_wav, temporary)
            return

        from pydub import AudioSegment

        audio = AudioSegment.from_file(temp_wav)
        with atomic_path(output_file) as temporary:
            audio.export(temporary, format=FFMPEG_FORMATS.get(audio_format, audio_format), bitrate=bitrate)
    finally:
        if os.path.exists(temp_wav):
            os.remove(temp_wav)


def _speak(text: str, wav_path: str) -> None:
    import pyttsx3

    engine = pyttsx3.init()
    engine.setProperty("rate", 150)
    engine.save_to_file(text, wav_path)
    engine.runAndWait()


def is_arabic(text: str) -> bool:
    """True if most of the letters are Arabic."""
    letters = [c for c in text if c.isalpha()]
    return sum("\u0600" <= c <= "\u06ff" or "\ufb50" <= c <= "\ufeff" for c in letters) * 2 > len(letters)


def _speak_on_windows(text: str, wav_path: str) -> None:
    """Use Windows speech directly: pyttsx3 can finish there without writing any sound."""
    import comtypes
    import comtypes.client

    comtypes.CoInitialize()  # needed once on every thread
    try:
        voice = comtypes.client.CreateObject("SAPI.SpVoice", dynamic=True)
        voices = voice.GetVoices()
        installed = [voices.Item(number) for number in range(voices.Count)]
        if not installed:
            raise RuntimeError("Windows has no voices installed. Add one in Settings > Time & language > Speech.")
        if is_arabic(text):
            arabic = [v for v in installed if _voice_language(v) == 0x01]
            if not arabic:
                raise RuntimeError(
                    "This PDF is in Arabic, but Windows has no Arabic voice. Add one in Settings > Time & language > Speech."
                )
            voice.Voice = arabic[0]

        stream = comtypes.client.CreateObject("SAPI.SpFileStream", dynamic=True)
        stream.Open(wav_path, 3, False)  # 3: create the file for writing
        try:
            voice.AudioOutputStream = stream
            voice.Speak(text, 16)  # 16: plain text, so "<" in a PDF isn't read as markup
        finally:
            stream.Close()
        del voice, voices, installed, stream  # release before CoUninitialize
    finally:
        comtypes.CoUninitialize()


def _voice_language(voice) -> int:
    """The main language of a Windows voice, without the country. Arabic is 1."""
    try:
        return int(voice.GetAttribute("Language").split(";")[0], 16) & 0x3FF
    except (OSError, ValueError):
        return 0


def convert(pdf_path: str, output_file: str, audio_format: str, bitrate: str = "192k") -> None:
    """Read a PDF aloud into output_file. Raises ValueError if it has no text."""
    text = extract_pdf_text(pdf_path)
    if not text.strip():
        raise ValueError(f"No text found in {pdf_path}. It may be a scanned PDF, which needs OCR first.")
    text_to_audio(text, output_file, audio_format=audio_format, bitrate=bitrate)


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Convert a PDF's text into an audio file.")
    parser.add_argument("pdf", nargs="?", help="Path to the PDF file")
    parser.add_argument("--output", help="Output audio filename, e.g. book.mp3")
    parser.add_argument("--format", help="Audio format (default: from --output's extension, else mp3)")
    parser.add_argument("--bitrate", default="192k", help="Audio bitrate (default: 192k)")
    parser.add_argument("--overwrite", action="store_true", help="Replace the output file if it exists")
    return parser


def main(argv: Optional[list] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)

    pdf_path = args.pdf or input("Enter the PDF file path: ")
    if not os.path.isfile(pdf_path):
        raise SystemExit(f"The file {pdf_path} was not found.")

    output_file = args.output or input("Enter the output audio filename (e.g. book.mp3): ")
    if os.path.exists(output_file) and not args.overwrite:
        raise SystemExit(f"{output_file} already exists. Use --overwrite to replace it.")
    if not os.path.isdir(os.path.dirname(os.path.abspath(output_file))):
        raise SystemExit(f"The folder for {output_file} doesn't exist.")
    audio_format = pick_format(output_file, args.format)

    # Check before the slow part: every format but wav is encoded by ffmpeg.
    if audio_format != "wav" and not shutil.which("ffmpeg"):
        raise SystemExit(f"ffmpeg is needed to write {audio_format} files. Install it, or use a .wav output file.")

    try:
        convert(pdf_path, output_file, audio_format, args.bitrate)
    except ModuleNotFoundError as e:
        raise SystemExit(
            f"pdf2audio is missing '{e.name}'. Install what it needs with: "
            "pip install pyttsx3 pdfplumber pydub tqdm (plus audioop-lts on Python 3.13+)"
        )
    except Exception as e:  # PDF, speech and ffmpeg errors come from three libraries
        raise SystemExit(f"Can't convert {pdf_path}: {e}")
    print(f"Finished. Saved to {output_file}")


if __name__ == "__main__":
    main()
