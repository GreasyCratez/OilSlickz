#!/usr/bin/env python3
"""Colorful skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

0.2.0: the pedal as a 3D object, after the real polyphonic pitch pedal this one follows (handbook
references/pedal-3d-process.md, the route of Junkz 0.2.0 and Howlz 0.2.0). tools/chassis/pedal.png is a path-traced
colour plate of our own model (tools/render_pedal.py, Blender; the print is tools/face_paint.py): a pink enamel box with
a white panel, six glossy white knobs in printed pink rings, an arc of oil film (our spin on the real pedal's rainbow),
the script Colorful with two oil drops for the dots of its i's, the Greasy.wtf mark where the maker's name stands on
the real box, two LED windows and two chrome footswitches with black caps. The plate and its anchors.json are checked in,
so this script needs only Pillow and numpy. Live on the pedal: the six knob pointers (film strips drawn in the plate's
perspective from the anchors), both LEDs (lit while their switch is on) and both footswitches.

The CONTROL DECK on the right holds the Q-Link columns. PEDAL (fnKey 0, first press): A Pitch / Tone / Activate,
B Primary / Tracking, C Secondary / Magic / Magic On. OUTBOARD (fnKey 0, second press; ours, not on the pedal):
E Exp Pedal / Glide / Pitch Step / Exp On, F Sync / Sec Voice, G Dry / Mix / Width / Level. Both show the same pedal.
0.2.1: both pedal pages lie on the butcher-block desk (tools/chassis/desk.png, tools/desk_wood.py) with wood showing
round the deck; the pedal is at 95 %. BENT is untouched.

BENT (fnKey 1): tools/bent_board.py + tools/bent_spec.py, untouched. Q-Links.json is byte-identical to 0.1.0.

No maker name, logo, product name or copied artwork anywhere.

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import atexit
import json
import math
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SDK = os.path.abspath(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(SDK, "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402  (registers Colorful's tar mask, the oil-drop mascot and the two-column layout)
import gc_mark  # noqa: E402

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")
FONT_ARCHIVO = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")


def _font_shim():
    """bent_board.py draws its board text in Windows' Bahnschrift and Consolas (the family is built on Windows). Away
    from Windows those files are missing, so point the board at stand-ins from tools/fonts and the system: the BENT page
    then renders anywhere, and on Windows nothing changes."""
    if os.path.isfile(os.path.join(bent_board.SYS_FONTS, "bahnschrift.ttf")):
        return
    mono = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
    monob = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
    sub = {"bahnschrift.ttf": FONT_SEMI, "consola.ttf": mono if os.path.isfile(mono) else FONT_MED,
           "consolab.ttf": monob if os.path.isfile(monob) else FONT_SEMI}
    d = tempfile.mkdtemp(prefix="colorful_fonts_")
    atexit.register(shutil.rmtree, d, True)
    for name, src in sub.items():
        shutil.copyfile(src, os.path.join(d, name))
    bent_board.SYS_FONTS = d


_font_shim()

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/oil_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Pitch", "Primary", "Secondary", "Tone", "Tracking", "Magic", "Activate", "Magic On", "Exp Pedal",
          "Exp On", "Dry", "Mix", "Width", "Pitch Step", "Sec Voice", "Sync", "Glide", "Xtal", "Splice", "Address",
          "Runaway", "Drift", "Backwards", "Word", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
MENU_PARAMS = ["Pitch Step", "Sec Voice", "Sync", "Word"]      # choice lists (filled from build/params.json)
CHOICES = {}
BOOLS = ["Activate", "Magic On", "Exp On", "Bend"]
BIPOLAR = ["Pitch", "Secondary", "Exp Pedal"]                   # unison / off at noon: the bipolar knob overlay
DEFAULTS = {}                                                   # name -> (normalised default, display text)


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette: the pedal's pink and white, on a dark plum control deck. One accent: the pink.
# ------------------------------------------------------------------------------------------------------------------
W, HT = 1280, 628
SS = 4
PS = 3
PINK = (236, 98, 160)           # THE accent: titles, lit LEDs, the chosen segment, focus
PINK_LED = (255, 86, 160)       # the LED lens when lit
WHITE = (244, 242, 246)         # names, values
DIM = (178, 164, 182)           # captions
DIM2 = (132, 118, 138)
INK = (26, 20, 28)              # the deck's plate
DROP = (90, 206, 196)           # the oil drop (our spin; used on the OUTBOARD stamp and the deck marks)
VALUE = (246, 242, 248)
SILVER = (220, 218, 224)
SILVER_DIM = (150, 140, 156)
KNOB_BASE, KNOB_LIT = (170, 164, 178), (255, 253, 255)

CHASSIS = os.path.join(HERE, "chassis")
with open(os.path.join(CHASSIS, "anchors.json"), encoding="utf-8") as _f:
    ANCH = json.load(_f)
FACE_S = 84                                # a face knob's film strip cell (pointer only)

MARGIN = 22                               # wood showing round the deck
GAP = 22                                  # wood between the pedal and the deck


def _pedal_right():
    """The pedal's right-most solid pixel on the screen, read off the plate."""
    a = np.asarray(Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA"))[..., 3]
    return int(np.where((a > 200).any(axis=0))[0].max())


# The deck: right of the pedal, on the desk
PX, PY = _pedal_right() + GAP, MARGIN
PW, PH = W - MARGIN - PX, HT - 2 * MARGIN
CCOLS = [PX + PW // 6, PX + PW // 2, PX + PW - PW // 6]        # column centres: 615, 878, 1141
CELL_W = 188
QPAD = 8
VAL_W = 128

# PEDAL deck: knob cells, then a switch cell
P_ROWS = tuple(PY + 82 + 138 * i for i in range(3))
P_KNOB, P_TOP, P_PDY, P_VH = 64, 18, 22, 20                    # cell height = 18 + 64 + 22 + 20 = 124
# OUTBOARD deck: four rows
O_ROWS = tuple(PY + 80 + 104 * i for i in range(4))
O_KNOB, O_TOP, O_PDY, O_VH = 50, 17, 18, 18                    # cell height = 103
O_VAL_W = 118
SEG_W, SEG_H = 204, 40
OPILL_W, OPILL_H = 160, 46


def font(path, size):
    return ImageFont.truetype(path, int(round(size)))


def mont(size, weight="Medium"):
    f = ImageFont.truetype(FONT_MONT, int(round(size)))
    f.set_variation_by_name(weight)
    return f


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    p = xx * dx + yy * dy
    t = (p - p.min()) / max(1e-6, p.max() - p.min())
    c1, c2 = np.array(c1, np.float32), np.array(c2, np.float32)
    arr = c1[None, None, :] + (c2 - c1)[None, None, :] * t[..., None]
    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGB")


def glaze(im, shape, box_or_pts, fill, width=0):
    """Composite a translucent ellipse / line / polygon over an RGBA image; returns the new image."""
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    if shape == "ellipse":
        od.ellipse(box_or_pts, fill=fill)
    elif shape == "line":
        od.line(box_or_pts, fill=fill, width=width)
    else:
        od.polygon(box_or_pts, fill=fill)
    return Image.alpha_composite(im, ov)


def hex_points(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]


def metal(big, cx, cy, r, base=168, amp=70, lobes=2, rot=-35.0, spin=True, seed=1, tint=(1.0, 1.0, 1.02)):
    """Polished or spun metal disc (RGBA, big x big): brightness swings round the angle (the room reflected in it),
    a lit top-left, fine concentric spin lines."""
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    b = base + amp * np.cos(lobes * (ang - math.radians(rot)))
    b += 22 * np.cos(ang - math.radians(-135))                         # top-left light
    if spin:
        rng = np.random.default_rng(seed)
        rings = rng.normal(0, 1, 4096).astype(np.float32)
        idx = np.clip((rr / max(r, 1) * 4000).astype(np.int32), 0, 4095)
        b += 7 * rings[idx]
    b = np.clip(b, 0, 255)
    rgb = np.stack([b * tint[0], b * tint[1], b * tint[2]], -1)
    a = np.clip((r - rr) * 1.5, 0, 1) * 255
    arr = np.concatenate([np.clip(rgb, 0, 255), a[..., None]], -1).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")






# ------------------------------------------------------------------------------------------------------------------
# Deck pieces
# ------------------------------------------------------------------------------------------------------------------
def to_img(rgb, alpha=None):
    a = np.clip(rgb, 0, 255).astype(np.uint8)
    if alpha is None:
        return Image.fromarray(a, "RGB")
    return Image.fromarray(np.dstack([a, (np.clip(alpha, 0, 1) * 255).astype(np.uint8)]), "RGBA")


def value_noise(w, h, cell, rng, sx=1.0):
    cw = max(1, int(cell * sx))
    small = rng.random((h // cell + 3, w // cw + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cw, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cw, cell, cw + w, cell + h)), np.float32) / 255.0


def grid(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return xx + 0.5, yy + 0.5


class Print:
    """Everything printed on the page, drawn at 3x and reduced."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * PS, h * PS), (255, 255, 255, 0))
        self.d = ImageDraw.Draw(self.im)

    def text(self, xy, s, size, fill=WHITE, track=1.0, anchor="mm", path=FONT_SEMI, weight=None):
        fnt = mont(size * PS, weight) if weight else font(path, size * PS)
        return tracked(self.d, (xy[0] * PS, xy[1] * PS), s, fnt, rgba(fill), track * PS, anchor) / PS

    def line(self, pts, width=2.0, fill=WHITE):
        self.d.line([(x * PS, y * PS) for x, y in pts], fill=rgba(fill), width=max(1, int(round(width * PS))))

    def rect(self, box, fill=WHITE, radius=0.0, outline=None, width=1.0):
        b = [v * PS for v in box]
        if outline is not None:
            self.d.rounded_rectangle(b, radius=radius * PS, outline=rgba(outline), width=max(1, int(round(width * PS))))
        else:
            self.d.rounded_rectangle(b, radius=radius * PS, fill=rgba(fill))

    def disc(self, cx, cy, r, fill):
        self.d.ellipse([(cx - r) * PS, (cy - r) * PS, (cx + r) * PS, (cy + r) * PS], fill=rgba(fill))

    def flat(self):
        return downsample(self.im, self.w, self.h)


def deck_panel(w, h, seed=9):
    """The deck: a dark plum plate with a faint brush in the paint, a pink hairline frame and four screws."""
    rng = np.random.default_rng(seed)
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    lum = 1.0 + 0.08 * (value_noise(w, h, 1, rng, sx=60.0) - 0.5) + 0.10 * (value_noise(w, h, 80, rng) - 0.5) - 0.20 * v
    col = np.array(INK, np.float32)[None, None, :] * lum[..., None] + np.array([8.0, 5.0, 8.0])
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=16, fill=255)
    im = to_img(col).convert("RGBA")
    im.putalpha(m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([1, 1, w - 2, h - 2], radius=15, outline=(84, 62, 82, 255), width=2)
    d.rounded_rectangle([9, 9, w - 10, h - 10], radius=11, outline=rgba(PINK, 150), width=2)
    d.rounded_rectangle([14, 14, w - 15, h - 15], radius=8, outline=rgba(PINK, 54), width=1)
    return im


def screw(size):
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.46, base=150, amp=60, lobes=1, rot=-135, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.46, c - big * 0.46, c + big * 0.46, c + big * 0.46], outline=(40, 34, 42, 255), width=SS)
    for a in (35, 125):
        t = math.radians(a)
        d.line([(c - math.cos(t) * big * 0.30, c - math.sin(t) * big * 0.30), (c + math.cos(t) * big * 0.30, c + math.sin(t) * big * 0.30)],
               fill=(40, 32, 42, 255), width=int(big * 0.09))
    return downsample(im, size, size)


def value_slot(w, h):
    """The window a live value sits in: a recessed dark slot with a pale lower lip."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=5 * SS, fill=(8, 5, 9, 255), outline=(98, 78, 98, 255), width=SS)
    d.line([(6 * SS, h * SS - 2 * SS), (w * SS - 6 * SS, h * SS - 2 * SS)], fill=rgba(PINK, 110), width=SS)
    d.line([(6 * SS, 2 * SS), (w * SS - 6 * SS, 2 * SS)], fill=(0, 0, 0, 200), width=SS * 2)
    return downsample(big, w, h)


# ------------------------------------------------------------------------------------------------------------------
# Hardware
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, frames=127, sweep=300.0, pointer=(24, 20, 28), ring=True):
    """The pedal's glossy white knob from above, lit from the top left: twelve soft scallops round a flared skirt, a
    domed top and a black line pointer from the centre across the rim; a pink printed ring round it, as on the panel.
    Height map style: every pixel gets a shade from the light, then a colour from the shade."""
    big = size * SS
    c = big / 2
    R = big * 0.375
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - c, yy - c
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    lobes = 12
    scal = 0.5 - 0.5 * np.cos(lobes * ang)
    Rm = R * (1.0 - 0.045 * scal ** 0.8)
    rn = rr / Rm
    L = np.cos(ang - math.radians(-135))                       # +1 towards the light (top left)
    t = np.clip(rn / 0.80, 0, 1)
    s_sk = 0.74 + 0.30 * L - 0.20 * scal + 0.10 * np.cos(lobes * ang) * L
    s_sk -= 0.30 * np.clip((rn - 0.94) / 0.06, 0, 1)
    s_top = 1.46 + 0.16 * L * t - 0.10 * t ** 2 + 0.04 * np.cos(rn * 25)
    bevel = np.clip((rn - 0.70) / 0.10, 0, 1)
    s_top += bevel * (0.30 * L - 0.12)
    shade = np.where(rn > 0.80, s_sk, s_top)
    shade = np.where(np.abs(rn - 0.80) < 0.012, 0.70, shade)
    base_a = np.array(KNOB_BASE, np.float32)
    lit_a = np.array(KNOB_LIT, np.float32)
    dark_a = base_a * 0.22
    sh = shade[..., None]
    col = np.where(sh < 1.0, dark_a + (base_a - dark_a) * np.clip((sh - 0.2) / 0.8, 0, 1),
                   base_a + (lit_a - base_a) * np.clip((sh - 1.0) / 0.55, 0, 1))
    col += np.clip(sh - 1.5, 0, 1) * 90                                    # specular
    a = np.clip((Rm - rr) * 1.4, 0, 1) * 255
    body = Image.fromarray(np.concatenate([np.clip(col, 0, 255), a[..., None]], -1).astype(np.uint8), "RGBA")
    shadow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse([c - R + big * 0.02, c - R + big * 0.05, c + R + big * 0.04, c + R + big * 0.08], fill=(0, 0, 0, 170))
    shadow = shadow.filter(ImageFilter.GaussianBlur(big * 0.03))
    ground = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d0 = ImageDraw.Draw(ground)
    if ring:                                                               # the printed pink double ring
        rr_o = big * 0.468
        d0.ellipse([c - rr_o, c - rr_o, c + rr_o, c + rr_o], fill=rgba(WHITE, 255))
        d0.ellipse([c - rr_o, c - rr_o, c + rr_o, c + rr_o], outline=rgba(PINK), width=int(SS * 2.2))
        rr_i = big * 0.425
        d0.ellipse([c - rr_i, c - rr_i, c + rr_i, c + rr_i], outline=rgba(PINK), width=max(1, int(SS * 0.9)))
    ground = Image.alpha_composite(ground, shadow)
    ground = Image.alpha_composite(ground, body)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        an = math.radians(-90 - sweep / 2 + sweep * v)
        im = ground.copy()
        ux, uy = math.cos(an), math.sin(an)
        px, py = -uy, ux
        half = big * 0.028

        def quad(r0, r1, hw):
            return [(c + ux * r0 + px * hw, c + uy * r0 + py * hw), (c + ux * r1 + px * hw, c + uy * r1 + py * hw),
                    (c + ux * r1 - px * hw, c + uy * r1 - py * hw), (c + ux * r0 - px * hw, c + uy * r0 - py * hw)]
        dd = ImageDraw.Draw(im)
        dd.polygon(quad(R * 0.04, R * 0.86, half), fill=tuple(pointer) + (255,))
        for rcap in (R * 0.04, R * 0.86):
            dd.ellipse([c + ux * rcap - half, c + uy * rcap - half, c + ux * rcap + half, c + uy * rcap + half], fill=tuple(pointer) + (255,))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def stomp(size, pressed=False):
    """The pedal's footswitch from above: a washer, a chrome hex nut, a threaded bushing and a black rubber cap."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - big * 0.47 + SS * 2, c - big * 0.47 + SS * 5, c + big * 0.47 + SS * 2, c + big * 0.47 + SS * 5],
                               fill=(0, 0, 0, 150))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.485, base=150, amp=50, lobes=2, rot=-40, spin=False))        # washer
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.485, c - big * 0.485, c + big * 0.485, c + big * 0.485], outline=(80, 74, 82, 255), width=SS)
    hx = hex_points(c, c, big * 0.45, 14)                                                                               # hex nut
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hx, fill=255)
    nut = metal(big, c, c, big * 0.45, base=198, amp=62, lobes=3, rot=-30, spin=False)
    nut.putalpha(ImageChops.multiply(nut.getchannel("A"), m))
    im = Image.alpha_composite(im, nut)
    d = ImageDraw.Draw(im)
    d.polygon(hx, outline=(86, 82, 90, 255))
    for k in range(6):                                                                                                  # nut edges
        a1 = math.radians(14 + 60 * k)
        d.line([(c + math.cos(a1) * big * 0.30, c + math.sin(a1) * big * 0.30), (c + math.cos(a1) * big * 0.45, c + math.sin(a1) * big * 0.45)],
               fill=(110, 106, 112, 160), width=max(1, SS // 2))
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.33, base=170, amp=70, lobes=2, rot=140, spin=False))        # bushing
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.33, c - big * 0.33, c + big * 0.33, c + big * 0.33], outline=(84, 80, 88, 255), width=SS)
    dy = SS * 2 if pressed else 0
    capr = big * (0.255 if not pressed else 0.24)
    cap = np.zeros((big, big, 4), np.float32)
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    rr = np.sqrt((xx - c) ** 2 + (yy - c - dy) ** 2) / capr
    L = ((xx - c) * -0.7 + (yy - c - dy) * -0.7) / (capr * 1.0)
    shade = 34 + 18 * np.clip(L, -1, 1) - 22 * np.clip(rr - 0.7, 0, 1)
    cap[..., 0] = shade
    cap[..., 1] = shade
    cap[..., 2] = shade + 3
    cap[..., 3] = np.clip((1.0 - rr) * capr * 1.4, 0, 1) * 255
    im = Image.alpha_composite(im, Image.fromarray(np.clip(cap, 0, 255).astype(np.uint8), "RGBA"))
    sheen = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sheen).ellipse([c - capr * 0.62, c - capr * 0.72 + dy, c + capr * 0.05, c - capr * 0.12 + dy], fill=(255, 255, 255, 62))
    im = Image.alpha_composite(im, sheen.filter(ImageFilter.GaussianBlur(capr * 0.12)))
    return downsample(im, size, size)


def lamp(size, lit):
    """A small LED in a black bezel (for the EXP ON button): dark, or lit in the accent."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    if lit:
        glow = Image.new("RGBA", (big, big), PINK_LED + (0,))
        ImageDraw.Draw(glow).ellipse([c - big * 0.48, c - big * 0.48, c + big * 0.48, c + big * 0.48], fill=rgba(PINK_LED, 150))
        im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.10)))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.34, c - big * 0.34, c + big * 0.34, c + big * 0.34], fill=(10, 8, 12, 255))
    lens = PINK_LED if lit else (96, 100, 94)
    d.ellipse([c - big * 0.20, c - big * 0.20, c + big * 0.20, c + big * 0.20], fill=rgba(lens))
    if lit:
        d.ellipse([c - big * 0.10, c - big * 0.10, c + big * 0.10, c + big * 0.10], fill=rgba(mix(PINK_LED, (255, 255, 255), 0.6)))
    im = glaze(im, "ellipse", [c - big * 0.12, c - big * 0.15, c - big * 0.02, c - big * 0.07], (255, 255, 255, 140))
    return downsample(im, size, size)


