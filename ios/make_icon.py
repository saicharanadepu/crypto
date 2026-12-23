"""Draws the Home Screen icon. Only needed again if you want to change it."""
from pathlib import Path
from PIL import Image, ImageDraw
S = 2048
im = Image.new("RGB", (S, S), "#0B1120")
d = ImageDraw.Draw(im)
for x, top, bottom, lo, hi, c in [(480, 1090, 1450, 960, 1590, "#FB7185"), (850, 900, 1330, 760, 1460, "#34D399"),
                                  (1220, 690, 1080, 560, 1220, "#34D399"), (1590, 460, 860, 330, 1000, "#60A5FA")]:
    d.rounded_rectangle((x - 22, lo, x + 22, hi), 22, fill=c)
    d.rounded_rectangle((x - 115, top, x + 115, bottom), 40, fill=c)
for n in (180, 192, 512):
    im.resize((n, n), Image.LANCZOS).save(Path(__file__).with_name(f"icon-{n}.png"))
