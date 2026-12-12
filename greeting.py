"""Read the greeting JSON and render its calligraphic text as a timed layer."""

from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


FONT_DIR = Path(__file__).resolve().with_name("fonts")
SCRIPT_FONT = FONT_DIR / "PinyonScript-Regular.ttf"
BRUSH_FONT = FONT_DIR / "MaShanZheng-Regular.ttf"
WINDOWS_FONTS = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
SYSTEM_FONTS = (
    WINDOWS_FONTS / "msyh.ttc",
    WINDOWS_FONTS / "segoeui.ttf",
    Path("/System/Library/Fonts/PingFang.ttc"),
    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
)


@dataclass(frozen=True)
class GreetingConfig:
    title: str
    recipient: str
    message: tuple[str, ...]
    signature: str = ""
    accent: str = "#ffc1d7"
    title_font: Path | None = None
    body_font: Path | None = None

    @property
    def accent_rgb(self) -> tuple[int, int, int]:
        value = int(self.accent[1:], 16)
        return value >> 16, value >> 8 & 255, value & 255


def _text(content: dict, key: str, maximum: int, default: str = "") -> str:
    value = content.get(key, default)
    if not isinstance(value, str) or any(char in value for char in "\r\n"):
        raise ValueError(f"{key} must be a single-line string.")
    if len(value) > maximum:
        raise ValueError(f"{key} must be at most {maximum} characters.")
    return value.strip()


def _font_path(content: dict, key: str, directory: Path) -> Path | None:
    raw = content.get(key)
    if raw is None:
        return None
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"font_paths.{key} must be a font file path.")
    path = directory / raw
    try:
        ImageFont.truetype(str(path), 20)
    except (OSError, ValueError) as error:
        raise ValueError(f"font_paths.{key} could not open {path}.") from error
    return path


