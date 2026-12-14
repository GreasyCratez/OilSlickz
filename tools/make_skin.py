#!/usr/bin/env python3
"""OilSlickz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The first screen is split between the pedal (left, upright, 470 x 612 px) and its OUTBOARD panel (right).

The face is ours, not a copy of any pedal: an enclosure finished like wet asphalt at night (a dark, satin charcoal with
a faint aggregate in it), silver print, six gunmetal knobs with a knurled skirt and a pointer in the one accent colour,
a printed scale round each knob (PITCH and SECONDARY, the two that sit at unison / off at noon, carry a noon tick in the
accent), two LEDs in chrome bezels and two round chrome footswitches. The one idea: the name "OilSlickz" stands on the
wet road like a sign at the kerb, its reflection under it, and along the waterline runs a thin oil film, the only
iridescent thing on the face. The dots of the two i's are oil drops in the accent colour. The Greasy.wtf mark sits
between the footswitches (recoloured, never redrawn; when the mark is not on this machine the older crate mark stands
in and the build says so).

Accent colour: SHEEN, a petrol teal (84, 216, 196). Everything else is charcoal, silver and chrome.

Tabs (function keys; PEDAL has two sub-tabs that show the same screen with different Q-Link banks):
  PEDAL     the face. Q-Link banks in columns, one per vertical strip of the pedal, read top to bottom:
            A Pitch / Tone / Activate, B Primary / Tracking, C Secondary / Magic / Magic On.
  OUTBOARD  (second press of PEDAL) the panel that is ours: E Exp Pedal / Glide / Pitch Step / Exp On,
            F Sync / Sec Voice, G Dry / Mix / Width / Level.
  BENT      the circuit-bent DSP board (tools/bent_board.py, shared by the family; tools/bent_spec.py).

Choice parameters are knobs (Sync) or drawn segment buttons (Pitch Step, Sec Voice, Word); there is no MenuOverlay.
One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws value labels in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import atexit
import colorsys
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
import bent_spec   # noqa: E402  (registers OilSlickz's tar mask, the oil-drop mascot and the two-column layout)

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
    d = tempfile.mkdtemp(prefix="oilslickz_fonts_")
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
# Palette: wet asphalt, silver print, chrome, one accent (SHEEN, a petrol teal)
# ------------------------------------------------------------------------------------------------------------------
BODY_HI = (60, 62, 66)          # the face, lit (top left)
BODY_LO = (25, 26, 29)          # in shade (bottom right)
SILVER = (230, 232, 234)        # the print
SILVER_DIM = (156, 162, 168)
SILVER_SOFT = (196, 200, 204)
DARK = (14, 15, 17)
SHEEN = (84, 216, 196)          # THE accent: pointers, noon ticks, oil drops, titles, LEDs, lit segments
SHEEN_LED = (70, 242, 212)      # the LED lens when lit
KNOB_BASE, KNOB_LIT = (74, 77, 83), (150, 155, 164)
OUT_TOP, OUT_BOT = (30, 31, 35), (15, 16, 18)                  # the OUTBOARD panel: a darker plate
BG_TOP, BG_BOT = (20, 21, 23), (8, 8, 9)
# the oil film: muted interference colours, magenta -> violet -> blue -> teal -> green-gold -> amber
FILM = [(176, 98, 168), (124, 96, 196), (78, 122, 206), (70, 188, 186), (142, 196, 104), (214, 170, 84)]
W, HT = 1280, 628
SS = 4

# Face geometry: the left of the screen.
FACE_X, FACE_Y, FACE_W, FACE_H = 16, 8, 470, 612
COLS = [96, 251, 406]
KNOB = 70
K1Y, K2Y = 182, 330
NAME_DY = 49                    # knob centre -> printed name centre
PDY = 28                        # knob bottom -> top of the value slot
PILL_W, VAL_H = 112, 20
CELL_W = 118
FACE_GAP = (12, 20)             # Q-Link frame gap round each face column's controls (sides, top and bottom)
WORD_BASE = 91                  # wordmark baseline
WORD_CAP = 50                   # wordmark cap height
LED_Y, LEDS = 446, 36
FS_CAP_Y = 486
FS_Y, FS = 548, 76
JACK_L = (250, 380)
JACK_R = (250, 380)
MARK_W = 112                    # the Greasy.wtf mark: 90 px wide or more (handbook)
MARK_C = (251, 522)
# OUTBOARD: the right part of the screen. Three columns.
OUT_X, OUT_W = 506, 766
OCOLS = [634, 889, 1144]
OKNOB = 56
OROWS = [52, 168, 284, 400]     # item tops
ITEM_H = 112                    # a knob item: caption, knob, name, value
OCELL_W = 172
OVAL_W, OVAL_H = 118, 18
OUT_GAP = (12, 12)
SEG_W, SEG_H = 188, 40
OPILL_W, OPILL_H = 160, 46


def font(path, size):
    return ImageFont.truetype(path, size)


def mont(size, weight="Medium"):
    f = ImageFont.truetype(FONT_MONT, size)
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


def text_width(text, fnt, track):
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    return sum(tmp.textlength(ch, font=fnt) for ch in text) + track * (len(text) - 1)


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
# Hardware
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, base, lit, frames=127, sweep=300.0, pointer=SHEEN):
    """A gunmetal knob from above, lit from the top left: a knurled skirt (a fine diamond knurl with bright ticks on the
    lit side), a bevel, a smooth spun top with a concentric sheen and a pointer line in the accent colour from the
    centre across the rim. Height map style: every pixel gets a shade from the light, then a colour from the shade."""
    big = size * SS
    c = big / 2
    R = big * 0.455
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - c, yy - c
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    rn = rr / R
    L = np.cos(ang - math.radians(-135))                       # +1 towards the light (top left)
    n_k = 54
    pat = 0.5 * (np.cos(n_k * ang + 24 * rn) + np.cos(n_k * ang - 24 * rn))
    lit_w = np.clip(L * 0.5 + 0.55, 0, 1.2)
    s_sk = 0.78 + 0.26 * L + 0.17 * pat * (0.55 + 0.45 * lit_w)
    s_sk += 0.34 * np.clip(pat - 0.50, 0, 1) * lit_w
    s_sk -= 0.30 * np.clip((rn - 0.93) / 0.07, 0, 1) * (1.15 - 0.6 * lit_w)
    t = np.clip(rn / 0.80, 0, 1)
    rng = np.random.default_rng(7)
    rings = rng.normal(0, 1, 2048).astype(np.float32)
    ridx = np.clip((rn * 2000).astype(np.int32), 0, 2047)
    s_top = 1.0 + 0.20 * L * t + 0.11 * np.cos(2 * (ang + math.radians(38))) * t ** 2 + 0.018 * rings[ridx]
    s_top += 0.018 * np.cos(rn * 60)
    bevel = np.clip((rn - 0.725) / 0.075, 0, 1)
    s_top += bevel * (0.46 * L - 0.04)
    shade = np.where(rn > 0.80, s_sk, s_top)
    shade = np.where(np.abs(rn - 0.80) < 0.012, 0.50, shade)
    base_a = np.array(base, np.float32)
    lit_a = np.array(lit, np.float32)
    dark_a = base_a * 0.18
    sh = shade[..., None]
    col = np.where(sh < 1.0, dark_a + (base_a - dark_a) * np.clip((sh - 0.2) / 0.8, 0, 1),
                   base_a + (lit_a - base_a) * np.clip((sh - 1.0) / 0.45, 0, 1))
    col += np.clip(sh - 1.45, 0, 1) * 160
    a = np.clip((R - rr) * 1.4, 0, 1) * 255
    body = Image.fromarray(np.concatenate([np.clip(col, 0, 255), a[..., None]], -1).astype(np.uint8), "RGBA")
    shadow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse([c - R + big * 0.025, c - R + big * 0.06, c + R + big * 0.045, c + R + big * 0.085],
                                   fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(big * 0.03))
    ground = Image.alpha_composite(shadow, body)
    d0 = ImageDraw.Draw(ground)
    d0.ellipse([c - R, c - R, c + R, c + R], outline=(10, 10, 12, 210), width=max(1, int(SS * 0.8)))
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        an = math.radians(-90 - sweep / 2 + sweep * v)
        im = ground.copy()
        ux, uy = math.cos(an), math.sin(an)
        px, py = -uy, ux
        half = big * 0.034

        def quad(r0, r1, hw, ox=0.0, oy=0.0):
            return [(c + ux * r0 + px * hw + ox, c + uy * r0 + py * hw + oy), (c + ux * r1 + px * hw + ox, c + uy * r1 + py * hw + oy),
                    (c + ux * r1 - px * hw + ox, c + uy * r1 - py * hw + oy), (c + ux * r0 - px * hw + ox, c + uy * r0 - py * hw + oy)]
        dd = ImageDraw.Draw(im)
        dd.polygon(quad(R * 0.02, R * 0.90, half + SS * 0.9, SS * 0.7, SS * 0.9), fill=(6, 8, 10, 170))   # slot shade
        dd.polygon(quad(R * 0.02, R * 0.90, half), fill=tuple(pointer) + (255,))
        dd.line([(c + ux * R * 0.04 + px * half * 0.55, c + uy * R * 0.04 + py * half * 0.55),
                 (c + ux * R * 0.88 + px * half * 0.55, c + uy * R * 0.88 + py * half * 0.55)],
                fill=mix(pointer, (255, 255, 255), 0.45) + (255,), width=max(1, SS // 2))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def stomp(size, pressed=False):
    """A round chrome footswitch from above: a washer, a knurled collar, a dark gap, a polished bezel and a brushed,
    slightly domed cap."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - big * 0.47 + SS * 2, c - big * 0.47 + SS * 5, c + big * 0.47 + SS * 2, c + big * 0.47 + SS * 5],
                               fill=(0, 0, 0, 150))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.485, base=160, amp=54, lobes=2, rot=-40, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.485, c - big * 0.485, c + big * 0.485, c + big * 0.485], outline=(70, 72, 76, 255), width=SS)
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.43, base=196, amp=60, lobes=3, rot=-30, spin=False))
    d = ImageDraw.Draw(im)
    for k in range(72):
        a = 2 * math.pi * k / 72
        lit = math.cos(a + math.radians(135))
        col = (255, 255, 255, int(40 + 90 * max(0.0, lit))) if k % 2 == 0 else (60, 60, 64, int(60 + 60 * max(0.0, -lit)))
        d.line([(c + math.cos(a) * big * 0.395, c + math.sin(a) * big * 0.395), (c + math.cos(a) * big * 0.428, c + math.sin(a) * big * 0.428)],
               fill=col, width=max(1, int(SS * 0.7)))
    d.ellipse([c - big * 0.43, c - big * 0.43, c + big * 0.43, c + big * 0.43], outline=(90, 90, 94, 255), width=SS)
    d.ellipse([c - big * 0.375, c - big * 0.375, c + big * 0.375, c + big * 0.375], fill=(30, 31, 34, 255))
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.355, base=158, amp=74, lobes=2, rot=140, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.355, c - big * 0.355, c + big * 0.355, c + big * 0.355], outline=(84, 84, 90, 255), width=SS)
    dy = SS * 2 if pressed else 0
    capr = big * (0.285 if not pressed else 0.27)
    d.ellipse([c - capr - SS * 2, c - capr - SS * 2 + dy, c + capr + SS * 2, c + capr + SS * 2 + dy], fill=(80, 80, 86, 255))
    im = Image.alpha_composite(im, metal(big, c, c + dy, capr, base=216, amp=30, lobes=2, rot=-40, spin=True, seed=3))
    sheen = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sheen).ellipse([c - capr * 0.62, c - capr * 0.70 + dy, c + capr * 0.05, c - capr * 0.10 + dy], fill=(255, 255, 255, 70))
    im = Image.alpha_composite(im, sheen.filter(ImageFilter.GaussianBlur(capr * 0.12)))
    return downsample(im, size, size)


