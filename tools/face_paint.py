"""The Colorful face print (0.2.0): the flat artwork that is laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py            writes tools/chassis/face.png (the texture) and chassis/face_flat.png (a preview)

After the real pedal's layout (briefs/Colorful-ref, never shipped): a pink enamel box, a white panel with three knobs
on each of two rows (each in a printed pink double ring), the knob names under them, rainbow arcs rising behind the
lower row, a script wordmark across the pink below them, two LED windows and two footswitches with their names.
Our one spin stands where the maker's art stands: the arcs are an OIL FILM (muted interference colours, drifting
round the arc), the script reads Colorful with oil drops for the dots of its two i's, and the Greasy.wtf mark sits
under it where the maker's own name sits on the real box.
Everything is drawn from code with fixed seeds. The lettering is drawn stroke by stroke (no font is close).
Nothing is traced or copied. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 6                                                # texture pixels per face unit
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")

PINK = (232, 90, 152)                                # the enamel (the 3D box uses the same colour)
WHITE = (244, 243, 245)
INKPINK = (226, 84, 146)                             # the print on the white panel
FILM = [(176, 98, 168), (124, 96, 196), (78, 122, 206), (70, 188, 186), (142, 196, 104), (214, 170, 84)]
DROP = (90, 206, 196)                                # the oil drops on the two i's


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise(w, h, cell, rng):
    small = rng.random((h // cell + 3, w // cell + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cell, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cell, cell, cell + w, cell + h)), np.float32) / 255.0


def mont(size, weight="ExtraBold"):
    f = ImageFont.truetype(FONT_MONT, int(round(size * K)))
    f.set_variation_by_name(weight)
    return f


class Layer:
    """One 'L' mask the size of the face; draw in face units, paint a colour through it."""

    def __init__(self):
        self.m = Image.new("L", (G.FW * K, G.FH * K), 0)
        self.d = ImageDraw.Draw(self.m)

    def box(self, b):
        return [v * K for v in b]

    def disc(self, cx, cy, r, v=255):
        self.d.ellipse(self.box([cx - r, cy - r, cx + r, cy + r]), fill=v)

    def ring(self, cx, cy, r, w, v=255):
        self.d.ellipse(self.box([cx - r, cy - r, cx + r, cy + r]), outline=v, width=max(1, int(round(w * K))))

    def rrect(self, b, r, v=255):
        self.d.rounded_rectangle(self.box(b), radius=r * K, fill=v)

    def poly(self, pts, v=255):
        self.d.polygon([(x * K, y * K) for x, y in pts], fill=v)

    def text(self, xy, s, size, weight="ExtraBold", v=255, track=0.0, stroke=0.0, rot=0.0):
        fnt = mont(size, weight)
        probe = ImageDraw.Draw(Image.new("L", (4, 4)))
        ws = [probe.textlength(ch, font=fnt) for ch in s]
        total = sum(ws) + track * K * (len(s) - 1)
        asc, desc = fnt.getmetrics()
        pad = int((stroke + 3) * K)
        t = Image.new("L", (int(total) + 2 * pad, asc + desc + 2 * pad), 0)
        td = ImageDraw.Draw(t)
        x = pad
        for ch, w_ in zip(s, ws):
            td.text((x, pad), ch, font=fnt, fill=255, stroke_width=int(round(stroke * K)), stroke_fill=255)
            x += w_ + track * K
        bb = t.getbbox()
        if rot:
            t = t.crop(bb).rotate(rot, Image.BICUBIC, expand=True)
            oy = xy[1] * K - t.height / 2
        else:
            t = t.crop((bb[0], 0, bb[2], t.height))           # sideways only: the baseline stays where the font puts it
            oy = xy[1] * K - (pad + asc - 0.36 * size * K)    # xy[1] is the middle of the capitals
        solid = Image.new("L", t.size, v)
        self.m.paste(solid, (int(round(xy[0] * K - t.width / 2)), int(round(oy))), t)

    def soft(self, blur=0.35):
        return np.asarray(self.m.filter(ImageFilter.GaussianBlur(blur * K)), np.float32)[..., None] / 255.0


def paint_over(col, layer, rgb):
    m = layer.soft()
    return col * (1 - m) + np.array(rgb, np.float32)[None, None, :] * m


# ----------------------------------------------------------------------------------------------------------------
# The script: letters drawn as strokes. Units: 1.0 = the height of an ascender, y up from the baseline.
# ----------------------------------------------------------------------------------------------------------------
def spline(pts, n=24):
    """Catmull-Rom through the points."""
    p = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for j in range(n):
            t = j / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in (0, 1)))
    out.append(pts[-1])
    return out


def ellipse_pts(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def curl(x, y, r, a0, turns=0.8, grow=-0.45, n=26):
    """A small spiral that winds inward from (x, y)'s polar start: the whimsical terminal of the script."""
    pts = []
    for i in range(n + 1):
        t = i / n
        a = math.radians(a0 + 360 * turns * t)
        rr = r * (1 + grow * t)
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    return pts


