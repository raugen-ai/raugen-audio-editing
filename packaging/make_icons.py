"""Generate the studio app icons used by the packaged builds."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
ICON_DIR = ROOT / "icons"
SIZES = (16, 32, 48, 64, 128, 256, 512, 1024)


def draw_icon(size: int) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    radius = max(3, size // 6)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=(9, 9, 11, 255))
    mid = size / 2
    bars = 9
    span = size * 0.62
    left = (size - span) / 2
    width = max(1, int(span / (bars * 1.7)))
    gap = (span - width * bars) / max(1, bars - 1)
    heights = (0.28, 0.48, 0.72, 0.42, 0.86, 0.54, 0.76, 0.38, 0.58)
    for index, fraction in enumerate(heights):
        x = left + index * (width + gap)
        half = size * fraction * 0.38
        draw.rounded_rectangle(
            (x, mid - half, x + width, mid + half),
            radius=max(1, width // 2),
            fill=(129, 140, 248, 255),
        )
    return image


def main() -> None:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    images = [draw_icon(size) for size in SIZES]
    images[-2].save(ICON_DIR / "studio.png")
    images[-2].save(
        ICON_DIR / "studio.ico",
        format="ICO",
        sizes=[(size, size) for size in (16, 32, 48, 64, 128, 256)],
    )
    iconset = ICON_DIR / "studio.iconset"
    iconset.mkdir(exist_ok=True)
    for size in (16, 32, 128, 256, 512):
        draw_icon(size).save(iconset / f"icon_{size}x{size}.png")
        draw_icon(size * 2).save(iconset / f"icon_{size}x{size}@2x.png")
    print(f"Wrote icons in {ICON_DIR}")


if __name__ == "__main__":
    main()
