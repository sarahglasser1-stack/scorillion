#!/usr/bin/env python3
"""Render Scorillion Instagram posts from a JSON spec.

Usage:
  python3 social/render.py social/posts/2026-12-04-welcome/post.json
  python3 social/render.py --avatar social/out/avatar.png

A post spec is JSON:
{
  "slides": [ {"layout": "...", ...}, ... ],   # 1 slide = single post, 2+ = carousel
  "caption": "..."
}
PNG slides (1080x1350, Instagram's 4:5 portrait) are written next to the spec
as slide-01.png, slide-02.png, ... plus caption.txt.

Layouts (all text is plain; *word* turns a word amber):
  title    : {"lines": ["big text", ...], "sub": "smaller text", "goat": true}
  stat     : {"kicker": "...", "number": "1,275,309", "lines": ["what it means"], "note": "source / small print"}
  question : {"kicker": "question of the day", "question": "...", "hint": "..."}
  fact     : {"kicker": "...", "lines": ["..."], "note": "source / small print"}
  climb    : {"kicker": "...", "steps": [["label", "pts"], ...]}   # goats climbing
  cta      : {"lines": ["..."], "url": "scorillion.io"}
  ladder   : {"kicker": "...", "rows": [["label", "pts", "#color"], ...], "foot": "...", "url": "scorillion.io"}
"""
import base64, html, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE
W, H = 1080, 1350

def b64(p):
    return base64.b64encode(Path(p).read_bytes()).decode()

FONTS = f"""
@font-face{{font-family:VT;src:url(data:font/woff2;base64,{b64(HERE/'fonts/VT323.woff2')}) format('woff2')}}
@font-face{{font-family:PS;src:url(data:font/woff2;base64,{b64(HERE/'fonts/PressStart2P.woff2')}) format('woff2')}}
"""
GOAT = f"data:image/png;base64,{b64(HERE/'assets/goat32.png')}"

CSS = FONTS + """
:root{--navy:#0c1433;--deep:#060a16;--amber:#ffc83a;--red:#ff5a4e;--chalk:#f2eedf;--dim:#8d97b5;--turf:#4fd36a;--amber-deep:#6a4a07}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1350px;background:var(--navy)}
.s{position:relative;width:1080px;height:1350px;background:radial-gradient(120% 45% at 50% 100%,rgba(255,200,58,.22),rgba(255,200,58,.05) 45%,transparent 70%),var(--navy);color:var(--chalk);font-family:VT;overflow:hidden}
.hdr{position:absolute;top:58px;left:64px;font-family:PS;font-size:26px;color:var(--amber);letter-spacing:.04em;text-shadow:2px 2px 0 var(--red),4px 4px 0 var(--red),6px 6px 0 #3a0d12}
.pg{position:absolute;top:58px;right:64px;font-family:VT;font-size:34px;color:var(--dim);letter-spacing:.06em}
.ft{position:absolute;bottom:52px;left:64px;font-size:34px;color:var(--dim);letter-spacing:.04em}
.fr{position:absolute;bottom:52px;right:64px;font-size:34px;color:var(--dim);letter-spacing:.04em}
.body{position:absolute;left:64px;right:64px;top:150px;bottom:130px;display:flex;flex-direction:column;justify-content:center}
.c{align-items:center;text-align:center}
b{font-weight:400;color:var(--amber)}
.big b,.mid b{text-shadow:3px 3px 0 var(--red),6px 6px 0 #3a0d12}
.big{font-size:104px;line-height:1.02;letter-spacing:.01em}
.mid{font-size:70px;line-height:1.12}
.sm{font-size:44px;line-height:1.2;color:var(--chalk)}
.note{font-size:32px;line-height:1.25;color:var(--dim);margin-top:40px}
.kick{font-family:PS;font-size:24px;color:var(--amber);text-shadow:2px 2px 0 var(--amber-deep);letter-spacing:.06em;margin-bottom:44px;line-height:1.5}
.num{font-family:PS;font-size:118px;line-height:1;color:var(--amber);text-shadow:6px 6px 0 var(--red),12px 12px 0 var(--red),18px 18px 0 #3a0d12;margin-bottom:64px;white-space:nowrap}
.goat{image-rendering:pixelated;display:block}
.climb{display:flex;align-items:flex-end;justify-content:space-around;height:820px;padding-bottom:24px}
.step{display:flex;flex-direction:column;align-items:center;gap:18px}
.step .lab{font-size:38px;color:var(--chalk);text-align:center;max-width:300px;line-height:1}
.step .pts{font-family:PS;font-size:22px;color:var(--amber)}
.ground{height:10px;background:var(--turf);margin:0 -64px}
.ladder{display:flex;flex-direction:column;gap:34px;margin-top:10px}
.row{display:flex;justify-content:space-between;align-items:baseline;border-bottom:2px dashed rgba(242,238,223,.14);padding-bottom:22px}
.tn{font-family:PS;font-size:30px;letter-spacing:.02em}
.tp{font-size:56px;color:var(--chalk)}
.phone{flex:none;width:460px;height:960px;border-radius:64px;padding:16px;background:#05070f;box-shadow:0 0 0 3px #2a3354,0 30px 80px rgba(0,0,0,.55)}
.phone img{width:100%;height:100%;border-radius:50px;object-fit:fill;display:block}
.url{font-family:PS;font-size:46px;color:var(--amber);text-shadow:4px 4px 0 var(--red);margin-top:70px}
"""