def led_strip(size, colours):
    """LED: chrome bezel and a lens per frame (None = dark)."""
    big = size * SS
    c = big / 2
    strip = Image.new("RGBA", (size, size * len(colours)), (0, 0, 0, 0))
    for fi, col in enumerate(colours):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        if col:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([c - big * 0.48, c - big * 0.48, c + big * 0.48, c + big * 0.48], fill=rgba(col, 150))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.10)))
        sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([c - big * 0.34, c - big * 0.30, c + big * 0.38, c + big * 0.40], fill=(0, 0, 0, 150))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(SS * 2)))
        im = Image.alpha_composite(im, metal(big, c, c, big * 0.34, base=178, amp=62, lobes=2, rot=-40, spin=False))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.22, c - big * 0.22, c + big * 0.22, c + big * 0.22], fill=(24, 25, 28, 255))
        lens = col if col else (70, 84, 82)
        d.ellipse([c - big * 0.17, c - big * 0.17, c + big * 0.17, c + big * 0.17], fill=rgba(lens))
        if col:
            d.ellipse([c - big * 0.09, c - big * 0.09, c + big * 0.09, c + big * 0.09], fill=rgba(mix(col, (255, 255, 255), 0.6)))
        im = glaze(im, "ellipse", [c - big * 0.10, c - big * 0.13, c - big * 0.01, c - big * 0.06], (255, 255, 255, 150))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def pill_button(text, on, w, h, led=SHEEN_LED):
    """A latching touch button: dark, with a small LED in a chrome bezel at its left end, lit while the button is
    engaged and dark while it is off (the state reads at a glance, like the footswitch LEDs on the face)."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=min(h, 22) * SS / 2, fill=(10, 11, 13, 220),
                        outline=rgba(SHEEN if on else SILVER_DIM, 255 if on else 200), width=int(SS * 1.6))
    ls = int(h * 0.62)
    lamp = frame(led_strip(ls, [None, led]), 1 if on else 0, 2).resize((ls * SS, ls * SS), Image.LANCZOS)
    fade = Image.new("L", lamp.size, 0)
    ImageDraw.Draw(fade).ellipse([ls * SS * 0.06] * 2 + [ls * SS * 0.94] * 2, fill=255)
    fade = fade.filter(ImageFilter.GaussianBlur(ls * SS * 0.06))
    lamp.putalpha(Image.fromarray((np.asarray(lamp.getchannel("A"), np.float32) * np.asarray(fade, np.float32) / 255).astype(np.uint8)))
    lx, ly = int(h * SS * 0.50 - ls * SS / 2 + SS * 2), int((h * SS - ls * SS) / 2)
    big.alpha_composite(lamp, (lx, ly))
    tx = (lx + ls * SS + w * SS - SS * 6) / 2
    tracked(d, (tx, h * SS / 2), text, font(FONT_SEMI, int(19 * SS)), rgba(SILVER), track=SS * 1.2)
    return downsample(big, w, h)


def seg_image(text, on, w, h, first, last):
    """One segment of a drawn choice switch: lit segments in the accent with dark print, the rest dark with silver."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    r = 9 * SS
    box = [SS, SS, w * SS - SS, h * SS - SS]
    d.rounded_rectangle(box, radius=r, fill=rgba(SHEEN) if on else (12, 13, 15, 225),
                        outline=rgba(SHEEN) if on else rgba(SILVER_DIM, 170), width=int(SS * 1.4))
    _ = first, last
    fs = 18 if len(text) <= 6 else 16
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, fs * SS), rgba(DARK) if on else rgba(SILVER), track=SS * 0.8)
    return downsample(big, w, h)


