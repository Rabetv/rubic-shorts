"""Einfache Erklär-Grafiken für Tiefe/Größe und Strecken (statt abstrakter Stockfotos).

Story-Shot:  "img": {"diagram": "depth", "depth": 5.2, "label": "5,2 m",
                     "refs": [{"h": 1.8, "label": "Mensch"}], "branches": 2, "bolt": true}
             "img": {"diagram": "route", "from": "Nördlinger Ries", "to": "Böhmen",
                     "dist": "rund 400 km", "bg": {"unsplash": "..."}}
Koordinaten unten in Ausgabe-Pixeln (1080x1920), gezeichnet mit Supersampling SC.
Inhalt liegt zwischen y≈430 und y≈1180, damit Bildtext (oben) und Untertitel (unten) frei bleiben.
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, "assets", "Gelasio.ttf")
GOLD = (236, 203, 128)
GLASS = (190, 235, 255)


def _font(px):
    try:
        return ImageFont.truetype(FONT, int(px))
    except Exception:
        return ImageFont.load_default()


def _gradient(bw, bh, top, bottom, y0=0, y1=None):
    y1 = bh if y1 is None else y1
    a = np.zeros((bh, bw, 3), np.float32)
    t = np.clip((np.arange(bh) - y0) / max(1, y1 - y0), 0, 1)[:, None, None]
    a[:] = np.array(top, np.float32) * (1 - t) + np.array(bottom, np.float32) * t
    return a


def _noise(bw, bh, amt, seed):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, (bh // 6 + 1, bw // 6 + 1)).astype(np.float32)
    n = np.asarray(Image.fromarray(((n * 40) + 128).clip(0, 255).astype(np.uint8)).resize((bw, bh), Image.BICUBIC), np.float32)
    return (n - 128) / 128 * amt


def _glow(base, layer, radius):
    g = layer.filter(ImageFilter.GaussianBlur(radius))
    base.alpha_composite(g)
    base.alpha_composite(layer)


def _text(d, xy, s, px, fill, anchor="la", stroke=None):
    d.text(xy, s, font=_font(px), fill=fill, anchor=anchor,
           stroke_width=int(px * 0.06) if stroke else 0, stroke_fill=stroke or (0, 0, 0))


def depth(spec, bw, bh, sc):
    X = lambda v: int(v * sc)
    surf, bottom = 520, 1170
    refs = spec.get("refs", [])
    dmax = max([spec["depth"]] + [r["h"] for r in refs]) * 1.08
    ppm = (bottom - surf) / dmax                                   # Pixel pro Meter (Ausgabe)
    sky = _gradient(bw, bh, (14, 16, 34), (40, 34, 52), 0, X(surf))
    ground = _gradient(bw, bh, (120, 92, 58), (48, 36, 26), X(surf), X(bottom + 300))
    ground += _noise(bw, bh, 18, 3)[..., None]
    rows = np.arange(bh)[:, None, None]
    a = np.where(rows < X(surf), sky, ground)
    for k, yy in enumerate(np.linspace(surf + 60, bottom + 200, 7)):      # Schichtlinien
        band = (np.abs(rows - X(yy + 10 * math.sin(k))) < X(2)).astype(np.float32)
        a = a * (1 - 0.18 * band)
    img = Image.fromarray(a.clip(0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(img)
    d.line([(0, X(surf)), (bw, X(surf))], fill=(210, 180, 130, 255), width=X(4))

    cx = 600
    rnd = random.Random(spec.get("seed", 5))
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    if spec.get("bolt", True):                                     # Blitz über der Einschlagstelle
        pts, x, y = [], cx, 120
        while y < surf:
            pts.append((X(x), X(y)))
            x += rnd.uniform(-45, 45); y += rnd.uniform(40, 80)
        pts.append((X(cx), X(surf)))
        ld.line(pts, fill=(235, 230, 255, 255), width=X(7), joint="curve")
    # Glasröhre mit Ästen
    def tube(x0, y0, y_end, drift, w):
        pts, x, y = [], x0, y0
        while y < y_end:
            pts.append((X(x), X(y)))
            x += rnd.uniform(-14, 14) + drift; y += rnd.uniform(18, 34)
        pts.append((X(x), X(y_end)))
        ld.line(pts, fill=GLASS + (255,), width=X(w), joint="curve")
        return x
    yd = surf + spec["depth"] * ppm
    tube(cx, surf, yd, 0, 14)
    for b in range(max(0, spec.get("branches", 1) - 1)):
        ys = surf + (0.12 + 0.1 * b) * (yd - surf)
        tube(cx, ys, surf + spec.get("depth2", spec["depth"] * 0.92) * ppm, 3.5 * (1 if b % 2 == 0 else -1), 10)
    _glow(img, lay, X(14))
    d = ImageDraw.Draw(img)

    # Maßstab links
    rx = 150
    d.line([(X(rx), X(surf)), (X(rx), X(yd))], fill=(255, 255, 255, 230), width=X(4))
    step = 1 if dmax <= 12 else 5
    m = step
    while m <= spec["depth"] + 1e-6:
        y = X(surf + m * ppm)
        d.line([(X(rx - 22), y), (X(rx + 22), y)], fill=(255, 255, 255, 230), width=X(4))
        _text(d, (X(rx - 34), y), f"{m} m", 34 * sc, (255, 255, 255, 230), "rm", stroke=(0, 0, 0))
        m += step
    # Tiefe hervorheben
    d.line([(X(rx), X(yd)), (X(cx - 40), X(yd))], fill=GOLD + (255,), width=X(4))
    _text(d, (X(cx + 60), X(yd)), spec.get("label", f"{spec['depth']} m"), 76 * sc, GOLD + (255,), "lm", stroke=(0, 0, 0))
    # Vergleichsgrößen rechts
    for j, r in enumerate(refs):
        x = 930 - j * 70
        y1 = X(surf + r["h"] * ppm)
        d.line([(X(x), X(surf)), (X(x), y1)], fill=(255, 255, 255, 170), width=X(3))
        d.line([(X(x - 16), y1), (X(x + 16), y1)], fill=(255, 255, 255, 170), width=X(3))
        _text(d, (X(x - 24), y1 + X(6)), r["label"], 30 * sc, (255, 255, 255, 200), "ra", stroke=(0, 0, 0))
    return img.convert("RGB")


def route(spec, bw, bh, sc, bg=None):
    X = lambda v: int(v * sc)
    if bg is not None:
        a = np.asarray(bg.convert("RGB"), np.float32) * 0.35
    else:
        a = _gradient(bw, bh, (18, 22, 30), (36, 30, 26)) + _noise(bw, bh, 10, 9)[..., None]
    img = Image.fromarray(a.clip(0, 255).astype(np.uint8)).convert("RGBA")
    A, B = spec.get("a_xy", (250, 1050)), spec.get("b_xy", (820, 640))
    mx, my = (A[0] + B[0]) / 2, min(A[1], B[1]) - 230                 # Bogen nach oben
    pts = [((1 - t) ** 2 * A[0] + 2 * (1 - t) * t * mx + t * t * B[0],
            (1 - t) ** 2 * A[1] + 2 * (1 - t) * t * my + t * t * B[1]) for t in np.linspace(0, 1, 120)]
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for k in range(0, len(pts) - 6, 8):                                  # gestrichelt
        ld.line([(X(x), X(y)) for x, y in pts[k:k + 5]], fill=GOLD + (255,), width=X(8))
    (x1, y1), (x2, y2) = pts[-6], pts[-1]
    ang = math.atan2(y2 - y1, x2 - x1)
    tip = [(x2, y2), (x2 - 46 * math.cos(ang - 0.45), y2 - 46 * math.sin(ang - 0.45)),
           (x2 - 46 * math.cos(ang + 0.45), y2 - 46 * math.sin(ang + 0.45))]
    ld.polygon([(X(x), X(y)) for x, y in tip], fill=GOLD + (255,))
    for (x, y), col in ((A, (255, 140, 90)), (B, GLASS)):
        ld.ellipse([X(x - 22), X(y - 22), X(x + 22), X(y + 22)], fill=col + (255,))
    _glow(img, lay, X(12))
    d = ImageDraw.Draw(img)
    _text(d, (X(A[0]), X(A[1] + 40)), spec["from"], 54 * sc, (255, 255, 255, 255), "ma", stroke=(0, 0, 0))
    _text(d, (X(B[0]), X(B[1] + 40)), spec["to"], 54 * sc, (255, 255, 255, 255), "ma", stroke=(0, 0, 0))
    if spec.get("dist"):
        px, py = pts[60]
        _text(d, (X(px), X(py - 40)), spec["dist"], 66 * sc, GOLD + (255,), "md", stroke=(0, 0, 0))
    return img.convert("RGB")


def render(spec, bw, bh, sc, bg=None):
    kind = spec["diagram"]
    if kind == "depth":
        return depth(spec, bw, bh, sc)
    if kind == "route":
        return route(spec, bw, bh, sc, bg)
    raise ValueError(f"Unbekannte Grafik '{kind}'")


if __name__ == "__main__":                                              # Vorschau
    import sys
    sc = 1.0
    depth({"depth": 5.2, "label": "5,2 m", "refs": [{"h": 1.8, "label": "Mensch"}, {"h": 3, "label": "Stockwerk"}],
           "branches": 2}, 1080, 1920, sc).save(sys.argv[1] if len(sys.argv) > 1 else "/tmp/depth.png")
    route({"from": "Nördlinger Ries", "to": "Böhmen", "dist": "rund 400 km"}, 1080, 1920, sc).save(
        sys.argv[2] if len(sys.argv) > 2 else "/tmp/route.png")
