"""Builds the portfolio house for a first-person walk, exports it and renders previews.

Usage: blender --background --python blender/house.py [-- view ...]
Views: hall living unit bathroom kitchen bedroom drawer (default: all)
Every object is parented to an empty named room_<name>. The bedroom door hangs
from the empty door_bedroom, placed on its hinge, so the web app can open it.
The nightstand drawer hangs from drawer_notes: move it 0.31 m out to open it.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent.parent
RENDERS = ROOT / "blender" / "renders"
GLB = ROOT / "blender" / "build" / "house.glb"  # compressed into public/models by blender/model.sh

T = 0.12  # wall thickness

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


# ---------- helpers ----------
def material(name, hex_color, rough=0.6, metal=0.0, emit=0.0):
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    color = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb] + [1]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = color
        b.inputs["Emission Strength"].default_value = emit
    return m


M = {
    "wall": material("wall", "EFE6DA", 0.9),
    "base": material("base", "3B3A4A", 0.8),
    "wood": material("wood", "B98256", 0.55),
    "wood2": material("wood2", "AB754B", 0.55),
    "dark": material("dark", "5A3D2E", 0.5),
    "white": material("white", "F7F5F1", 0.35),
    "tile_a": material("tile_a", "DCE9E8", 0.25),
    "tile_b": material("tile_b", "8FBDBB", 0.25),
    "slate_a": material("slate_a", "E8DFD0", 0.35),
    "slate_b": material("slate_b", "CDBFA9", 0.35),
    "teal": material("teal", "2F6F73", 0.8),
    "teal2": material("teal2", "3C858A", 0.8),
    "mustard": material("mustard", "E0A23B", 0.8),
    "coral": material("coral", "DE6E55", 0.8),
    "rug": material("rug", "F0D9BE", 1.0),
    "navy": material("navy", "34406B", 0.8),
    "sage": material("sage", "7E9C7F", 0.6),
    "leaf": material("leaf", "4C8455", 0.7),
    "metal": material("metal", "C9CCD1", 0.25, 1.0),
    "black": material("black", "15161C", 0.3),
    "screen": material("screen", "5CC8E8", 0.3, 0, 1.5),
    "sky": material("sky", "BFE3F5", 0.3, 0, 1.2),
    "lamp": material("lamp", "FFD9A0", 0.5, 0, 5),
    "water": material("water", "8AD0E0", 0.08),
    "mirror": material("mirror", "DDE8EC", 0.04, 1.0),
    "terracotta": material("terracotta", "C27A55", 0.8),
    "terracotta2": material("terracotta2", "B36C49", 0.8),
    "terrazzo_a": material("terrazzo_a", "E6DCCB", 0.35),
    "terrazzo_b": material("terrazzo_b", "D8CAB4", 0.35),
    "cream": material("cream", "F3E7CF", 0.7),
    "mint": material("mint", "A9D3C4", 0.25),
    "flower": material("flower", "D9486B", 0.7),
    "radio": material("radio", "A8432F", 0.4),
    "brass": material("brass", "C9A24B", 0.3, 1.0),
    "iron": material("iron", "2B2D33", 0.5),
    "glass": material("glass", "CFE8F0", 0.05),
    "paper": material("paper", "FFFFFF", 0.9),
    "sepia": material("sepia", "D9BF95", 0.6),
    "sepia_mid": material("sepia_mid", "8A6A48", 0.7),
    "sepia_dark": material("sepia_dark", "4A3422", 0.7),
    "silver": material("silver", "B4B8BE", 0.38),
    "standby": material("standby", "FF2A1A", 0.4, 0, 3),
    "silhouette": material("silhouette", "14141C", 0.55),
}

glass = next(n for n in M["glass"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
glass.inputs["Alpha"].default_value = 0.25

room = None


def begin(name, center):
    global room
    room = bpy.data.objects.new(f"room_{name}", None)
    room.location = (*center, 0)
    scene.collection.objects.link(room)
    bpy.context.view_layer.update()


def finish(o, name, mat, bevel=0.0, smooth=False):
    o.name = f"{room.name[5:]}_{name}"
    if mat:
        o.data.materials.append(M[mat])
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments = bevel, 3
        mod.limit_method = "ANGLE"
    if smooth:
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    o.parent = room
    o.matrix_parent_inverse = room.matrix_world.inverted()
    return o


def logo(name, key, x, y, z, radius, size, turn=0.0, steps=16):
    """Paints blender/logos/<key>.png on the +y side of a jar, following its curve.
    turn (radians, towards +x) aims it at whoever is looking."""
    m = bpy.data.materials.new(f"logo_{key}")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.4
    tex = m.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(ROOT / "blender" / "logos" / f"{key}.png"))
    m.node_tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    m.node_tree.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    M[f"logo_{key}"] = m
    verts, faces, uvs = [], [], []
    for i in range(steps + 1):
        u = i / steps
        a = turn + (0.5 - u) * size / radius                   # seen from +y, left is +x
        for v in (0, 1):
            verts.append((radius * math.sin(a), radius * math.cos(a), (v - 0.5) * size))
            uvs.append((u, v))
    for i in range(steps):
        k = i * 2
        faces.append((k, k + 2, k + 3, k + 1))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    layer = mesh.uv_layers.new()
    for loop in mesh.loops:
        layer.data[loop.index].uv = uvs[loop.vertex_index]
    o = bpy.data.objects.new(name, mesh)
    o.location = (x, y, z)
    scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    return finish(o, name, f"logo_{key}", smooth=True)


def sheet(name, key, x, y, z, tilt=0.0, turn=0.0, width=0.21):
    """A loose A4 page showing blender/notes/<key>.png. x, y, z is its bottom edge;
    tilt raises the top edge, turn spins it on the table (degrees)."""
    m = bpy.data.materials.new(f"note_{key}")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.9
    tex = m.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(ROOT / "blender" / "notes" / f"{key}.png"))
    m.node_tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    M[f"note_{key}"] = m
    height, steps = width * 594 / 420, 8
    verts, faces, uvs = [], [], []
    for i in range(steps + 1):
        v = i / steps
        for u in (0, 1):                                # slightly curled, like real paper
            verts.append(((u - 0.5) * width, v * height, 0.012 * (2 * v - 1) ** 2))
            uvs.append((u, v))
    for i in range(steps):
        k = i * 2
        faces.append((k, k + 1, k + 3, k + 2))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    layer = mesh.uv_layers.new()
    for loop in mesh.loops:
        layer.data[loop.index].uv = uvs[loop.vertex_index]
    o = bpy.data.objects.new(name, mesh)
    o.location = (x, y, z)
    o.rotation_euler = (math.radians(tilt), 0, math.radians(turn))
    scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    return finish(o, name, f"note_{key}", smooth=True)


def box(name, x, y, z, sx, sy, sz, mat, bevel=0.02, rot=0.0):
    """x, y are the centre; z is the underside."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.data.transform(Matrix.Diagonal((sx, sy, sz, 1)))
    o.location, o.rotation_euler.z = (x, y, z + sz / 2), rot
    return finish(o, name, mat, min(bevel, min(sx, sy, sz) * 0.45))


