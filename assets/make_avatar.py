"""Draws the Gremlin-bot avatar: gremlin-idle.png (mouth closed) and gremlin-talk.png (open).

Re-run after tweaking colors or the face:  .venv\\Scripts\\python assets\\make_avatar.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

S = 2048          # drawn at 2x, saved at 1024 for smooth edges
OUT = Path(__file__).parent / "avatar"

INK = (24, 26, 32, 255)
CASING = (216, 207, 180, 255)
CASING_DARK = (178, 168, 140, 255)
BEZEL = (120, 113, 96, 255)
SCREEN = (8, 20, 15, 255)
PHOSPHOR = (93, 255, 155, 255)
METAL = (61, 68, 82, 255)
METAL_DARK = (40, 45, 56, 255)
ORANGE = (255, 154, 60, 255)
RED = (255, 77, 90, 255)

SCREEN_BOX = (520, 470, 1530, 1250)
P = 46                       # face pixel size
CX, CY = 1025, 850           # face center


PINK = (255, 140, 180, 255)


def face_pixels(talking: bool) -> list[tuple[int, int, tuple]]:
    """Friendly face: big round eyes, blush, and a smile that curls up on one side."""
    px = []
    for x0 in (-7, 4):                                                  # big round eyes
        for x in range(x0, x0 + 4):
            for y in range(-5, 0):
                corner = x in (x0, x0 + 3) and y in (-5, -1)
                shine = (x, y) == (x0 + 1, -4)
                if not corner and not shine:
                    px.append((x, y, PHOSPHOR))
    px += [(-8, 1, PINK), (-7, 1, PINK), (7, 1, PINK), (8, 1, PINK)]    # blush
    if talking:                                                         # happy open mouth
        px += [(x, 2, PHOSPHOR) for x in range(-3, 4)]
        px += [(-3, 3, PHOSPHOR), (3, 3, PHOSPHOR), (-2, 4, PHOSPHOR), (2, 4, PHOSPHOR)]
        px += [(x, 5, PHOSPHOR) for x in range(-1, 2)]
        px += [(x, 4, PINK) for x in range(-1, 2)]                      # tongue
    else:                                                               # smile + mischief curl
        px += [(-3, 2, PHOSPHOR), (3, 2, PHOSPHOR), (4, 1, PHOSPHOR)]
        px += [(x, 3, PHOSPHOR) for x in range(-2, 3)]
    return px


def draw(talking: bool) -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # body (cut off by the bottom edge, like a webcam framing)
    d.polygon([(560, 1500), (1490, 1500), (1640, S), (410, S)], fill=METAL, outline=INK,
              width=24)
    d.rounded_rectangle((820, 1640, 1230, 1890), 40, fill=METAL_DARK, outline=INK, width=16)
    for y in range(1700, 1850, 40):
        d.line((1000, y, 1180, y), fill=INK, width=12)
    d.ellipse((860, 1690, 940, 1770), fill=RED if talking else (150, 50, 58, 255),
              outline=INK, width=10)
    for cx, color in ((640, METAL_DARK), (1410, ORANGE)):              # shoulder bolts
        d.ellipse((cx - 38, 1560, cx + 38, 1636), fill=color, outline=INK, width=10)

    # neck
    d.rectangle((900, 1400, 1150, 1520), fill=METAL_DARK, outline=INK, width=18)
    for y in (1440, 1480):
        d.line((910, y, 1140, y), fill=INK, width=8)

    # antenna, bent
    tip = (1150, 95)
    for w, c in ((40, INK), (18, (150, 156, 168, 255))):
        d.line([(1180, 340), (1250, 175), tip], fill=c, width=w, joint="curve")
    r = 56 if talking else 48
    d.ellipse((tip[0] - r, tip[1] - r, tip[0] + r, tip[1] + r), fill=RED, outline=INK, width=14)
    d.ellipse((tip[0] - r // 2, tip[1] - r // 2, tip[0] - 4, tip[1] - 4), fill=(255, 200, 205, 255))
    if talking:                                                         # sparks
        for a, b in (((1060, 110), (980, 120)), ((1240, 110), (1320, 120)), ((1080, 40), (1020, 0)), ((1220, 40), (1280, 0))):
            d.line([a, b], fill=PHOSPHOR, width=16)

    # side "ears": a proper bolt and a mismatched orange screw
    d.ellipse((250, 800, 400, 950), fill=(138, 146, 158, 255), outline=INK, width=18)
    d.regular_polygon((325, 875, 42), 6, fill=(100, 108, 120, 255), outline=INK)
    d.ellipse((1655, 815, 1785, 945), fill=ORANGE, outline=INK, width=18)
    d.line((1690, 880, 1750, 880), fill=INK, width=16)
    d.line((1720, 850, 1720, 910), fill=INK, width=16)

    # CRT head
    d.rounded_rectangle((380, 330, 1670, 1420), 120, fill=CASING, outline=INK, width=26)
    d.rounded_rectangle((400, 1290, 1650, 1400), 60, fill=CASING_DARK)
    d.rounded_rectangle((465, 415, 1585, 1305), 95, fill=BEZEL, outline=INK, width=14)
    d.rounded_rectangle(SCREEN_BOX, 70, fill=SCREEN)
    d.ellipse((600, 1325, 650, 1375), fill=PHOSPHOR if talking else (40, 120, 75, 255),
              outline=INK, width=8)                                     # power LED
    for x in (1380, 1470):                                              # knobs
        d.ellipse((x - 28, 1322, x + 28, 1378), fill=METAL_DARK, outline=INK, width=8)
    d.line([(430, 520), (470, 470), (455, 440), (500, 400)], fill=INK, width=8)  # crack
    d.polygon([(1440, 345), (1600, 380), (1585, 440), (1425, 405)],             # tape patch
              fill=(235, 232, 220, 230), outline=(150, 145, 130, 255))

    # glowing pixel face
    face = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    fd = ImageDraw.Draw(face)
    for gx, gy, color in face_pixels(talking):
        x, y = CX + gx * P, CY + gy * P
        fd.rectangle((x - P // 2 + 3, y - P // 2 + 3, x + P // 2 - 3, y + P // 2 - 3),
                     fill=color)
    glow = face.filter(ImageFilter.GaussianBlur(28))
    img.alpha_composite(glow)
    img.alpha_composite(glow)
    img.alpha_composite(face)

    # scanlines, only on the screen
    lines = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lines)
    for y in range(SCREEN_BOX[1], SCREEN_BOX[3], 14):
        ld.line((SCREEN_BOX[0], y, SCREEN_BOX[2], y), fill=(0, 0, 0, 70), width=5)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle(SCREEN_BOX, 70, fill=255)
    img.paste(Image.alpha_composite(img, lines), (0, 0), mask)
    # glass shine
    shine = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shine).polygon([(600, 500), (900, 500), (640, 760), (560, 760)],
                                  fill=(255, 255, 255, 28))
    img.alpha_composite(shine)

    if talking:                                                         # small bounce
        img = img.transform(img.size, Image.AFFINE, (1, 0, 0, 0, 1, 24))
    return img.resize((S // 2, S // 2), Image.LANCZOS)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    draw(False).save(OUT / "gremlin-idle.png")
    draw(True).save(OUT / "gremlin-talk.png")
    print("saved", OUT / "gremlin-idle.png", "and", OUT / "gremlin-talk.png")
