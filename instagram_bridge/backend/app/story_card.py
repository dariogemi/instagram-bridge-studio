"""1080x1920 (9:16) Instagram Story card image renderer using Pillow."""

from __future__ import annotations

import textwrap
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

THEMES: dict[str, tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]] = {
    "cosmic": ((18, 12, 42), (76, 29, 149), (236, 72, 153)),
    "sunset": ((45, 16, 48), (190, 24, 93), (245, 158, 11)),
    "emerald": ((6, 40, 38), (15, 118, 110), (52, 211, 153)),
    "obsidian": ((15, 23, 42), (30, 41, 59), (99, 102, 241)),
}

FONT_CANDIDATES_BOLD = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]

FONT_CANDIDATES_REG = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
]


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REG
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _draw_vertical_gradient(
    width: int,
    height: int,
    top: tuple[int, int, int],
    mid: tuple[int, int, int],
    bottom: tuple[int, int, int],
) -> Image.Image:
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    half = height // 2
    for y in range(height):
        if y < half:
            ratio = y / max(1, half)
            c = tuple(int(top[i] + (mid[i] - top[i]) * ratio) for i in range(3))
        else:
            ratio = (y - half) / max(1, height - half)
            c = tuple(int(mid[i] + (bottom[i] - mid[i]) * ratio) for i in range(3))
        draw.line([(0, y), (width, y)], fill=c)
    return img


def render_story_card(
    *,
    title: str,
    body: str,
    subtitle: str = "",
    footer: str = "@dariogemioficial",
    theme: str = "cosmic",
    output_path: Path,
) -> Path:
    """Render a crisp 1080x1920 JPEG Story card and save it to output_path."""
    width, height = 1080, 1920
    palette = THEMES.get(theme.lower(), THEMES["cosmic"])
    img = _draw_vertical_gradient(width, height, *palette).convert("RGBA")

    # Glassmorphic card overlay
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    # Decorative subtle glow circles
    odraw.ellipse((680, 120, 1180, 620), fill=(255, 255, 255, 24))
    odraw.ellipse((-180, 1320, 380, 1880), fill=(255, 255, 255, 20))

    # Main rounded card container
    card_margin_x = 76
    card_top = 260
    card_bottom = 1660
    odraw.rounded_rectangle(
        (card_margin_x, card_top, width - card_margin_x, card_bottom),
        radius=56,
        fill=(12, 16, 30, 185),
        outline=(255, 255, 255, 65),
        width=3,
    )
    img = Image.alpha_composite(img, overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    font_sub = _load_font(36, bold=True)
    font_title = _load_font(68, bold=True)
    font_body = _load_font(46, bold=False)
    font_footer = _load_font(34, bold=True)

    y = card_top + 90
    sub_text = subtitle.strip() or datetime.now().strftime("%d/%m/%Y")
    draw.text((140, y), sub_text.upper(), font=font_sub, fill=(244, 114, 182))
    y += 72

    # Title (wrapped)
    for line in textwrap.wrap(title.strip(), width=20):
        draw.text((140, y), line, font=font_title, fill=(255, 255, 255))
        y += 84

    # Accent divider
    y += 22
    draw.rounded_rectangle((140, y, 360, y + 8), radius=4, fill=(236, 72, 153))
    y += 64

    # Body paragraphs (wrapped nicely)
    for paragraph in body.strip().splitlines():
        p = paragraph.strip()
        if not p:
            y += 28
            continue
        for line in textwrap.wrap(p, width=32):
            if y > card_bottom - 180:
                break
            draw.text((140, y), line, font=font_body, fill=(226, 232, 240))
            y += 64
        y += 20

    # Footer
    if footer.strip():
        draw.text(
            (140, card_bottom - 110),
            footer.strip(),
            font=font_footer,
            fill=(148, 163, 184),
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="JPEG", quality=92, optimize=True)
    return output_path