def cyl(name, x, y, z, r, h, mat, r2=None, bevel=0.01):
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=r, radius2=r if r2 is None else r2,
                                    depth=h, location=(x, y, z + h / 2))
    return finish(bpy.context.object, name, mat, bevel)


def ball(name, x, y, z, r, mat, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=r, location=(x, y, z))
    o = bpy.context.object
    o.data.transform(Matrix.Diagonal((*scale, 1)))
    return finish(o, name, mat, smooth=True)


def floor(x0, x1, y0, y1, step_x, step_y, mats, checker):
    """Single mesh with two materials: planks or checkerboard tiles."""
    verts, faces, ids = [], [], []
    nx, ny = math.ceil((x1 - x0) / step_x - 1e-6), math.ceil((y1 - y0) / step_y - 1e-6)
    for i in range(nx):
        for j in range(ny):
            a, c = x0 + i * step_x, y0 + j * step_y
            b, d = min(a + step_x, x1), min(c + step_y, y1)
            n = len(verts)
            verts += [(a, c, 0), (b, c, 0), (b, d, 0), (a, d, 0)]
            faces.append((n, n + 1, n + 2, n + 3))
            ids.append((i + j) % 2 if checker else (i * 7 + j * 3) % 5 % 2)
    me = bpy.data.meshes.new("floor")
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(M[m])
    me.polygons.foreach_set("material_index", ids)
    o = bpy.data.objects.new("floor", me)
    scene.collection.objects.link(o)
    finish(o, "floor", None)


def plant(x, y, s=1.0):
    cyl("pot", x, y, 0, 0.15 * s, 0.32 * s, "coral", 0.2 * s)
    for i in range(7):
        a = i * 2.4
        ball("leaf", x + 0.15 * s * math.cos(a), y + 0.15 * s * math.sin(a),
             (0.5 + 0.09 * i) * s, 0.2 * s, "leaf", (0.8, 0.8, 1.1))


def label(name, text, x, y, z, size, mat):
    """Flat text facing +y, converted to a mesh so it survives the export."""
    curve = bpy.data.curves.new(name, "FONT")
    curve.body, curve.size, curve.extrude = text, size, 0.001
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    curve.resolution_u = 3
    tmp = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    mesh.materials.clear()
    o = bpy.data.objects.new(name, mesh)
    o.location, o.rotation_euler = (x, y, z), (math.radians(90), 0, math.pi)
    scene.collection.objects.link(o)
    return finish(o, name, mat)


def light(name, kind, loc, energy, color, size, target=None):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = energy, color
    if kind == "AREA":
        d.size = size
    elif kind == "SUN":
        d.angle = size
    else:
        d.shadow_soft_size = size
    o = bpy.data.objects.new(name, d)
    o.location = loc
    if target:
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(o)


# ---------- layout ----------
# Seen from the front door (walking towards +y):
#   living room on the left (-x), its balcony on the far facade (x = -6)
#   TV wall unit on the living room's left wall (y = -2), with the bathroom door
#   bedroom behind the opposite wall (y = 2), balcony on the same facade
#   kitchen across the hall, slightly further in, leading to the patio (+x)
H, DOOR = 2.5, 2.0


def wall_x(y, x0, x1, h, z=0.0):
    box("wall", (x0 + x1) / 2, y, z, x1 - x0, T, h, "wall", 0.01)


def wall_y(x, y0, y1, h, z=0.0):
    box("wall", x, (y0 + y1) / 2, z, T, y1 - y0, h, "wall", 0.01)


def slab(x0, x1, y0, y1):
    box("slab", (x0 + x1) / 2, (y0 + y1) / 2, -0.31, x1 - x0, y1 - y0, 0.3, "base", 0)


def balcony(yc, x=-6.0, width=2.4, depth=1.1, door=1.5):
    """Balcony slab, railing and open French doors in the facade."""
    slab(x - depth, x, yc - width / 2, yc + width / 2)
    box("balcony_floor", x - depth / 2, yc, -0.01, depth, width, 0.012, "terracotta", 0)
    bars = []
    n = 15
    for i in range(n):
        bars.append((x - depth + 0.05, yc - width / 2 + 0.05 + i * (width - 0.1) / (n - 1)))
    for i in range(1, 7):
        for s in (-1, 1):
            bars.append((x - depth + 0.05 + i * (depth - 0.1) / 7, yc + s * (width / 2 - 0.05)))
    for bx, by in bars:
        box("railing_bar", bx, by, 0, 0.022, 0.022, 0.92, "iron", 0)
    box("railing_top", x - depth + 0.05, yc, 0.92, 0.05, width, 0.04, "iron")
    for s in (-1, 1):
        box("railing_top", x - depth / 2, yc + s * (width / 2 - 0.05), 0.92, depth, 0.05, 0.04, "iron")
        # leaf swung open against the inside of the facade
        y = yc + s * (door / 2 + 0.36)
        for dy in (-0.32, 0.32):
            box("balcony_door", x + 0.11, y + dy, 0.02, 0.05, 0.07, 1.96, "white", 0.01)
        for z in (0.02, 0.7, 1.9):
            box("balcony_door", x + 0.11, y, z, 0.05, 0.6, 0.08, "white", 0.01)
        box("balcony_glass", x + 0.11, y, 0.1, 0.015, 0.58, 1.8, "glass", 0)
        cyl("balcony_pot", x - depth + 0.25, yc + s * 0.85, 0, 0.11, 0.2, "coral", 0.14)
        for i in range(5):
            ball("balcony_flower", x - depth + 0.25 + 0.09 * math.cos(i * 1.3),
                 yc + s * 0.85 + 0.09 * math.sin(i * 1.3), 0.3 + 0.03 * (i % 2), 0.08,
                 "leaf" if i % 2 else "flower")


def doorway(axis, at, c, width=0.9, frame="dark"):
    """Lintel and casing for an opening centred on c in a wall at x or y = at."""
    along = wall_x if axis == "x" else wall_y
    along(at, c - width / 2, c + width / 2, H - DOOR, DOOR)
    if not frame:
        return
    for s in (-1, 1):
        u = c + s * (width / 2 - 0.03)
        x, y, sx, sy = (u, at, 0.07, 0.18) if axis == "x" else (at, u, 0.18, 0.07)
        box("door_casing", x, y, 0, sx, sy, DOOR, frame, 0.01)
    x, y, sx, sy = (c, at, width, 0.2) if axis == "x" else (at, c, 0.2, width)
    box("door_casing", x, y, DOOR - 0.06, sx, sy, 0.07, frame, 0.01)


def ceiling(x0, x1, y0, y1, lamp):
    box("ceiling", (x0 + x1) / 2, (y0 + y1) / 2, H, x1 - x0, y1 - y0, 0.1, "white", 0)
    cyl("pendant_cable", *lamp, H - 0.3, 0.008, 0.3, "iron", bevel=0)
    cyl("pendant", *lamp, H - 0.48, 0.19, 0.2, "lamp", 0.08)


