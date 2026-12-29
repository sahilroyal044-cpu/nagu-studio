"""NAGU AI VIDEO STUDIO 2.0 - Step 1: a 5 second 3D test clip of Nagu."""
import math
import os
import subprocess

import bpy
from mathutils import Vector

FPS = 24
FRAMES = int(os.environ.get("NAGU_FRAMES", FPS * 5))
OUT = os.path.abspath("out")


def color(hex_code):
    """Hex colour to Blender's linear RGBA."""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(lin(int(hex_code[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)


def material(name, hex_code, roughness=0.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = color(hex_code)
    shader.inputs["Roughness"].default_value = roughness
    return mat


def sphere(name, mat, location, scale, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1)
    obj = bpy.context.object
    obj.name = name
    obj.location = location
    obj.scale = scale
    obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    obj.parent = parent
    return obj


def tube(name, mat, points, radii, thickness, parent=None):
    """A smooth round tube through the points; radii taper it."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = thickness
    curve.bevel_resolution = 8
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for p, co, r in zip(spline.points, points, radii):
        p.co = (co[0], co[1], co[2], 1)
        p.radius = r
    curve.materials.append(mat)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj


def move_tube(obj, points):
    for p, co in zip(obj.data.splines[0].points, points):
        p.co = (co[0], co[1], co[2], 1)


def smooth_path(keys, steps=14):
    """Catmull-Rom curve through the key points."""
    keys = [Vector(k) for k in keys]
    keys = [keys[0]] + keys + [keys[-1]]
    path = []
    for i in range(1, len(keys) - 2):
        a, b, c, d = keys[i - 1:i + 3]
        for s in range(steps):
            t = s / steps
            path.append(0.5 * (2 * b + (c - a) * t
                               + (2 * a - 5 * b + 4 * c - d) * t * t
                               + (3 * b - a - 3 * c + d) * t ** 3))
    path.append(keys[-2])
    return path


# ---------- Scene ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

green = material("green", "35D12F", 0.35)
dark_green = material("dark_green", "1E9C27")
yellow = material("yellow", "FFD93B")
white = material("white", "FFFFFF", 0.2)
black = material("black", "101010", 0.15)
red = material("red", "E5202E", 0.3)
mouth_red = material("mouth", "5A0D18")
ground_mat = material("ground", "E8B96A", 0.9)
leaf = material("leaf", "4FA83D", 0.8)

# Ground and a few bushes
bpy.ops.mesh.primitive_plane_add(size=200)
bpy.context.object.data.materials.append(ground_mat)
for x, y, r in [(-3.2, 6, 1.3), (3.0, 8, 1.7), (-1.0, 12, 1.5), (5.0, 14, 2.2)]:
    sphere("bush", leaf, (x, y, r * 0.45), (r, r, r * 0.8))

# ---------- Nagu ----------
# Coiled tail: two turns, thin at the tip, ending at the back of the coil
coil, coil_r = [], []
N = 160
for i in range(N + 1):
    t = i / N
    angle = math.pi / 2 - (1 - t) * 4 * math.pi
    radius = 1.35 - 0.8 * t
    coil.append((radius * math.cos(angle), radius * math.sin(angle), 0.24 + 0.5 * t))
    coil_r.append(min(1.0, 0.15 + t * 4))
tube("coil", green, coil, coil_r, 0.3)


def neck_points(sway):
    return smooth_path([
        coil[-1],
        (sway * 0.2, 0.40, 1.20),
        (sway * 0.6, 0.02, 1.70),
        (sway * 0.8, 0.05, 2.20),
        (sway, -0.02, 2.65),
    ])


def belly_points(neck):
    return [p + Vector((0, -0.13, 0)) for p in neck[8:]]


start = neck_points(0)
neck = tube("neck", green, start, [1.0] * len(start), 0.31)
belly = tube("belly", yellow, belly_points(start), [1.0] * (len(start) - 8), 0.22)

head = bpy.data.objects.new("head", None)
scene.collection.objects.link(head)
head.location = (0, -0.02, 2.82)

sphere("skull", green, (0, 0, 0), (0.78, 0.68, 0.64), head)
sphere("spot", dark_green, (0, 0.05, 0.60), (0.22, 0.26, 0.07), head)

eyes = []
for side in (-1, 1):
    eyes.append([
        sphere("eye", white, (0.31 * side, -0.50, 0.25), (0.26, 0.26, 0.28), head),
        sphere("pupil", black, (0.29 * side, -0.73, 0.24), (0.13, 0.10, 0.15), head),
        sphere("glint", white, (0.24 * side, -0.835, 0.31), (0.04, 0.025, 0.04), head),
    ])
    sphere("nostril", black, (0.09 * side, -0.675, -0.03), (0.025, 0.02, 0.025), head)

mouth = sphere("mouth", mouth_red, (0, -0.60, -0.23), (0.30, 0.10, 0.04), head)


def tongue_points(out):
    base = Vector((0, -0.62, -0.25))
    mid = base + Vector((0, -0.38, -0.12)) * out
    tips = [mid + Vector((0.11 * s, -0.16, -0.03)) * out for s in (-1, 1)]
    return [base, mid], [[mid, tip] for tip in tips]


stem, prongs = tongue_points(1)
tongue = [tube("tongue", red, stem, [1.0, 0.8], 0.05, head)]
tongue += [tube("prong", red, p, [0.8, 0.25], 0.045, head) for p in prongs]


def pose(frame):
    t = frame / FPS
    sway = 0.16 * math.sin(t * math.pi * 0.8)
    points = neck_points(sway)
    move_tube(neck, points)
    move_tube(belly, belly_points(points))
    head.location = (sway, -0.02, 2.82 + 0.05 * math.sin(t * math.pi * 1.6))
    head.rotation_euler = (0, sway * 0.6, 0)

    # Blink twice
    closed = any(abs(t - b) < 0.09 for b in (1.3, 3.6))
    for eye, pupil, glint in eyes:
        eye.scale.z = 0.04 if closed else 0.28
        pupil.hide_render = glint.hide_render = closed

    # Mouth moves as if talking between 1.8s and 3.2s
    talking = 1.8 < t < 3.2
    mouth.scale.z = 0.04 + (0.13 * abs(math.sin(t * 14)) if talking else 0)

    # Tongue flicks
    flick = max((math.sin(math.pi * (t - s) / 0.6) for s in (0.5, 4.0)
                 if s < t < s + 0.6), default=0)
    flick *= 1 + 0.15 * math.sin(t * 50)
    stem, prongs = tongue_points(flick)
    for obj, pts in zip(tongue, [stem] + prongs):
        move_tube(obj, pts)
        obj.hide_render = flick < 0.05


# ---------- Camera, light, sky ----------
cam_data = bpy.data.cameras.new("cam")
cam_data.lens = 70
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
cam.location = (0, -12.6, 3.1)
cam.rotation_euler = (Vector((0, 0, 1.75)) - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam

for name, energy, angles in [("sun", 3.0, (50, 0, -30)), ("fill", 0.8, (65, 0, 45))]:
    light = bpy.data.lights.new(name, "SUN")
    light.energy = energy
    light.angle = math.radians(12)
    obj = bpy.data.objects.new(name, light)
    scene.collection.objects.link(obj)
    obj.rotation_euler = [math.radians(a) for a in angles]

scene.world = bpy.data.worlds.new("sky")
scene.world.use_nodes = True
sky = scene.world.node_tree.nodes["Background"]
sky.inputs["Color"].default_value = color("8FD3FF")
sky.inputs["Strength"].default_value = 0.8

# ---------- Render ----------
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.use_persistent_data = True
scene.render.resolution_x = 720
scene.render.resolution_y = 1280
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "Standard"

os.makedirs(OUT, exist_ok=True)
for frame in range(FRAMES):
    pose(frame)
    scene.render.filepath = os.path.join(OUT, f"frame_{frame:04d}.png")
    bpy.ops.render.render(write_still=True)
    print(f"NAGU frame {frame + 1}/{FRAMES} done", flush=True)

subprocess.run([
    "ffmpeg", "-y", "-framerate", str(FPS), "-i", os.path.join(OUT, "frame_%04d.png"),
    "-vf", "scale=1080:1920:flags=lanczos,format=yuv420p",
    "-c:v", "libx264", "-crf", "18", "-movflags", "+faststart", "nagu_test.mp4",
], check=True)
print("Video ready: nagu_test.mp4")