def pill_button(text, on, w, h):
    """A latching touch button: dark, with a small LED at its left end, lit while the button is on."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=min(h, 22) * SS / 2, fill=(12, 8, 14, 230),
                        outline=rgba(PINK if on else SILVER_DIM, 255 if on else 200), width=int(SS * 1.6))
    ls = int(h * 0.62)
    lm = lamp(ls, on).resize((ls * SS, ls * SS), Image.LANCZOS)
    lx, ly = int(h * SS * 0.50 - ls * SS / 2 + SS * 2), int((h * SS - ls * SS) / 2)
    big.alpha_composite(lm, (lx, ly))
    tx = (lx + ls * SS + w * SS - SS * 6) / 2
    tracked(d, (tx, h * SS / 2), text, mont(18 * SS, "SemiBold"), rgba(WHITE), track=SS * 1.2)
    return downsample(big, w, h)


def seg_image(text, on, w, h):
    """One segment of a drawn choice switch: the chosen one lit in the accent with dark print, the rest dark."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    box = [SS, SS, w * SS - SS, h * SS - SS]
    d.rounded_rectangle(box, radius=9 * SS, fill=rgba(PINK) if on else (14, 10, 16, 230),
                        outline=rgba(PINK) if on else rgba(SILVER_DIM, 170), width=int(SS * 1.4))
    fs = 16 if len(text) <= 5 else 14.5
    tracked(d, (w * SS / 2, h * SS / 2), text, mont(fs * SS, "SemiBold"), rgba((28, 14, 24)) if on else rgba(WHITE), track=SS * 0.8)
    return downsample(big, w, h)


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