# ---------- shell ----------
begin("shell", (0, 0))
slab(-6.1, -1, -2, 2)
slab(-6.1, -1, 2, 5.7)
slab(-4.5, -1, -5, -2)
slab(-1, 0.6, -2.1, 2.1)
slab(0.6, 5.8, -1.7, 2.1)
for y0, y1 in ((-2.06, -0.75), (0.75, 3.05), (4.55, 5.66)):   # facade
    wall_y(-6.06, y0, y1, H)
for yc in (0, 3.8):
    wall_y(-6.06, yc - 0.75, yc + 0.75, H - DOOR, DOOR)
wall_x(-2, -6, -2.05, H)                       # TV wall and bathroom door
wall_x(-2, -1.2, -0.65, H)
doorway("x", -2, -1.625, 0.85)
wall_y(-1, -1.94, -1.25, H)                    # hall to living room
wall_y(-1, -0.3, 5.54, H)
doorway("y", -1, -0.775, 0.95)
wall_x(2, -6, -5.75, H)                        # living room to bedroom
wall_x(2, -4.85, -1.06, H)
wall_x(2, -0.94, 4.06, H)
doorway("x", 2, -5.3, 0.9, None)
wall_x(5.6, -6, -0.94, H)                      # bedroom
wall_x(-4.95, -4.5, -0.94, H)                  # bathroom
wall_y(-4.45, -4.89, -2.06, H)
wall_y(-1, -4.89, -2.06, H)
wall_x(-2, 0.25, 0.66, H)                      # front door
wall_x(-2, -0.65, 0.25, H - DOOR, DOOR)
wall_y(0.6, -1.94, 0.4, H)                     # hall to kitchen
wall_y(0.6, 1.25, 1.94, H)
doorway("y", 0.6, 0.825, 0.85)
wall_x(-1.65, 0.66, 4.06, H)                   # kitchen
wall_y(4, -1.59, -0.25, H)
wall_y(4, 0.65, 1.94, H)
doorway("y", 4, 0.2, 0.9, "white")
wall_x(-1.65, 4.06, 5.8, 1.7)                  # patio
wall_x(2, 4.06, 5.8, 1.7)
wall_y(5.8, -1.71, 2.06, 1.7)
ceiling(-6.1, -0.94, -2.06, 2, (-3, -0.1))
ceiling(-6.1, -0.94, 2, 5.66, (-3.5, 3.4))
ceiling(-4.5, -0.94, -5, -2.06, (-2.6, -3.5))
ceiling(-0.94, 0.6, -2.06, 2.06, (-0.2, 0.2))
ceiling(0.6, 4.06, -1.7, 2.06, (2.4, 0.2))

# ---------- hall ----------
begin("hall", (-0.2, 0))
floor(-1, 0.6, -2, 2, 0.4, 0.4, ("slate_a", "terracotta"), True)
box("front_door", -0.2, -2.02, 0.01, 0.88, 0.06, 1.98, "dark", 0.01)
for z in (0.2, 1.1):
    for x in (-0.41, 0.01):
        box("front_door_panel", x, -1.985, z, 0.3, 0.02, 0.7, "wood2", 0.01)
ball("door_knob", 0.14, -1.95, 1.0, 0.035, "brass")
box("console", -0.2, 1.78, 0.74, 0.95, 0.28, 0.05, "wood", 0.012)
for x in (-0.6, 0.2):
    box("console_leg", x, 1.78, 0, 0.05, 0.24, 0.74, "dark", 0.01)
box("hall_picture_frame", -0.2, 1.925, 1.15, 0.72, 0.03, 0.72, "dark", 0.01)
box("hall_picture", -0.2, 1.905, 1.2, 0.62, 0.02, 0.62, "teal", 0)
cyl("hall_picture_sun", -0.2, 0, 0, 0.17, 0.02, "mustard", bevel=0)
o = bpy.context.object
o.location, o.rotation_euler.x = (-0.2, 1.895, 1.55), math.radians(90)
cyl("key_bowl", -0.4, 1.78, 0.79, 0.06, 0.05, "coral", 0.1)
box("doormat", -0.2, -1.55, 0, 0.75, 0.45, 0.02, "sage", 0.008)

# ---------- living room ----------
begin("living", (-3.5, 0))
floor(-6, -1, -2, 2, 0.4, 0.4, ("terrazzo_a", "terrazzo_b"), True)
balcony(0)
box("rug", -3.0, -0.1, 0, 1.9, 1.5, 0.025, "coral")
box("rug_inner", -3.0, -0.1, 0.02, 1.6, 1.2, 0.012, "rug", 0.004)

# round table in front of the balcony
tx, ty = -4.7, -0.4
cyl("round_table_foot", tx, ty, 0, 0.26, 0.05, "dark")
cyl("round_table_leg", tx, ty, 0.04, 0.06, 0.66, "dark", bevel=0)
cyl("round_table_cloth", tx, ty, 0.5, 0.57, 0.22, "cream", 0.55)
cyl("round_table_top", tx, ty, 0.7, 0.56, 0.035, "cream", bevel=0.015)
cyl("vase", tx, ty, 0.735, 0.05, 0.16, "teal", 0.07)
for i in range(6):
    ball("vase_flower", tx + 0.08 * math.cos(i * 1.05), ty + 0.08 * math.sin(i * 1.05),
         0.97 + 0.03 * (i % 2), 0.05, "mustard" if i % 2 else "flower")
MY_CHAIR = (115, 0.95)     # angle around the table and distance; it faces the TV
for deg, dist in (MY_CHAIR, (270, 0.76)):     # the other one has its back to the TV
    a = math.radians(deg)
    cx, cy = tx + dist * math.cos(a), ty + dist * math.sin(a)
    box("chair_seat", cx, cy, 0.42, 0.38, 0.38, 0.05, "wood", 0.02, a)
    box("chair_back", cx + 0.17 * math.cos(a), cy + 0.17 * math.sin(a), 0.47, 0.04, 0.36, 0.42, "dark", 0.015, a)
    for sx in (-0.15, 0.15):
        for sy in (-0.15, 0.15):
            cyl("chair_leg", cx + sx * math.cos(a) - sy * math.sin(a),
                cy + sx * math.sin(a) + sy * math.cos(a), 0, 0.018, 0.42, "dark", bevel=0)
spare = bpy.data.objects.new("chair_spare", None)
spare.location = (tx, ty - 0.76, 0)
scene.collection.objects.link(spare)
spare.parent = room
spare.matrix_parent_inverse = room.matrix_world.inverted()
bpy.context.view_layer.update()
for o in [o for o in room.children if "_chair_" in o.name and o.location.y < ty]:
    o.parent = spare
    o.matrix_parent_inverse = spare.matrix_world.inverted()