# ------------------------------------------------------------------------------------------------------------------
# The enclosure: wet asphalt
# ------------------------------------------------------------------------------------------------------------------
def enclosure(im, x0, y0, w, h, top, bot, radius=22, seed=1, edge=(6, 6, 8, 235), hl=(220, 236, 240, 70),
              shadow=170, noise=1.0, speckle=0.0):
    """Rounded box: soft drop shadow, satin body, a faint aggregate (speckle), a faint top-left edge light and a wet
    sheen down the lit side."""
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 4, y0 + 7, x0 + w + 4, y0 + h + 7], radius=radius, fill=(0, 0, 0, shadow))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    body = np.array(linear(w, h, top, bot, 62), np.float32)
    rng = np.random.default_rng(seed)
    body += rng.normal(0, noise, (h, w)).astype(np.float32)[..., None]
    if speckle:
        # the aggregate: sparse, soft, barely there (the user wants clean surfaces, not texture)
        sp = np.zeros((h, w), np.float32)
        n = int(w * h * 0.0035)
        ys, xs = rng.integers(0, h, n), rng.integers(0, w, n)
        sp[ys, xs] = rng.uniform(-1.0, 1.0, n)
        sp8 = Image.fromarray(np.clip(128 + sp * 127, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(0.6))
        sp = (np.asarray(sp8, np.float32) - 128.0) / 127.0
        body += (sp * speckle)[..., None]
    body_im = Image.fromarray(np.clip(body + 0.5, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(body_im, (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=edge, width=2)
    hlim = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(hlim).rounded_rectangle([x0 + 2, y0 + 2, x0 + w - 3, y0 + h - 3], radius=radius - 2, outline=hl, width=2)
    hm = Image.new("L", im.size, 0)
    ImageDraw.Draw(hm).polygon([(x0, y0), (x0 + w * 0.8, y0), (x0, y0 + h * 0.6)], fill=255)
    hlim.putalpha(ImageChops.multiply(hlim.getchannel("A"), hm.filter(ImageFilter.GaussianBlur(40))))
    im.alpha_composite(hlim)
    sheen = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sheen).rounded_rectangle([x0 + w * 0.06, y0 + 14, x0 + w * 0.22, y0 + h - 14], radius=30, fill=(210, 230, 240, 18))
    sm = Image.new("L", im.size, 0)
    sm.paste(m, (x0, y0))
    sheen.putalpha(ImageChops.multiply(sheen.getchannel("A"), sm))
    im.alpha_composite(sheen.filter(ImageFilter.GaussianBlur(18)))
    return m


def side_jack(im, x, y, left, h=46):
    """A jack on the box side, seen edge-on: a black block standing out past the edge, a sliver of chrome at the nut."""
    w = 13
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:h * SS, 0:w * SS].astype(np.float32)
    u = xx / (w * SS) if left else 1 - xx / (w * SS)
    b = 20 + 30 * np.sin(np.clip(u, 0, 1) * math.pi * 0.8) + 16 * np.cos((yy / (h * SS) - 0.2) * math.pi)
    arr = np.clip(np.stack([b, b, b * 1.04], -1), 0, 255)
    m = Image.new("L", big.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=4 * SS, fill=255)
    big = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
    big.putalpha(m)
    ImageDraw.Draw(big).line([(3 * SS, SS), (w * SS - 3 * SS, SS)], fill=(120, 120, 126, 200), width=SS)
    nut = downsample(big, w, h)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    x0 = x - w + 5 if left else x - 5
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 2, y - h // 2 + 4, x0 + w + 2, y + h // 2 + 4], radius=3, fill=(0, 0, 0, 130))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
    im.alpha_composite(nut, (x0, y - h // 2))


# ------------------------------------------------------------------------------------------------------------------
# The maker's mark: the Greasy.wtf mark, recoloured (never redrawn or stretched), 90 px wide or more
# ------------------------------------------------------------------------------------------------------------------
def find_mark():
    """The mark's cropped alpha (greasy-wtf-mask.png, the family master lives in Crushz/tools/brand/). Looked for in
    this plugin's tools/brand/, in $GC_BRAND (a folder), and in a Crushz checkout beside this plugin."""
    cands = [os.path.join(HERE, "brand", "greasy-wtf-mask.png")]
    if os.environ.get("GC_BRAND"):
        cands.insert(0, os.path.join(os.environ["GC_BRAND"], "greasy-wtf-mask.png"))
    cands.append(os.path.join(SDK, "plugins", "Crushz", "tools", "brand", "greasy-wtf-mask.png"))
    for c in cands:
        if os.path.isfile(c):
            return c
    return None


def stamp_mark(im, path, cx, cy, width, col):
    """The mark at a given width (aspect kept), filled with one colour, a soft shadow under it."""
    m = Image.open(path).convert("RGBA")
    a = m.getchannel("A") if m.getextrema()[3][0] < 255 else m.convert("L")
    a = a.crop(a.getbbox())
    hh = max(1, int(round(a.height * width / float(a.width))))
    a = a.resize((width, hh), Image.LANCZOS)
    ink = Image.new("RGBA", a.size, rgba(col))
    ink.putalpha(a)
    sh = Image.new("RGBA", a.size, (0, 0, 0, 0))
    sh.putalpha(a.point(lambda v: v * 0.55))
    x, y = int(cx - width / 2), int(cy - hh / 2)
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(1.5)), (x + 1, y + 2))
    im.alpha_composite(ink, (x, y))
    return hh


def crate_mark(d, cx, cy, s, col, fill):
    """The family's older record-crate mark (stands in only when the Greasy.wtf mark is not on this machine)."""
    w, h = 26 * s, 17 * s
    d.ellipse([cx - 9 * s, cy - h / 2 - 9 * s, cx + 9 * s, cy - h / 2 + 9 * s], outline=rgba(col), width=max(1, int(1.6 * s)))
    d.ellipse([cx - 2.4 * s, cy - h / 2 - 2.4 * s, cx + 2.4 * s, cy - h / 2 + 2.4 * s], fill=rgba(col))
    d.rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], fill=rgba(fill), outline=rgba(col), width=max(1, int(1.8 * s)))
    for k in (-1, 1):
        d.line([(cx + k * w / 6, cy - h / 2), (cx + k * w / 6, cy + h / 2)], fill=rgba(col), width=max(1, int(1.4 * s)))
    d.line([(cx - w / 2, cy), (cx + w / 2, cy)], fill=rgba(col), width=max(1, int(1.2 * s)))