# ------------------------------------------------------------------------------------------------------------------
# Live parts on the rendered pedal (positions from tools/chassis/anchors.json)
# ------------------------------------------------------------------------------------------------------------------
POINTER = (0.06, 0.78, 1.10)              # the pointer's span on the cap (share of the anchor radius), how far it runs down the side


def face_origin(name):
    c = ANCH["knobs"][name]["c"]
    return int(round(c[0] - FACE_S / 2.0)), int(round(c[1] - FACE_S / 2.0 + 6))


def face_pointer_strip(name, frames=127, sweep=300.0):
    """The black line on a rendered knob: along its top, then down its side where that side faces the camera. The
    knob's plane comes from projected points, so the line turns in the plate's own perspective."""
    a_ = ANCH["knobs"][name]
    c = np.array(a_["c"])
    ex, ey, ez = np.array(a_["ex"]) - c, np.array(a_["ey"]) - c, np.array(a_["ez"]) - c
    ox, oy = face_origin(name)
    r0, r1, drop = POINTER
    strip = Image.new("RGBA", (FACE_S, FACE_S * frames), (0, 0, 0, 0))
    ink = (22, 20, 26, 255)

    def px(rho, ang, down=0.0):
        v = c + ex * (rho * math.sin(ang)) + ey * (rho * math.cos(ang)) + ez * down
        return ((v[0] - ox) * SS, (v[1] - oy) * SS)

    wd = 2.6 * SS
    for fi in range(frames):
        ang = math.radians(-sweep / 2 + sweep * fi / (frames - 1))
        im = Image.new("RGBA", (FACE_S * SS, FACE_S * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        top = [px(r0, ang), px(r1, ang)]
        d.line(top, fill=ink, width=int(wd))
        for q in top:
            d.ellipse([q[0] - wd / 2, q[1] - wd / 2, q[0] + wd / 2, q[1] + wd / 2], fill=ink)
        facing = -math.cos(ang)
        if facing > 0.02:
            al = int(235 * min(1.0, facing / 0.30))
            side = [px(1.0, ang, 0.06), px(1.02, ang, drop * 0.4), px(1.02, ang, drop)]
            lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(lay).line(side, fill=(60, 54, 66, al), width=int(wd * 0.85), joint="curve")
            im.alpha_composite(lay)
        strip.paste(downsample(im, FACE_S, FACE_S), (0, fi * FACE_S))
    return strip


def led_box(name):
    a = ANCH["leds"][name]
    c = a["c"]
    r = abs(a["ex"][0] - c[0])
    pad = int(r * 2.0)
    return int(c[0]) - pad, int(c[1]) - pad, 2 * pad, 2 * pad


def led_img(name, on):
    """The LED window on the pedal. Lit while its switch is on: a hot pink lens in the black bezel, with a halo.
    Dark: nothing is drawn, the plate's own unlit lens shows."""
    x0, y0, w, h = led_box(name)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if not on:
        return im
    a = ANCH["leds"][name]
    cx, cy = a["c"][0] - x0, a["c"][1] - y0
    rx = abs(a["ex"][0] - a["c"][0])
    ry = abs(a["ey"][1] - a["c"][1])
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    glow = Image.new("RGBA", big.size, PINK_LED + (0,))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([(cx - rx * 1.9) * SS, (cy - ry * 1.9) * SS, (cx + rx * 1.9) * SS, (cy + ry * 1.9) * SS], fill=rgba(PINK_LED, 150))
    big.alpha_composite(glow.filter(ImageFilter.GaussianBlur(rx * 0.7 * SS)))
    d = ImageDraw.Draw(big)
    d.ellipse([(cx - rx * 0.98) * SS, (cy - ry * 0.98) * SS, (cx + rx * 0.98) * SS, (cy + ry * 0.98) * SS], fill=(10, 8, 12, 255))
    lr, lry = rx * 0.52, ry * 0.52
    d.ellipse([(cx - lr) * SS, (cy - lry) * SS, (cx + lr) * SS, (cy + lry) * SS], fill=rgba(PINK_LED))
    d.ellipse([(cx - lr * 0.55) * SS, (cy - lry * 0.55) * SS, (cx + lr * 0.55) * SS, (cy + lry * 0.55) * SS],
              fill=rgba(mix(PINK_LED, (255, 255, 255), 0.65)))
    d.ellipse([(cx - lr * 0.7) * SS, (cy - lry * 0.9) * SS, (cx - lr * 0.1) * SS, (cy - lry * 0.4) * SS], fill=(255, 255, 255, 150))
    return downsample(big, w, h)


def fs_box(name):
    f = ANCH["footswitches"][name]
    x0, x1 = int(f["left"][0]) - 2, int(f["right"][0]) + 3
    y0, y1 = int(f["top"][1]) - 2, int(f["bottom"][1]) + 3
    return x0, y0, x1 - x0, y1 - y0


# ------------------------------------------------------------------------------------------------------------------
# Layout tables: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
# item: (kind, param, printed name, caption, range words (knob) / None)
PEDAL_COLS = [
    dict(title="PITCH & TONE", items=[
        ("knob", "Pitch", "PITCH", "noon is unison", ("-4TH", "+3RD")),
        ("knob", "Tone", "TONE", "dark to bright", ("DARK", "BRIGHT")),
        ("sw", "Activate", "ACTIVATE", "", ("ON", "BYPASS"))]),
    dict(title="VOICE & LAG", items=[
        ("knob", "Primary", "PRIMARY", "the pitched voice", ("OFF", "+6 dB")),
        ("knob", "Tracking", "TRACKING", "the lag behind the dry", ("LONG", "TIGHT"))]),
    dict(title="SECONDARY & MAGIC", items=[
        ("knob", "Secondary", "SECONDARY", "an octave of PRIMARY", ("BELOW", "ABOVE")),
        ("knob", "Magic", "MAGIC", "regeneration", ("OFF", "WILD")),
        ("sw", "Magic On", "MAGIC ON", "", ("ON", "OFF"))]),
]
OUT_COLS = [
    dict(title="PITCH & EXP", items=[
        ("knob", "Exp Pedal", "EXP PEDAL", "the EXP jack, heel to toe", ("HEEL", "TOE")),
        ("knob", "Glide", "GLIDE", "how the pitch slides", ("SNAP", "SLOW")),
        ("seg", "Pitch Step", "PITCH STEP", "free sweep or semitones", None),
        ("pill", "Exp On", "EXP ON", "a pedal in the EXP jack", None)]),
    dict(title="TIME & VOICE", items=[
        ("knob", "Sync", "SYNC", "the lag on the MPC tempo", ("OFF", "1/4D")),
        ("seg", "Sec Voice", "SEC VOICE", "what SECONDARY adds", None)]),
    dict(title="OUTPUT", items=[
        ("knob", "Dry", "DRY", "the dry signal", ("OFF", "+4 dB")),
        ("knob", "Mix", "MIX", "input to pedal", ("INPUT", "PEDAL")),
        ("knob", "Width", "WIDTH", "the two voices apart", ("MONO", "WIDE")),
        ("knob", "Level", "LEVEL", "the output", ("OFF", "+4 dB"))]),
]
FACE_QCOLS = [[it[1] for it in c["items"]] for c in PEDAL_COLS]
OUT_QCOLS = [[it[1] for it in c["items"]] for c in OUT_COLS]
assert FACE_QCOLS == [["Pitch", "Tone", "Activate"], ["Primary", "Tracking"], ["Secondary", "Magic", "Magic On"]]


def seg_name(param, k):
    return "seg_%s_%d" % (param.lower().replace(" ", "_"), k)


def knob_widget(param, cx, ty, size, top, pdy, vh, strip, vw, col, name, cap, ends):
    return dict(kind="knob", param=param, cx=cx, cy=ty + top + size // 2, size=size, strip=strip, pdy=pdy, cw=CELL_W, vw=vw, vh=vh,
                top=top, col=col, name=name, cap=cap, ends=ends)


def deck_widgets(sub):
    wg = []
    cols = PEDAL_COLS if sub == 0 else OUT_COLS
    for c, spec in enumerate(cols):
        cx = CCOLS[c]
        rows = P_ROWS if sub == 0 else O_ROWS
        for item, ty in zip(spec["items"], rows):
            kind, param, name, cap, ends = item
            if kind == "knob" and sub == 0:
                wg.append(knob_widget(param, cx, ty, P_KNOB, P_TOP, P_PDY, P_VH, "knob_deck.png", VAL_W, c, name, cap, ends))
            elif kind == "knob":
                wg.append(knob_widget(param, cx, ty, O_KNOB, O_TOP, O_PDY, O_VH, "knob_out.png", O_VAL_W, c, name, cap, ends))
            elif kind == "sw":
                h = P_TOP + P_KNOB + P_PDY + P_VH
                wg.append(dict(kind="sw", param=param, x=cx - CELL_W // 2, y=ty, w=CELL_W, h=h, img="deck_" + param.lower().replace(" ", "_"),
                               col=c, name=name, ends=ends, ty=ty))
            elif kind == "seg":
                n = len(CHOICES[param])
                gap = 4
                sw = (SEG_W - gap * (n - 1)) // n
                x = cx - (sw * n + gap * (n - 1)) // 2
                for k, t in enumerate(CHOICES[param]):
                    wg.append(dict(kind="seg", param=param, idx=k, n=n, x=x + k * (sw + gap), y=ty + 46, w=sw, h=SEG_H, text=t,
                                   img=seg_name(param, k), col=c, name=name, cap=cap, ty=ty))
            else:
                wg.append(dict(kind="pill", param=param, x=cx - OPILL_W // 2, y=ty + 26, w=OPILL_W, h=OPILL_H,
                               img="pill_" + param.lower().replace(" ", "_"), text=name, col=c, name=name, cap=cap, ty=ty))
    return wg


def face_widgets():
    """The live parts of the 3D pedal, the same on both sub-tabs."""
    wg = []
    for p in ("Primary", "Pitch", "Secondary", "Magic", "Tone", "Tracking"):
        x, y = face_origin(p)
        wg.append(dict(kind="face", param=p, x=x, y=y, w=FACE_S, h=FACE_S, strip="face_%s.png" % p.lower()))
    for name, param in (("Magic", "Magic On"), ("Activate", "Activate")):
        x, y, w, h = led_box(name)
        wg.append(dict(kind="lit", param=param, x=x, y=y, w=w, h=h, img="lit_%s" % name.lower()))
    for name, param in (("Magic", "Magic On"), ("Activate", "Activate")):
        x, y, w, h = fs_box(name)
        wg.append(dict(kind="fs", param=param, x=x, y=y, w=w, h=h, img="stomp_clear_%s" % name.lower()))
    return wg


def widget_box(wd):
    if wd["kind"] == "knob":
        return wd["cx"] - wd["cw"] // 2, wd["cy"] - wd["size"] // 2 - wd["top"], wd["cw"], wd["top"] + wd["size"] + wd["pdy"] + wd["vh"]
    return wd["x"], wd["y"], wd["w"], wd["h"]


def column_rects(deck):
    rects = []
    for c in sorted({wd["col"] for wd in deck}):
        boxes = [widget_box(wd) for wd in deck if wd["col"] == c]
        l = min(b[0] for b in boxes) - QPAD
        t = min(b[1] for b in boxes) - QPAD
        r = max(b[0] + b[2] for b in boxes) + QPAD
        btm = max(b[1] + b[3] for b in boxes) + QPAD
        rects.append("%d %d %d %d" % (l, t, r - l, btm - t))
    return rects


def pedal_qrects():
    return column_rects(deck_widgets(0))


def outboard_qrects():
    return column_rects(deck_widgets(1))


# ------------------------------------------------------------------------------------------------------------------
# The deck's own bitmaps
# ------------------------------------------------------------------------------------------------------------------
def switch_img(wd, on):
    """A deck switch cell: the footswitch seen from above, its state printed in a value slot under the printed name."""
    im = Image.new("RGBA", (wd["w"], wd["h"]), (0, 0, 0, 0))
    st = stomp(70, pressed=on)
    im.alpha_composite(st, ((wd["w"] - 70) // 2, 8))
    sy = P_TOP + P_KNOB + P_PDY
    im.alpha_composite(value_slot(VAL_W, P_VH), ((wd["w"] - VAL_W) // 2, sy))
    p = Print(wd["w"], wd["h"])
    word = wd["ends"][0 if on else 1]
    p.text((wd["w"] / 2, sy + P_VH / 2), word, 17, PINK_LED if on else SILVER_DIM, track=1.4, path=FONT_SEMI)
    im.alpha_composite(p.flat())
    return im


def knob_scale(p, cx, cy, size, bipolar):
    """Ticks round a deck knob (300 degrees), a bigger pink tick at noon for the knobs that rest there."""
    r0, r1 = size / 2 + 5.5, size / 2 + 9.0
    for i in range(11):
        a = math.radians(-150 + 30 * i)
        noon = bipolar and i == 5
        rr1 = r1 + (3 if noon else 0)
        p.line([(cx + r0 * math.sin(a), cy - r0 * math.cos(a)), (cx + rr1 * math.sin(a), cy - rr1 * math.cos(a))],
               width=2.0 if noon else 1.0, fill=PINK if noon else DIM2)


def desk():
    """Behind everything: the butcher-block desk, lit like the pedal (tools/chassis/desk.png, render_pedal.py --desk)."""
    im = Image.open(os.path.join(CHASSIS, "desk.png")).convert("RGBA")
    if im.size != (W, HT):
        raise ValueError("tools/chassis/desk.png must be %dx%d" % (W, HT))
    return im


def lay_panel(im, pan, x, y):
    """Lay the deck on the desk: a tight contact shadow and a wider soft one, thrown right and down like the pedal's."""
    a = pan.getchannel("A")
    for dx, dy, blur, alpha in ((2, 3, 2.5, 150), (7, 10, 13, 115)):
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.paste((18, 10, 4, alpha), (x + dx, y + dy), a)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    im.alpha_composite(pan, (x, y))


def draw_deck_page(sub):
    """sub 0: PEDAL deck, 1: OUTBOARD deck. The same rendered pedal on the left of both."""
    plate = Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA")
    if plate.size != (W, HT):
        raise ValueError("tools/chassis/pedal.png must be %dx%d" % (W, HT))
    im = desk()
    im.alpha_composite(plate)                    # before the deck: its shadow must not dim the deck's labels
    lay_panel(im, deck_panel(PW, PH), PX, PY)
    sc = screw(14)
    for sx, sy in ((PX + 20, PY + 20), (PX + PW - 20, PY + 20), (PX + 20, PY + PH - 20), (PX + PW - 20, PY + PH - 20)):
        im.alpha_composite(sc, (sx - 7, sy - 7))
    deck = deck_widgets(sub)
    p = Print(W, HT)
    spec_cols = PEDAL_COLS if sub == 0 else OUT_COLS
    drawn_seg = set()
    for wd in deck:
        if wd["kind"] == "knob":
            im.alpha_composite(value_slot(wd["vw"], wd["vh"]), (wd["cx"] - wd["vw"] // 2, wd["cy"] - wd["size"] // 2 + wd["size"] + wd["pdy"]))
            kcy = wd["cy"]
            p.text((wd["cx"], wd["cy"] + wd["size"] / 2 + wd["pdy"] / 2 + 0.5), wd["name"], 15.5, WHITE, track=1.2, weight="ExtraBold")
            p.text((wd["cx"], kcy - wd["size"] / 2 - wd["top"] / 2 - 1), wd["cap"], 14.5, DIM, track=0.5, path=FONT_MED)
            knob_scale(p, wd["cx"], kcy, wd["size"], wd["param"] in BIPOLAR)
            ends = wd["ends"]
            for sgn, word, anc in ((-1, ends[0], "rm"), (1, ends[1], "lm")):
                p.text((wd["cx"] + sgn * (wd["size"] / 2 + 13), kcy + wd["size"] * 0.34), word, 13.5, SILVER, track=0.5, anchor=anc, path=FONT_SEMI)
        elif wd["kind"] == "sw":
            p.text((wd["x"] + wd["w"] / 2, wd["y"] + P_TOP + P_KNOB + P_PDY / 2 + 0.5), wd["name"], 15.5, WHITE, track=1.2, weight="ExtraBold")
        elif wd["param"] not in drawn_seg:
            drawn_seg.add(wd["param"])
            cx = CCOLS[wd["col"]]
            p.text((cx, wd["ty"] + 8), wd["cap"], 14.5, DIM, track=0.5, path=FONT_MED)
            if wd["kind"] == "seg":
                p.text((cx, wd["ty"] + 30), wd["name"], 15.5, WHITE, track=1.2, weight="ExtraBold")
    title = "THE PEDAL" if sub == 0 else "OUTBOARD"
    p.text((PX + 30, PY + 32), title, 26, WHITE, track=2.0, anchor="lm", path=FONT_ARCHIVO)
    p.text((PX + PW - 30, PY + 34), "Q-LINK COLUMNS", 15, DIM, track=1.8, anchor="rm", path=FONT_SEMI)
    p.line([(PX + 26, PY + 50), (PX + PW - 26, PY + 50)], width=1.2, fill=DIM2)
    for c, spec in enumerate(spec_cols):
        p.text((CCOLS[c], PY + 62), spec["title"], 15, PINK, track=2.2, weight="ExtraBold")
    for dx in ((CCOLS[0] + CCOLS[1]) // 2, (CCOLS[1] + CCOLS[2]) // 2):          # dotted dividers
        for yy in range(PY + 74, PY + 505, 9):
            p.disc(dx, yy, 1.0, mix(INK, SILVER_DIM, 0.45))
    if sub == 0:
        cx = CCOLS[1]
        dp = [(cx + 8.5 * x_, PY + 380 - 8.5 * y_) for x_, y_ in [(math.cos(math.tau * i / 48) * (1.0 - 0.55 * max(0.0, math.sin(math.tau * i / 48))),
                                                          math.sin(math.tau * i / 48) * (1.55 if math.sin(math.tau * i / 48) > 0 else 1.0)) for i in range(48)]]
        p.d.polygon([(x_ * PS, y_ * PS) for x_, y_ in dp], fill=rgba(DROP))
        for i, t in enumerate(("MAGIC only works while", "its footswitch is on.", "Hold either footswitch to", "use it only while held.")):
            p.text((cx, PY + 408 + i * 22), t, 15, DIM, track=0.5, path=FONT_MED)
        lines = ["ACTIVATE bypasses the whole pedal. MAGIC feeds both voices back into each other:",
                 "near full the trails climb or fall by themselves. TONE rolls the top off the wet path.",
                 "Press PEDAL again for OUTBOARD: the jack and the parts that are ours."]
    else:
        sx, sy = CCOLS[1], PY + 398
        p.rect([sx - 82, sy - 58, sx + 82, sy + 58], radius=14, outline=PINK, width=1.6)
        p.rect([sx - 76, sy - 52, sx + 76, sy + 52], radius=10, outline=mix(INK, PINK, 0.35), width=1.0)
        p.text((sx, sy - 26), "OUTBOARD", 17, PINK, track=3.5, weight="ExtraBold")
        p.text((sx, sy + 2), "OURS", 26, WHITE, track=6.0, weight="Black")
        p.text((sx, sy + 32), "not on the pedal", 15, DIM, track=0.6, path=FONT_SEMI)
        lines = ["EXP ON hands PITCH to the expression pedal. SYNC sets TRACKING's lag in notes of the MPC tempo.",
                 "PITCH STEP Semi moves PITCH and EXP PEDAL in semitones. SEC VOICE picks what SECONDARY adds.",
                 "DRY, MIX, WIDTH and LEVEL are ours. Press PEDAL for the pedal."]
    for i, t in enumerate(lines):
        p.text((PX + PW / 2, PY + PH - 66 + i * 17), t, 15, SILVER, track=0.3, path=FONT_MED)
    im.alpha_composite(p.flat())
    return im


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=PINK):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def overlay_for(param):
    return "knob overlay bi" if param in BIPOLAR else "knob overlay"


def knob_cell_name(wd):
    return "knob_%s_%d_%d_%d_%d_%s" % (wd["strip"].split(".")[0], wd["size"], wd["pdy"], wd["cw"], wd["top"],
                                       "bi" if wd["param"] in BIPOLAR else "uni")


def knob_cell_def(wd):
    """Knob + value readout. The printed name and the caption are in the background. Every knob opens the knob overlay
    (bipolar for the knobs that rest at noon); choice knobs too."""
    size, pdy, top = wd["size"], wd["pdy"], wd["top"]
    w, h = wd["cw"], top + size + pdy + wd["vh"]
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], 127), "%d %d %d %d" % (kx, top, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(VALUE), 17.0),
                      "%d %d %d %d" % ((w - wd["vw"]) // 2, top + size + pdy, wd["vw"], wd["vh"]), "No", "Show", "Always")]
    return component_definition(acts(overlay_for(wd["param"])), children, "00000000")


def face_def(wd):
    """A live knob on the pedal itself: the pointer film strip only (its value shows on the deck)."""
    w, h = wd["w"], wd["h"]
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], 127), "0 0 %d %d" % (w, h), "No", "Show", "Always")]
    return component_definition(acts(overlay_for(wd["param"])), children, "00000000")


def build_tui(cell_defs):
    bgc = "ff0e0a10"
    pages = [("PEDAL", 0, 0, face_widgets() + deck_widgets(0), "bg_pedal.png", pedal_qrects()),
             ("OUTBOARD", 0, 1, face_widgets() + deck_widgets(1), "bg_outboard.png", outboard_qrects())]

    def children_for(widgets):
        ch = []
        for wd in widgets:
            p, k = wd["param"], wd["kind"]
            remap = [("Data", H(p))]
            x, y, w, h = widget_box(wd)
            bounds = "%d %d %d %d" % (x, y, w, h)
            if k == "knob":
                name = knob_cell_name(wd)
                cell_defs.setdefault(name, knob_cell_def(wd))
                ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")), bounds, "Yes", "Hide", "Always", remap=remap))
            elif k == "face":
                name = "face_%s" % wd["strip"].split(".")[0]
                cell_defs.setdefault(name, face_def(wd))
                ch.append(entry(p + " pedal", name, obj(("version", 1), ("handleName", "Data")), bounds, "Yes", "Hide", "Always", remap=remap))
            elif k == "seg":
                ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", wd["idx"], wd["n"]),
                                bounds, "No", "Hide", "Always", remap=remap))
            else:                                                     # sw, pill, lit, fs: one on / off pair
                tag = {"sw": " deck", "pill": "", "lit": " led", "fs": " footswitch"}[k]
                ch.append(entry(p + tag, "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1), bounds, "No", "Hide",
                                "Always", remap=remap))
        return ch

    tabs = []
    for name, fk, sub, widgets, bg, rects in pages:
        tabs.append(obj(("version", 1), ("tabName", name), ("fnKeyIndex", fk), ("fnKeySubIndex", sub),
                        ("componentDefinition", component_definition([], children_for(widgets), "ff5e4330", bg_image=bg)),
                        ("qlinkBoundsData", rects)))
    defs = list(cell_defs.items())
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("knob overlay bi", overlay_component("KnobOverlay", knob_overlay_data(True), bgc)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = []
    for n, chs in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(chs))))
    for n in BOOLS:
        if n not in CHOICES:
            replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def qmap_cols(cols):
    """Column c of the 4 x 4 grid, read top to bottom (Q-Links 13, 9, 5, 1 for the first)."""
    m = {}
    for c, params in enumerate(cols):
        for r, p in enumerate(params):
            m[13 + c - 4 * r] = P[p]
    return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))


