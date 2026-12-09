"""Draws scorillion's app icons from the pixel goat (social/assets/goat32.png), the same goat as @scorillion's avatar.
Writes app/assets/* (for `npm run icons`, which fills the iOS and Android icon sets) and site/icon-*.png (home-screen web app).
Run from the repo root: python3 app/scripts/make_icons.py"""
from PIL import Image, ImageDraw, ImageFont

SKY, BG = (12, 20, 51), (6, 10, 22)  # --sky and --bg in site/index.html
goat = Image.open("social/assets/goat32.png").convert("RGBA")


def card(size, goat_h, bg=SKY, transparent=False):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0) if transparent else bg + (255,))
    s = max(1, round(goat_h / goat.height))
    g = goat.resize((goat.width * s, goat.height * s), Image.NEAREST)
    im.alpha_composite(g, ((size - g.width) // 2, (size - g.height) // 2))
    return im if transparent else im.convert("RGB")  # store icons can't have transparency


AMBER, RED, DEEP = (255, 200, 58), (255, 90, 78), (58, 13, 18)  # the SCORILLION logo colors in site/index.html


def badge(size, goat_h, text_px, bg=SKY, transparent=False):
    """A small goat with SCORILLION underneath, in the lobby logo's style (amber with stacked red shadows)."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0) if transparent else bg + (255,))
    s = max(1, round(goat_h / goat.height))
    g = goat.resize((goat.width * s, goat.height * s), Image.NEAREST)
    font = ImageFont.truetype("site/fonts/PressStart2P.woff2", text_px)
    word = "SCORILLION"
    tw = font.getbbox(word)[2]
    gap = round(text_px * 0.55)
    top = (size - (g.height + gap + text_px)) // 2
    im.alpha_composite(g, ((size - g.width) // 2, top))
    d = ImageDraw.Draw(im)
    x, y, o = (size - tw) // 2, top + g.height + gap, max(1, round(text_px / 26))
    for k, c in ((3, DEEP), (2, RED), (1, RED)):
        d.text((x + k * o, y + k * o), word, font=font, fill=c)
    d.text((x, y), word, font=font, fill=AMBER)
    return im if transparent else im.convert("RGB")


badge(1024, 330, 76).save("app/assets/icon-only.png")
badge(1024, 220, 50, transparent=True).save("app/assets/icon-foreground.png")  # android adaptive: keep inside the safe zone
Image.new("RGB", (1024, 1024), SKY).save("app/assets/icon-background.png")
for name, bg in (("splash.png", BG), ("splash-dark.png", BG)):
    card(2732, 450, bg=bg).save("app/assets/" + name)
badge(192, 64, 14).save("site/icon-192.png")
badge(512, 165, 38).save("site/icon-512.png")
badge(512, 110, 25).save("site/icon-maskable-512.png")  # maskable: goat inside the 80% circle
print("icons written")