# wall unit, as in the original house. Facing it, left section (+x): books,
# glass cabinet with cups, telephone, three drawers. Right section, opposite
# the table: brassware, TV with the family photo on top, cupboard.
ux0, umid, ux1, uy = -5.55, -3.85, -2.2, -1.72
BASE, NICHE, SHELF, TOP = 0.58, 1.07, 1.62, 2.16       # heights of the boards
uw, uc = ux1 - ux0, (ux0 + ux1) / 2
lw, lc = ux1 - umid, (umid + ux1) / 2                  # left section
rw, rc = umid - ux0, (ux0 + umid) / 2                  # right section
box("unit_back", uc, -1.925, 0, uw, 0.02, TOP, "dark", 0)
box("unit_plinth", uc, uy - 0.02, 0, uw - 0.04, 0.36, 0.07, "dark", 0)
box("unit_carcass", uc, uy, 0.06, uw, 0.4, BASE - 0.09, "wood2", 0.01)
box("unit_board", uc, uy, BASE - 0.03, uw, 0.44, 0.03, "wood2", 0.006)
box("unit_board", uc, uy, SHELF, uw, 0.4, 0.03, "wood2", 0.006)
box("unit_board", lc, uy, NICHE, lw, 0.4, 0.03, "wood2", 0.006)
box("unit_cornice", uc, uy, TOP, uw + 0.06, 0.46, 0.07, "wood2", 0.015)
for x in (ux0 + 0.02, ux1 - 0.02):
    box("unit_side", x, uy, 0.06, 0.04, 0.44, TOP - 0.06, "wood2", 0.008)
# the divider stops above the telephone: that space runs on to the TV
box("unit_side", umid, uy, NICHE, 0.04, 0.42, TOP - NICHE, "wood2", 0.008)

for i in range(3):                                      # drawers
    box("unit_drawer", lc, uy + 0.205, 0.085 + i * 0.156, lw - 0.07, 0.02, 0.143, "wood", 0.008)
    for s in (-1, 1):
        ball("unit_knob", lc + s * 0.45, uy + 0.23, 0.157 + i * 0.156, 0.018, "brass")
for s in (-1, 1):                                       # cupboard, same height
    box("unit_door", rc + s * (rw / 4 - 0.01), uy + 0.205, 0.085, rw / 2 - 0.045, 0.02, 0.455, "wood", 0.008)
    box("unit_door_panel", rc + s * (rw / 4 - 0.01), uy + 0.216, 0.145, rw / 2 - 0.19, 0.012, 0.335, "wood2", 0.006)
    ball("unit_knob", rc + s * 0.06, uy + 0.23, 0.32, 0.018, "brass")

colors = ("coral", "navy", "mustard", "teal", "cream", "sage", "dark")
x, k = umid + 0.05, 0                                   # books
while x < ux1 - 0.1:
    w = 0.03 + 0.011 * (k * 7 % 4)
    box("books", x + w / 2, uy + 0.03, SHELF + 0.03, w, 0.22, 0.29 + 0.032 * (k * 5 % 5), colors[k * 5 % 7], 0.004)
    x, k = x + w + 0.003, k + 1

for i in range(6):                                      # cups on their saucers
    x = umid + 0.17 + i * (lw - 0.34) / 5
    for z, m in ((NICHE + 0.03, "white"), (NICHE + 0.29, "cream")):
        cyl("saucer", x, uy, z, 0.045, 0.012, m, 0.075, 0.003)
        cyl("cup", x, uy, z + 0.012, 0.032, 0.07, m, 0.05, 0.004)
        cyl("cup_rim", x, uy, z + 0.082, 0.051, 0.006, "brass", bevel=0)
        box("cup_handle", x + 0.058, uy, z + 0.035, 0.026, 0.012, 0.03, m, 0.005)
box("glass_shelf", lc, uy - 0.02, NICHE + 0.275, lw - 0.06, 0.34, 0.012, "tile_a", 0.002)
for i in range(3):                                      # glazed doors
    w = (lw - 0.06) / 3
    x = umid + 0.03 + (i + 0.5) * w
    box("cabinet_glass", x, uy + 0.195, NICHE + 0.04, w - 0.02, 0.006, SHELF - NICHE - 0.05, "glass", 0)
    for s in (-1, 1):
        box("cabinet_frame", x + s * (w / 2 - 0.016), uy + 0.198, NICHE + 0.032, 0.028, 0.022, SHELF - NICHE - 0.034, "wood", 0.004)
    for z in (NICHE + 0.032, SHELF - 0.03):
        box("cabinet_frame", x, uy + 0.198, z, w - 0.01, 0.022, 0.028, "wood", 0.004)
    ball("unit_knob", x + (w / 2 - 0.016) * (1 if i == 0 else -1), uy + 0.22, NICHE + 0.27, 0.011, "brass")

px0, py0 = lc + 0.1, uy + 0.03                          # telephone
box("phone_base", px0, py0, BASE, 0.21, 0.23, 0.05, "cream", 0.018)
box("phone_keys_plate", px0 - 0.035, py0 + 0.02, BASE + 0.05, 0.1, 0.13, 0.006, "white", 0.003)
for i in range(3):
    for j in range(4):
        box("phone_key", px0 - 0.065 + i * 0.03, py0 - 0.025 + j * 0.03, BASE + 0.055, 0.019, 0.017, 0.007, "iron", 0.002)
box("phone_handset", px0 + 0.07, py0, BASE + 0.062, 0.045, 0.22, 0.028, "cream", 0.012)
for s in (-1, 1):
    box("phone_handset_end", px0 + 0.07, py0 + s * 0.088, BASE + 0.045, 0.055, 0.055, 0.035, "cream", 0.014)
for i in range(16):                                     # coiled cord
    a = i / 15
    ball("phone_cord", px0 + 0.115 + 0.035 * math.sin(a * math.pi), py0 + 0.1 - a * 0.19,
         BASE + 0.012 + 0.004 * (i % 2), 0.009, "cream")

z = SHELF + 0.03                                        # brassware
cyl("brass_tray", rc - 0.02, 0, 0, 0.19, 0.015, "brass", 0.17)
o = bpy.context.object
o.location, o.rotation_euler.x = (rc - 0.02, uy - 0.13, z + 0.19), math.radians(82)
cyl("brass_mortar", rc + 0.62, uy, z, 0.065, 0.13, "brass", 0.095)
cyl("brass_pestle", rc + 0.64, uy, z + 0.05, 0.014, 0.17, "brass", 0.02).rotation_euler.y = 0.3
cyl("brass_jug", rc + 0.33, uy, z, 0.09, 0.14, "brass", 0.06)
cyl("brass_jug_neck", rc + 0.33, uy, z + 0.14, 0.045, 0.1, "brass", 0.065)
box("brass_jug_handle", rc + 0.425, uy, z + 0.07, 0.02, 0.02, 0.13, "brass", 0.008)
cyl("brass_pot", rc - 0.36, uy, z, 0.1, 0.13, "brass", 0.115)
box("brass_pot_handle", rc - 0.36, uy + 0.14, z + 0.1, 0.025, 0.12, 0.014, "brass", 0.005)
cyl("brass_candle_foot", rc - 0.65, uy, z, 0.065, 0.025, "brass", 0.05)
cyl("brass_candle_stem", rc - 0.65, uy, z + 0.025, 0.016, 0.2, "brass", 0.02)
cyl("brass_candle_cup", rc - 0.65, uy, z + 0.225, 0.025, 0.04, "brass", 0.036)

tvx = rc
# early 2000s silver CRT: speakers at the sides, buttons and standby light below
front = uy + 0.075
box("tv_tube", tvx, uy - 0.08, 0.64, 0.66, 0.24, 0.54, "iron", 0.05)
box("tv_body", tvx, uy + 0.03, 0.6, 0.84, 0.09, 0.64, "silver", 0.03)
box("tv_bezel", tvx, front - 0.004, 0.695, 0.635, 0.012, 0.495, "black", 0.004)
box("tv_screen", tvx, front, 0.71, 0.605, 0.02, 0.465, "screen", 0.03)
for s in (-1, 1):
    for i in range(14):
        box("tv_speaker", tvx + s * 0.368, front, 0.72 + i * 0.033, 0.055, 0.006, 0.014, "iron", 0.002)
for i in range(5):
    box("tv_button", tvx + 0.1 + i * 0.045, front, 0.642, 0.03, 0.012, 0.014, "iron", 0.003)
box("tv_brand", tvx, front, 0.645, 0.09, 0.006, 0.012, "white", 0.002)
ball("tv_standby", tvx - 0.33, front + 0.002, 0.65, 0.007, "standby")

# family photo on top of the TV: grandmother, grandfather, uncles and aunts.
# Plain silhouettes until the real picture replaces family_photo.
fz, fy = 1.24, uy + 0.0
box("family_frame", tvx, fy, fz, 0.4, 0.025, 0.29, "brass", 0.008)
box("family_photo", tvx, fy + 0.012, fz + 0.025, 0.35, 0.008, 0.24, "sepia", 0)
for dx, h, r, m in ((-0.115, 0.165, 0.021, "sepia_mid"), (0.115, 0.17, 0.021, "sepia_mid"),
                    (-0.042, 0.13, 0.024, "sepia_dark"), (0.042, 0.142, 0.024, "sepia_dark")):
    y = fy + (0.0165 if m == "sepia_mid" else 0.0185)
    box("family_silhouette", tvx + dx, y, fz + 0.026, r * 3.1, 0.003, h - r * 1.6, m, 0.0014)
    ball("family_silhouette", tvx + dx, y, fz + 0.026 + h - r * 0.7, r, m, (0.9, 0.09, 1.1))

# door to the bedroom: right of the balcony, past the sofa
box("bedroom_door", -5.3, 2, 0.01, 0.8, 0.05, 1.96, "wood", 0.01)
for s in (-1, 1):
    box("bedroom_door_frame", -5.3 + s * 0.44, 2, 0, 0.09, 0.2, 1.97, "dark", 0.01)
    for z in (0.15, 1.05):
        for side in (-1, 1):
            box("bedroom_door_panel", -5.3 + s * 0.18, 2 + side * 0.03, z, 0.27, 0.02, 0.78, "wood2", 0.008)
    ball("bedroom_door_knob", -5.0, 2 + s * 0.07, 1.0, 0.035, "brass")
box("bedroom_door_frame", -5.3, 2, 1.97, 0.97, 0.2, 0.09, "dark", 0.01)

hinge = bpy.data.objects.new("door_bedroom", None)
hinge.location = (-5.7, 2, 0)
scene.collection.objects.link(hinge)
hinge.parent = room
hinge.matrix_parent_inverse = room.matrix_world.inverted()
bpy.context.view_layer.update()
for o in [o for o in room.children if "_bedroom_door" in o.name and "frame" not in o.name]:
    o.parent = hinge
    o.matrix_parent_inverse = hinge.matrix_world.inverted()

# sofa facing the TV
sx, sy = -2.75, 1.45
box("sofa_base", sx, sy, 0.1, 1.95, 0.85, 0.3, "teal", 0.08)
box("sofa_back", sx, sy + 0.32, 0.3, 1.95, 0.24, 0.52, "teal", 0.1)
for s in (-1, 1):
    box("sofa_arm", sx + s * 0.93, sy - 0.02, 0.1, 0.22, 0.9, 0.5, "teal", 0.09)
    box("sofa_cushion", sx + s * 0.41, sy - 0.09, 0.38, 0.8, 0.62, 0.15, "teal2", 0.06)
    box("pillow", sx + s * 0.66, sy + 0.08, 0.52, 0.36, 0.16, 0.34, "mustard" if s < 0 else "coral", 0.07, -s * 0.25)

def figure(x, y, rot):
    """Stylised seated silhouette (front is -y), fused into a single smooth mesh."""
    parts = []

    def limb(a, b, r1, r2):
        a, b = Vector(a), Vector(b)
        for i in range(15):
            t = i / 14
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10,
                                                 radius=r1 + (r2 - r1) * t, location=a.lerp(b, t))
            parts.append(bpy.context.object)

    def blob(loc, scale):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=1, location=loc)
        bpy.context.object.scale = scale
        parts.append(bpy.context.object)

    blob((0, 0.01, 1.3), (0.1, 0.118, 0.135))            # head
    blob((0, -0.112, 1.285), (0.018, 0.026, 0.028))            # nose, so the profile reads
    limb((0, 0.055, 1.06), (0, 0.03, 1.22), 0.078, 0.064)   # neck
    blob((0, 0.06, 1.07), (0.17, 0.08, 0.06))               # shoulders
    blob((0, 0.03, 0.93), (0.19, 0.11, 0.21))              # chest
    blob((0, 0.035, 0.74), (0.155, 0.105, 0.19))             # waist
    blob((0, 0.02, 0.575), (0.175, 0.125, 0.115))            # hips
    for s in (-1, 1):
        limb((s * 0.09, 0.02, 0.56), (s * 0.115, -0.4, 0.535), 0.09, 0.066)     # thigh
        limb((s * 0.115, -0.4, 0.535), (s * 0.12, -0.38, 0.09), 0.064, 0.043)   # shin
        blob((s * 0.125, -0.45, 0.045), (0.05, 0.125, 0.045))
        limb((s * 0.165, 0.06, 1.05), (s * 0.235, 0.0, 0.8), 0.058, 0.045)     # upper arm
        limb((s * 0.235, 0.0, 0.8), (s * 0.13, -0.19, 0.655), 0.044, 0.034)    # hand on lap
        blob((s * 0.12, -0.23, 0.645), (0.04, 0.065, 0.028))
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o = bpy.context.object
    r = o.modifiers.new("fuse", "REMESH")
    r.mode, r.voxel_size = "VOXEL", 0.014
    s = o.modifiers.new("smooth", "SMOOTH")
    s.factor, s.iterations = 0.5, 6
    d = o.modifiers.new("reduce", "DECIMATE")
    d.ratio = 0.3
    for m in ("fuse", "smooth", "reduce"):
        bpy.ops.object.modifier_apply(modifier=m)
    o.location, o.rotation_euler.z = (x, y, 0), rot
    finish(o, "me", "silhouette", smooth=True)


a = math.radians(MY_CHAIR[0])
figure(tx + MY_CHAIR[1] * math.cos(a), ty + MY_CHAIR[1] * math.sin(a), a - math.pi / 2)

# ---------- kitchen (and patio) ----------
begin("kitchen", (2.3, 0.2))
floor(0.6, 4, -1.65, 2, 0.4, 0.4, ("white", "sage"), True)
# right-hand side: worktop and gas stove
box("counter", 1.2, -1.3, 0.08, 0.95, 0.56, 0.76, "cream", 0.015)
box("counter", 3.15, -1.3, 0.08, 1.55, 0.56, 0.76, "cream", 0.015)
box("worktop", 1.2, -1.28, 0.84, 0.97, 0.62, 0.05, "terrazzo_a", 0.01)
box("worktop", 3.15, -1.28, 0.84, 1.57, 0.62, 0.05, "terrazzo_a", 0.01)
for x in (0.97, 1.43, 2.65, 3.15, 3.65):
    box("counter_door", x, -1.01, 0.14, 0.42, 0.02, 0.64, "sage", 0.01)
    box("counter_handle", x, -0.985, 0.68, 0.16, 0.02, 0.02, "metal", 0.005)
box("stove", 2.02, -1.29, 0.03, 0.62, 0.6, 0.86, "white", 0.02)
box("stove_top", 2.02, -1.29, 0.89, 0.6, 0.56, 0.012, "black", 0)
box("stove_window", 2.02, -0.985, 0.25, 0.42, 0.015, 0.3, "black", 0.01)
box("stove_handle", 2.02, -0.96, 0.64, 0.46, 0.03, 0.03, "metal", 0.01)
for i in range(4):
    ball("stove_knob", 1.83 + i * 0.125, -0.98, 0.77, 0.026, "black")
for dx in (-0.15, 0.15):
    for dy in (-0.13, 0.13):
        cyl("burner", 2.02 + dx, -1.29 + dy, 0.902, 0.075, 0.018, "iron")
cyl("pot", 1.87, -1.42, 0.92, 0.1, 0.13, "coral")
cyl("moka", 2.17, -1.16, 0.92, 0.05, 0.15, "metal", 0.038)
box("hood", 2.02, -1.4, 1.6, 0.66, 0.42, 0.14, "white", 0.02)
box("hood_duct", 2.02, -1.48, 1.74, 0.26, 0.24, 0.76, "white", 0.02)
box("wall_tiles", 2.33, -1.583, 0.89, 3.25, 0.012, 0.5, "tile_b", 0)
box("sink", 3.2, -1.28, 0.885, 0.52, 0.38, 0.012, "metal", 0)
cyl("tap", 3.2, -1.5, 0.88, 0.016, 0.26, "metal", bevel=0)
box("tap_spout", 3.2, -1.42, 1.12, 0.028, 0.17, 0.028, "metal", 0.01)
# one jar per technology, with its logo from blender/logos (Simple Icons, CC0)
STACK = (
    ("typescript", "3178C6"), ("javascript", "F7DF1E"), ("python", "3776AB"), ("sql", "5B7F95"),
    ("rust", "B7410E"), ("html", "E34F26"), ("css", "663399"), ("astro", "FF5D01"),
    ("django", "0C4B33"), ("flask", "3BABC3"),
)
for z in (1.2, 1.64):
    box("stack_shelf", 3.17, -1.46, z, 1.56, 0.25, 0.035, "wood", 0.008)
for i, (key, color) in enumerate(STACK):
    M[f"stack_{key}"] = material(f"stack_{key}", color, 0.4)
    x, z = 3.79 - (i % 5) * 0.31, 1.675 if i < 5 else 1.235     # reads left to right
    cyl(f"stack_{key}", x, -1.46, z, 0.115, 0.23, f"stack_{key}", bevel=0.015)
    cyl(f"stack_{key}_lid", x, -1.46, z + 0.23, 0.1, 0.04, "wood2", bevel=0.01)
    logo(f"stack_{key}_logo", key, x, -1.46, z + 0.115, 0.1156, 0.145,
         math.atan2(2.7 - x, 0.4 + 1.46))                # the visitor stands at (2.7, 0.4)
# left-hand side: small vintage fridge with rounded corners
box("fridge", 0.96, 1.62, 0.07, 0.54, 0.54, 1.18, "mint", 0.1)
box("fridge_line", 1.225, 1.62, 0.88, 0.02, 0.36, 0.014, "iron", 0)
box("fridge_handle", 1.255, 1.43, 0.62, 0.035, 0.035, 0.2, "metal", 0.012)
box("fridge_badge", 1.235, 1.72, 1.03, 0.012, 0.14, 0.035, "metal", 0.004)
for dy in (-0.18, 0.18):
    for dx in (-0.18, 0.18):
        cyl("fridge_foot", 0.96 + dx, 1.62 + dy, 0, 0.025, 0.09, "black", bevel=0)
box("kitchen_table", 2.65, 1.3, 0.7, 0.95, 0.65, 0.04, "wood", 0.015)
for dx in (-0.41, 0.41):
    for dy in (-0.26, 0.26):
        box("kitchen_table_leg", 2.65 + dx, 1.3 + dy, 0, 0.045, 0.045, 0.7, "white", 0.008)
for x in (1.95, 3.35):
    cyl("stool", x, 1.3, 0.42, 0.16, 0.04, "wood", bevel=0.012)
    for i in range(3):
        cyl("stool_leg", x + 0.1 * math.cos(i * 2.1), 1.3 + 0.1 * math.sin(i * 2.1), 0, 0.016, 0.42, "white", bevel=0)
cyl("fruit_bowl", 2.65, 1.3, 0.74, 0.08, 0.07, "white", 0.15)
for i, m in enumerate(("coral", "mustard", "leaf")):
    ball("fruit", 2.65 + 0.065 * math.cos(i * 2.1), 1.3 + 0.065 * math.sin(i * 2.1), 0.82, 0.055, m)
# patio
floor(4, 5.75, -1.65, 2.05, 0.35, 0.35, ("terracotta", "terracotta2"), True)
for x, y, s in ((5.35, -1.25, 1.1), (4.4, -1.3, 0.75), (5.4, 1.65, 0.9)):
    plant(x, y, s)
for y in (-0.75, 1.15):
    cyl("line_post", 5.2, y, 0, 0.025, 1.6, "iron", bevel=0)
box("clothes_line", 5.2, 0.2, 1.55, 0.012, 1.9, 0.012, "white", 0)
for y, w, h, m in ((-0.4, 0.42, 0.6, "white"), (0.12, 0.45, 0.45, "coral"), (0.68, 0.5, 0.65, "tile_b")):
    box("laundry", 5.2, y, 1.56 - h, 0.02, w, h, m, 0.006)

