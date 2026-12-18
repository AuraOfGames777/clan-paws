"""Builds the Clan Paws cat in Blender: a rigged, animated cat made just
for this game (no models from the other games).

  blender --background --factory-startup --python tools/build_clan_cat.py -- models/clanCat.glb

WHAT IT MAKES
-------------
* A soft cat body made with the Skin modifier: a stick-figure "skeleton"
  of points, each with a thickness, that Blender wraps in a smooth skin.
  Separate skins for the body, neck, four legs and tail overlap, like
  sculpting with clay sausages.
* A round head with cheeks, muzzle, chin, nose, ears with pink insides,
  whiskers and big almond eyes (dark rim, coloured iris, slit pupil and
  a shine). Each eye has its own bone so the game can blink it.
* An armature (the cat's bones). Every point of the skin is tied to the
  nearest bones ("weights"), so moving a bone bends the fur around it.
* Animations: Idle, Walk, Run, Sit, Lie, Sleep, Groom, Meow.

The fur colours are NOT painted here. The whole coat uses one material
called "Fur", and the game replaces it with its own fur shader that draws
stripes, patches and white socks differently for every cat. The iris
material ("Iris") is recoloured per cat too.

AXES: Blender's +Z is up and the cat faces -Y. Its left side is +X.
The glTF exporter turns that into the game's +Y up, +Z forward.
"""
import bpy, math, sys
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = args[0] if args else "models/clanCat.glb"

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 24


def lin(h):
    out = []
    for i in (16, 8, 0):
        c = ((h >> i) & 255) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def material(name, hexc, rough=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(hexc), 1)
    b.inputs["Roughness"].default_value = rough
    return m


FUR = material("Fur", 0xB08A66)
IRIS = material("Iris", 0x9BC53D, rough=0.3)
DARK = material("EyeDark", 0x120E0B, rough=0.4)
SHINE = material("Shine", 0xFFFFFF, rough=0.1)
PINK = material("Pink", 0xD99AA0, rough=0.6)
WHISK = material("Whisker", 0xF4F0E6, rough=0.5)

# =====================================================================
# BONES
# =====================================================================
L = 1   # left side is +X
BONES = [
    # name, head, tail, parent
    ("root", (0, 0, 0), (0, 0, 0.08), None),
    ("hips", (0, 0.12, 0.235), (0, 0.03, 0.245), "root"),
    ("spine", (0, 0.03, 0.245), (0, -0.08, 0.25), "hips"),
    ("chest", (0, -0.08, 0.25), (0, -0.17, 0.262), "spine"),
    ("neck", (0, -0.17, 0.262), (0, -0.222, 0.335), "chest"),
    ("head", (0, -0.222, 0.335), (0, -0.25, 0.405), "neck"),
    ("jaw", (0, -0.25, 0.345), (0, -0.302, 0.33), "head"),
    ("tail0", (0, 0.15, 0.245), (0, 0.2, 0.215), "hips"),
    ("tail1", (0, 0.2, 0.215), (0, 0.238, 0.175), "tail0"),
    ("tail2", (0, 0.238, 0.175), (0, 0.268, 0.132), "tail1"),
    ("tail3", (0, 0.268, 0.132), (0, 0.302, 0.1), "tail2"),
    ("tail4", (0, 0.302, 0.1), (0, 0.345, 0.09), "tail3"),
    ("tail5", (0, 0.345, 0.09), (0, 0.388, 0.1), "tail4"),
]
for side, s in (("L", 1), ("R", -1)):
    BONES += [
        (f"ear.{side}", (s * 0.033, -0.238, 0.41), (s * 0.044, -0.238, 0.47), "head"),
        (f"eye.{side}", (s * 0.031, -0.303, 0.394), (s * 0.031 + s * 0.012, -0.331, 0.394), "head"),
        (f"arm.{side}", (s * 0.042, -0.165, 0.215), (s * 0.042, -0.172, 0.115), "chest"),
        (f"forearm.{side}", (s * 0.042, -0.172, 0.115), (s * 0.042, -0.172, 0.03), f"arm.{side}"),
        (f"hand.{side}", (s * 0.042, -0.172, 0.03), (s * 0.042, -0.2, 0.012), f"forearm.{side}"),
        (f"thigh.{side}", (s * 0.048, 0.1, 0.215), (s * 0.048, 0.06, 0.125), "hips"),
        (f"shin.{side}", (s * 0.048, 0.06, 0.125), (s * 0.048, 0.125, 0.055), f"thigh.{side}"),
        (f"foot.{side}", (s * 0.048, 0.125, 0.055), (s * 0.048, 0.11, 0.012), f"shin.{side}"),
    ]

