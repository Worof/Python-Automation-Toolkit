"""Simple line icons, drawn in code so there are no image files to ship.

Coordinates are on a 24 x 24 grid. Drawing large and shrinking smooths the edges.
"""

from __future__ import annotations

from typing import Callable, Dict

from PIL import Image, ImageDraw

SCALE = 8


class _Pen:
    def __init__(self, size: int, color: str, width: float) -> None:
        self.image = Image.new("RGBA", (size * SCALE, size * SCALE), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image)
        self.unit = size * SCALE / 24
        self.color = color
        self.width = max(1, round(width * self.unit))

    def line(self, *points: float) -> None:
        xy = [value * self.unit for value in points]
        self.draw.line(xy, fill=self.color, width=self.width, joint="curve")
        radius = self.width / 2
        for x, y in zip(xy[::2], xy[1::2]):
            self.draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=self.color)

    def box(self, *corners: float, radius: float = 2) -> None:
        xy = [value * self.unit for value in corners]
        self.draw.rounded_rectangle(xy, radius * self.unit, outline=self.color, width=self.width)

    def circle(self, x: float, y: float, r: float, fill: bool = False) -> None:
        xy = [value * self.unit for value in (x - r, y - r, x + r, y + r)]
        self.draw.ellipse(xy, outline=self.color, width=self.width, fill=self.color if fill else None)

    def arc(self, x: float, y: float, rx: float, ry: float, start: int, end: int) -> None:
        xy = [value * self.unit for value in (x - rx, y - ry, x + rx, y + ry)]
        self.draw.arc(xy, start, end, fill=self.color, width=self.width)


def _organize(p: _Pen) -> None:
    p.line(3, 19, 3, 5, 9, 5, 11, 8, 21, 8, 21, 19, 3, 19)
    p.line(12, 11, 12, 16)
    p.line(9.5, 13.7, 12, 16.2, 14.5, 13.7)


def _rename(p: _Pen) -> None:
    p.line(4, 20, 5, 15.5, 15.5, 5, 19, 8.5, 8.5, 19, 4, 20)
    p.line(13, 7.5, 16.5, 11)


def _duplicates(p: _Pen) -> None:
    p.box(8, 8, 20, 20)
    p.line(5, 15.5, 4, 15.5, 4, 4, 15.5, 4, 15.5, 5)


def _disk(p: _Pen) -> None:
    p.circle(12, 12, 9)
    p.line(12, 12, 12, 3)
    p.line(12, 12, 19, 17.5)


def _images(p: _Pen) -> None:
    p.box(3, 4, 21, 20)
    p.circle(8.5, 9.5, 1.6)
    p.line(4, 18, 10, 13, 13, 15.5, 16.5, 11.5, 20, 15.5)


def _audio(p: _Pen) -> None:
    p.line(4, 9.5, 7.5, 9.5, 12, 5.5, 12, 18.5, 7.5, 14.5, 4, 14.5, 4, 9.5)
    p.arc(12.5, 12, 4, 4.5, -55, 55)
    p.arc(12.5, 12, 8, 8, -50, 50)


def _ports(p: _Pen) -> None:
    p.box(3, 4, 21, 11)
    p.box(3, 13, 21, 20)
    for y in (7.5, 16.5):
        p.circle(7, y, 0.7, fill=True)
        p.line(12, y, 17, y)


def _web(p: _Pen) -> None:
    p.circle(12, 12, 9)
    p.arc(12, 12, 4, 9, 0, 360)
    p.line(3, 12, 21, 12)


def _tidy(p: _Pen) -> None:
    p.circle(12, 12, 9)
    p.line(12, 7, 12, 12, 15.5, 14.5)


def _backup(p: _Pen) -> None:
    p.box(3, 14, 21, 21)
    p.circle(17.5, 17.5, 0.7, fill=True)
    p.line(12, 3, 12, 10.5)
    p.line(8.8, 7.5, 12, 10.7, 15.2, 7.5)


def _find_text(p: _Pen) -> None:
    p.circle(10.5, 10.5, 7)
    p.line(15.7, 15.7, 21, 21)
    p.line(7.5, 9, 13.5, 9)
    p.line(7.5, 12, 11.5, 12)


def _convert(p: _Pen) -> None:
    p.line(4, 8, 20, 8)
    p.line(16.5, 4.5, 20, 8, 16.5, 11.5)
    p.line(20, 16, 4, 16)
    p.line(7.5, 12.5, 4, 16, 7.5, 19.5)


def _watermark(p: _Pen) -> None:
    p.box(3, 4, 21, 20)
    p.line(14.5, 12.5, 17.5, 15.2, 14.5, 17.9, 11.5, 15.2, 14.5, 12.5)
    p.line(6, 8, 12, 8)


def _read_text(p: _Pen) -> None:
    for x, y, dx, dy in ((3, 3, 1, 1), (21, 3, -1, 1), (3, 21, 1, -1), (21, 21, -1, -1)):
        p.line(x + 4 * dx, y, x, y, x, y + 4 * dy)
    p.line(8, 8, 16, 8)
    p.line(12, 8, 12, 16)


def _pdf(p: _Pen) -> None:
    p.line(14, 3, 5, 3, 5, 21, 19, 21, 19, 8, 14, 3, 14, 8, 19, 8)
    p.line(8.5, 12.5, 15.5, 12.5)
    p.line(8.5, 16.5, 15.5, 16.5)


def _tables(p: _Pen) -> None:
    p.box(3, 4, 21, 20)
    p.line(3, 9.5, 21, 9.5)
    p.line(3, 14.8, 21, 14.8)
    p.line(10, 4, 10, 20)


ICONS: Dict[str, Callable[[_Pen], None]] = {
    "organize": _organize,
    "rename": _rename,
    "duplicates": _duplicates,
    "disk": _disk,
    "images": _images,
    "audio": _audio,
    "ports": _ports,
    "web": _web,
    "tidy": _tidy,
    "backup": _backup,
    "find_text": _find_text,
    "convert": _convert,
    "watermark": _watermark,
    "read_text": _read_text,
    "pdf": _pdf,
    "tables": _tables,
}


def draw_icon(name: str, size: int, color: str, width: float = 1.7) -> Image.Image:
    pen = _Pen(size, color, width)
    ICONS[name](pen)
    return pen.image.resize((size, size), Image.LANCZOS)


def draw_logo(size: int) -> Image.Image:
    """The app's own icon: the folder from Organize on a rounded tile."""
    large = size * 4
    logo = Image.new("RGBA", (large, large), (0, 0, 0, 0))
    ImageDraw.Draw(logo).rounded_rectangle((0, 0, large - 1, large - 1), large * 0.22, fill="#2457D6")
    mark = draw_icon("organize", round(large * 0.68), "#FFFFFF", width=2)
    logo.alpha_composite(mark, (round(large * 0.16), round(large * 0.15)))
    return logo.resize((size, size), Image.LANCZOS)
