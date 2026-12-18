#!/usr/bin/env python3
"""Render Social Bridge promo Short using real-3D Blender animation."""
import bpy, math

# ---- Settings ----
W, H = 1080, 1920      # 9:16 Short
FPS = 30
SECS = 30
OUT = "/storage/emulated/0/social-bridge/scripts/social_bridge_ad.mp4"

bpy.context.scene.render.resolution_x = W
bpy.context.scene.render.resolution_y = H
bpy.context.scene.render.fps = FPS
bpy.context.scene.frame_end = SECS * FPS
bpy.context.scene.render.image_settings.file_format = "FFMPEG"
bpy.context.scene.render.ffmpeg.format = "MPEG4"
bpy.context.scene.render.filepath = OUT

# Clear default
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()

# ---- Camera ----
cam = bpy.data.cameras.new("Cam")
cam_obj = bpy.data.objects.new("Cam", cam)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = (0, -4, 3)
cam_obj.rotation_euler = (math.radians(75), 0, 0)
bpy.context.scene.camera = cam_obj

# ---- Lights ----
bpy.ops.object.light_add(type="SUN", location=(5, -5, 8))
sun = bpy.context.active_object
sun.data.energy = 3
bpy.ops.object.light_add(type="POINT", location=(-5, 5, 5))
pt = bpy.context.active_object
pt.data.energy = 100

# ---- Phone model (low poly clay) ----
def make_phone():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    phone = bpy.context.active_object
    phone.name = "Phone"
    phone.scale = (0.42, 0.72, 0.08)
    bpy.ops.object.shade_smooth()
    return phone

phone = make_phone()

# ---- Floor ----
bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, -0.5))
floor = bpy.context.active_object
floor.name = "Floor"

# ---- Animate phone float ----
phone.keyframe_insert(data_path="location", frame=1)
phone.keyframe_insert(data_path="rotation_euler", frame=1)
phone.location = (0, 0, 1.2)
phone.rotation_euler = (math.radians(10), math.radians(5), 0)
phone.keyframe_insert(data_path="location", frame=SECS * FPS // 2)
phone.keyframe_insert(data_path="rotation_euler", frame=SECS * FPS // 2)
phone.location = (0, 0, 1.2)
phone.rotation_euler = (math.radians(-5), math.radians(-5), 0)
phone.keyframe_insert(data_path="location", frame=SECS * FPS)
phone.keyframe_insert(data_path="rotation_euler", frame=SECS * FPS)

# ---- Logo orbit group ----
orbit = bpy.data.objects.new("Orbit", None)
bpy.context.collection.objects.link(orbit)

logos = ["YouTube", "Instagram", "TikTok", "X", "Facebook"]
for i, name in enumerate(logos):
    angle = i * 2 * math.pi / len(logos)
    x = math.cos(angle) * 1.6
    y = math.sin(angle) * 1.6
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.18, location=(x, y, 1.2))
    obj = bpy.context.active_object
    obj.name = f"Logo_{name}"
    obj.parent = orbit
    obj.rotation_euler = (0, 0, angle)
    obj.keyframe_insert(data_path="rotation_euler", frame=1)

orbit.rotation_euler = (0, 0, 0)
orbit.keyframe_insert(data_path="rotation_euler", frame=1)
orbit.rotation_euler = (0, 0, math.radians(360))
orbit.keyframe_insert(data_path="rotation_euler", frame=SECS * FPS)

# ---- Text cards (floating) ----
cards = [
    ("TikTok publishing — NEW", 0, 3*FPS),
    ("20+ AI providers — free models", 3*FPS, 6*FPS),
    ("Comment 'free' -> auto-reply + DM", 6*FPS, 9*FPS),
    ("Web dashboard + MCP server", 9*FPS, 12*FPS),
    ("FREE FOREVER. NO SUBSCRIPTION.", 12*FPS, 15*FPS),
]

for text, start, end in cards:
    bpy.ops.object.text_add(location=(0, 1.2, 1.5))
    txt = bpy.context.active_object
    txt.data.body = text
    txt.data.size = 0.6
    txt.data.extrude = 0.02
    txt.name = f"Card_{text[:10]}"
    txt.keyframe_insert(data_path="hide_render", frame=start)
    txt.hide_render = False
    txt.keyframe_insert(data_path="hide_render", frame=start+1)
    txt.keyframe_insert(data_path="hide_render", frame=end-1)
    txt.hide_render = True
    txt.keyframe_insert(data_path="hide_render", frame=end)

# ---- Render ----
bpy.context.scene.render.filepath = OUT
bpy.ops.render.render(animation=True)
print(f"Rendered: {OUT}")