# glyph: (advance, [strokes]); a stroke is a list of control points; "dot" entries are drops
def glyphs():
    g = {}
    # O: a big round loop that overlaps itself, with a curl where it closes
    o = ellipse_pts(0.40, 0.41, 0.36, 0.40, 62, 62 + 365, 44)
    g["O"] = (0.86, [spline(o, 3)[::1], spline([(0.40 + 0.34 * math.cos(math.radians(62 + 365)) * 0.9, 0.41 + 0.38 * math.sin(math.radians(62 + 365)) * 0.9),
                                              (0.60, 0.80), (0.70, 0.86), (0.76, 0.80), (0.72, 0.74)], 12)], [])
    g["i"] = (0.30, [spline([(0.12, 0.50), (0.12, 0.30), (0.13, 0.10), (0.20, 0.02), (0.29, 0.06), (0.34, 0.14), (0.30, 0.20), (0.26, 0.15)], 14)],
              [("drop", 0.12, 0.72)])
    g["l"] = (0.36, [spline([(0.06, 0.86), (0.13, 0.99), (0.20, 0.96), (0.18, 0.80), (0.14, 0.50), (0.13, 0.20), (0.17, 0.04),
                             (0.27, 0.02), (0.34, 0.09), (0.31, 0.16), (0.27, 0.12)], 14)], [])
    g["S"] = (0.66, [spline([(0.60, 0.74), (0.50, 0.83), (0.34, 0.85), (0.18, 0.77), (0.15, 0.63), (0.28, 0.51), (0.45, 0.44), (0.60, 0.33),
                             (0.58, 0.14), (0.43, 0.03), (0.24, 0.03), (0.09, 0.14), (0.05, 0.22)], 14),
                     spline(curl(0.62, 0.74, 0.07, 160, 0.9), 4)], [])
    g["c"] = (0.50, [spline([(0.44, 0.40), (0.31, 0.50), (0.16, 0.45), (0.08, 0.29), (0.14, 0.11), (0.29, 0.04), (0.43, 0.11)], 14),
                     spline(curl(0.46, 0.44, 0.06, 200, 0.9), 4)], [])
    g["k"] = (0.56, [spline([(0.06, 0.86), (0.13, 0.99), (0.20, 0.96), (0.18, 0.80), (0.14, 0.50), (0.13, 0.20), (0.15, 0.04)], 14),
                     spline([(0.43, 0.54), (0.30, 0.46), (0.17, 0.32), (0.15, 0.27)], 12),
                     spline([(0.20, 0.34), (0.32, 0.22), (0.38, 0.08), (0.46, 0.02), (0.54, 0.06), (0.53, 0.13), (0.49, 0.10)], 12)], [])
    g["z"] = (0.56, [spline([(0.07, 0.50), (0.17, 0.52), (0.30, 0.50), (0.42, 0.48), (0.30, 0.34), (0.17, 0.18), (0.06, 0.07), (0.20, 0.04),
                             (0.38, 0.05), (0.50, 0.08), (0.56, 0.15), (0.51, 0.20), (0.47, 0.15)], 12),
                     spline(curl(0.07, 0.50, 0.05, 20, 0.9), 4)], [])
    # the letters of "Colorful" (the 0.2.0 name): same pen, same x-height, same little curls as the glyphs above
    c = ellipse_pts(0.40, 0.41, 0.36, 0.40, 55, 55 + 255, 40)
    g["C"] = (0.80, [spline(c, 3), spline(curl(0.60, 0.74, 0.07, 160, 0.9), 4)], [])
    o = ellipse_pts(0.25, 0.26, 0.19, 0.24, 90, 90 + 365, 36)
    g["o"] = (0.50, [spline(o, 3), spline([(0.25, 0.50), (0.35, 0.51), (0.44, 0.47), (0.47, 0.41)], 8)], [])
    g["r"] = (0.48, [spline([(0.07, 0.48), (0.12, 0.40), (0.13, 0.22), (0.12, 0.04)], 10),
                     spline([(0.14, 0.30), (0.21, 0.44), (0.33, 0.50), (0.43, 0.45), (0.45, 0.37), (0.41, 0.39)], 10)], [])
    g["f"] = (0.50, [spline([(0.14, 0.04), (0.16, 0.30), (0.20, 0.60), (0.26, 0.85), (0.36, 0.97), (0.46, 0.93), (0.45, 0.84), (0.40, 0.86)], 14),
                     spline([(0.04, 0.50), (0.16, 0.50), (0.30, 0.52), (0.42, 0.50)], 8)], [])
    g["u"] = (0.58, [spline([(0.06, 0.50), (0.06, 0.22), (0.14, 0.05), (0.28, 0.06), (0.35, 0.22), (0.36, 0.50)], 12),
                     spline([(0.36, 0.45), (0.37, 0.12), (0.44, 0.04), (0.54, 0.10), (0.52, 0.16)], 10)], [])
    return g