def build_qlinks():
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(FACE_QCOLS))),
               obj(("Tab", 1), ("SubTab", 2), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(OUT_QCOLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap_cols(bent_spec.qlink_columns(bent_spec.SPEC))))]
    prog = qmap_cols([["Pitch", "Primary", "Secondary", "Tone"], ["Tracking", "Magic", "Activate", "Magic On"],
                      ["Exp Pedal", "Mix", "Dry", "Width"], ["Glide", "Sec Voice", "Sync", "Level"]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews (the Init program: every parameter at its default, as build/params.json reports it)
# ------------------------------------------------------------------------------------------------------------------
QFRAME = (255, 162, 26, 255)


def norm_of(p):
    return DEFAULTS[p][0]


def choice_index(p):
    return int(round(norm_of(p) * (len(CHOICES[p]) - 1)))


def draw_frames(im, qrects):
    d = ImageDraw.Draw(im, "RGBA")
    for qr in qrects:
        x, y, w, h = map(int, qr.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=QFRAME, width=3)
    return im


def render_preview(bg, widgets, assets, qrects=()):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        x, y, w, h = widget_box(wd)
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            im.alpha_composite(frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            txt = CHOICES[p][choice_index(p)] if p in CHOICES else DEFAULTS[p][1]
            tracked(d, (wd["cx"], y + wd["top"] + s + wd["pdy"] + wd["vh"] / 2), txt, vf, rgba(VALUE), track=0.5)
        elif k == "face":
            im.alpha_composite(frame(assets[wd["strip"]], int(round(norm_of(p) * 126)), 127), (x, y))
        elif k == "seg":
            im.alpha_composite(assets[wd["img"] + ("_on.png" if choice_index(p) == wd["idx"] else "_off.png")], (x, y))
        elif k in ("sw", "pill", "lit"):
            im.alpha_composite(assets[wd["img"] + ("_on.png" if norm_of(p) >= 0.5 else "_off.png")], (x, y))
    return draw_frames(im, qrects)


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        DEFAULTS[p["name"]] = (float(p["default"]), p.get("display", ""))
        if p["name"] in MENU_PARAMS:
            if not p.get("choices"):
                sys.exit('make_skin: "%s" should list its choices in params.json' % p["name"])
            CHOICES[p["name"]] = list(p["choices"])
        if p["name"] in BOOLS and p.get("kind") != "bool":
            sys.exit('make_skin: "%s" should be a bool in params.json' % p["name"])


def check_layout(widgets, rect_sets):
    """Stop the build when two deck controls overlap, a control leaves the screen, or a Q-Link frame cuts a control."""
    boxes = [(wd["param"] + (" %d" % wd["idx"] if "idx" in wd else ""), widget_box(wd)) for wd in widgets]
    for i, (na, a) in enumerate(boxes):
        if a[0] < 0 or a[1] < 0 or a[0] + a[2] > W or a[1] + a[3] > HT:
            sys.exit("make_skin: %s leaves the screen %s" % (na, a))
        for nb, b in boxes[i + 1:]:
            if a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]:
                sys.exit("make_skin: %s and %s overlap" % (na, nb))
    for rects in rect_sets:
        for qr in rects:
            x, y, w, h = map(int, qr.split())
            for nb, b in boxes:
                ix, iy = min(x + w, b[0] + b[2]) - max(x, b[0]), min(y + h, b[1] + b[3]) - max(y, b[1])
                if ix > 0 and iy > 0 and not (b[0] >= x and b[1] >= y and b[0] + b[2] <= x + w and b[1] + b[3] <= y + h):
                    sys.exit("make_skin: the Q-Link frame %s cuts %s" % (qr, nb))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    for sub in (0, 1):
        check_layout(deck_widgets(sub), ((pedal_qrects() if sub == 0 else outboard_qrects()),))
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    for p in ("Primary", "Pitch", "Secondary", "Magic", "Tone", "Tracking"):
        save("face_%s.png" % p.lower(), face_pointer_strip(p))
    for name in ("Magic", "Activate"):
        save("lit_%s_on.png" % name.lower(), led_img(name, True))
        save("lit_%s_off.png" % name.lower(), led_img(name, False))
        x, y, w, h = fs_box(name)
        save("stomp_clear_%s_on.png" % name.lower(), Image.new("RGBA", (w, h), (0, 0, 0, 0)))
        save("stomp_clear_%s_off.png" % name.lower(), Image.new("RGBA", (w, h), (0, 0, 0, 0)))
    save("knob_deck.png", knob_strip(P_KNOB))
    save("knob_out.png", knob_strip(O_KNOB))
    for sub in (0, 1):
        for wd in deck_widgets(sub):
            if wd["kind"] == "sw":
                save(wd["img"] + "_on.png", switch_img(wd, True))
                save(wd["img"] + "_off.png", switch_img(wd, False))
            elif wd["kind"] == "pill":
                save(wd["img"] + "_on.png", pill_button(wd["text"], True, wd["w"], wd["h"]))
                save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"]))
            elif wd["kind"] == "seg":
                save(wd["img"] + "_on.png", seg_image(wd["text"], True, wd["w"], wd["h"]))
                save(wd["img"] + "_off.png", seg_image(wd["text"], False, wd["w"], wd["h"]))
    bg_pedal = draw_deck_page(0)
    bg_out = draw_deck_page(1)
    bg_pedal.convert("RGB").save(os.path.join(a.out, "bg_pedal.png"), optimize=True)
    bg_out.convert("RGB").save(os.path.join(a.out, "bg_outboard.png"), optimize=True)

    # BENT page: the circuit-bent board (tools/bent_board.py + tools/bent_spec.py)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    tui = build_tui({})
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        fw = face_widgets()
        pw, ow = fw + deck_widgets(0), fw + deck_widgets(1)
        render_preview(bg_pedal, pw, assets, pedal_qrects()).convert("RGB").save(os.path.join(a.preview, "Colorful - PEDAL.png"))
        render_preview(bg_pedal, pw, assets).convert("RGB").save(os.path.join(a.preview, "Colorful - PEDAL (clean).png"))
        render_preview(bg_out, ow, assets, outboard_qrects()).convert("RGB").save(os.path.join(a.preview, "Colorful - OUTBOARD.png"))
        render_preview(bg_out, ow, assets).convert("RGB").save(os.path.join(a.preview, "Colorful - OUTBOARD (clean).png"))
        bent = bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO)
        bent.convert("RGB").save(os.path.join(a.preview, "Colorful - BENT (clean).png"))
        draw_frames(bent, bent_board.qlink_rects()).convert("RGB").save(os.path.join(a.preview, "Colorful - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
