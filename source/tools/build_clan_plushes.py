"""Builds the two training plushes for Clan Paws in Blender.

  blender --background --factory-startup --python tools/build_clan_plushes.py -- models/clanPlushes.glb

Makes:
  CatPlush   - a stuffed practice cat sewn from soft fur, with button eyes,
               stitched seams, a patched-up side and a floppy tail.
  MousePlush - a little grey mouse with round ears, bead eyes and a long
               string tail (the mentor ties a pull-string to it).

Both stand on the ground at the origin and face forward, about life size
for the game (the cat plush is roughly 0.5 m tall). Colours are plain
material colours, no image textures, so the game page can load them from
inside itself without any extra files.

Never edit the .glb by hand - change this script and run it again.
"""
import bpy, math, sys
from mathutils import Vector, Quaternion

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = args[0] if args else "models/clanPlushes.glb"

bpy.ops.wm.read_factory_settings(use_empty=True)


# ---------- helpers ----------
def lin(hex_rgb):
    """sRGB hex colour -> the linear colour Blender's materials want."""
    out = []
    for i in (16, 8, 0):
        c = ((hex_rgb >> i) & 255) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def material(name, hex_rgb, rough=0.92, sheen=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(hex_rgb), 1)
    b.inputs["Roughness"].default_value = rough
    return m


def finish(o, mat, smooth=True):
    o.data.materials.append(mat)
    if smooth:
        for p in o.data.polygons:
            p.use_smooth = True
    return o


