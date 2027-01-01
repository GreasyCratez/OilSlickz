"""Optional art bake: blender -b -P tools/render_pedal.py [-- --draft] [-- --desk] [-- --dry]
(Blender 5.x), after python tools/face_paint.py and python tools/desk_wood.py.

The normal MPC build uses this script's checked-in results in tools/chassis/: pedal.png (the plate, 1280 x 628, RGBA
on a transparent film with the pedal's shadow), desk.png (--desk: the butcher-block desk alone under the same lights)
and anchors.json (where every live control sits on the screen). All geometry, materials and lighting are original.
Positions are in inches (face_geom.py). Same route as Junkz 0.2.0 and Howlz 0.2.0 (handbook references/pedal-3d-process.md).
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import face_geom as G  # noqa: E402

DRAFT = "--draft" in sys.argv
DESK = "--desk" in sys.argv          # the desk alone (desk.png)
DRY = "--dry" in sys.argv            # print the framing, render nothing
OUT = TOOLS / "chassis"
OUT.mkdir(exist_ok=True)
SW, SH = 1280, 628
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 24 if DRAFT else 220
scene.cycles.use_denoising = True
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        if any(dev.type == backend for dev in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type == backend
            scene.cycles.device = "GPU"
            break
    except (TypeError, RuntimeError):
        continue
scene.render.resolution_x, scene.render.resolution_y = SW, SH
scene.render.resolution_percentage = 100
scene.render.film_transparent = not DESK
scene.render.image_settings.color_mode = "RGB" if DESK else "RGBA"
scene.world = bpy.data.worlds.new("Dim studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.18, 0.19, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.30
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"


def material(name, color, metal=0.0, rough=0.4, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.06
    return m


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


PINK = srgb((232, 90, 152))
chrome = material("Chrome", (0.86, 0.85, 0.84), 1.0, 0.09)
nickel = material("Satin nickel", (0.62, 0.61, 0.60), 1.0, 0.28)
nickel_bright = material("Bright nickel", (0.78, 0.77, 0.76), 1.0, 0.20)
white = material("White knob", srgb((240, 239, 242)), 0.0, 0.20, 0.6)
black = material("Black bezel", (0.010, 0.010, 0.011), 0.0, 0.30, 0.2)
rubber = material("Black rubber", (0.014, 0.014, 0.015), 0.0, 0.40, 0.25)
lens = material("LED lens", srgb((120, 130, 118)), 0.0, 0.10, 0.9)

# the enamel: the painted face on the top, plain pink everywhere else, one clear coat over both
enamel = material("Pink enamel", PINK, 0.0, 0.30, 0.85)
nt = enamel.node_tree
bsdf = nt.nodes["Principled BSDF"]
tc = nt.nodes.new("ShaderNodeTexCoord")
mp = nt.nodes.new("ShaderNodeMapping")
mp.inputs["Location"].default_value = (0.5, 0.5, 0)
mp.inputs["Scale"].default_value = (1.0 / G.PED_W, 1.0 / G.PED_L, 1)
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(str(OUT / "face.png"))
tex.extension = "EXTEND"
tex.interpolation = "Cubic"
geo = nt.nodes.new("ShaderNodeNewGeometry")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
rng_ = nt.nodes.new("ShaderNodeMapRange")
rng_.inputs["From Min"].default_value = 0.55
rng_.inputs["From Max"].default_value = 0.90
mixn = nt.nodes.new("ShaderNodeMix")
mixn.data_type = "RGBA"
mixn.inputs["A"].default_value = (*PINK, 1)
nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
nt.links.new(sep.outputs["Z"], rng_.inputs["Value"])
nt.links.new(rng_.outputs["Result"], mixn.inputs["Factor"])
nt.links.new(tex.outputs["Color"], mixn.inputs["B"])
nt.links.new(mixn.outputs["Result"], bsdf.inputs["Base Color"])


def finish(obj, name, mat, bevel=0.0, segments=4):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Rolled edge", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        normal = obj.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    return obj


def box(name, loc, dims, mat, bevel=0.035, segments=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, mat, bevel, segments)


def cyl(name, loc, r, h, mat, rot=(0, 0, 0), bevel=0.012, n=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    for f in o.data.polygons:
        f.use_smooth = len(f.vertices) == 4
    return finish(o, name, mat, bevel)


def knob(name, x, y, z0, R, h, lobes=12, seg=240):
    """The pedal's knob: a smooth skirt that flares, a scalloped upper body, a softly domed top (glossy white)."""
    rings = [(0.00, 0.900, 0.0), (0.03, 0.935, 0.0), (0.18, 0.950, 0.0), (0.24, 0.930, 0.0), (0.30, 0.985, 0.6), (0.38, 1.000, 1.0),
             (0.80, 0.985, 1.0), (0.92, 0.960, 1.0), (0.97, 0.915, 0.9), (0.995, 0.840, 0.6), (1.012, 0.700, 0.25), (1.024, 0.450, 0.0),
             (1.030, 0.200, 0.0)]
    bm = bmesh.new()
    loops = []
    for zf, rf, fl in rings:
        loop = []
        for i in range(seg):
            a = i * math.tau / seg
            flute = 1.0 - 0.085 * fl * (0.5 - 0.5 * math.cos(lobes * a)) ** 0.8
            r = R * rf * flute
            loop.append(bm.verts.new((r * math.cos(a), r * math.sin(a), zf * h)))
        loops.append(loop)
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    top = bm.verts.new((0, 0, 1.032 * h))
    for i in range(seg):
        bm.faces.new((loops[-1][i], loops[-1][(i + 1) % seg], top))
    bm.faces.new(list(reversed(loops[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    o = bpy.data.objects.new(name, me)
    o.location = (x, y, z0)
    scene.collection.objects.link(o)
    me.materials.append(white)
    return o


H = G.PED_H
# the desk: an oiled butcher-block top (tools/desk_wood.py draws the colour and the relief, 192 px per inch).
# Under the pedal it is the shadow catcher, so the plate carries the pedal's real shadow and the wood's warm bounce;
# with --desk it is rendered by itself, as the page background.
TABLE_W, TABLE_H, TABLE_CX = 18.0, 10.0, 3.6
wood = bpy.data.materials.new("Butcher block")
wood.use_nodes = True
wn = wood.node_tree
wb = wn.nodes["Principled BSDF"]
wtc = wn.nodes.new("ShaderNodeTexCoord")
wmp = wn.nodes.new("ShaderNodeMapping")
wmp.inputs["Location"].default_value = (0.5 - TABLE_CX / TABLE_W, 0.5, 0)
wmp.inputs["Scale"].default_value = (1.0 / TABLE_W, 1.0 / TABLE_H, 1)
wcol = wn.nodes.new("ShaderNodeTexImage")
wcol.image = bpy.data.images.load(str(OUT / "desk_albedo.png"))
wcol.interpolation = "Cubic"
whgt = wn.nodes.new("ShaderNodeTexImage")
whgt.image = bpy.data.images.load(str(OUT / "desk_height.png"))
whgt.image.colorspace_settings.name = "Non-Color"
wbump = wn.nodes.new("ShaderNodeBump")
wbump.inputs["Strength"].default_value = 0.22
wbump.inputs["Distance"].default_value = 0.012
wrough = wn.nodes.new("ShaderNodeMapRange")       # pores and seams stay matt, the sanded wood takes the oil
wrough.inputs["To Min"].default_value = 0.68
wrough.inputs["To Max"].default_value = 0.50
wn.links.new(wtc.outputs["Object"], wmp.inputs["Vector"])
wn.links.new(wmp.outputs["Vector"], wcol.inputs["Vector"])
wn.links.new(wmp.outputs["Vector"], whgt.inputs["Vector"])
wn.links.new(wcol.outputs["Color"], wb.inputs["Base Color"])
wn.links.new(whgt.outputs["Color"], wbump.inputs["Height"])
wn.links.new(wbump.outputs["Normal"], wb.inputs["Normal"])
wn.links.new(whgt.outputs["Color"], wrough.inputs["Value"])
wn.links.new(wrough.outputs["Result"], wb.inputs["Roughness"])
wb.inputs["Coat Weight"].default_value = 0.10
wb.inputs["Coat Roughness"].default_value = 0.34

bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
catcher = bpy.context.object
catcher.name = "Desk"
catcher.data.materials.append(wood)
catcher.is_shadow_catcher = not DESK
box("Die-cast box", (0, 0, H / 2), (G.PED_W, G.PED_L, H), enamel, 0.125, 12)
box("Base plate", (0, 0, 0.012), (G.PED_W - 0.03, G.PED_L - 0.03, 0.05), rubber, 0.01)

anchors = {}
KR = G.KNOB_R * G.UNIT
KH = 0.38
for name, (u, v) in G.KNOBS.items():
    x, y = G.model_xy(u, v)
    cyl("Pot nut", (x, y, H + 0.012), KR * 0.80, 0.024, nickel, bevel=0.004, n=6)
    knob("Knob " + name, x, y, H + 0.03, KR, KH)
    top = H + 0.03 + 1.032 * KH
    anchors[name] = dict(c=(x, y, top), ex=(x + KR, y, top), ey=(x, y + KR, top), ez=(x, y, top - KR))

# footswitches: washer, hex nut, threaded bushing, a black rubber cap
FSW = {}
for name, (u, v) in G.FS.items():
    fx, fy = G.model_xy(u, v)
    FSW[name] = (fx, fy)
    cyl("Switch washer", (fx, fy, H + 0.010), 0.34, 0.020, nickel, bevel=0.004)
    o = cyl("Switch nut", (fx, fy, H + 0.060), 0.31, 0.080, nickel_bright, bevel=0.014, n=6)
    o.rotation_euler = (0, 0, math.radians(14))
    cyl("Switch bushing", (fx, fy, H + 0.15), 0.235, 0.12, nickel_bright, bevel=0.012)
    cyl("Switch cap", (fx, fy, H + 0.30), 0.185, 0.22, rubber, bevel=0.050)
    cyl("Switch rim", (fx, fy, H + 0.215), 0.205, 0.03, nickel, bevel=0.008)

# the two LED windows: a black bezel and a dim lens
LEDP = {}
for name, (u, v) in G.LEDS.items():
    lx, ly = G.model_xy(u, v)
    LEDP[name] = (lx, ly)
    cyl("LED bezel", (lx, ly, H + 0.018), G.LED_R * G.UNIT, 0.040, black, bevel=0.012, n=64)
    cyl("LED lens", (lx, ly, H + 0.040), 0.055, 0.016, lens, bevel=0.006, n=40)

# jacks: two on the top edge (input, output), one on the left wall (EXP)
for u in G.JACK_TOP:
    jx = G.model_xy(u, 0)[0]
    py = G.PED_L / 2
    rot = (math.pi / 2, 0, 0)
    cyl("Jack washer", (jx, py + 0.008, 0.78), 0.215, 0.016, rubber, rot, bevel=0.004)
    cyl("Jack nut", (jx, py + 0.040, 0.78), 0.195, 0.050, nickel, rot, bevel=0.012, n=6)
    cyl("Jack sleeve", (jx, py + 0.095, 0.78), 0.140, 0.065, nickel, rot, bevel=0.012)
    cyl("Jack bore", (jx, py + 0.130, 0.78), 0.090, 0.004, rubber, rot, bevel=0)
ey_ = G.model_xy(0, G.JACK_EXP_V)[1]
px_ = -G.PED_W / 2
rot = (0, math.pi / 2, 0)
cyl("EXP washer", (px_ - 0.008, ey_, 0.78), 0.215, 0.016, rubber, rot, bevel=0.004)
cyl("EXP nut", (px_ - 0.040, ey_, 0.78), 0.195, 0.050, nickel, rot, bevel=0.012, n=6)
cyl("EXP sleeve", (px_ - 0.095, ey_, 0.78), 0.140, 0.065, nickel, rot, bevel=0.012)
cyl("EXP bore", (px_ - 0.130, ey_, 0.78), 0.090, 0.004, rubber, rot, bevel=0)


def area(name, loc, power, color, size, height, aim=(0, 0, 1.0)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = (Vector(aim) - ob.location).to_track_quat("-Z", "Y").to_euler()
    ob.data.energy = power
    ob.data.color = color
    ob.data.shape = "RECTANGLE"
    ob.data.size = size
    ob.data.size_y = height


area("Key softbox", (-6.5, 2.5, 10), 1250, (1.0, 0.96, 0.92), 7, 5)
area("Front fill", (1.5, -9, 6), 380, (1.0, 0.97, 0.95), 8, 3)
area("Right edge", (8, 1, 5), 480, (0.82, 0.90, 1.0), 4, 6)
area("Back strip", (0, 9, 6), 420, (1.0, 0.88, 0.80), 9, 1.2)

# camera: in front of and above the pedal, a normal lens, the pedal framed on the left of the screen
TILT = math.radians(14)
DIST = 23.15                          # the pedal at 95 %, wood round it (0.2.1)
target = Vector((0, -0.02, H * 0.60))
bpy.ops.object.camera_add(location=target + Vector((0, -math.sin(TILT) * DIST, math.cos(TILT) * DIST)))
cam = bpy.context.object
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "PERSP"
cam.data.lens = 70
cam.data.shift_x = 0.312
cam.data.shift_y = 0.0
scene.camera = cam
bpy.context.view_layer.update()


def pixel(pos):
    v = world_to_camera_view(scene, cam, Vector(pos))
    return [round(SW * v.x, 2), round(SH * (1 - v.y), 2)]


layout = {"knobs": {k: {n: pixel(p) for n, p in d.items()} for k, d in anchors.items()}}
layout["leds"] = {}
for name, (lx, ly) in LEDP.items():
    layout["leds"][name] = dict(c=pixel((lx, ly, H + 0.045)), ex=pixel((lx + G.LED_R * G.UNIT, ly, H + 0.045)),
                                ey=pixel((lx, ly + G.LED_R * G.UNIT, H + 0.045)))
layout["footswitches"] = {}
for name, (fx, fy) in FSW.items():
    layout["footswitches"][name] = dict(c=pixel((fx, fy, H + 0.28)), top=pixel((fx, fy + 0.34, H + 0.42)), bottom=pixel((fx, fy - 0.36, H)),
                                        left=pixel((fx - 0.36, fy, H + 0.1)), right=pixel((fx + 0.36, fy, H + 0.1)))
corners = [pixel((sx * G.PED_W / 2, sy * G.PED_L / 2, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (0, H)]
layout["box"] = [min(c[0] for c in corners), min(c[1] for c in corners), max(c[0] for c in corners), max(c[1] for c in corners)]
print("BOX", layout["box"])
if DRY:
    sys.exit(0)
if DESK:
    for ob in scene.objects:
        if ob.type == "MESH" and ob is not catcher:
            ob.hide_render = True
    scene.render.filepath = str(OUT / ("desk_draft.png" if DRAFT else "desk.png"))
    bpy.ops.render.render(write_still=True)
    sys.exit(0)
(OUT / "anchors.json").write_text(json.dumps(layout, indent=1) + "\n")
scene.render.filepath = str(OUT / ("pedal_draft.png" if DRAFT else "pedal.png"))
bpy.ops.render.render(write_still=True)
