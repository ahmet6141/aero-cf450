"""
render_qa_sheets.py — Blender 4.5 compatible multi-angle Workbench QA contact sheets
(solid, random, wire) matching blender-asset-qa review_shots.py output.
"""
import math
import os
import bpy
import numpy as np
from mathutils import Vector

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RENDERS_DIR = os.path.join(ROOT_DIR, "renders")

DIRS = {
    "front": (0, -1, 0.15),
    "right": (1, 0, 0.15),
    "top": (0, -0.001, 1),
    "three_quarter": (1, -1, 0.6),
}


def get_bounds(obs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return (lo + hi) / 2, max((hi - lo).length / 2, 1e-3)


def render_sheet(obs, mode, out_path, res=768):
    sc = bpy.context.scene
    r, sh = sc.render, sc.display.shading
    for o in sc.objects:
        if o.type == "MESH":
            o.hide_render = o not in obs

    r.engine = "BLENDER_WORKBENCH"
    r.resolution_x = r.resolution_y = res
    r.resolution_percentage = 100
    r.film_transparent = False
    r.image_settings.file_format = "PNG"
    sh.light = "STUDIO"
    sh.show_cavity = mode in ("solid", "wire")
    sh.show_object_outline = True
    sh.color_type = {"random": "RANDOM", "wire": "OBJECT"}.get(mode, "SINGLE")

    temp = []
    if mode == "wire":
        wire_t = get_bounds(obs)[1] * 0.005
        for o in obs:
            w = o.copy()
            w.data = o.data
            w.modifiers.new("QA_Wire", "WIREFRAME").thickness = wire_t
            w.color = (0, 0, 0, 1)
            sc.collection.objects.link(w)
            temp.append(w)
            o.color = (0.82, 0.82, 0.82, 1)

    cam_data = bpy.data.cameras.new("QA_Cam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("QA_Cam", cam_data)
    sc.collection.objects.link(cam)
    temp.append(cam)
    sc.camera = cam

    center, radius = get_bounds(obs)
    fov = 2 * math.atan(cam_data.sensor_width / (2 * cam_data.lens))
    dist = radius / math.sin(fov / 2) * 1.05
    cam_data.clip_end = dist * 4
    cam_data.clip_start = dist / 1000

    views = ["front", "right", "top", "three_quarter"]
    imgs = []
    for v in views:
        d = Vector(DIRS[v]).normalized()
        cam.location = center + d * dist
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        p = os.path.splitext(out_path)[0] + f"_{v}.png"
        r.filepath = p
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(p, check_existing=False)
        a = np.empty(res * res * 4, dtype=np.float32)
        im.pixels.foreach_get(a)
        imgs.append(a.reshape(res, res, 4))
        bpy.data.images.remove(im)
        os.remove(p)

    sheet = np.empty((2 * res, 2 * res, 4), dtype=np.float32)
    for i, a in enumerate(imgs):
        rr, cc = 1 - i // 2, i % 2
        sheet[rr * res:(rr + 1) * res, cc * res:(cc + 1) * res] = a
    im = bpy.data.images.new("QA_Sheet", 2 * res, 2 * res, alpha=True)
    im.pixels.foreach_set(sheet.ravel())
    im.filepath_raw = out_path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)

    for o in temp:
        cd = o.data if o.type == "CAMERA" else None
        bpy.data.objects.remove(o, do_unlink=True)
        if cd:
            bpy.data.cameras.remove(cd)


def main():
    obs = list(bpy.data.collections["Printable_Frame"].objects)
    for mode in ("solid", "random", "wire"):
        out_p = os.path.join(RENDERS_DIR, f"qa_{mode}_sheet.png")
        render_sheet(obs, mode, out_p, res=768)
        print(f"[OK] Rendered {out_p}")


if __name__ == "__main__":
    main()