def sphere(loc, scale, mat, seg=40, rings=20, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = scale
    return finish(o, mat)


def cyl(loc, r, depth, mat, rot=(0, 0, 0), verts=24, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    if bevel:
        m = o.modifiers.new("bevel", "BEVEL")
        m.width = bevel
        m.segments = 3
    return finish(o, mat)


def cone(loc, r1, r2, depth, mat, rot=(0, 0, 0), scale=(1, 1, 1), verts=24):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = scale
    s = o.modifiers.new("soft", "SUBSURF")
    s.levels = 2
    return finish(o, mat)


def tube(points, radius, mat, taper_end=1.0):
    """A soft tube along a smooth curve (tails, strings, stitched lines)."""
    cu = bpy.data.curves.new("tube", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    cu.resolution_u = 12
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for i, p in enumerate(points):
        bp = sp.bezier_points[i]
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        bp.radius = 1.0 + (taper_end - 1.0) * i / max(1, len(points) - 1)
    o = bpy.data.objects.new("tube", cu)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target="MESH")
    o = bpy.context.object
    return finish(o, mat)


def stitches(center, radius, axis, mat, count=22, arc=(0, 2 * math.pi), squash=(1, 1, 1), size=0.012):
    """A ring of little thread stitches, like the seam on a sewn toy."""
    made = []
    a0, a1 = arc
    for i in range(count):
        a = a0 + (a1 - a0) * (i + 0.5) / count
        c, s = math.cos(a), math.sin(a)
        if axis == "x":
            p = Vector((0, c * radius * squash[1], s * radius * squash[2]))
            rot = (a, 0, 0)
        elif axis == "y":
            p = Vector((c * radius * squash[0], 0, s * radius * squash[2]))
            rot = (0, -a, 0)
        else:
            p = Vector((c * radius * squash[0], s * radius * squash[1], 0))
            rot = (0, 0, a)
        bpy.ops.mesh.primitive_cube_add(size=1, location=Vector(center) + p, rotation=rot)
        o = bpy.context.object
        o.scale = (size * 0.35, size * 0.35, size) if axis != "z" else (size * 0.35, size, size * 0.35)
        made.append(finish(o, mat, smooth=False))
    return made


def join_all(name):
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.get("done")]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.convert(target="MESH")                       # bakes modifiers (bevels, subdivision)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.join()
    o = bpy.context.object
    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    o.name = name
    o.data.name = name
    o["done"] = True
    return o


# ---------- materials ----------
FUR = material("PlushFur", 0xC9A57A)            # soft tan rabbit fur
FUR_DARK = material("PlushFurDark", 0x9C7550)   # stripes and the sewn-on patch
FUR_LIGHT = material("PlushFurLight", 0xF0E2C8) # belly, muzzle, paws
PINK = material("PlushPink", 0xE59AA3)
BUTTON = material("PlushButton", 0x2B1E16, rough=0.35)
THREAD = material("PlushThread", 0x5A3B28, rough=0.8)
MOUSE = material("MouseFur", 0x9A938C)
MOUSE_LIGHT = material("MouseBelly", 0xD8D0C6)
BEAD = material("MouseBead", 0x111111, rough=0.2)
STRING = material("String", 0xD9C7A0, rough=0.95)

# =====================================================================
# THE CAT PLUSH  (faces -Y in Blender, which becomes +Z, "forward", in the game)
# =====================================================================
# sitting body: a soft pear shape
sphere((0, 0, 0.17), (0.155, 0.14, 0.17), FUR)
sphere((0, -0.085, 0.16), (0.095, 0.06, 0.12), FUR_LIGHT)                  # belly patch
# back paws, sticking out in front like a sitting toy
for s in (-1, 1):
    sphere((s * 0.075, -0.09, 0.035), (0.05, 0.065, 0.035), FUR_LIGHT)
    for k in (-1, 0, 1):                                                      # toe stitches
        cyl((s * 0.075 + k * 0.016, -0.152, 0.04), 0.0025, 0.025, THREAD, rot=(0, 0, 0), verts=6)
    # front paws resting on the belly
    sphere((s * 0.06, -0.12, 0.13), (0.035, 0.04, 0.05), FUR)
# head: big and round, like a stuffed toy
sphere((0, -0.01, 0.4), (0.14, 0.125, 0.12), FUR)
sphere((0, -0.105, 0.37), (0.06, 0.04, 0.042), FUR_LIGHT)                   # muzzle
for s in (-1, 1):
    # ears
    cone((s * 0.085, 0.0, 0.5), 0.05, 0.004, 0.1, FUR, rot=(0, s * -0.45, 0), scale=(1, 0.5, 1))
    cone((s * 0.083, -0.012, 0.497), 0.034, 0.003, 0.07, PINK, rot=(0, s * -0.45, 0), scale=(1, 0.3, 1))
    # button eyes, each sewn on with a cross of thread. They sit ON the
    # round head, tilted to match its curve, so no fur pokes through.
    HC, HR = Vector((0, -0.01, 0.4)), Vector((0.14, 0.125, 0.12))      # the head's centre and size
    ex, ez = s * 0.052, 0.415
    u = ((ex - HC.x) / HR.x) ** 2 + ((ez - HC.z) / HR.z) ** 2
    surf = Vector((ex, HC.y - HR.y * math.sqrt(1 - u), ez))           # the spot on the front of the head
    n = Vector(((surf.x - HC.x) / HR.x ** 2, (surf.y - HC.y) / HR.y ** 2, (surf.z - HC.z) / HR.z ** 2)).normalized()
    q = n.to_track_quat("Z", "Y")                                      # turn a button to face out along n
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.022, depth=0.01, location=surf + n * 0.0035)
    o = bpy.context.object
    o.rotation_mode = "QUATERNION"; o.rotation_quaternion = q
    bev = o.modifiers.new("bevel", "BEVEL"); bev.width = 0.003; bev.segments = 3
    finish(o, BUTTON)
    for a in (0.785, -0.785):
        bpy.ops.mesh.primitive_cube_add(size=1, location=surf + n * 0.0092)
        o = bpy.context.object
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = q @ Quaternion((0, 0, 1), a)
        o.scale = (0.022, 0.0025, 0.002)
        finish(o, STRING, smooth=False)
    # cheek stripes
    for k in range(2):
        tube([(s * 0.13, -0.04, 0.41 - k * 0.025), (s * 0.14, -0.0, 0.41 - k * 0.025)], 0.006, FUR_DARK)
# nose and a stitched smile
cone((0, -0.143, 0.385), 0.014, 0.003, 0.016, PINK, rot=(math.pi / 2 + 0.3, 0, math.pi), scale=(1.3, 1, 0.8))
tube([(-0.025, -0.142, 0.36), (-0.012, -0.146, 0.352), (0, -0.145, 0.362)], 0.0022, THREAD)
tube([(0, -0.145, 0.362), (0.012, -0.146, 0.352), (0.025, -0.142, 0.36)], 0.0022, THREAD)
# forehead stripes, like a tabby
for k in (-1, 0, 1):
    tube([(k * 0.03, -0.09, 0.49), (k * 0.035, -0.11, 0.455)], 0.007, FUR_DARK, taper_end=0.4)