MARK_FOUND = {"path": None}


# ------------------------------------------------------------------------------------------------------------------
# The wordmark: "OilSlickz" in a heavy face, silver, standing on the wet road; its reflection under it, a thin oil film
# along the waterline, and oil drops for the dots of the i's.
# ------------------------------------------------------------------------------------------------------------------
WORD = "OılSlıckz"     # dotless i's: the dots are drawn as oil drops
WORD_TRACK = 0.035               # letter gap, as a share of the cap height
WORD_MAX_W = 392


def wordmark_image(cap=WORD_CAP):
    """Returns (RGBA image at 1x, [x of each i's centre], cap top y, baseline y, i top y), all in the image."""
    K3 = 3
    ref = ImageFont.truetype(FONT_ARCHIVO, 400)
    ob = ref.getbbox("O", anchor="ls")
    size = 400.0 * cap * K3 / (ob[3] - ob[1])
    for _ in range(2):
        f = ImageFont.truetype(FONT_ARCHIVO, int(size))
        widths = [f.getlength(ch) for ch in WORD]
        total = sum(widths) + cap * K3 * WORD_TRACK * (len(WORD) - 1)
        if total <= WORD_MAX_W * K3:
            break
        size *= WORD_MAX_W * K3 / total
    pad = 12 * K3
    asc = int(cap * K3 * 0.34)                                    # room above the caps for the l's ascender and drops
    base_y = pad + asc + int(cap * K3 * 1.06)
    cw, ch_ = int(total + 2 * pad), base_y + pad + int(cap * K3 * 0.30)
    mask = Image.new("L", (cw, ch_), 0)
    md = ImageDraw.Draw(mask)
    x = pad
    i_xs = []
    for chr_, w_ in zip(WORD, widths):
        md.text((x, base_y), chr_, font=f, fill=255, anchor="ls")
        if chr_ == "ı":
            i_xs.append((x + w_ / 2) / K3)
        x += w_ + cap * K3 * WORD_TRACK
    ib = f.getbbox("ı", anchor="ls")
    i_top = (base_y + ib[1]) / K3
    cap_top = base_y - cap * K3
    yy = np.mgrid[0:ch_, 0:cw][0].astype(np.float32)
    t = np.clip((yy - cap_top) / max(1, base_y - cap_top), 0, 1)
    top_c, bot_c = np.array((248, 249, 250), np.float32), np.array((150, 156, 164), np.float32)
    rgb = top_c[None, None, :] * (1 - t[..., None]) + bot_c[None, None, :] * t[..., None]
    rgb += 26 * np.exp(-((t - 0.30) / 0.10) ** 2)[..., None]       # a polished band, as on a cast badge
    a = np.asarray(mask, np.float32)
    edge = np.asarray(mask.filter(ImageFilter.MaxFilter(2 * K3 + 1)), np.float32)
    out_a = np.maximum(a, edge)
    keyline = np.array((6, 7, 8), np.float32)
    w_ = (a / 255.0)[..., None]
    rgb = rgb * w_ + keyline[None, None, :] * (1 - w_)
    big = Image.fromarray(np.concatenate([np.clip(rgb, 0, 255), out_a[..., None]], -1).astype(np.uint8), "RGBA")
    img = downsample(big, cw // K3, ch_ // K3)
    return img, i_xs, cap_top / K3, base_y / K3, i_top


def oil_drop(ov, cx, cy, r, k=SS):
    """A drop of oil seen side-on: a round belly, a pointed top, accent colour shading to dark, a white glint."""
    od = ImageDraw.Draw(ov)
    pts = []
    for i in range(61):
        t = i / 60.0 * 2 * math.pi
        # a teardrop: x = r sin t * (1 - cos t)/2 ... shaped by hand: belly at the bottom, point at the top
        px = r * math.sin(t) * (0.5 - 0.5 * math.cos(t)) ** 0.9 * 1.05
        py = -r * math.cos(t) * 1.25
        pts.append(((cx + px) * k, (cy + py + r * 0.35) * k))
    od.polygon(pts, fill=rgba(mix(SHEEN, (0, 0, 0), 0.25)))
    inner = [((cx + (x / k - cx) * 0.72 - r * 0.12) * k, (cy + (y / k - cy) * 0.72 + r * 0.05) * k) for x, y in pts]
    od.polygon(inner, fill=rgba(SHEEN))
    od.ellipse([(cx - r * 0.42) * k, (cy + r * 0.15) * k, (cx - r * 0.12) * k, (cy + r * 0.55) * k], fill=(255, 255, 255, 200))


def oil_film(im, x0, x1, y, thick=3.2):
    """The oil film along the waterline: a thin line whose colour runs through the interference colours, a soft
    glow under it; it fades in and out at the ends."""
    ov = Image.new("RGBA", (W * SS, HT * SS), (0, 0, 0, 0))
    glow = Image.new("RGBA", (W * SS, HT * SS), (0, 0, 0, 0))
    od, gd = ImageDraw.Draw(ov), ImageDraw.Draw(glow)
    n = int(x1 - x0)
    prev = None
    for i in range(n + 1):
        t = i / float(n)
        xx = x0 + i
        yy = y + 1.2 * math.sin(xx / 21.0) + 0.7 * math.sin(xx / 7.3 + 1.0)
        f = (t * 1.6 + 0.08) % 1.0 * (len(FILM) - 1)
        j = int(f)
        col = mix(mix(FILM[j], FILM[min(j + 1, len(FILM) - 1)], f - j), (128, 130, 138), 0.22)   # muted: a calm sheen, not a full spectrum
        env = math.sin(math.pi * t) ** 0.7
        if prev:
            od.line([(prev[0] * SS, prev[1] * SS), (xx * SS, yy * SS)], fill=rgba(col, int(195 * env)), width=int(thick * SS))
            gd.line([(prev[0] * SS, prev[1] * SS), (xx * SS, yy * SS)], fill=rgba(col, int(42 * env)), width=int(thick * 4 * SS))
        prev = (xx, yy)
    im.alpha_composite(downsample(glow.filter(ImageFilter.GaussianBlur(5 * SS)), W, HT))
    im.alpha_composite(downsample(ov, W, HT))


# ------------------------------------------------------------------------------------------------------------------
# The face
# ------------------------------------------------------------------------------------------------------------------
FACE_KNOBS = (((K1Y), (("Pitch", "PITCH"), ("Primary", "PRIMARY"), ("Secondary", "SECONDARY"))),
              ((K2Y), (("Tone", "TONE"), ("Tracking", "TRACKING"), ("Magic", "MAGIC"))))


def knob_scale(ov, cx, cy, size, bipolar, k=SS):
    """The printed scale round a face knob: eleven dots over the knob's 300 degree travel, a bar at each end, and for
    a knob that sits at unison / off at noon a noon tick in the accent."""
    od = ImageDraw.Draw(ov)
    r = size / 2 + 7
    for i in range(11):
        a = math.radians(-90 - 150 + 30 * i)
        if i in (0, 10):
            r0, r1 = r - 1.5, r + 4.5
            od.line([((cx + math.cos(a) * r0) * k, (cy + math.sin(a) * r0) * k), ((cx + math.cos(a) * r1) * k, (cy + math.sin(a) * r1) * k)],
                    fill=rgba(SILVER_SOFT, 230), width=int(2.0 * k))
        elif not (bipolar and i == 5):
            rr = 1.5
            px, py = cx + math.cos(a) * (r + 1.2), cy + math.sin(a) * (r + 1.2)
            od.ellipse([(px - rr) * k, (py - rr) * k, (px + rr) * k, (py + rr) * k], fill=rgba(SILVER_DIM, 220))
    if bipolar:
        od.polygon([((cx - 4.0) * k, (cy - r - 6.5) * k), ((cx + 4.0) * k, (cy - r - 6.5) * k), (cx * k, (cy - r + 1.0) * k)],
                   fill=rgba(SHEEN))


def draw_face(im):
    x0, y0, w, h = FACE_X, FACE_Y, FACE_W, FACE_H
    cx = x0 + w / 2
    enclosure(im, x0, y0, w, h, BODY_HI, BODY_LO, radius=22, seed=11, noise=1.1, speckle=10.0)
    for jy in JACK_L:
        side_jack(im, x0, jy, True)
    for jy in JACK_R:
        side_jack(im, x0 + w, jy, False)
    # the knob scales and the printed names
    ov = Image.new("RGBA", (W * SS, HT * SS), (0, 0, 0, 0))
    for ky, items in FACE_KNOBS:
        for col, (p, _name) in enumerate(items):
            knob_scale(ov, COLS[col], ky, KNOB, p in BIPOLAR)
    im.alpha_composite(downsample(ov, W, HT))
    d = ImageDraw.Draw(im, "RGBA")
    lab = mont(16, "Bold")
    for ky, items in FACE_KNOBS:
        for col, (_p, name) in enumerate(items):
            tracked(d, (COLS[col], ky + NAME_DY), name, lab, rgba(SILVER), track=1.0)
    # the wordmark on the wet road: its reflection first, then the oil film along the waterline, then the letters
    wm, i_xs, cap_top, base, i_top = wordmark_image()
    wx = int(round(cx - wm.width / 2))
    wy = int(round(WORD_BASE - base))
    refl = wm.transpose(Image.FLIP_TOP_BOTTOM)
    ra = np.asarray(refl.getchannel("A"), np.float32)
    rows = np.arange(refl.height, dtype=np.float32)[:, None]
    top_row = refl.height - base                                        # the baseline, mirrored
    fade = np.clip(1.0 - (rows - top_row) / 30.0, 0, 1) * (rows >= top_row)
    refl.putalpha(Image.fromarray((ra * fade * 0.16).astype(np.uint8)))
    ry = int(round(WORD_BASE + 3 - top_row))
    rl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    rl.alpha_composite(refl.filter(ImageFilter.GaussianBlur(1.2)), (wx, ry))
    clip = Image.new("L", im.size, 0)
    ImageDraw.Draw(clip).rectangle([x0 + 20, WORD_BASE + 2, x0 + w - 20, FACE_Y + 112], fill=255)
    rl.putalpha(ImageChops.multiply(rl.getchannel("A"), clip))
    im.alpha_composite(rl)
    oil_film(im, x0 + 34, x0 + w - 34, WORD_BASE + 5)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.alpha_composite(wm, (wx + 2, wy + 3))
    shadow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    shadow.putalpha(sh.getchannel("A").point(lambda v: v * 0.6))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(2.5)))
    im.alpha_composite(wm, (wx, wy))
    ov = Image.new("RGBA", (W * SS, HT * SS), (0, 0, 0, 0))
    for ix in i_xs:
        oil_drop(ov, wx + ix, wy + i_top - 12, 6.2)
    im.alpha_composite(downsample(ov, W, HT))
    d = ImageDraw.Draw(im, "RGBA")
    # footswitch captions
    cf = mont(16, "Bold")
    tracked(d, (COLS[0], FS_CAP_Y), "ACTIVATE", cf, rgba(SILVER), track=1.4)
    tracked(d, (COLS[2], FS_CAP_Y), "MAGIC", cf, rgba(SILVER), track=1.4)
    # the maker's mark between the footswitches
    if MARK_FOUND["path"]:
        stamp_mark(im, MARK_FOUND["path"], MARK_C[0], MARK_C[1], MARK_W, SILVER_SOFT)
    else:
        crate_mark(d, MARK_C[0], MARK_C[1] - 6, 0.95, SILVER_SOFT, mix(BODY_HI, BODY_LO, 0.8))
        tracked(d, (MARK_C[0], MARK_C[1] + 22), "GREASYCRATEZ", font(FONT_SEMI, 15), rgba(SILVER_SOFT, 235), track=1.6)


