"""bent_spec.py - OilSlickz's BENT page: the pitch shifter's DSP board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on OilSlickz's board).

The board is a small DSP pedal: a DSP chip runs the two shifted voices and the regeneration loop, a static RAM holds the
2.7 s input line both voices read from, a crystal clocks the DSP, a codec does the converters, an up/down counter steps
the RAM's read address, a window table shapes each grain's crossfade, a regulator feeds the reference, a microcontroller
reads the pots. The bends (src/OilSlickz.cpp, src/oil_engine.h):
  XTAL       a trimpot across the crystal                    -> the wet path's clock pulled down: it aliases
  ADDRESS    a lead lifted on the RAM's low address lines     -> stuck bits: stepped, stuttering reads
  RUNAWAY    a bodge wire from the output into the loop       -> regeneration past unity, even with MAGIC off
  BACKWARDS  a jumper on the counter's up/down pin            -> some grains read backwards
  SPLICE     the window table's fade cut short                -> the grain crossfade turns into hard splices
  DRIFT      a finger pad on the regulator's reference        -> the pitch sags with the input and wanders
  WORD       three taped jumpers on the codec's data lines    -> Stock, 12-bit, 8-bit
  BEND       the toggle that switches all of it in (down = the stock pedal)
Tar solder mask (a warm brown-black, not the family's black), an oil drop falling into a puddle with sheen rings in the
copper, REV GC-77 (provisional: claim it in the handbook's bent-guide table before release).

Q-Links in COLUMNS (the house direction): left column (bank 1) the four bends that change the sound most, Xtal,
Address, Runaway, Backwards; right column (bank 2) Splice, Drift, Word, BEND. The two-column layout, the tar mask and the
oil-drop mascot are registered here at import, so bent_board.py stays identical to the master.
"""

import math

import bent_board as bb

# ---- OilSlickz's own mask and mascot (added to the shared board's tables at import) -------------------------------
bb.MASKS.setdefault("tar", dict(sub=(16, 11, 8), pour=(54, 40, 29), hi=(70, 53, 39), hi2=(98, 76, 56),
                                hatch=(92, 70, 51), panel=(14, 10, 8), line=(226, 216, 202),
                                dim=(206, 192, 174), edge=(8, 5, 3), bevel=(88, 66, 48)))

_mascot_mask = bb.mascot_mask


def _oildrop_mask(kind, x, y, s=1.0):
    """An oil drop falling into a puddle: the teardrop with a highlight cut into it, a puddle whose sheen shows as
    concentric rings cut through the copper, a splash of droplets, and two gold sheen arcs along the outer ring."""
    if kind != "oildrop":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        a = T(cx, cy)
        bb._ell(d, a[0], a[1], rx * s, ry * s, fill)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    # the drop: a round belly and a pointed top, a highlight cut out of the lit side
    cx, cy, r = 150, 58, 28
    ell(cx, cy, r, r)
    poly([(cx, cy - 50), (cx - r * 0.93, cy - 10), (cx + r * 0.93, cy - 10)])
    ell(cx - 11, cy - 2, 6, 11, 0)
    # the puddle and its sheen rings (rings cut through, then filled back smaller)
    px, py = 150, 132
    for rx, ry, fill in ((140, 34, 255), (116, 27, 0), (108, 24, 255), (82, 18, 0), (74, 15, 255), (48, 10, 0),
                         (40, 7, 255)):
        ell(px, py, rx, ry, fill)
    # the splash
    for sx, sy, sr in ((104, 100, 5), (196, 98, 5), (82, 88, 3.5), (220, 86, 3.5)):
        ell(sx, sy, sr, sr)
    for sx, sy, sr in ((126, 84, 2.6), (176, 82, 2.6), (60, 112, 2.2), (240, 110, 2.2)):
        dots.append((T(sx, sy)[0], T(sx, sy)[1], sr * s))
    # two gold sheen arcs along the outer ring (exposed copper, like the rings on a real slick)
    for a_from, a_to in ((200, 250), (300, 345)):
        arc = []
        for k in range(25):
            t = math.radians(a_from + (a_to - a_from) * k / 24.0)
            arc.append(T(px + math.cos(t) * 128, py + math.sin(t) * 30))
        extras.append((arc, 1.8))
    return m, extras, dots


bb.mascot_mask = _oildrop_mask

