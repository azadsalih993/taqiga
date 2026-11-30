"""Generates the application icon (PNG + multi-size ICO)."""
from pathlib import Path

from PIL import Image, ImageDraw

S = 1024


def draw() -> Image.Image:
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bg = Image.new("RGBA", (S, S))
    top, bot = (47, 111, 219), (31, 56, 100)
    px = bg.load()
    for y in range(S):
        t = y / S
        c = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)) + (255,)
        for x in range(S):
            px[x, y] = c
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([40, 40, S - 40, S - 40], 200, fill=255)
    im.paste(bg, (0, 0), mask)
    d = ImageDraw.Draw(im)
    w = (255, 255, 255, 255)
    # building
    d.rectangle([220, 380, 520, 800], outline=w, width=34)
    for row in range(3):
        for col in range(2):
            x, y = 275 + col * 125, 450 + row * 110
            d.rectangle([x, y, x + 65, y + 55], fill=w)
    d.line([(160, 800), (870, 800)], fill=w, width=34)
    # crane / rising progress line
    pts = [(560, 720), (650, 600), (730, 650), (850, 420)]
    d.line(pts, fill=(124, 214, 139, 255), width=44, joint="curve")
    d.polygon([(850, 330), (905, 455), (790, 440)], fill=(124, 214, 139, 255))
    # document corner
    d.rounded_rectangle([600, 200, 820, 340], 22, outline=w, width=26)
    d.line([(640, 250), (780, 250)], fill=w, width=20)
    d.line([(640, 295), (740, 295)], fill=w, width=20)
    return im


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    img = draw()
    res = here.parent / "engreport" / "resources"
    img.resize((256, 256), Image.LANCZOS).save(res / "app.png")
    img.resize((256, 256), Image.LANCZOS).save(here / "app.ico",
                                               sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("icons written")