# ------------------------------------------------------------------------------------------------------------------
# OUTBOARD: what the pedal keeps on its expression jack, and what we added. Every item is ours to draw; the panel says
# so. item: (kind, name, param, caption, range words (knob) / choice labels (seg) / None)
# ------------------------------------------------------------------------------------------------------------------
OUT_COLS = [
    dict(title="PITCH & EXP", items=[
        ("knob", "EXP PEDAL", "Exp Pedal", "the EXP jack, heel to toe", ("HEEL", "TOE")),
        ("knob", "GLIDE", "Glide", "how the pitch slides", ("SNAP", "SLOW")),
        ("seg", "PITCH STEP", "Pitch Step", "free sweep or semitones", None),
        ("pill", "EXP ON", "Exp On", "a pedal in the EXP jack", None)]),
    dict(title="TIME & VOICE", items=[
        ("knob", "SYNC", "Sync", "the lag on the MPC tempo", ("OFF", "1/4D")),
        ("seg", "SEC VOICE", "Sec Voice", "what SECONDARY adds", None)]),
    dict(title="OUTPUT", items=[
        ("knob", "DRY", "Dry", "the dry signal", ("OFF", "+4 dB")),
        ("knob", "MIX", "Mix", "input to pedal", ("INPUT", "PEDAL")),
        ("knob", "WIDTH", "Width", "the two voices apart", ("MONO", "WIDE")),
        ("knob", "LEVEL", "Level", "the output", ("OFF", "+4 dB"))]),
]