# back stripes
for k in range(3):
    z = 0.24 - k * 0.055
    tube([(-0.12, 0.07, z), (0, 0.145, z + 0.01), (0.12, 0.07, z)], 0.01, FUR_DARK)
# the seam round the neck, and down the middle of the tummy
stitches((0, -0.005, 0.305), 0.097, "z", THREAD, count=24, squash=(1.0, 0.9, 1), size=0.013)   # snug round the neck
stitches((0, 0, 0.17), 0.158, "x", THREAD, count=14, arc=(math.pi * 1.2, math.pi * 1.8), squash=(1, 0.92, 1.05), size=0.012)
# a patch sewn on its side, where it's been mended after too much training
bpy.ops.mesh.primitive_cube_add(size=1, location=(0.15, 0.01, 0.2), rotation=(0, 0.1, 0.05))
o = bpy.context.object
o.scale = (0.012, 0.07, 0.07)
m = o.modifiers.new("bevel", "BEVEL"); m.width = 0.008; m.segments = 3
finish(o, FUR_DARK)
for zz, yy in ((0.238, 0), (0.162, 0), (0.2, -0.038), (0.2, 0.038)):
    horiz = yy == 0
    for k in range(4):
        off = (k - 1.5) * 0.017
        loc = (0.158, yy + (off if horiz else 0), zz + (0 if horiz else off))
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        o = bpy.context.object
        o.scale = (0.004, 0.003, 0.01) if horiz else (0.004, 0.01, 0.003)
        finish(o, THREAD, smooth=False)
# a floppy tail curling round the side
tube([(0, 0.13, 0.08), (0.06, 0.2, 0.06), (0.15, 0.17, 0.05), (0.2, 0.08, 0.06), (0.19, 0.0, 0.1)], 0.026, FUR, taper_end=0.8)
for k in range(3):
    t = 0.25 + k * 0.25
    p = Vector((0.06, 0.2, 0.06)).lerp(Vector((0.2, 0.08, 0.06)), t)
    sphere(tuple(p), (0.03, 0.03, 0.03), FUR_DARK, seg=16, rings=8)

join_all("CatPlush")

# =====================================================================
# THE MOUSE PLUSH
# =====================================================================
sphere((0, 0, 0.055), (0.055, 0.085, 0.052), MOUSE)                         # body, a soft teardrop
sphere((0, -0.07, 0.06), (0.038, 0.05, 0.038), MOUSE)                         # head
sphere((0, -0.035, 0.032), (0.04, 0.06, 0.022), MOUSE_LIGHT)                  # belly
sphere((0, -0.118, 0.058), (0.009, 0.009, 0.008), PINK, seg=16, rings=8)      # nose
for s in (-1, 1):
    sphere((s * 0.034, -0.06, 0.1), (0.028, 0.008, 0.028), MOUSE, seg=24, rings=12)     # ears
    sphere((s * 0.034, -0.066, 0.1), (0.019, 0.004, 0.019), PINK, seg=24, rings=12)
    sphere((s * 0.019, -0.105, 0.072), (0.0065, 0.0065, 0.0065), BEAD, seg=16, rings=8)  # bead eyes
    sphere((s * 0.03, -0.075, 0.008), (0.012, 0.016, 0.007), PINK, seg=16, rings=8)      # little feet
    for k in range(3):                                                                  # whisker threads
        tube([(s * 0.008, -0.112, 0.056), (s * 0.05, -0.118 + k * 0.006, 0.05 + k * 0.007)], 0.0012, THREAD)
# the seam along its back
stitches((0, 0, 0.055), 0.054, "x", THREAD, count=12, arc=(math.pi * 0.25, math.pi * 0.75), squash=(1, 1.55, 0.97), size=0.008)
# a long string tail, where the mentor ties the pull-string
tube([(0, 0.08, 0.04), (0.02, 0.15, 0.02), (-0.03, 0.22, 0.01), (0.01, 0.3, 0.008), (0.06, 0.36, 0.008)], 0.0045, STRING)

join_all("MousePlush")

bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_apply=True, export_yup=True,
                          export_materials="EXPORT", use_selection=False)
print("WROTE", OUT)