def rich(t):
    t = html.escape(str(t).lower())  # brand voice: everything lowercase (Sarah, 2026-12-04)
    return re.sub(r"\*(.+?)\*", r"<b>\1</b>", t)

def goat(px, mirror=True, extra=""):
    w = 32 * px
    tf = "transform:scaleX(-1);" if mirror else ""
    return f'<img class="goat" src="{GOAT}" style="width:{w}px;{tf}{extra}">'

def lines(ls, cls):
    return "".join(f'<div class="{cls}">{rich(l) or "&nbsp;"}</div>' for l in ls)

def slide_html(s, i, n):
    lay = s["layout"]
    if lay == "title":
        inner = (goat(9, extra="margin:0 auto 70px") if s.get("goat") else "") + lines(s["lines"], "big")
        if s.get("sub"):
            inner += f'<div class="sm" style="margin-top:56px;color:var(--dim)">{rich(s["sub"])}</div>'
        body = f'<div class="body c">{inner}</div>'
    elif lay == "stat":
        inner = (f'<div class="kick">{rich(s["kicker"])}</div>' if s.get("kicker") else "")
        inner += f'<div class="num">{rich(s["number"])}</div>' + lines(s.get("lines", []), "mid")
        if s.get("note"):
            inner += f'<div class="note">{rich(s["note"])}</div>'
        body = f'<div class="body c">{inner}</div>'
    elif lay == "question":
        inner = f'<div class="kick">{rich(s.get("kicker","question of the day"))}</div>'
        inner += f'<div class="big">{rich(s["question"])}</div>'
        if s.get("hint"):
            inner += f'<div class="sm" style="margin-top:60px;color:var(--dim)">{rich(s["hint"])}</div>'
        body = f'<div class="body">{inner}</div>'
    elif lay == "fact":
        inner = (f'<div class="kick">{rich(s["kicker"])}</div>' if s.get("kicker") else "")
        inner += lines(s["lines"], "mid")
        if s.get("note"):
            inner += f'<div class="note">{rich(s["note"])}</div>'
        body = f'<div class="body">{inner}</div>'
    elif lay == "climb":
        steps = s["steps"]
        cols = []
        for k, (lab, pts) in enumerate(steps):
            lift = int(k * 330 / max(1, len(steps) - 1))
            size = 4 + k * 2 if len(steps) <= 3 else 3 + k
            cols.append(f'<div class="step" style="margin-bottom:{lift}px">{goat(size)}'
                        f'<div class="lab">{rich(lab)}</div><div class="pts">{rich(pts)}</div></div>')
        inner = (f'<div class="kick" style="text-align:center">{rich(s["kicker"])}</div>' if s.get("kicker") else "")
        inner += f'<div class="climb">{"".join(cols)}</div><div class="ground"></div>'
        body = f'<div class="body">{inner}</div>'
    elif lay == "ladder":
        rows = "".join(f'<div class="row"><span class="tn" style="color:{c}">{rich(l)}</span><span class="tp">{rich(pt)}</span></div>'
                       for l, pt, c in s["rows"])
        inner = (f'<div class="kick">{rich(s["kicker"])}</div>' if s.get("kicker") else "")
        inner += f'<div class="ladder">{rows}</div>'
        if s.get("foot"):
            inner += f'<div class="mid" style="margin-top:56px">{rich(s["foot"])}</div>'
        if s.get("url"):
            inner += f'<div class="url" style="margin-top:40px">{rich(s["url"])}</div>'
        body = f'<div class="body">{inner}</div>'
    elif lay == "phone":
        # Dec 10: a real phone screenshot of the site in a phone frame, text on the left
        img = b64(BASE / s["image"])
        txt = (f'<div class="kick">{rich(s["kicker"])}</div>' if s.get("kicker") else "") + lines(s["lines"], "sm")
        if s.get("note"):
            txt += f'<div class="note">{rich(s["note"])}</div>'
        body = (f'<div class="body" style="flex-direction:row;align-items:center;gap:48px">'
                f'<div style="flex:1">{txt}</div>'
                f'<div class="phone"><img src="data:image/png;base64,{img}"></div></div>')
    elif lay == "cta":
        inner = goat(7, extra="margin:0 auto 64px") + lines(s["lines"], "mid")
        inner += f'<div class="url">{rich(s.get("url","scorillion.io"))}</div>'
        body = f'<div class="body c">{inner}</div>'
    else:
        raise SystemExit(f"unknown layout {lay}")
    pg = f'<div class="pg">{i:02d} / {n:02d}</div>' if n > 1 else ""
    right = "swipe ›" if i < n else "scorillion.io"
    return (f'<div class="s"><div class="hdr">SCORILLION</div>{pg}{body}'
            f'<div class="ft">@scorillion</div><div class="fr">{right}</div></div>')

