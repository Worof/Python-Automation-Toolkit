"""Convert the text of a PDF into an audio file."""

from __future__ import annotations

import argparse
import os
import tempfile
from typing import Optional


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
    import pyttsx3
    from pydub import AudioSegment

    engine = pyttsx3.init()
    engine.setProperty("rate", 150)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        temp_wav = tmp.name

    try:
        engine.save_to_file(text, temp_wav)
        engine.runAndWait()
        audio = AudioSegment.from_wav(temp_wav)
        audio.export(output_file, format=audio_format, bitrate=bitrate)
    finally:
        if os.path.exists(temp_wav):
            os.remove(temp_wav)


def list_voices():
    import pyttsx3

    engine = pyttsx3.init()
    return engine.getProperty("voices")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Convert a PDF's text into an audio file.")
    parser.add_argument("pdf", nargs="?", help="Path to the PDF file")
    parser.add_argument("--output", help="Output audio filename, e.g. book.mp3")
    parser.add_argument("--format", default="mp3", help="Audio format (default: mp3)")
    parser.add_argument("--bitrate", default="192k", help="Audio bitrate (default: 192k)")
    return parser


def main(argv: Optional[list] = None) -> None:
    args = build_parser().parse_args(argv)

    pdf_path = args.pdf or input("Enter the PDF file path: ")
    output_file = args.output or input("Enter the output audio filename (e.g. book.mp3): ")

    if not os.path.exists(pdf_path):
        raise SystemExit(f"The file {pdf_path} was not found.")

    text = extract_pdf_text(pdf_path)
    text_to_audio(text, output_file, audio_format=args.format, bitrate=args.bitrate)
    print(f"Finished. Saved to {output_file}")


if __name__ == "__main__":
    main()