def drop_poly(cx, cy, r, n=48):
    """An oil drop: round at the bottom, drawn to a soft point at the top."""
    pts = []
    for i in range(n):
        a = math.tau * i / n
        x, y = math.cos(a), math.sin(a)
        if y > 0:                                    # the upper half pulls into a point
            k = 1.0 - 0.55 * y
            x *= k
            y = y * 1.55
        pts.append((cx + r * x, cy + r * y))
    return pts


def wordmark_layers(word="Colorful", em=61.0, x_stretch=1.22, cx=224.0, baseline=379.0, pen=0.068, track=0.015):
    """Return (white lettering layer, drop layer) in face units; the word is centred on cx."""
    gl = glyphs()
    total = sum(gl[c][0] + track for c in word) - track
    x0 = cx - total * em * x_stretch / 2.0
    white, drops = Layer(), Layer()

    def to_px(px, py, x_cur):
        return ((x_cur + px * em * x_stretch), baseline - py * em)

    x_cur = x0
    for ch in word:
        adv, strokes, dots = gl[ch]
        for s in strokes:
            pts = [to_px(px, py, x_cur) for px, py in s]
            n = len(pts)
            for i in range(n):
                t = i / max(1, n - 1)
                w = pen * em * (1.0 + 0.30 * math.sin(math.pi * t) - 0.10 * t)
                white.d.ellipse([(pts[i][0] - w / 2) * K, (pts[i][1] - w / 2) * K, (pts[i][0] + w / 2) * K, (pts[i][1] + w / 2) * K], fill=255)
                if i:                                # fill the gaps between samples
                    a, b = pts[i - 1], pts[i]
                    white.d.line([(a[0] * K, a[1] * K), (b[0] * K, b[1] * K)], fill=255, width=max(1, int(w * K)))
        for kind, dx, dy in dots:
            cxp, cyp = to_px(dx, dy, x_cur)
            pts = drop_poly(cxp, cyp, 0.088 * em)
            drops.poly([(p[0], p[1]) for p in pts])
        x_cur += (adv + track) * em * x_stretch
    return white, drops


# ----------------------------------------------------------------------------------------------------------------
# The film: concentric arcs in muted interference colours that drift round the arc
# ----------------------------------------------------------------------------------------------------------------
def film_colour(s):
    s = np.clip(s, 0, 1) * (len(FILM) - 1)
    i = np.clip(np.floor(s).astype(np.int32), 0, len(FILM) - 2)
    f = (s - i)[..., None]
    arr = np.array(FILM, np.float32)
    return arr[i] * (1 - f) + arr[i + 1] * f


BANDS = [(169, 188, 0.20), (130, 149, 0.46), (89, 109, 0.72)]     # inner r, outer r, where on the film it starts
THIN = (203, 207)


def rainbow(col, rng):
    cx, cy = G.RAINBOW
    h, w = G.FH * K, G.FW * K
    y0, y1 = int(150 * K), int(362 * K)
    yy, xx = np.mgrid[y0:y1, 0:w].astype(np.float32)
    x, y = xx / K, yy / K
    r = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
    ang = np.arctan2(cy - y, x - cx)                  # 0 = right, pi/2 = up
    cut = smooth(358.0, 354.0, y)                     # the arcs stop at the lettering line
    sub = col[y0:y1].copy()
    inside = smooth(207.5, 206.5, r) * cut
    sub = sub * (1 - inside[..., None]) + np.array(WHITE, np.float32) * inside[..., None]      # the white half disc
    # the thin outer line: printed in the pink
    thin = smooth(THIN[0] - 0.4, THIN[0] + 0.4, r) * (1 - smooth(THIN[1] - 0.4, THIN[1] + 0.4, r)) * cut
    sub = sub * (1 - thin[..., None]) + np.array(INKPINK, np.float32) * thin[..., None]
    drift = value_noise(w, y1 - y0, 40 * K, rng)
    for r_in, r_out, s0 in BANDS:
        m = smooth(r_in - 0.4, r_in + 0.4, r) * (1 - smooth(r_out - 0.4, r_out + 0.4, r)) * cut
        # the colour drifts with the angle round the arc and with the radius across the band, so it reads as a film
        s = s0 + 0.16 * (ang / math.pi - 0.5) + 0.07 * ((r - r_in) / (r_out - r_in)) + 0.10 * (drift - 0.5)
        c = film_colour(s)
        c = c * 0.86 + np.array((212, 205, 216), np.float32) * 0.14          # a little softer than the raw film
        sub = sub * (1 - m[..., None]) + c * m[..., None]
    core = (1 - smooth(69.0 - 0.4, 69.0 + 0.4, r)) * cut                      # the core stays enamel pink
    sub = sub * (1 - core[..., None]) + np.array(PINK, np.float32) * core[..., None]
    col[y0:y1] = sub
    return col


