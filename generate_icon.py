import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ICONSET_DIR = Path("assets/DownBank.iconset")
ICNS_FILE = Path("assets/DownBank.icns")
FAVICON_FILE = Path("assets/favicon.ico")
FAVICON_PNG_FILES = {
    16: Path("assets/favicon-16x16.png"),
    32: Path("assets/favicon-32x32.png"),
    48: Path("assets/favicon-48x48.png"),
    64: Path("assets/favicon-64x64.png"),
}
SIZE_MAP = {
    16: "icon_16x16.png",
    32: "icon_16x16@2x.png",
    32: "icon_32x32.png",
    64: "icon_32x32@2x.png",
    128: "icon_128x128.png",
    256: "icon_128x128@2x.png",
    256: "icon_256x256.png",
    512: "icon_256x256@2x.png",
    512: "icon_512x512.png",
    1024: "icon_512x512@2x.png",
}

GRADIENT_LIGHT = (88, 186, 255)
GRADIENT_DARK = (0, 45, 158)


def _rounded_rect(draw: ImageDraw.ImageDraw, box, radius, fill, outline=None, width=1):
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def draw_icon(size: int) -> Image.Image:
    corner_radius = int(size * 0.28)
    padding = int(size * 0.05)
    bg_box = [padding, padding, size - padding, size - padding]

    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    base_draw = ImageDraw.Draw(base)

    # Gradient background with rounded masking
    gradient = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gradient_draw = ImageDraw.Draw(gradient)
    for y in range(size):
        t = y / (size - 1)
        r = int(GRADIENT_LIGHT[0] * (1 - t) + GRADIENT_DARK[0] * t)
        g = int(GRADIENT_LIGHT[1] * (1 - t) + GRADIENT_DARK[1] * t)
        b = int(GRADIENT_LIGHT[2] * (1 - t) + GRADIENT_DARK[2] * t)
        gradient_draw.line([(0, y), (size, y)], fill=(r, g, b))

    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(bg_box, radius=corner_radius, fill=255)

    base = Image.composite(gradient, base, mask)

    # Soft translucent overlay within rounded shape
    overlay = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    overlay_draw = ImageDraw.Draw(overlay)
    overlay_draw.rounded_rectangle(bg_box, radius=corner_radius, fill=(255, 255, 255, 18))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=size * 0.015))
    base = Image.alpha_composite(base, overlay)
    draw = ImageDraw.Draw(base)

    # Centered glowing circle symbol
    center_x = size / 2
    center_y = size / 2
    circle_size = size * 0.45
    circle_box = [
        center_x - circle_size / 2,
        center_y - circle_size / 2,
        center_x + circle_size / 2,
        center_y + circle_size / 2,
    ]
    draw.ellipse(circle_box, fill=(255, 255, 255, 230))

    # Red YouTube-style play triangle
    play_color = (230, 45, 55, 255)
    play_width = circle_size * 0.45
    play_height = circle_size * 0.45
    play_points = [
        (center_x - play_width * 0.2, center_y - play_height * 0.5),
        (center_x - play_width * 0.2, center_y + play_height * 0.5),
        (center_x + play_width * 0.35, center_y),
    ]
    draw.polygon(play_points, fill=play_color)

    # Top highlight ellipse
    highlight = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    highlight_draw = ImageDraw.Draw(highlight)
    highlight_box = [padding * 1.5, padding * 1.5, size - padding * 1.5, size * 0.45]
    highlight_draw.ellipse(highlight_box, fill=(255, 255, 255, 60))
    highlight = highlight.filter(ImageFilter.GaussianBlur(radius=size * 0.03))
    base = Image.alpha_composite(base, highlight)

    return base


def generate_iconset():
    ICONSET_DIR.mkdir(parents=True, exist_ok=True)
    for size, filename in SIZE_MAP.items():
        image = draw_icon(size)
        image.save(ICONSET_DIR / filename, format="PNG")


def generate_icns():
    if ICNS_FILE.exists():
        ICNS_FILE.unlink()
    result = os.system(f"iconutil -c icns {ICONSET_DIR} -o {ICNS_FILE}")
    if result != 0:
        raise RuntimeError("iconutil failed to generate .icns file")
    print(f"Generated {ICNS_FILE}")


def generate_favicon():
    images = []
    for size, path in FAVICON_PNG_FILES.items():
        image = draw_icon(size)
        image.save(path, format="PNG")
        images.append(image)

    # Save the ICO file with multiple sizes
    images[0].save(
        FAVICON_FILE,
        format="ICO",
        sizes=[(size, size) for size in FAVICON_PNG_FILES.keys()],
    )
    print(f"Generated {FAVICON_FILE}")


def main():
    generate_iconset()
    generate_icns()
    generate_favicon()


if __name__ == "__main__":
    main()