# ---- the two-column layout (registered into the shared board at import) ------------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts --------------------------------------------------------------------------------------------------
DSP = (540, 96)          # the DSP chip: both voices and the regeneration loop
RAM = (780, 96)          # the static RAM: the input line (ADDRESS)
XTAL = (676, 190)        # the DSP's crystal (XTAL)
MCU = (432, 214)         # the microcontroller: reads the pots
CNT = (560, 262)         # the read-address up/down counter (BACKWARDS)
WIN = (800, 228)         # the grain window table (SPLICE)
CODEC = (790, 330)       # the converters (WORD: data lines below it)
VREG = (408, 330)        # the regulator / reference (DRIFT: a finger pad on it)
OUTP = (386, 470)        # the output pad (RUNAWAY's bodge starts here)


def parts(d, lyr):
    _ = lyr
    bb.dip(d, DSP[0], DSP[1], 14, 140, 48, ["DSP", "SHIFT x2"], print_size=14)
    bb.silk_text(d, (DSP[0] - 92, DSP[1] - 14), "U1", 14)
    bb.dip(d, RAM[0], RAM[1], 14, 120, 44, ["SRAM", "512K"], print_size=14)
    bb.silk_text(d, (RAM[0] + 66, RAM[1] - 14), "U2", 14)
    bb.crystal(d, XTAL[0], XTAL[1], "24.576")
    bb.silk_text(d, (XTAL[0] - 30, XTAL[1] - 34), "Y1", 13)
    bb.dip(d, MCU[0], MCU[1], 8, 96, 40, ["MCU", "POTS"], print_size=13)
    bb.silk_text(d, (MCU[0] - 26, MCU[1] - 42), "U3", 14)
    bb.dip(d, CNT[0], CNT[1], 8, 96, 40, ["UP/DN", "CNT"], print_size=13)
    bb.silk_text(d, (CNT[0] + 56, CNT[1] - 14), "U4", 14)
    bb.dip(d, WIN[0], WIN[1], 8, 96, 40, ["WINDOW"], print_size=13)
    bb.silk_text(d, (WIN[0] + 56, WIN[1] - 14), "U5", 14)
    bb.dip(d, CODEC[0], CODEC[1], 8, 96, 40, ["CODEC"], print_size=13)
    bb.silk_text(d, (CODEC[0] + 56, CODEC[1] - 14), "U6", 14)
    bb.electrolytic(d, VREG[0], VREG[1], 16, "47u", col=(40, 40, 96))
    bb.silk_text(d, (VREG[0] - 24, VREG[1] - 42), "VREF", 12)
    bb.body_contact(d, VREG[0] + 46, VREG[1] + 6, 12)
    bb.trimpot(d, XTAL[0] + 62, XTAL[1] + 2, 24, 30)
    bb.silk_text(d, (XTAL[0] + 46, XTAL[1] + 20), "CLK", 12)
    bb.solder_joint(d, CNT[0] - 64, CNT[1] + 6, 6)
    bb.silk_text(d, (CNT[0] - 84, CNT[1] + 18), "U/D", 12)
    bb.solder_joint(d, OUTP[0], OUTP[1], 8)
    bb.silk_text(d, (OUTP[0] - 16, OUTP[1] + 14), "OUT", 12)
    bb.resistor(d, 640, 730, 400)
    bb.silk_text(d, (672, 416), "R7", 13)


def on_tape(d, lyr):
    _ = lyr
    # WORD: three taped jumpers on the codec's data lines (Stock, 12-bit, 8-bit)
    for x, label, col in ((730, "STK", (60, 60, 64)), (800, "12B", (40, 60, 150)), (870, "8B", (200, 60, 50))):
        bb.film_box(d, x, 452, 44, 24, label, col)
        bb.leads(d, (x - 12, 464), (x - 16, 476), 2)
        bb.leads(d, (x + 12, 464), (x + 16, 476), 2)


PRODUCT = "OilSlickz"
TABS = ["PEDAL", "BENT"]
ACTIVE = 1
DEMO = {"Xtal": (0.30, "30 %"), "Address": (0.0, "Off"), "Runaway": (0.20, "20 %"), "Backwards": (0.45, "45 %"),
        "Splice": (0.25, "25 %"), "Drift": (0.0, "Off"), "Word": (1, ""), "Bend": (1, "")}

