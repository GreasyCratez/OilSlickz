"""Colorful face geometry, shared by the painter (face_paint.py) and the 3D bake (render_pedal.py). No dependencies.

Face units: 448 wide x 572 tall, origin top left. One unit is one pixel of the straight-on reference photo
(briefs/Colorful-ref, never shipped), measured from the box's top left corner.
Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 448, 572
PED_W = 3.70                         # inches across
PED_L = PED_W * FH / FW              # 4.72 long
PED_H = 1.45                         # box height
UNIT = PED_W / FW                    # inches per face unit

KNOBS = {"Primary": (80, 97), "Pitch": (224, 96), "Secondary": (368, 97),
         "Magic": (80, 237), "Tone": (224, 237), "Tracking": (368, 237)}
KNOB_R = 33                          # face units (the cap's widest radius)
LEDS = {"Magic": (74, 422), "Activate": (374, 422)}
LED_R = 17                           # the bezel
FS = {"Magic": (74, 500), "Activate": (374, 500)}
RAINBOW = (224, 378)                 # the centre of the arcs
JACK_TOP = (96, 352)                 # the two top jacks, face units from the left
JACK_EXP_V = 313                     # the EXP jack on the left wall, face units from the top


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT
