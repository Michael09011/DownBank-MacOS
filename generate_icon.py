import os
from pathlib import Path

from PIL import Image, ImageDraw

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


def draw_icon(size: int) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    for y in range(size):
        t = y / (size - 1)
        r = int(GRADIENT_LIGHT[0] * (1 - t) + GRADIENT_DARK[0] * t)
        g = int(GRADIENT_LIGHT[1] * (1 - t) + GRADIENT_DARK[1] * t)
        b = int(GRADIENT_LIGHT[2] * (1 - t) + GRADIENT_DARK[2] * t)
        draw.line([(0, y), (size, y)], fill=(r, g, b))

    shadow_color = (0, 0, 0, 80)
    draw.ellipse(
        [
            size * 0.08,
            size * 0.08,
            size * 0.92,
            size * 0.92,
        ],
        fill=shadow_color,
    )

    circle_size = size * 0.8
    circle_box = [
        (size - circle_size) / 2,
        (size - circle_size) / 2,
        (size + circle_size) / 2,
        (size + circle_size) / 2,
    ]
    draw.ellipse(circle_box, fill=(255, 255, 255, 230))

    arrow_width = size * 0.25
    arrow_height = size * 0.28
    arrow_x = size / 2
    arrow_y = size * 0.32
    triangle = [
        (arrow_x - arrow_width * 0.6, arrow_y),
        (arrow_x + arrow_width * 0.6, arrow_y),
        (arrow_x, arrow_y + arrow_height),
    ]

    stem_top = (arrow_x - arrow_width * 0.15, arrow_y + arrow_height * 0.2)
    stem_bottom = (arrow_x + arrow_width * 0.15, arrow_y + arrow_height + size * 0.08)
    draw.polygon(triangle, fill=(17, 113, 255))
    draw.rectangle([stem_top, stem_bottom], fill=(17, 113, 255))

    # Add a file icon below the arrow
    file_width = size * 0.4
    file_height = size * 0.25
    file_x = size / 2 - file_width / 2
    file_y = size * 0.65
    file_box = [file_x, file_y, file_x + file_width, file_y + file_height]
    draw.rectangle(file_box, fill=(255, 255, 255), outline=(17, 113, 255), width=int(size * 0.02))

    # Add a small fold to make it look like a file
    fold_size = size * 0.08
    fold_box = [file_x + file_width - fold_size, file_y, file_x + file_width, file_y + fold_size]
    draw.rectangle(fold_box, fill=(17, 113, 255))

    return image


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