# ----------------------------------------------------------------------------------------------------------------
def paint():
    h, w = G.FH * K, G.FW * K
    rng = np.random.default_rng(11)
    noise = (value_noise(w, h, 5 * K, rng) - 0.5) * 2.2 + (value_noise(w, h, 60 * K, rng) - 0.5) * 2.0
    col = np.array(PINK, np.float32)[None, None, :] * np.ones((h, w, 1), np.float32) + noise[..., None]

    # the white panel (its lower edge is straight, as on the real face)
    panel = Layer()
    panel.rrect([10, 18, 438, 360], 16)
    panel.d.rectangle([10 * K, 326 * K, 438 * K, 361 * K], fill=0)
    col = paint_over(col, panel, WHITE)
    col = rainbow(col, rng)

    # knob rings: a white disc and halo (so the ring reads on the arcs), the pink double ring
    halo, ring = Layer(), Layer()
    for (u, v) in G.KNOBS.values():
        halo.disc(u, v, 47.5)
        ring.ring(u, v, 43.0, 4.4)
        ring.ring(u, v, 37.6, 1.5)
    col = paint_over(col, halo, WHITE)
    col = paint_over(col, ring, INKPINK)

    # names: pink on the white panel above, white with a pink outline across the arcs below
    top, low_o, low = Layer(), Layer(), Layer()
    for name in ("Primary", "Pitch", "Secondary"):
        top.text((G.KNOBS[name][0], 162), name, 22.5, "ExtraBold", track=0.5)
    for name in ("Magic", "Tone", "Tracking"):
        u = G.KNOBS[name][0]
        low_o.text((u, 303), name, 22.5, "ExtraBold", track=0.5, stroke=2.6)
        low.text((u, 303), name, 22.5, "ExtraBold", track=0.5)
    col = paint_over(col, top, INKPINK)
    col = paint_over(col, low_o, INKPINK)
    col = paint_over(col, low, WHITE)

    # small marks on the white: the two arrows and the 9 V sign
    sym = Layer()
    sym.poly([(82 - 9, 36), (82 + 9, 36), (82, 22)])
    sym.poly([(367 - 9 + -6, 24), (367 + 9 - 6, 24), (361, 38)])
    cx = 224
    sym.ring(cx - 15, 25, 4.6, 1.5)
    sym.disc(cx - 15, 25, 1.7)
    sym.ring(cx + 15, 25, 4.6, 1.5)
    sym.disc(cx + 15, 25, 1.7)
    sym.d.arc([(cx - 7) * K, 19 * K, (cx + 7) * K, 31 * K], 90, 270, fill=255, width=int(1.5 * K))
    sym.d.line([(cx - 10) * K, 25 * K, (cx + 10) * K, 25 * K], fill=255, width=int(1.5 * K))
    sym.text((cx, 39), "9V", 11.5, "ExtraBold")
    col = paint_over(col, sym, INKPINK)

    # the script and its drops, then the Greasy.wtf mark where the maker's name stands
    word, drops = wordmark_layers()
    halo_w = Layer()
    halo_w.m = word.m.filter(ImageFilter.MaxFilter(2 * int(1.9 * K) + 1))
    col = paint_over(col, halo_w, INKPINK)
    col = paint_over(col, word, WHITE)
    col = paint_over(col, drops, DROP)
    mw = 172
    mh = mw / gc_mark.ASPECT
    mk = Layer()
    m = gc_mark.mask(int(mw * K))
    mk.m.paste(m, (int((224 - mw / 2) * K), int((432 - mh / 2) * K)))
    col = paint_over(col, mk, WHITE)

    # footswitch names and the EXP jack's name
    lab = Layer()
    lab.text((G.FS["Magic"][0], 553), "Magic", 20, "Bold", track=0.3)
    lab.text((G.FS["Activate"][0], 553), "Activate", 20, "Bold", track=0.3)
    lab.text((13, 313), "EXP", 15, "ExtraBold", track=0.8, rot=90)
    col = paint_over(col, lab, WHITE)
    return Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB")


if __name__ == "__main__":
    out_dir = os.path.join(HERE, "chassis")
    os.makedirs(out_dir, exist_ok=True)
    im = paint()
    im.save(os.path.join(out_dir, "face.png"), optimize=True)
    im.resize((G.FW * 2, G.FH * 2), Image.LANCZOS).save(os.path.join(out_dir, "face_flat.png"))
    print("face_paint: %dx%d -> %s" % (im.width, im.height, os.path.join(out_dir, "face.png")))