SPEC = dict(
    mask="tar",
    title="OILSLICKZ",
    rev="REV GC-77",
    mascot=("oildrop", 452, 392, 0.9),
    seed=77,
    top=[
        dict(kind="knob", param="Xtal", name="Xtal", pad_dx=LPAD, to=(XTAL[0] + 50, XTAL[1] + 12),
             path=bb.route_hv(lpad(0), (XTAL[0] + 50, XTAL[1] + 12))),
        dict(kind="knob", param="Address", name="Address", pad_dx=LPAD, to=(RAM[0] - 54, RAM[1] + 24),
             path=[lpad(1), (380, lpad(1)[1]), (380, 156), (RAM[0] - 54, 156), (RAM[0] - 54, RAM[1] + 24)]),
        dict(kind="knob", param="Runaway", name="Runaway", pad_dx=LPAD, to=(OUTP[0] - 8, OUTP[1] - 12),
             path=bb.route_hv(lpad(2), (OUTP[0] - 8, OUTP[1] - 12))),
        dict(kind="knob", param="Backwards", name="Backwards", pad_dx=LPAD, to=(CNT[0] - 64, CNT[1] + 12),
             path=[lpad(3), (360, lpad(3)[1]), (360, 290), (CNT[0] - 64, 290), (CNT[0] - 64, CNT[1] + 12)]),
    ],
    bottom=[
        dict(kind="knob", param="Splice", name="Splice", pad_dx=RPAD, to=(WIN[0] + 50, WIN[1] + 10),
             path=[rpad(0), (908, rpad(0)[1]), (908, WIN[1] + 10), (WIN[0] + 50, WIN[1] + 10)]),
        dict(kind="knob", param="Drift", name="Drift", pad_dx=RPAD, to=(VREG[0] + 46, VREG[1] + 18),
             path=[rpad(1), (920, rpad(1)[1]), (920, 296), (470, 296), (470, VREG[1] + 18), (VREG[0] + 58, VREG[1] + 18)]),
        dict(kind="seg", param="Word", name="Word", options=["Stock", "12-bit", "8-bit"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(DSP[0] + 72, DSP[1]), (RAM[0] - 62, RAM[1])],                                   # DSP <-> RAM
        [(DSP[0] + 72, DSP[1] + 14), (620, DSP[1] + 14), (620, XTAL[1] - 10), (XTAL[0] - 30, XTAL[1] - 10)],   # clock
        [(MCU[0] + 50, MCU[1]), (480, MCU[1]), (480, DSP[1] + 10), (DSP[0] - 72, DSP[1] + 10)],   # pots -> DSP
        [(CNT[0] + 50, CNT[1] - 6), (690, CNT[1] - 6), (690, 140), (RAM[0] - 40, 140), (RAM[0] - 40, RAM[1] + 22)],  # address
        [(WIN[0] - 50, WIN[1]), (730, WIN[1]), (730, DSP[1] + 26), (DSP[0] + 72, DSP[1] + 26)],   # window -> DSP
        [(CODEC[0] - 50, CODEC[1]), (650, CODEC[1]), (650, CNT[1] + 20), (CNT[0] + 50, CNT[1] + 20)],   # codec
        [(VREG[0] + 16, VREG[1]), (VREG[0] + 30, VREG[1]), (VREG[0] + 30, MCU[1] + 22), (MCU[0] - 50, MCU[1] + 22)],
    ],
    parts=parts,
    tape=[(800, 460, 226, 46, 0.8, 77)],
    on_tape=on_tape,
    wires=[
        ((OUTP[0] + 8, OUTP[1] - 4), (470, 420), (470, 160), (DSP[0] - 40, DSP[1] + 26), (226, 60, 60)),       # RUNAWAY
        ((CNT[0] - 64, CNT[1] + 6), (520, 320), (600, 330), (CNT[0] + 20, CNT[1] + 22), (240, 200, 40)),       # BACKWARDS
        ((XTAL[0] + 62, XTAL[1] - 8), (720, 160), (700, 150), (XTAL[0] + 20, XTAL[1] - 8), (236, 236, 236)),   # XTAL
    ],
    leads=[],
    glue=[(XTAL[0] + 62, XTAL[1] + 4, 30, 24)],
    kapton=[(RAM[0], RAM[1] + 34, 60, 14, 5, 21)],
    notes=[
        (712, 30, "address lines stuck", 19, -2),
        (752, 146, "clock pulled down", 19, 3),
        (700, 258, "fade cut short", 19, -3),
        (340, 390, "loop past unity", 19, -3),
        (606, 298, "counts backwards", 19, -3),
        (474, 352, "finger on the rail", 19, 3),
        (728, 492, "data lines cut", 19, -3, bb.PAINT_RED),
        (856, 560, "flip it", 20, -5),
    ],
    arrows=[[(904, 572), (926, 562), (950, 552)]],
    skulls=[(930, 120, 10)],
    stars=[(372, 46), (944, 446)],
    tag=(860, 368),
    legend=(338, 568),
)