def outboard_panel(im):
    """The right part: a darker plate, a thin accent edge, three columns, and a line that says the box is ours."""
    x0, y0, w, h = OUT_X, FACE_Y, OUT_W, FACE_H
    enclosure(im, x0, y0, w, h, OUT_TOP, OUT_BOT, radius=20, seed=23, edge=(4, 4, 5, 255), hl=(220, 236, 240, 36),
              shadow=190, noise=1.0)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0 + 8, y0 + 8, x0 + w - 9, y0 + h - 9], radius=14, outline=rgba(SHEEN, 70), width=1)
    head = mont(17, "Bold")
    lab = mont(16, "Bold")
    note = font(FONT_SEMI, 15)
    for col, spec in enumerate(OUT_COLS):
        cx = OCOLS[col]
        tracked(d, (cx, 24), spec["title"], head, rgba(SHEEN), track=3.5)
        for item, ty in zip(spec["items"], OROWS):
            kind, name, param, cap, ends = item
            tracked(d, (cx, ty + 8), cap, note, rgba(SILVER_DIM), track=0.6)
            if kind == "knob":
                ky = ty + 18 + OKNOB // 2
                tracked(d, (cx, ty + 84), name, lab, rgba(SILVER), track=0.8)
                for sgn, word, anc in ((-1, ends[0], "rm"), (1, ends[1], "lm")):
                    tracked(d, (cx + sgn * (OKNOB / 2 + 4), ky + 14), word, note, rgba(SILVER_SOFT), track=0.5, anchor=anc)
            elif kind == "seg":
                tracked(d, (cx, ty + 30), name, lab, rgba(SILVER), track=0.8)
    for dx in ((OCOLS[0] + OCOLS[1]) // 2, (OCOLS[1] + OCOLS[2]) // 2):          # dotted dividers
        for yy in range(44, 524, 9):
            d.ellipse([dx - 1, yy, dx + 1, yy + 2], fill=rgba(SILVER_DIM, 60))
    for xx in range(x0 + 26, x0 + w - 24, 9):
        d.ellipse([xx, 535, xx + 2, 537], fill=rgba(SILVER_DIM, 60))
    # under TIME & VOICE: the panel's own stamp, saying this box is ours
    sx, sy = OCOLS[1], 408
    stamp = Image.new("RGBA", (W * SS, HT * SS), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp)
    sd.rounded_rectangle([(sx - 82) * SS, (sy - 62) * SS, (sx + 82) * SS, (sy + 62) * SS], radius=14 * SS,
                         outline=rgba(SHEEN, 150), width=int(1.6 * SS))
    sd.rounded_rectangle([(sx - 76) * SS, (sy - 56) * SS, (sx + 76) * SS, (sy + 56) * SS], radius=10 * SS,
                         outline=rgba(SHEEN, 60), width=int(1.0 * SS))
    tracked(sd, (sx * SS, (sy - 26) * SS), "OUTBOARD", mont(17 * SS, "Bold"), rgba(SHEEN), track=3.5 * SS)
    tracked(sd, (sx * SS, (sy + 2) * SS), "OURS", mont(26 * SS, "Black"), rgba(SILVER), track=6 * SS)
    tracked(sd, (sx * SS, (sy + 32) * SS), "not on the pedal", font(FONT_SEMI, 15 * SS), rgba(SILVER_DIM), track=0.6 * SS)
    im.alpha_composite(downsample(stamp, W, HT))
    d = ImageDraw.Draw(im, "RGBA")
    lines = ["EXP ON hands PITCH to the expression pedal. SYNC sets TRACKING's lag in notes of the MPC tempo.",
             "MAGIC feeds both voices back into each other: near full the trails climb or fall on their own.",
             "PITCH STEP Semi moves PITCH and EXP PEDAL in semitones. DRY, MIX, WIDTH and LEVEL are ours."]
    for i, t in enumerate(lines):
        tracked(d, (x0 + w / 2, 555 + i * 23), t, font(FONT_MED, 16), rgba(SILVER_SOFT), track=0.3)


def draw_pedal_tab():
    im = Image.new("RGBA", (W, HT), BG_BOT + (255,))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    draw_face(im)
    outboard_panel(im)
    return im


# ------------------------------------------------------------------------------------------------------------------
# Widgets
# ------------------------------------------------------------------------------------------------------------------
def seg_name(param, k):
    return "seg_%s_%d" % (param.lower().replace(" ", "_"), k)


def face_widgets():
    """The PEDAL screen (both sub-tabs show it): the face, then the OUTBOARD panel."""
    wg = []
    for ky, items in FACE_KNOBS:
        for col, (p, _name) in enumerate(items):
            wg.append(dict(kind="knob", param=p, cx=COLS[col], cy=ky, size=KNOB, strip="knob_face.png", pdy=PDY,
                           cw=CELL_W, vw=PILL_W, vh=VAL_H, top=0))
    wg.append(dict(kind="led", param="Activate", cx=COLS[0], cy=LED_Y, size=LEDS, strip="led_sheen.png", frames=2))
    wg.append(dict(kind="led", param="Magic On", cx=COLS[2], cy=LED_Y, size=LEDS, strip="led_sheen.png", frames=2))
    wg.append(dict(kind="stomp", param="Activate", cx=COLS[0], cy=FS_Y, size=FS))
    wg.append(dict(kind="stomp", param="Magic On", cx=COLS[2], cy=FS_Y, size=FS))
    for col, spec in enumerate(OUT_COLS):
        cx = OCOLS[col]
        for item, ty in zip(spec["items"], OROWS):
            kind, name, param, cap, ends = item
            if kind == "knob":
                # the cell holds the caption above the knob too, so a Q-Link frame never runs through it
                wg.append(dict(kind="knob", param=param, cx=cx, cy=ty + 18 + OKNOB // 2, size=OKNOB, strip="knob_out.png",
                               pdy=94 - 18 - OKNOB, cw=OCELL_W, vw=OVAL_W, vh=OVAL_H, top=18))
            elif kind == "seg":
                n = len(CHOICES[param])
                gap = 4
                sw = (SEG_W - gap * (n - 1)) // n
                x = cx - (sw * n + gap * (n - 1)) // 2
                for k, t in enumerate(CHOICES[param]):
                    wg.append(dict(kind="seg", param=param, idx=k, n=n, x=x + k * (sw + gap), y=ty + 46, w=sw, h=SEG_H,
                                   text=t, img=seg_name(param, k)))
            else:
                wg.append(dict(kind="pill", param=param, x=cx - OPILL_W // 2, y=ty + 26, w=OPILL_W, h=OPILL_H,
                               img="pill_" + param.lower().replace(" ", "_"), text=name))
    return wg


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


def focus_child(w, h, accent=SHEEN):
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
    """Knob + value readout (and, on the outboard, the caption room above the knob). The printed name is in the
    background. Every knob opens the knob overlay (bipolar for the knobs that sit at noon); choice knobs too."""
    size, pdy, top = wd["size"], wd["pdy"], wd["top"]
    w, h = wd["cw"], top + size + pdy + wd["vh"]
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], 127), "%d %d %d %d" % (kx, top, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(SILVER), 17.0),
                      "%d %d %d %d" % ((w - wd["vw"]) // 2, top + size + pdy, wd["vw"], wd["vh"]), "No", "Show", "Always")]
    return component_definition(acts(overlay_for(wd["param"])), children, "00000000")


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        return wd["cx"] - wd["cw"] // 2, wd["cy"] - wd["size"] // 2 - wd["top"], wd["cw"], wd["top"] + wd["size"] + wd["pdy"] + wd["vh"]
    if k in ("stomp", "led"):
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    return wd["x"], wd["y"], wd["w"], wd["h"]


def build_tui(face, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff0e0f11"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("knob overlay bi", overlay_component("KnobOverlay", knob_overlay_data(True), bgc)))

    def children_for(widgets):
        ch = []
        for wd in widgets:
            p = wd["param"]
            remap = [("Data", H(p))]
            k = wd["kind"]
            x, y, w, h = widget_box(wd)
            if k == "knob":
                ch.append(entry(p, knob_cell_name(wd), obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
            elif k == "pill":
                ch.append(entry(p, "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1),
                                "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
            elif k == "seg":
                ch.append(entry("%s %d" % (p, wd["idx"]), "Button",
                                button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", wd["idx"], wd["n"]),
                                "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
            elif k == "stomp":
                ch.append(entry(p, "Button", button_data("stomp_on.png", "stomp_off.png", 1, 1), "%d %d %d %d" % (x, y, w, h), "No",
                                "Hide", "Always", remap=remap))
            elif k == "led":
                strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                            ("numFrames", wd["frames"]), ("handleName", "Data"))
                ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
        return ch

    tabs = []
    for name, fk, sub, rects in (("PEDAL", 0, 0, pedal_qrects()), ("OUTBOARD", 0, 1, outboard_qrects())):
        tabs.append(obj(("version", 1), ("tabName", name), ("fnKeyIndex", fk), ("fnKeySubIndex", sub),
                        ("componentDefinition", component_definition([], children_for(face), bgc, bg_image="bg_pedal.png")),
                        ("qlinkBoundsData", rects)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = []
    for n, ch in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(ch))))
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


# Q-Link columns (one bank per column, Bank Direction "Column": each column read top to bottom)
FACE_QCOLS = [["Pitch", "Tone", "Activate"], ["Primary", "Tracking"], ["Secondary", "Magic", "Magic On"]]
OUT_QCOLS = [[it[2] for it in spec["items"]] for spec in OUT_COLS]


def column_rect(cx, gap, params):
    """One frame round every widget of these parameters that is centred on cx: the same gap on both sides and the same
    gap above and below (gap = (sides, top and bottom); the SDK validator's even-gap rule)."""
    boxes = [widget_box(wd) for wd in face_widgets()
             if wd["param"] in params and abs((widget_box(wd)[0] + widget_box(wd)[2] / 2) - cx) < OCELL_W]
    l, t = min(b[0] for b in boxes), min(b[1] for b in boxes)
    r, btm = max(b[0] + b[2] for b in boxes), max(b[1] + b[3] for b in boxes)
    gx, gy = gap
    return "%d %d %d %d" % (l - gx, t - gy, r - l + 2 * gx, btm - t + 2 * gy)


def pedal_qrects():
    """One tall frame per strip of the pedal: its knobs, then (A and C) the LED and the footswitch under them."""
    return [column_rect(cx, FACE_GAP, ps) for cx, ps in zip(COLS, FACE_QCOLS)]


def outboard_qrects():
    return [column_rect(cx, OUT_GAP, ps) for cx, ps in zip(OCOLS, OUT_QCOLS)]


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
            tracked(d, (wd["cx"], y + wd["top"] + s + wd["pdy"] + wd["vh"] / 2), txt, vf, rgba(SILVER), track=0.5)
        elif k == "pill":
            im.alpha_composite(assets[wd["img"] + ("_on.png" if norm_of(p) >= 0.5 else "_off.png")], (x, y))
        elif k == "seg":
            im.alpha_composite(assets[wd["img"] + ("_on.png" if choice_index(p) == wd["idx"] else "_off.png")], (x, y))
        elif k == "stomp":
            im.alpha_composite(assets["stomp_on.png" if norm_of(p) >= 0.5 else "stomp_off.png"], (x, y))
        elif k == "led":
            n = wd["frames"]
            im.alpha_composite(frame(assets[wd["strip"]], int(round(norm_of(p) * (n - 1))), n), (x, y))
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
    """Stop the build when two controls overlap, a control leaves the screen, or a Q-Link frame cuts a control."""
    boxes = [(wd["param"] + (" %d" % wd["idx"] if "idx" in wd else ""), widget_box(wd)) for wd in widgets
             if wd["kind"] != "led"]
    for i, (na, a) in enumerate(boxes):
        if a[0] < 0 or a[1] < 0 or a[0] + a[2] > W or a[1] + a[3] > HT:
            sys.exit("make_skin: %s leaves the screen %s" % (na, a))
        for nb, b in boxes[i + 1:]:
            if a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]:
                if not ({na, nb} <= {"Activate", "Magic On"} and na != nb):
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
    MARK_FOUND["path"] = find_mark()
    if not MARK_FOUND["path"]:
        print("make_skin: WARNING: the Greasy.wtf mark (greasy-wtf-mask.png) is not on this machine (looked in "
              "tools/brand/, $GC_BRAND and plugins/Crushz/tools/brand/); the older crate mark stands in on the face")
    widgets = face_widgets()
    check_layout(widgets, (pedal_qrects(), outboard_qrects()))
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_face.png", knob_strip(KNOB, KNOB_BASE, KNOB_LIT))
    save("knob_out.png", knob_strip(OKNOB, KNOB_BASE, KNOB_LIT))
    save("stomp_off.png", stomp(FS))
    save("stomp_on.png", stomp(FS, pressed=True))
    save("led_sheen.png", led_strip(LEDS, [None, SHEEN_LED]))
    for wd in widgets:
        if wd["kind"] == "pill":
            save(wd["img"] + "_on.png", pill_button(wd["text"], True, wd["w"], wd["h"]))
            save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"]))
        elif wd["kind"] == "seg":
            save(wd["img"] + "_on.png", seg_image(wd["text"], True, wd["w"], wd["h"], wd["idx"] == 0, wd["idx"] == wd["n"] - 1))
            save(wd["img"] + "_off.png", seg_image(wd["text"], False, wd["w"], wd["h"], wd["idx"] == 0, wd["idx"] == wd["n"] - 1))

    def slot_img(w, h):
        big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        dd = ImageDraw.Draw(big)
        dd.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=h * SS // 2, fill=(2, 3, 4, 170))
        dd.arc([0, 0, w * SS - 1, h * SS - 1], 195, 345, fill=(0, 0, 0, 120), width=SS)
        return downsample(big, w, h)

    bg_pedal = draw_pedal_tab()
    # Value slots are printed into the background (an Image widget under the value label was not drawn on the MPC)
    for wd in widgets:
        if wd["kind"] == "knob":
            x = wd["cx"] - wd["vw"] // 2
            y = wd["cy"] - wd["size"] // 2 + wd["size"] + wd["pdy"]
            bg_pedal.alpha_composite(slot_img(wd["vw"], wd["vh"]), (x, y))
            ImageDraw.Draw(bg_pedal, "RGBA").line([(x + 10, y + wd["vh"]), (x + wd["vw"] - 10, y + wd["vh"])],
                                                  fill=rgba(SHEEN, 46), width=1)
    bg_pedal.convert("RGB").save(os.path.join(a.out, "bg_pedal.png"), optimize=True)

    # BENT page: the circuit-bent board (tools/bent_board.py + tools/bent_spec.py)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in widgets:
        if wd["kind"] == "knob":
            cell_defs.setdefault(knob_cell_name(wd), knob_cell_def(wd))
    tui = build_tui(widgets, cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for name, qr in (("PEDAL", pedal_qrects()), ("OUTBOARD", outboard_qrects())):
            render_preview(bg_pedal, widgets, assets, qr).convert("RGB").save(os.path.join(a.preview, "OilSlickz - %s.png" % name))
        render_preview(bg_pedal, widgets, assets).convert("RGB").save(os.path.join(a.preview, "OilSlickz - PEDAL (clean).png"))
        bent = bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO)
        bent.convert("RGB").save(os.path.join(a.preview, "OilSlickz - BENT (clean).png"))
        draw_frames(bent, bent_board.qlink_rects()).convert("RGB").save(os.path.join(a.preview, "OilSlickz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