# ---------- bedroom ----------
begin("bedroom", (-3.5, 3.8))
floor(-6, -1, 2, 5.6, 1.2, 0.2, ("wood", "wood2"), False)
balcony(3.8)
for x in (-4.35, -2.65):
    box("bed_frame", x, 4.55, 0.12, 1.0, 1.95, 0.18, "dark", 0.03)
    box("headboard", x, 5.49, 0.1, 1.02, 0.07, 0.78, "dark", 0.03)
    box("mattress", x, 4.53, 0.28, 0.93, 1.88, 0.18, "white", 0.06)
    box("bedspread", x, 4.25, 0.32, 1.02, 1.34, 0.17, "navy", 0.06)
    box("bedspread_fold", x, 4.95, 0.34, 1.02, 0.2, 0.17, "mustard", 0.06)
    box("pillow", x, 5.24, 0.45, 0.66, 0.34, 0.14, "white", 0.065)
# hollow nightstand: the web app slides drawer_notes out when you sit on the bed
box("nightstand_top", -3.5, 5.28, 0.53, 0.52, 0.42, 0.025, "wood2", 0.006)
box("nightstand_back", -3.5, 5.47, 0.08, 0.5, 0.015, 0.45, "wood2", 0)
for s in (-1, 1):
    box("nightstand_side", -3.5 + s * 0.241, 5.28, 0.0, 0.018, 0.4, 0.53, "wood2", 0.004)
box("nightstand_shelf", -3.5, 5.28, 0.305, 0.47, 0.38, 0.015, "wood2", 0)
box("nightstand_drawer", -3.5, 5.085, 0.08, 0.455, 0.02, 0.22, "wood", 0.006)
ball("nightstand_knob", -3.5, 5.06, 0.19, 0.018, "brass")
drawer = bpy.data.objects.new("drawer_notes", None)
drawer.location = (-3.5, 5.085, 0.33)
scene.collection.objects.link(drawer)
drawer.parent = room
drawer.matrix_parent_inverse = room.matrix_world.inverted()
# what is being learned: loose handwritten sheets kept in the top drawer
parts = [
    box("drawer_front", -3.5, 5.085, 0.325, 0.455, 0.02, 0.2, "wood", 0.006),
    ball("drawer_knob", -3.5, 5.06, 0.425, 0.018, "brass"),
    box("drawer_bottom", -3.5, 5.27, 0.33, 0.44, 0.35, 0.01, "cream", 0),
    box("drawer_end", -3.5, 5.44, 0.33, 0.44, 0.012, 0.13, "wood", 0),
    box("drawer_side", -3.714, 5.27, 0.33, 0.012, 0.35, 0.13, "wood", 0),
    box("drawer_side", -3.286, 5.27, 0.33, 0.012, 0.35, 0.13, "wood", 0),
    sheet("note_python", "python", -3.61, 5.2, 0.345, 0, -4, 0.15),
    sheet("note_rust", "rust", -3.425, 5.205, 0.35, 0, -13, 0.15),
    sheet("note_tfm", "tfm", -3.625, 5.105, 0.36, 2, -11, 0.15),
    sheet("note_tf_jax", "tf-jax", -3.42, 5.1, 0.366, 2, -5, 0.15),
]
bpy.context.view_layer.update()
for o in parts:
    o.parent = drawer
    o.matrix_parent_inverse = drawer.matrix_world.inverted()
cyl("lamp_base", -3.65, 5.34, 0.55, 0.045, 0.13, "coral")
cyl("lamp_shade", -3.65, 5.34, 0.68, 0.11, 0.15, "lamp", 0.07)
# small radio on the side of the right-hand bed, facing it
box("radio", -3.36, 5.25, 0.55, 0.11, 0.27, 0.17, "radio", 0.02)
box("radio_grille", -3.303, 5.2, 0.575, 0.01, 0.13, 0.12, "cream", 0.004)
box("radio_dial", -3.303, 5.325, 0.645, 0.01, 0.075, 0.045, "lamp", 0.003)
ball("radio_knob", -3.3, 5.325, 0.6, 0.016, "brass")
o = cyl("radio_antenna", -3.38, 5.3, 0.71, 0.004, 0.3, "metal", bevel=0)
o.rotation_euler.x = 0.35
box("bedside_rug", -3.5, 4.25, 0, 0.55, 1.2, 0.02, "coral", 0.008)
box("dresser", -2.6, 2.32, 0.06, 1.15, 0.46, 0.76, "wood2", 0.015)
for i in range(3):
    box("dresser_drawer", -2.6, 2.56, 0.1 + i * 0.24, 1.05, 0.02, 0.21, "wood", 0.008)
    for s in (-1, 1):
        ball("dresser_knob", -2.6 + s * 0.28, 2.58, 0.205 + i * 0.24, 0.02, "brass")

# ---------- bathroom ----------
begin("bathroom", (-2.7, -3.5))
floor(-4.4, -1, -4.9, -2, 0.34, 0.34, ("tile_a", "tile_b"), True)
box("tub", -3.55, -4.45, 0.04, 1.55, 0.75, 0.52, "white", 0.11)
box("tub_water", -3.55, -4.45, 0.545, 1.32, 0.52, 0.025, "water", 0.01)
cyl("tub_tap", -4.2, -4.8, 0.5, 0.018, 0.3, "metal", bevel=0)
box("tub_spout", -4.2, -4.72, 0.78, 0.03, 0.18, 0.03, "metal", 0.01)
ball("duck", -3.3, -4.4, 0.62, 0.06, "mustard", (1.2, 0.9, 0.8))
ball("duck_head", -3.25, -4.4, 0.69, 0.036, "mustard")
cyl("basin_column", -1.35, -4.62, 0, 0.1, 0.7, "white", 0.08)
box("basin", -1.35, -4.6, 0.7, 0.6, 0.46, 0.15, "white", 0.06)
box("basin_water", -1.35, -4.57, 0.845, 0.4, 0.28, 0.012, "tile_b", 0.005)
cyl("basin_tap", -1.35, -4.79, 0.84, 0.015, 0.16, "metal", bevel=0)
for n, r, h, m in (("mirror_frame", 0.32, 0.04, "dark"), ("mirror", 0.285, 0.05, "mirror")):
    o = cyl(n, -1.35, 0, 0, r, h, m, bevel=0)
    o.location, o.rotation_euler.x = (-1.35, -4.87, 1.5), math.radians(90)
box("toilet_tank", -1.98, -4.77, 0.36, 0.42, 0.18, 0.4, "white", 0.04)
box("toilet_base", -1.98, -4.5, 0, 0.25, 0.4, 0.34, "white", 0.07)
cyl("toilet_seat", -1.98, -4.42, 0.33, 0.2, 0.07, "white", bevel=0.03)
# project roll: every paper_sheet_NN is one project, in unrolling order
px, py, pz, pr = -2.5, -4.74, 0.86, 0.12
for s in (-1, 1):
    box("paper_holder", px + s * 0.115, -4.82, pz - 0.02, 0.015, 0.17, 0.04, "metal", 0.004)
