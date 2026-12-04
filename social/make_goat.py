from PIL import Image, ImageDraw, ImageFont
f = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
im = Image.new("RGBA", (160,160), (0,0,0,0))
ImageDraw.Draw(im).text((10,10), "🐐", font=f, embedded_color=True)
im = im.crop(im.getbbox())
for n in (24,32):
    w = n; h = round(im.height*n/im.width)
    s = im.resize((w,h), Image.BOX)
    # hard alpha
    px = s.load()
    for y in range(h):
        for x in range(w):
            r,g,b,a = px[x,y]
            px[x,y] = (r,g,b,255) if a>110 else (0,0,0,0)
    s = s.convert("RGBA")
    s.save(f"assets/goat{n}.png")
    s.resize((w*20,h*20), Image.NEAREST).save(f"assets/goat{n}_big.png")