def shoot(pages, outs, size=(W, H)):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        import os
        exe = os.environ.get("CHROMIUM_PATH") or ("/opt/pw-browsers/chromium" if os.path.exists("/opt/pw-browsers/chromium") else None)
        try:
            b = p.chromium.launch()
        except Exception:
            b = p.chromium.launch(executable_path=exe)
        pg = b.new_page(viewport={"width": size[0], "height": size[1]}, device_scale_factor=1)
        for doc, out in zip(pages, outs):
            pg.set_content(doc)
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(150)
            pg.screenshot(path=str(out), clip={"x": 0, "y": 0, "width": size[0], "height": size[1]})
            print("wrote", out)
        b.close()

def doc(body, w=W, h=H):
    return f"<!doctype html><html><head><meta charset=utf-8><style>{CSS}html,body{{width:{w}px;height:{h}px}}</style></head><body>{body}</body></html>"

def render_post(spec_path):
    global BASE
    spec_path = Path(spec_path)
    BASE = spec_path.parent
    spec = json.loads(spec_path.read_text())
    slides = spec["slides"]
    n = len(slides)
    pages = [doc(slide_html(s, i + 1, n)) for i, s in enumerate(slides)]
    outs = [spec_path.parent / f"slide-{i+1:02d}.png" for i in range(n)]
    shoot(pages, outs)
    # brand voice: lowercase, no hashtags (Sarah, 2026-12-04)
    cap = re.sub(r"(?<!\S)#\w+", "", spec["caption"].lower())
    cap = re.sub(r"[ \t]+\n", "\n", cap)
    cap = re.sub(r"\n{3,}", "\n\n", cap).strip()
    (spec_path.parent / "caption.txt").write_text(cap + "\n")
    print("wrote", spec_path.parent / "caption.txt")

def render_avatar(out, size=320, scale=3):
    """Profile picture: small, crisp pixel goat on the game's navy (like Krillion's small shrimp).
    Instagram stores profile pictures at 320x320, so render at exactly that size with an integer
    nearest-neighbour scale: every sprite pixel stays a sharp square, no resampling blur."""
    from PIL import Image
    g = Image.open(HERE / "assets/goat32.png").convert("RGBA").transpose(Image.FLIP_LEFT_RIGHT)
    g = g.resize((g.width * scale, g.height * scale), Image.NEAREST)
    a = Image.new("RGBA", (size, size), (12, 20, 51, 255))  # --sky #0c1433
    a.paste(g, ((size - g.width) // 2, (size - g.height) // 2 + scale), g)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    a.convert("RGB").save(out)
    print("wrote", out)

if __name__ == "__main__":
    if sys.argv[1] == "--avatar":
        render_avatar(sys.argv[2])
    else:
        for a in sys.argv[1:]:
            render_post(a)