for n, r, w, m in (("paper_roll", pr, 0.18, "white"), ("paper_core", 0.035, 0.24, "wood")):
    o = cyl(n, px, 0, 0, r, w, m, bevel=0)
    o.location, o.rotation_euler.y = (px, py, pz), math.radians(90)
    o.data.polygons.foreach_set("use_smooth", [len(q.vertices) == 4 for q in o.data.polygons])
BEND, FRONT = 0.1, py + pr
DROP = pz - BEND - 0.012


def paper_point(s):
    """Point (y, z) at distance s along the paper: down, round the bend, across the floor."""
    arc = BEND * math.pi / 2
    if s < DROP:
        return FRONT, pz - s
    if s < DROP + arc:
        a = (s - DROP) / BEND
        return FRONT + BEND * (1 - math.cos(a)), 0.012 + BEND * (1 - math.sin(a))
    s -= DROP + arc
    return FRONT + BEND + s, 0.012 + 0.012 * math.sin(s * 7) ** 2


SHEET, GAP, STEPS = 0.36, 0.012, 14
for k in range(8):
    verts, faces = [], []
    for i in range(STEPS + 1):
        y, z = paper_point(k * (SHEET + GAP) + SHEET * i / STEPS)
        verts += [(px - 0.09, y, z), (px + 0.09, y, z)]
        if i:
            faces.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
    me = bpy.data.meshes.new("paper")
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new("paper", me)
    scene.collection.objects.link(o)
    finish(o, f"paper_sheet_{k + 1:02d}", "paper", smooth=True)
    M["paper"].use_backface_culling = False
box("bath_mat", -3.4, -3.75, 0, 0.9, 0.45, 0.025, "mustard", 0.01)

# ---------- merge static geometry ----------
# One mesh per room keeps draw calls low; anything the web app animates,
# hides or makes clickable stays separate.
INTERACTIVE = ("_me", "_paper_", "_stack_", "_front_door", "_tv_screen", "_radio", "_family_", "_note_")
deps = bpy.context.evaluated_depsgraph_get()
for r in [o for o in scene.objects if o.name.startswith("room_")]:
    static = [o for o in r.children if o.type == "MESH" and not any(k in o.name for k in INTERACTIVE)]
    for o in static:
        mesh = bpy.data.meshes.new_from_object(o.evaluated_get(deps))
        o.modifiers.clear()
        o.data = mesh
    if len(static) > 1:
        with bpy.context.temp_override(active_object=static[0], object=static[0],
                                       selected_objects=static, selected_editable_objects=static):
            bpy.ops.object.join()
    if static:
        static[0].name = f"{r.name[5:]}_static"

# ---------- export (geometry only) ----------
GLB.parent.mkdir(parents=True, exist_ok=True)
RENDERS.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(GLB), export_format="GLB", export_apply=True)

# ---------- walking routes (metres, Blender axes) ----------
# Must stay clear of furniture: checked below for a body 0.4 m wide.
ROUTES = {
    "living": [(-0.2, -1.1), (-0.6, -0.78), (-1.5, -0.78), (-2.2, -0.35)],
    "bathroom": [(-0.2, -1.1), (-0.6, -0.78), (-1.35, -0.85), (-1.62, -1.4), (-1.62, -2.3), (-1.9, -2.7)],
    "kitchen": [(-0.2, -1.1), (-0.2, 0.5), (0.1, 0.82), (1.0, 0.82), (2.1, 0.45)],
    "bedroom": [(-0.2, -1.1), (-0.6, -0.78), (-1.5, -0.78), (-2.6, 0.2), (-3.9, 0.55), (-4.55, 1.25),
                (-5.2, 1.6), (-5.2, 2.4), (-4.2, 2.85), (-3.5, 3.6)],
}
deps = bpy.context.evaluated_depsgraph_get()
for name, points in ROUTES.items():
    for a, b in zip(points, points[1:]):
        a, b = Vector((*a, 0)), Vector((*b, 0))
        d = (b - a).normalized()
        side = Vector((-d.y, d.x, 0))
        for off in (-0.2, 0, 0.2):
            for z in (0.3, 0.8, 1.3, 1.6):
                origin = a + side * off + Vector((0, 0, z))
                hit, where, _, _, obj, _ = scene.ray_cast(deps, origin, d, distance=(b - a).length)
                if hit and obj.parent != hinge:
                    print("ROUTE_BLOCKED", name, obj.name, [round(c, 2) for c in where])
print("ROUTES_CHECKED", len(ROUTES))

# ---------- preview lighting and renders ----------
world = bpy.data.worlds.new("world")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (0.55, 0.75, 1, 1)
bg.inputs[1].default_value = 1.2
light("sun", "SUN", (0, 0, 5), 9, (1, 0.84, 0.62), 0.03)
bpy.data.objects["sun"].rotation_euler = Vector((5, 0.4, -2.6)).to_track_quat("-Z", "Y").to_euler()
for name, x, y, energy in (("living", -3, -0.1, 14), ("bedroom", -3.5, 3.4, 45), ("bathroom", -2.6, -3.5, 55),
                           ("hall", -0.2, 0.2, 35), ("kitchen", 2.4, 0.2, 55)):
    light(f"lamp_{name}", "POINT", (x, y, 1.95), energy, (1, 0.86, 0.68), 0.18)
begin("render_only", (0, 0))
M["glow"] = material("glow", "FFD08A", 1, 0, 7)
box("glow", -9.5, 2, -2, 0.1, 14, 9, "glow", 0)

scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = backend
        prefs.get_devices()
        if any(d.type == backend for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == backend
            scene.cycles.device = "GPU"
            break
    except TypeError:
        continue
scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1200, 750
scene.render.use_persistent_data = True

cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.lens, cam.data.clip_start = 20, 0.03
views = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for name, eye, target in (
    ("hall", (-0.2, -1.75, 1.55), (-0.25, 1.9, 1.25)),
    ("living", (-1.3, -0.35, 1.5), (-5.1, 0.1, 1.0)),
    ("unit", (-3.75, 0.75, 1.4), (-3.88, -1.9, 1.1)),
    ("bathroom", (-1.75, -2.35, 1.55), (-2.5, -4.6, 0.65)),
    ("kitchen", (1.75, 0.65, 1.55), (2.85, -1.5, 1.25)),
    ("bedroom", (-3.5, 3.4, 1.55), (-3.5, 5.0, 0.55)),
    ("drawer", (-3.62, 4.48, 1.0), (-3.51, 4.88, 0.36)),
):
    if views and name not in views:
        continue
    drawer.location.y = 5.085 - (0.31 if name == "drawer" else 0)
    cam.location = eye
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(RENDERS / f"{name}.png")
    bpy.ops.render.render(write_still=True)

bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "blender" / "house.blend"))
