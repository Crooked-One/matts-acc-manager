"""Render assets/icon.svg's design to assets/icon.png (256x256).

Unraid's Docker tab renders template icons best from a raster image, so we
mirror the SVG here with Pillow. Re-run after changing the SVG.
"""
from PIL import Image, ImageDraw, ImageFont

S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

BG = (20, 26, 33)        # #141a21
BORDER = (44, 53, 64)    # #2c3540
WHITE = (230, 233, 236)  # #e6e9ec
GRAY = (58, 70, 83)      # #3a4653
ACCENT = (232, 86, 63)   # #e8563f
MUTED = (154, 167, 178)  # #9aa7b2


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


# Background + inner border
d.rounded_rectangle([0, 0, S - 1, S - 1], radius=52, fill=BG)
d.rounded_rectangle([2, 2, S - 3, S - 3], radius=50, outline=BORDER, width=4)

# Checkered band: 12 columns x 2 rows of 16px cells
band_x, band_y, cell = 32, 36, 16
for r in range(2):
    for c in range(12):
        x = band_x + c * cell
        y = band_y + r * cell
        d.rectangle([x, y, x + cell - 1, y + cell - 1],
                    fill=WHITE if (r + c) % 2 == 0 else GRAY)

# ACC
d.text((S // 2, 136), "ACC", font=font("C:/Windows/Fonts/arialbd.ttf", 68),
       fill=WHITE, anchor="mm")

# Accent bar
d.rounded_rectangle([88, 180, 168, 188], radius=4, fill=ACCENT)

# MANAGER (letter-spaced)
font_man = font("C:/Windows/Fonts/arial.ttf", 20)
spacing = 6
chars = list("MANAGER")
widths = [d.textlength(ch, font=font_man) for ch in chars]
total_w = sum(widths) + spacing * (len(chars) - 1)
x = (S - total_w) / 2
for ch, w in zip(chars, widths):
    d.text((x, 213), ch, font=font_man, fill=MUTED, anchor="lm")
    x += w + spacing

img.save("assets/icon.png")
print("saved assets/icon.png", img.size)