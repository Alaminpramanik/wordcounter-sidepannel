#!/usr/bin/env python3
"""Generate Chrome Web Store listing assets.

Renders the REAL side-panel markup with headless Chrome (sample data, no
chrome.* APIs needed), then composes branded screenshots + promo tiles.
"""
import os, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "assets")
os.makedirs(OUT, exist_ok=True)

ACCENT = (37, 99, 235)
ACCENT_DK = (29, 78, 216)
INK = (26, 27, 30)
MUTED = (107, 114, 128)
BG = (238, 242, 251)

F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def font(bold, size):
    return ImageFont.truetype(FB if bold else F, size)

CSS = os.path.join(ROOT, "sidepanel.css")

# ---- Demo panel HTML (mirrors sidepanel.html, static sample data) ----
def kd_items(rows):
    return "".join(
        f'<li><span class="kd-term">{t}</span><span class="kd-badge">{c}</span></li>'
        for t, c in rows
    )

def saved_items(rows):
    return "".join(
        f'<li class="saved-item"><button class="saved-load">'
        f'<span class="saved-prev">{p}</span> <small>({w} words)</small>'
        f'</button><button class="saved-del">×</button></li>'
        for p, w in rows
    )

def demo(stats, times, text, kd_open, saved_open,
         kd_rows=None, saved_rows=None, dark=False):
    body_cls = "dark" if dark else ""
    kd_cls = "kd" if kd_open else "kd collapsed"
    sv_cls = "kd" if saved_open else "kd collapsed"
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="file://{CSS}">
<style>html{{background:#888}}html,body{{height:720px;}}body{{width:390px;margin:0;}}</style></head>
<body class="{body_cls}">
<header class="topbar">
  <button class="title-btn"><span class="stats-caret">▾</span> Word Counter</button>
  <button class="icon-btn">🌙</button>
</header>
<div id="stats-wrap">
<section class="stats">
  <div class="stat primary"><span class="num">{stats[0]}</span><span class="label">Words</span></div>
  <div class="stat primary"><span class="num">{stats[1]}</span><span class="label">Characters</span></div>
  <div class="stat"><span class="num">{stats[2]}</span><span class="label">Chars (no space)</span></div>
  <div class="stat"><span class="num">{stats[3]}</span><span class="label">Sentences</span></div>
  <div class="stat"><span class="num">{stats[4]}</span><span class="label">Paragraphs</span></div>
  <div class="stat"><span class="num">{stats[5]}</span><span class="label">Lines</span></div>
</section>
<section class="times">
  <div class="time">⏱️ Reading: <span>{times[0]}</span></div>
  <div class="time">🗣️ Speaking: <span>{times[1]}</span></div>
</section>
</div>
<div class="toolbar">
  <button class="btn">Count this page</button>
  <button class="btn">Paste</button>
  <button class="btn">Copy</button>
  <button class="btn">Save</button>
  <button class="btn danger">Clear</button>
</div>
<section class="{sv_cls}">
  <div class="kd-head">
    <button class="kd-title"><span class="kd-caret">▾</span> Saved</button>
    <span class="saved-count">{len(saved_rows or [])}</span>
  </div>
  <ul class="kd-list">{saved_items(saved_rows or [])}</ul>
</section>
<section class="{kd_cls}">
  <div class="kd-head">
    <button class="kd-title"><span class="kd-caret">▾</span> Keyword Density</button>
    <div class="kd-tabs">
      <button class="kd-tab active">x1</button>
      <button class="kd-tab">x2</button>
      <button class="kd-tab">x3</button>
    </div>
  </div>
  <ul class="kd-list">{kd_items(kd_rows or [])}</ul>
</section>
<textarea id="input">{text}</textarea>
<footer class="hint">Tip: select text on a page, or right-click → "Count selected text".</footer>
</body></html>"""

PANEL_W = 390
def shoot(html, name, h=720):
    path = os.path.join(tempfile.gettempdir(), name + ".html")
    with open(path, "w") as f:
        f.write(html)
    out = os.path.join(tempfile.gettempdir(), name + ".png")
    # Render in a wide window (Chrome enforces a min width) then crop the
    # fixed-width body to PANEL_W so the panel is never clipped.
    subprocess.run([
        "google-chrome", "--headless=new", "--disable-gpu", "--hide-scrollbars",
        "--force-device-scale-factor=2", f"--window-size=640,{h}",
        f"--screenshot={out}", f"file://{path}",
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    img = Image.open(out).convert("RGBA").crop((0, 0, PANEL_W * 2, h * 2))
    # Trim the grey html background (136,136,136) below the panel content.
    px = img.load()
    bottom = img.height
    for y in range(img.height - 1, -1, -1):
        r, g, b, _ = px[img.width // 2, y]
        if not (120 < r < 150 and 120 < g < 150 and 120 < b < 150):
            bottom = y + 1
            break
    return img.crop((0, 0, img.width, bottom))

def rounded(img, radius):
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, img.size[0], img.size[1]], radius, fill=255)
    img.putalpha(mask)
    return img

def shadowed(canvas, panel, x, y):
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle([x+6, y+12, x+panel.width+6, y+panel.height+12], 26, fill=(20, 30, 60, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(16))
    canvas.alpha_composite(sh)
    canvas.alpha_composite(panel, (x, y))

def wrap(draw, text, fnt, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines

def screenshot(panel_img, headline, bullets, fname):
    W, H = 1280, 800
    canvas = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(canvas)
    # accent side band
    d.rectangle([0, 0, W, 8], fill=ACCENT)
    # scale panel to fit height
    target_h = 700
    scale = target_h / panel_img.height
    pw = int(panel_img.width * scale)
    panel = rounded(panel_img.resize((pw, target_h), Image.LANCZOS), 24)
    px = W - pw - 80
    shadowed(canvas, panel, px, 50)
    # text column
    tx = 70
    # logo chip
    d.rounded_rectangle([tx, 90, tx+56, 146], 14, fill=ACCENT)
    lf = font(True, 34)
    d.text((tx+12, 96), "W", font=lf, fill=(255, 255, 255))
    # headline
    hf = font(True, 46)
    y = 180
    for line in wrap(d, headline, hf, px - tx - 50):
        d.text((tx, y), line, font=hf, fill=INK)
        y += 58
    y += 16
    bf = font(False, 25)
    bbf = font(True, 25)
    for b in bullets:
        d.ellipse([tx+2, y+9, tx+12, y+19], fill=ACCENT)
        for i, line in enumerate(wrap(d, b, bf, px - tx - 60)):
            d.text((tx+26, y), line, font=bf, fill=(55, 60, 70))
            y += 34
        y += 12
    canvas.convert("RGB").save(os.path.join(OUT, fname), quality=95)
    print("wrote", fname)

# ---------- Build the three panel states ----------
EN = "The quick guide to writing better: count your words, track sentences, and watch your reading time. Works while you type and updates live in any language."

p1 = shoot(demo(["3,289","22,857","20,798","304","9","181"],
                ["14m 18s","25m 18s"], EN, False, False), "p1")

p2 = shoot(demo(["3,289","22,857","20,798","304","9","181"],
                ["14m 18s","25m 18s"], EN, True, False,
                kd_rows=[("writing","9 (3%)"),("words","9 (3%)"),("count","8 (3%)"),
                         ("track","6 (2%)"),("reading","5 (2%)"),("guide","5 (2%)"),
                         ("better","5 (2%)"),("sentences","5 (2%)")]), "p2")

BN = "আমি বাংলায় গান গাই। এই এক্সটেনশন যেকোনো ভাষায় শব্দ গণনা করতে পারে — বাংলা, English, 中文, العربية সব ঠিকঠাক।"
p3 = shoot(demo(["1,204","6,540","5,330","88","4","52"],
                ["5m 14s","9m 16s"], BN, False, True,
                dark=False,
                saved_rows=[("Blog draft — intro paragraph about pro…", 512),
                            ("আমি বাংলায় গান গাই, এই লেখাটি…", 240),
                            ("Email reply to the marketing team reg…", 98)]), "p3")

screenshot(p1, "Count words in any language",
           ["Words, characters, sentences, paragraphs & lines — live as you type.",
            "Reading & speaking time estimates.",
            "Select text on any web page to count it instantly."], "screenshot-1.png")

screenshot(p2, "Keyword density, x1 / x2 / x3",
           ["See your most-used words and phrases.",
            "Single words, 2-word and 3-word phrases.",
            "Great for SEO and tightening your writing."], "screenshot-2.png")

screenshot(p3, "Save notes. 100+ languages.",
           ["Save text as sticky notes — load them back anytime.",
            "Full support for Bangla, CJK, Arabic and more.",
            "Dark mode included."], "screenshot-3.png")

# Screenshot 4 — counting text selected on a web page
SEL = "“The best way to predict the future is to invent it. People who are crazy enough to think they can change the world are the ones who do.”"
p4 = shoot(demo(["26","139","115","2","1","1"],
                ["6s","12s"], SEL, False, False), "p4")
screenshot(p4, "Count any text you select",
           ["Select text on any web page — it appears here instantly.",
            "Right-click → “Count selected text”.",
            "Or hit “Count this page” for the whole page."], "screenshot-4.png")

# Screenshot 5 — dark mode
p5 = shoot(demo(["3,289","22,857","20,798","304","9","181"],
                ["14m 18s","25m 18s"], EN, True, False, dark=True,
                kd_rows=[("writing","9 (3%)"),("words","9 (3%)"),("count","8 (3%)"),
                         ("track","6 (2%)"),("reading","5 (2%)"),("guide","5 (2%)"),
                         ("better","5 (2%)"),("sentences","5 (2%)")]), "p5")
screenshot(p5, "Dark mode, built in",
           ["Easy on the eyes for late-night writing.",
            "All the same counting and keyword tools.",
            "Your text and theme are saved automatically."], "screenshot-5.png")

# ---------- Promo tiles ----------
def wmark(d, x, y, s, color=(255,255,255)):
    d.rounded_rectangle([x, y, x+s, y+s], int(s*0.22), fill=ACCENT if color!=ACCENT else (255,255,255))
    f = font(True, int(s*0.62))
    bb = d.textbbox((0,0), "W", font=f)
    d.text((x+(s-(bb[2]-bb[0]))/2-bb[0], y+(s-(bb[3]-bb[1]))/2-bb[1]), "W", font=f, fill=color)

def fit_font(d, text, bold, max_size, maxw):
    size = max_size
    while size > 8 and d.textlength(text, font=font(bold, size)) > maxw:
        size -= 1
    return font(bold, size)

def tile(w, h, fname, title_size, sub):
    img = Image.new("RGB", (w, h), ACCENT)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([w*0.55, -40, w+40, h+40], 40, fill=ACCENT_DK)
    s = int(h*0.30)
    lx = int(w*0.06)
    wmark(d, lx, int(h/2 - s/2), s, color=ACCENT)
    tx = lx + s + int(w*0.045)
    avail = w - tx - int(w*0.05)
    tf = fit_font(d, "Word Counter", True, title_size, avail)
    sf = fit_font(d, sub, False, int(title_size*0.42), avail)
    ts = tf.size + 14 + sf.size
    y = (h - ts) / 2
    d.text((tx, y), "Word Counter", font=tf, fill=(255, 255, 255))
    d.text((tx, y + tf.size + 14), sub, font=sf, fill=(220, 230, 250))
    img.save(os.path.join(OUT, fname), quality=95)
    print("wrote", fname)

tile(440, 280, "promo-small-440x280.png", 46, "Count words in any language")
tile(1400, 560, "promo-marquee-1400x560.png", 110, "Words · keyword density · 100+ languages")

print("\nAll assets in", OUT)