def load_config(path: Path) -> GreetingConfig:
    """Load an editable, UTF-8 JSON greeting with paths relative to that file."""
    path = Path(path)
    try:
        content = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise ValueError(f"Could not read greeting {path}: {error}") from error
    if not isinstance(content, dict):
        raise ValueError("Greeting JSON must contain an object.")

    message = content.get("message", [])
    if (
        not isinstance(message, list)
        or len(message) > 10
        or any(not isinstance(line, str) or "\n" in line or "\r" in line for line in message)
    ):
        raise ValueError("message must be an array of up to 10 single-line strings.")
    if sum(map(len, message)) > 360:
        raise ValueError("message must contain at most 360 characters in total.")

    accent = content.get("accent", "#ffc1d7")
    if not isinstance(accent, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
        raise ValueError("accent must be a hex color such as #ffc1d7.")
    font_paths = content.get("font_paths", {})
    if not isinstance(font_paths, dict):
        raise ValueError("font_paths must be an object with optional title and body paths.")
    return GreetingConfig(
        title=_text(content, "title", 64),
        recipient=_text(content, "recipient", 44),
        message=tuple(line.strip() for line in message),
        signature=_text(content, "signature", 44),
        accent=accent.lower(),
        title_font=_font_path(font_paths, "title", path.resolve().parent),
        body_font=_font_path(font_paths, "body", path.resolve().parent),
    )


def _character_clusters(text: str) -> list[str]:
    clusters: list[str] = []
    for char in text:
        if clusters and (
            unicodedata.category(char).startswith("M")
            or char == "\u200d"
            or clusters[-1].endswith("\u200d")
        ):
            clusters[-1] += char
        else:
            clusters.append(char)
    return clusters


def _choose_font(text: str, candidates: tuple[Path | None, ...]) -> Path | None:
    first_available = None
    characters = {c for c in text if not c.isspace() and unicodedata.category(c) != "Cf"}
    characters.difference_update(chr(code) for code in range(0xFE00, 0xFE10))
    for path in candidates:
        if path is None:
            continue
        try:
            font = ImageFont.truetype(str(path), 25)
        except (OSError, ValueError):
            continue
        first_available = first_available or path
        missing = bytes(font.getmask("\U0010ffff", mode="L"))
        if all(bytes(font.getmask(char, mode="L")) != missing for char in characters):
            return path
    return first_available


def _font(path: Path | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if path is not None:
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size=size)


def _width(font, text: str) -> float:
    left, _, right, _ = font.getbbox(text)
    return max(font.getlength(text), right) - min(0, left)


def _wrap(text: str, font, max_width: int) -> list[str]:
    if _width(font, text) <= max_width:
        return [text]
    closing = "，。！？；：、…）》】」』〉〕．％”’!?.,:;)]}"
    opening = "（《【「『〈〔“‘([{"
    pending: list[str] = []
    for cluster in _character_clusters(text):
        if pending and (cluster[0] in closing or pending[-1][-1] in opening):
            pending[-1] += cluster
        else:
            pending.append(cluster)
    rows = []
    row: list[str] = []
    for cluster in pending:
        if row and _width(font, "".join(row) + cluster) > max_width:
            breaks = [index for index, value in enumerate(row) if value.isspace()]
            position = breaks[-1] if breaks else len(row)
            rows.append("".join(row[:position]).rstrip())
            row = row[position + 1:]
        if row or not cluster.isspace():
            row.append(cluster)
    if row:
        rows.append("".join(row).rstrip())
    return rows


def _fit_lines(lines, path, size, max_width, max_height, spacing):
    while True:
        font = _font(path, size)
        rows = [row for line in lines for row in _wrap(line, font, max_width)]
        preferred = max(4, round(size * spacing))
        allowed = max_height // len(rows) if rows else preferred
        minimum = max(4, round(size * min(spacing, 1.14)))
        if allowed >= minimum or size <= 3:
            return font, rows, max(minimum, min(preferred, allowed))
        size -= 1


def _tint(color: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    return tuple(round(channel + (255 - channel) * amount) for channel in color)


@dataclass(frozen=True)
class _Ink:
    image: Image.Image
    position: tuple[int, int]
    cuts: tuple[int, ...]

    def draw(self, layer: Image.Image, fraction: float, *, smooth: bool = False) -> None:
        if fraction <= 0:
            return
        if fraction >= 1:
            layer.alpha_composite(self.image, self.position)
            return
        width, height = self.image.size
        if smooth:
            softness = max(5, height // 3)
            leading = round(fraction * (width + softness))
            piece = self.image.crop((0, 0, min(leading, width), height))
            if piece.width == 0:
                return
            alpha = piece.getchannel("A")
            solid = max(0, leading - softness)
            for x in range(solid, piece.width):
                column = alpha.crop((x, 0, x + 1, height))
                weight = (leading - x) / softness
                alpha.paste(column.point(lambda value: value * weight), (x, 0))
            piece.putalpha(alpha)
        else:
            visible = int(fraction * (len(self.cuts) + 0.5))
            if visible == 0:
                return
            piece = self.image.crop((0, 0, self.cuts[visible - 1], height))
        layer.alpha_composite(piece, self.position)


def _ink(text: str, font, position: tuple[int, int], color: tuple[int, int, int], glow: float) -> _Ink:
    left, top, right, bottom = font.getbbox(text)
    padding = max(2, round(glow * 4))
    width = round(max(font.getlength(text), right) - left) + 2 * padding
    height = max(bottom - top, 1) + 2 * padding
    shape = Image.new("L", (width, height))
    draw = ImageDraw.Draw(shape)
    draw.text((padding - left, padding - top), text, fill=255, font=font)

    art = Image.new("RGBA", shape.size, (*color, 0))
    art.putalpha(shape.filter(ImageFilter.GaussianBlur(glow)).point(lambda alpha: alpha * 0.25))
    strokes = Image.new("RGBA", shape.size, color)
    strokes.putalpha(shape)
    art.alpha_composite(strokes)

    prefixes = []
    prefix = ""
    for cluster in _character_clusters(text):
        prefix += cluster
        prefixes.append(min(width, max(1, round(font.getlength(prefix)) - left + padding)))
    prefixes[-1] = width
    x, y = position
    return _Ink(art, (x - padding, y - padding), tuple(prefixes))


class GreetingLayer:
    """Cache the text artwork and reveal it at seconds 11.3 through 17.4."""

    def __init__(self, config: GreetingConfig, width: int, height: int):
        self.size = width, height
        self._empty = Image.new("RGBA", self.size)
        px = round(width * 0.663)
        max_width = round(width * 0.306)
        accent = config.accent_rgb
        glow = max(0.35, height / 430)
        title_path = _choose_font(config.title, (config.title_font, SCRIPT_FONT, BRUSH_FONT, *SYSTEM_FONTS))
        body_path = _choose_font(
            " ".join((config.recipient, *config.message, config.signature)),
            (config.body_font, BRUSH_FONT, *SYSTEM_FONTS),
        )
        self.title = self._label(
            config.title, title_path, round(height * 0.094), max_width,
            round(height * 0.131), (px - round(width * 0.008), round(height * 0.172)),
            _tint(accent, 0.64), glow,
        )
        self.recipient = self._label(
            config.recipient, body_path, round(height * 0.046), max_width,
            round(height * 0.078), (px, round(height * 0.313)), _tint(accent, 0.58), glow,
        )
        body_top = round(height * 0.399)
        body_bottom = round(height * 0.845)
        self.message: list[tuple[_Ink, int]] = []
        font, rows, line_height = _fit_lines(
            config.message, body_path, round(height * 0.037), max_width, body_bottom - body_top, 1.43,
        )
        for index, row in enumerate(rows):
            if row:
                ink = _ink(row, font, (px, body_top + index * line_height), _tint(accent, 0.86), glow)
                self.message.append((ink, len(ink.cuts)))
        self._characters = sum(characters for _, characters in self.message)
        signature_top = min(body_top + (len(rows) + 1) * line_height, round(height * 0.884))
        self.signature = self._label(
            config.signature, body_path, round(height * 0.032), max_width,
            round(height * 0.103), (px, signature_top), _tint(accent, 0.48), glow,
        )
        self._final = self._render_uncached(18)

    @staticmethod
    def _label(text, path, size, max_width, max_height, position, color, glow) -> tuple[_Ink, ...]:
        if not text:
            return ()
        font, rows, line_height = _fit_lines((text,), path, size, max_width, max_height, 1.06)
        x, y = position
        return tuple(_ink(row, font, (x, y + index * line_height), color, glow) for index, row in enumerate(rows))

    @staticmethod
    def _reveal_label(label: tuple[_Ink, ...], layer: Image.Image, fraction: float) -> None:
        for line, ink in enumerate(label):
            ink.draw(layer, fraction * len(label) - line, smooth=True)

    def render(self, t: float) -> Image.Image:
        """Return the transparent greeting overlay at time `t` in seconds."""
        if t <= 11.3:
            return self._empty
        if t >= 17.4:
            return self._final
        return self._render_uncached(t)

    def _render_uncached(self, t: float) -> Image.Image:
        layer = Image.new("RGBA", self.size)
        self._reveal_label(self.title, layer, (t - 11.3) / 1.5)
        self._reveal_label(self.recipient, layer, (t - 12.7) / 0.7)
        visible = (t - 13.4) / 3.12 * self._characters
        for ink, characters in self.message:
            if visible <= 0:
                break
            ink.draw(layer, visible / characters)
            visible -= characters
        self._reveal_label(self.signature, layer, (t - 16.65) / 0.75)
        return layer
