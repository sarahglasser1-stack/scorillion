"""Draws scorillion's app icons from the pixel goat (social/assets/goat32.png), the same goat as @scorillion's avatar.
Writes app/assets/* (for `npm run icons`, which fills the iOS and Android icon sets) and site/icon-*.png (home-screen web app).
Run from the repo root: python3 app/scripts/make_icons.py"""
from PIL import Image

SKY, BG = (12, 20, 51), (6, 10, 22)  # --sky and --bg in site/index.html
goat = Image.open("social/assets/goat32.png").convert("RGBA")


def card(size, goat_h, bg=SKY, transparent=False):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0) if transparent else bg + (255,))
    s = max(1, round(goat_h / goat.height))
    g = goat.resize((goat.width * s, goat.height * s), Image.NEAREST)
    im.alpha_composite(g, ((size - g.width) // 2, (size - g.height) // 2))
    return im if transparent else im.convert("RGB")  # store icons can't have transparency


card(1024, 675).save("app/assets/icon-only.png")
card(1024, 540, transparent=True).save("app/assets/icon-foreground.png")  # android adaptive: keep inside the safe zone
Image.new("RGB", (1024, 1024), SKY).save("app/assets/icon-background.png")
for name, bg in (("splash.png", BG), ("splash-dark.png", BG)):
    card(2732, 450, bg=bg).save("app/assets/" + name)
card(192, 128).save("site/icon-192.png")
card(512, 360).save("site/icon-512.png")
card(512, 270).save("site/icon-maskable-512.png")  # maskable: goat inside the 80% circle
print("icons written")