arm_data = bpy.data.armatures.new("CatRig")
arm_obj = bpy.data.objects.new("ClanCat", arm_data)
scene.collection.objects.link(arm_obj)
bpy.context.view_layer.objects.active = arm_obj
bpy.ops.object.mode_set(mode="EDIT")
for name, h, t, parent in BONES:
    b = arm_data.edit_bones.new(name)
    b.head, b.tail = h, t
    b.roll = 0
    if parent:
        b.parent = arm_data.edit_bones[parent]
        if Vector(arm_data.edit_bones[parent].tail) == Vector(h):
            b.use_connect = True
bpy.ops.object.mode_set(mode="OBJECT")
SEG = {name: (Vector(h), Vector(t)) for name, h, t, _ in BONES}


# =====================================================================
# THE BODY
# =====================================================================
def skin_chain(name, pts):
    """A smooth tube through points [(x, y, z, radius), ...]."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([p[:3] for p in pts], [(i, i + 1) for i in range(len(pts) - 1)], [])
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    o.modifiers.new("skin", "SKIN")
    for i, p in enumerate(pts):
        rx = p[3]
        ry = p[4] if len(p) > 4 else p[3]
        me.skin_vertices[0].data[i].radius = (rx, ry)
    me.skin_vertices[0].data[0].use_root = True
    sub = o.modifiers.new("smooth", "SUBSURF")
    sub.levels = 2
    bake(o)
    o.data.materials.append(FUR)
    return o


def bake(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for p in o.data.polygons:
        p.use_smooth = True


def ball(name, loc, scale, mat, rot=(0, 0, 0), seg=32, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bake(o)
    o.data.materials.append(mat)
    return o


def cone(name, loc, r, h, mat, rot, scale):
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=r, radius2=0.002, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    s = o.modifiers.new("soft", "SUBSURF")
    s.levels = 2
    bake(o)
    o.data.materials.append(mat)
    return o


def rod(name, a, b, r, mat):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=5, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.object
    o.name = name
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    bake(o)
    o.data.materials.append(mat)
    return o


PIECES = []   # (object, which bones may move it)

# body: from the neck back to the rump, a little deeper than wide
PIECES.append((skin_chain("body", [
    (0, -0.195, 0.28, 0.064, 0.07), (0, -0.14, 0.252, 0.08, 0.088), (0, -0.05, 0.243, 0.07, 0.08),
    (0, 0.05, 0.243, 0.072, 0.082), (0, 0.115, 0.24, 0.078, 0.086), (0, 0.16, 0.245, 0.035)]),
    ["hips", "spine", "chest", "neck", "tail0"]))
PIECES.append((skin_chain("neck", [(0, -0.12, 0.258, 0.078), (0, -0.18, 0.298, 0.07), (0, -0.218, 0.345, 0.06), (0, -0.238, 0.378, 0.052)]),
               ["chest", "neck", "head"]))
for side, s in (("L", 1), ("R", -1)):
    PIECES.append((skin_chain(f"frontleg.{side}", [
        (s * 0.03, -0.135, 0.272, 0.05), (s * 0.04, -0.158, 0.215, 0.045), (s * 0.042, -0.168, 0.16, 0.03), (s * 0.042, -0.172, 0.115, 0.024),
        (s * 0.042, -0.172, 0.04, 0.019), (s * 0.042, -0.18, 0.018, 0.021), (s * 0.042, -0.198, 0.014, 0.019)]),
        ["chest", f"arm.{side}", f"forearm.{side}", f"hand.{side}"]))
    PIECES.append((skin_chain(f"backleg.{side}", [
        (s * 0.05, 0.1, 0.235, 0.058), (s * 0.05, 0.08, 0.17, 0.045), (s * 0.05, 0.06, 0.125, 0.03),
        (s * 0.05, 0.1, 0.085, 0.021), (s * 0.05, 0.125, 0.055, 0.018), (s * 0.05, 0.12, 0.02, 0.019),
        (s * 0.05, 0.1, 0.014, 0.019)]),
        ["hips", f"thigh.{side}", f"shin.{side}", f"foot.{side}"]))
tail_pts = [SEG["tail0"][0]] + [SEG[f"tail{i}"][1] for i in range(6)]
PIECES.append((skin_chain("tail", [(*p, 0.022 - i * 0.0018) for i, p in enumerate(tail_pts)]),
               ["hips"] + [f"tail{i}" for i in range(6)]))

# head: skull, cheeks, muzzle, chin, nose
HEAD_ONLY = []
HEAD_ONLY.append(ball("skull", (0, -0.248, 0.385), (0.068, 0.064, 0.06), FUR))
for s in (1, -1):
    HEAD_ONLY.append(ball("cheek", (s * 0.034, -0.268, 0.362), (0.041, 0.036, 0.034), FUR))
    HEAD_ONLY.append(ball("muzzle", (s * 0.0135, -0.304, 0.358), (0.022, 0.021, 0.019), FUR))
HEAD_ONLY.append(ball("nose", (0, -0.322, 0.37), (0.012, 0.007, 0.008), PINK, seg=16, rings=8))
JAW_ONLY = [ball("chin", (0, -0.296, 0.338), (0.019, 0.024, 0.012), FUR)]
# ears: soft triangles with pink insides
EARS = {}
for side, s in (("L", 1), ("R", -1)):
    rot = (0.15, s * -0.32, s * 0.6)
    outer = cone("ear", (s * 0.037, -0.238, 0.44), 0.034, 0.065, FUR, rot, (1, 0.45, 1))
    inner = cone("earin", (s * 0.037, -0.246, 0.438), 0.023, 0.048, PINK, rot, (1, 0.3, 1))
    EARS[side] = [outer, inner]
# eyes: BIG almond eyes, each on its own bone so it can blink
EYES = {}
for side, s in (("L", 1), ("R", -1)):
    c = Vector((s * 0.031, -0.303, 0.394))
    a = s * 0.42
    f = Vector((math.sin(a), -math.cos(a), 0))          # the way this eye looks
    up = Vector((0, 0, 1))
    right = f.cross(up)
    parts = [
        ball("rim", c, (0.0205, 0.007, 0.0142), DARK, rot=(0, 0, a)),
        ball("iris", c + f * 0.0022, (0.0172, 0.006, 0.0122), IRIS, rot=(0, 0, a)),
        ball("pupil", c + f * 0.0063, (0.0032, 0.0032, 0.0106), DARK, rot=(0, 0, a)),
        ball("shine", c + f * 0.0088 + up * 0.0045 - right * s * 0.0045, (0.0026, 0.0026, 0.0026), SHINE, seg=12, rings=6),
    ]
    EYES[side] = parts
# whiskers
WHISKERS = []
for s in (1, -1):
    for k in range(3):
        WHISKERS.append(rod("whisker", (s * 0.022, -0.31, 0.352 - k * 0.004),
                            (s * (0.105 + k * 0.006), -0.29 - k * 0.006, 0.362 - k * 0.012), 0.0012, WHISK))


# =====================================================================
# WEIGHTS: which bones move which bits of skin
# =====================================================================
def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length


def weigh(o, bones):
    groups = {b: o.vertex_groups.new(name=b) for b in bones}
    for v in o.data.vertices:
        p = o.matrix_world @ v.co
        ds = sorted(((seg_dist(p, *SEG[b]), b) for b in bones))[:3]
        ws = [(1.0 / (d + 0.004) ** 4, b) for d, b in ds]
        tot = sum(w for w, _ in ws)
        for w, b in ws:
            if w / tot > 0.02:
                groups[b].add([v.index], w / tot, "REPLACE")


def rigid(o, bone):
    g = o.vertex_groups.new(name=bone)
    g.add([v.index for v in o.data.vertices], 1.0, "REPLACE")


for o, bones in PIECES:
    weigh(o, bones)
for o in HEAD_ONLY + WHISKERS:
    rigid(o, "head")
for o in JAW_ONLY:
    rigid(o, "jaw")
for side in ("L", "R"):
    for o in EARS[side]:
        rigid(o, f"ear.{side}")
    for o in EYES[side]:
        rigid(o, f"eye.{side}")

# glue every piece into one mesh and hand it to the bones
meshes = [o for o in scene.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.join()
cat = bpy.context.object
cat.name = "CatBody"
cat.data.name = "CatBody"
mod = cat.modifiers.new("rig", "ARMATURE")
mod.object = arm_obj
cat.parent = arm_obj

# =====================================================================
# ANIMATIONS
# Poses are written as angles in degrees about the CAT's own axes:
#   pitch: + lifts a forward-pointing bone's tip / swings a leg forward
#   yaw:   + turns towards the cat's left
#   roll:  + leans to the cat's left
# =====================================================================
REST = {b.name: b.matrix_local.copy() for b in arm_data.bones}


def local_rot(bone, pitch=0.0, yaw=0.0, roll=0.0):
    R = (Matrix.Rotation(math.radians(yaw), 3, "Z")
         @ Matrix.Rotation(math.radians(-pitch), 3, "X")
         @ Matrix.Rotation(math.radians(roll), 3, "Y"))
    M = REST[bone].to_3x3()
    return (M.inverted() @ R @ M).to_quaternion()


def local_loc(bone, off):
    return REST[bone].to_3x3().inverted() @ Vector(off)


ALL = [b.name for b in arm_data.bones]


def make_action(name, frames):
    """frames: [(frame, {bone: (pitch, yaw, roll)}, root_offset_xyz)]"""
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    for frame, rots, root in frames:
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
        arm_obj.pose.bones["root"].location = local_loc("root", root)
        for b, ang in rots.items():
            arm_obj.pose.bones[b].rotation_quaternion = local_rot(b, *(list(ang) + [0, 0, 0])[:3])
        for b in ALL:
            pb = arm_obj.pose.bones[b]
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=b)
            pb.keyframe_insert("location", frame=frame, group=b)
    return act


def tail(base_pitch, curl, side, sway=0.0, phase=0.0):
    out = {}
    for i in range(6):
        out[f"tail{i}"] = (base_pitch if i == 0 else curl, side + sway * math.sin(phase - i * 0.6), 0)
    return out


def merge(*ds):
    out = {}
    for d in ds:
        for k, v in d.items():
            if k in out:
                out[k] = tuple(a + b for a, b in zip(out[k], v))
            else:
                out[k] = tuple(v)
    return out


# --- Idle: breathing, tail swishing, a little look around ---
fr = []
for f in range(0, 97, 4):
    t = f / 96 * 2 * math.pi
    fr.append((f, merge({"chest": (math.sin(t * 2) * 1.5, 0, 0), "neck": (-4, math.sin(t) * 10, 0), "head": (6, 0, math.sin(t) * 3)},
                        tail(0, 6, 0, 14, t * 2)), (0, 0, 0)))
make_action("Idle", fr)


# --- Walk: legs move one after another (back-left, front-left, back-right, front-right) ---
def gait(t, amp, lift, phases):
    rots = {}
    for side in ("L", "R"):
        for leg in ("f", "b"):
            ph = phases[leg + side]
            a = 2 * math.pi * (t + ph)
            sw = math.sin(a)
            up = max(0.0, math.cos(a))          # lifting while the leg swings forward
            if leg == "f":
                rots[f"arm.{side}"] = (amp * sw, 0, 0)
                rots[f"forearm.{side}"] = (-lift * 1.4 * up, 0, 0)
                rots[f"hand.{side}"] = (lift * 0.6 * up, 0, 0)
            else:
                rots[f"thigh.{side}"] = (amp * sw, 0, 0)
                rots[f"shin.{side}"] = (lift * up, 0, 0)
                rots[f"foot.{side}"] = (-lift * 0.8 * up, 0, 0)
    return rots


fr = []
for f in range(0, 25, 2):
    t = f / 24
    a = 2 * math.pi * t
    body = {"hips": (0, math.sin(a) * 2, math.sin(a) * 2), "chest": (0, -math.sin(a) * 2, -math.sin(a) * 2),
            "neck": (-6 + math.sin(a * 2) * 2, 0, 0), "head": (6 - math.sin(a * 2) * 2, 0, 0)}
    fr.append((f, merge(body, gait(t, 24, 40, {"bL": 0, "fL": 0.25, "bR": 0.5, "fR": 0.75}), tail(18, 4, 0, 10, a)),
               (0, 0, -abs(math.sin(a)) * 0.006)))
make_action("Walk", fr)

# --- Run: a bounding gallop, the back bending and stretching ---
fr = []
for f in range(0, 17, 2):
    t = f / 16
    a = 2 * math.pi * t
    body = {"hips": (math.sin(a) * 9, 0, 0), "chest": (-math.sin(a) * 9, 0, 0), "neck": (-12, 0, 0), "head": (10, 0, 0)}
    fr.append((f, merge(body, gait(t, 44, 60, {"fL": 0, "fR": 0.08, "bL": 0.5, "bR": 0.58}), tail(25, -2, 0, 6, a)),
               (0, 0, math.sin(a) * 0.018)))
make_action("Run", fr)


# --- Sit: haunches down, front legs straight, tail wrapped round the paws ---
def sit_pose(breath=0.0, extra=None):
    p = {
        "hips": (24, 0, 0), "spine": (3 + breath, 0, 0), "chest": (3, 0, 0),
        "neck": (-8, 0, 0), "head": (-18, 0, 0),
        "arm.L": (-30, 0, 0), "arm.R": (-30, 0, 0), "forearm.L": (0, 0, 0), "forearm.R": (0, 0, 0),
        "hand.L": (4, 0, 0), "hand.R": (4, 0, 0),
        "thigh.L": (22, 0, 4), "thigh.R": (22, 0, -4), "shin.L": (-100, 0, 0), "shin.R": (-100, 0, 0),
        "foot.L": (112, 0, 0), "foot.R": (112, 0, 0),
    }
    p = merge(p, tail(22, 0, 26))
    if extra:
        p = merge(p, extra)
    return p


fr = []
for f in range(0, 49, 8):
    b = math.sin(f / 48 * 2 * math.pi) * 1.5
    fr.append((f, sit_pose(b), (0, 0.0, -0.158)))
make_action("Sit", fr)


# --- Lie: tummy down, front paws out in front, back legs tucked ---
def lie_pose(head=(4, 0, 0), neck=(-4, 0, 0), curl=0, breath=0.0):
    p = {
        "hips": (0, curl, 0), "spine": (breath, curl, 0), "chest": (0, curl, 0),
        "neck": (neck[0], neck[1] + curl, 0), "head": head,
        "arm.L": (80, 0, 0), "arm.R": (80, 0, 0), "forearm.L": (6, 0, 0), "forearm.R": (6, 0, 0),
        "hand.L": (-10, 0, 0), "hand.R": (-10, 0, 0),
        "thigh.L": (72, 0, -14), "thigh.R": (72, 0, 14), "shin.L": (-122, 0, 0), "shin.R": (-122, 0, 0),
        "foot.L": (55, 0, 0), "foot.R": (55, 0, 0),
    }
    return merge(p, tail(-12, 0, 22 + curl * 0.5))


fr = []
for f in range(0, 49, 8):
    b = math.sin(f / 48 * 2 * math.pi) * 1.5
    fr.append((f, lie_pose(breath=b), (0, 0, -0.145)))
make_action("Lie", fr)

# --- Sleep: curled up, head tucked down on the paws ---
fr = []
for f in range(0, 97, 12):
    b = math.sin(f / 96 * 2 * math.pi) * 2.5
    fr.append((f, lie_pose(head=(-30, 18, 10), neck=(-28, 16), curl=10, breath=b), (0, 0, -0.15)))
make_action("Sleep", fr)

# --- Groom: sitting, licking a raised front paw ---
fr = []
for f in range(0, 25, 3):
    lick = math.sin(f / 24 * 4 * math.pi)
    extra = {"arm.R": (75, 8, 0), "forearm.R": (-125, 0, 0), "hand.R": (-30, 0, 0),
             "neck": (-14, -14, 0), "head": (-8 + lick * 7, -12, -10)}
    fr.append((f, sit_pose(0, extra), (0, 0.0, -0.158)))
make_action("Groom", fr)

# --- Meow: head up, mouth open, then closed again ---
fr = []
for f, o in ((0, 0), (5, 1), (14, 1), (22, 0), (24, 0)):
    fr.append((f, merge({"neck": (14 * o - 4, 0, 0), "head": (8 * o + 4, 0, 0), "jaw": (-28 * o, 0, 0), "chest": (3 * o, 0, 0)},
                        tail(0, 6, 0)), (0, 0, 0)))
make_action("Meow", fr)

# leave the rig in its rest pose for exporting
arm_obj.animation_data.action = bpy.data.actions["Idle"]
for pb in arm_obj.pose.bones:
    pb.location = (0, 0, 0)
    pb.rotation_quaternion = (1, 0, 0, 0)

bpy.ops.object.select_all(action="DESELECT")
bpy.ops.export_scene.gltf(
    filepath=OUT, export_format="GLB", export_yup=True, export_apply=False,
    export_skins=True, export_animations=True, export_animation_mode="ACTIONS",
    export_nla_strips=False, export_materials="EXPORT", use_selection=False,
)
print("WROTE", OUT, "actions:", sorted(a.name for a in bpy.data.actions))
