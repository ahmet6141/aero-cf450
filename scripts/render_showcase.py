"""
render_showcase.py — Photorealistic Cycles OPTIX (RTX 5060 Ti) Studio Renders for AERO-CF450 v2
Run via: blender --factory-startup -b cad/aero_cf450_assembly.blend -P scripts/render_showcase.py
"""

import math
import os

import bmesh
import bpy
from mathutils import Euler, Vector

MM = 0.001
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RENDERS_DIR = os.path.join(ROOT_DIR, "renders")
STL_DIR = os.path.join(ROOT_DIR, "cad", "stl")


def setup_cycles_optix(sc, res_x=1600, res_y=1000, samples=96):
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 4
    sc.cycles.transmission_bounces = 6

    # Configure RTX 5060 Ti OPTIX GPU
    try:
        cprefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            cprefs.compute_device_type = dev_type
            cprefs.get_devices()
            gpu_devs = [d for d in cprefs.devices if d.type == dev_type]
            if gpu_devs:
                for d in cprefs.devices:
                    d.use = (d.type == dev_type)
                sc.cycles.device = "GPU"
                print(f"[CYCLES] Using {dev_type}: {[d.name for d in gpu_devs]}")
                break
        else:
            sc.cycles.device = "CPU"
            print("[CYCLES] No GPU device found, using CPU")
    except Exception as e:
        sc.cycles.device = "CPU"
        print(f"[CYCLES] GPU setup fallback to CPU: {e}")

    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False

    # AgX Photographic Color Management
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = 0.15

    # Studio World
    if sc.world is None:
        sc.world = bpy.data.worlds.new("StudioWorld")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.72, 0.76, 0.81, 1.0)
        bg.inputs["Strength"].default_value = 0.38

    # Studio Softbox 3-Point Lighting
    for o in list(sc.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o, do_unlink=True)

    def add_area(name, loc, target, energy, size, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        sc.collection.objects.link(lobj)
        lobj.location = loc
        direction = (Vector(target) - Vector(loc)).normalized()
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lobj

    add_area("KeySoftbox", (0.85, 0.75, 0.92), (0.0, 0.0, 0.01), 42.0, 0.95, (1.0, 0.98, 0.95))
    add_area("FillSoftbox", (-0.95, 0.65, 0.55), (0.0, 0.0, 0.01), 18.0, 1.35, (0.88, 0.93, 1.0))
    add_area("RimKicker", (0.15, -1.05, 0.78), (0.0, 0.0, 0.02), 34.0, 0.85, (1.0, 0.96, 0.90))
    add_area("BottomBounce", (0.0, 0.20, -0.85), (0.0, 0.0, 0.0), 14.0, 1.40, (0.94, 0.96, 1.0))


def make_studio_floor(sc, z_mm=-78.2):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=64, radius1=1.6, radius2=1.6, depth=0.004)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, (z_mm - 2.0) * MM), verts=bm.verts[:])
    me = bpy.data.meshes.new("StudioFloorMesh")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("StudioFloor", me)
    sc.collection.objects.link(ob)
    mat = bpy.data.materials.new("StudioFloorMat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.56, 0.60, 0.65, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.72
        bsdf.inputs["Metallic"].default_value = 0.0
    ob.data.materials.append(mat)
    return ob


def make_camera(sc, name="ShowcaseCam", lens=45.0):
    cam_data = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.005
    cam_data.clip_end = 20.0
    cam = bpy.data.objects.get(name) or bpy.data.objects.new(name, cam_data)
    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def aim_camera(cam, eye, target):
    cam.location = Vector(eye)
    direction = (Vector(target) - Vector(eye)).normalized()
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def set_collection_vis(col_name, hide):
    col = bpy.data.collections.get(col_name)
    if not col:
        return
    for o in col.objects:
        o.hide_render = hide


def tile_images(paths, out_path, cols=2, w=750, h=750):
    import numpy as np
    rows = math.ceil(len(paths) / cols)
    sheet = np.full((rows * h, cols * w, 4), 0.75, dtype=np.float32)
    sheet[:, :, 3] = 1.0
    for i, p in enumerate(paths):
        im = bpy.data.images.load(p, check_existing=False)
        a = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(a)
        bpy.data.images.remove(im)
        rr = rows - 1 - (i // cols)
        cc = i % cols
        sheet[rr * h:(rr + 1) * h, cc * w:(cc + 1) * w] = a.reshape(h, w, 4)
    out_im = bpy.data.images.new("TileOut", cols * w, rows * h, alpha=True)
    out_im.pixels.foreach_set(sheet.ravel())
    out_im.filepath_raw = out_path
    out_im.file_format = "PNG"
    out_im.save()
    bpy.data.images.remove(out_im)


def main():
    os.makedirs(RENDERS_DIR, exist_ok=True)
    sc = bpy.context.scene
    setup_cycles_optix(sc, 1600, 1000, samples=96)
    cam = make_camera(sc, lens=46.0)
    floor_ob = make_studio_floor(sc, z_mm=-78.2)

    # 1. HERO ASSEMBLED (Studio Floor + Full Electronics + Hardware + Twisted 3D Props + Decals)
    set_collection_vis("Printable_Frame", False)
    set_collection_vis("Electronics_Reference", False)
    set_collection_vis("Showcase_Decals", False)
    floor_ob.hide_render = False
    aim_camera(cam, (0.46, 0.48, 0.25), (0.0, 0.0, 0.0))
    sc.render.filepath = os.path.join(RENDERS_DIR, "hero_assembled.png")
    bpy.ops.render.render(write_still=True)

    # Hide floor for floating exploded & underside views
    floor_ob.hide_render = True

    # 2. EXPLODED VIEW
    saved_locs = {o.name: o.location.copy() for o in sc.objects if o.type == "MESH"}

    def shift(name_prefix, dx, dy, dz):
        for o in sc.objects:
            if o.name.startswith(name_prefix):
                o.location += Vector((dx * MM, dy * MM, dz * MM))

    shift("05a_landing_arch", 0, 0, -45)
    shift("05b_skid_runner_R", 36, 0, -80)
    shift("05b_skid_runner_L", -36, 0, -80)
    shift("HW_RunBolt_96", 36, 0, -80)
    shift("HW_RunBolt_-96", -36, 0, -80)
    shift("Ref_Battery", 0, 0, -28)
    shift("Ref_LiPo_Strap", 0, 0, -28)
    shift("Ref_Optical", 0, 0, -20)
    shift("07_nose_camera_pod", 0, 46, 0)
    shift("Ref_Nose_Camera", 0, 46, 0)
    shift("Ref_Cam_", 0, 46, 0)
    shift("Ref_XT60", 0, -28, 0)
    shift("Ref_ELRS_TAnt", 0, -28, 0)
    shift("Ref_ESC", 0, 0, 22)
    shift("Ref_FC", 0, 0, 36)
    shift("Ref_VTX", -18, 0, 22)
    shift("Ref_ELRS_RX", 18, 0, 22)
    shift("Ref_Cap", 0, 0, 22)
    shift("Ref_Buzzer", 0, 0, 22)
    shift("02_upper_deck", 0, 0, 58)
    shift("HW_DeckBolt", 0, 0, 58)
    shift("Ref_Pi_", 0, 0, 74)
    shift("Ref_5V_UBEC", 0, 0, 74)
    shift("03_aero_canopy", 0, 0, 120)
    shift("HW_CanopyBolt", 0, 0, 120)
    shift("06_gps_mast", 0, 0, 115)
    shift("Ref_M10_GPS", 0, 0, 130)
    shift("Ref_GPS_Patch", 0, 0, 130)
    for tag, sx, sy in [("FR", 1, 1), ("FL", -1, 1), ("RL", -1, -1), ("RR", 1, -1)]:
        shift(f"04_cf_truss_arm_{tag}", sx * 38, sy * 38, 0)
        shift(f"HW_ArmBolt_{tag}", sx * 38, sy * 38, 0)
        shift(f"Ref_NavLED_{tag}", sx * 38, sy * 38, 0)
        shift(f"Ref_MotorBase_{tag}", sx * 38, sy * 38, 30)
        shift(f"Ref_MotorStator_{tag}", sx * 38, sy * 38, 30)
        shift(f"Ref_MotorBell_{tag}", sx * 38, sy * 38, 30)
        shift(f"Ref_MotorCrown_{tag}", sx * 38, sy * 38, 30)
        shift(f"Ref_Prop_{tag}", sx * 38, sy * 38, 60)

    aim_camera(cam, (0.68, 0.62, 0.40), (0.0, 0.0, 0.035))
    sc.render.filepath = os.path.join(RENDERS_DIR, "exploded_view.png")
    bpy.ops.render.render(write_still=True)

    # Restore locations
    for o in sc.objects:
        if o.name in saved_locs:
            o.location = saved_locs[o.name]

    # 3. BOTTOM & INTERIOR CLOSE-UP SHEET
    sc.render.resolution_x = 750
    sc.render.resolution_y = 750
    cam.data.lens = 50.0

    for o in sc.objects:
        if o.name.startswith(("03_aero_canopy", "DC_Canopy", "HW_CanopyBolt", "Ref_Prop", "Ref_Motor")):
            o.hide_render = True
        if o.name.startswith(("02_upper_deck", "HW_DeckBolt", "06_gps_mast", "Ref_Pi", "Ref_5V", "Ref_M10", "Ref_GPS")):
            o.location += Vector((0.0, 0.0, 65.0 * MM))
    aim_camera(cam, (0.24, 0.22, 0.24), (0.0, 0.0, 0.03))
    p_int = os.path.join(RENDERS_DIR, "_tmp_interior.png")
    sc.render.filepath = p_int
    bpy.ops.render.render(write_still=True)

    for o in sc.objects:
        if o.name in saved_locs:
            o.location = saved_locs[o.name]
        o.hide_render = False
        if o.name == "StudioFloor" or o.name.startswith(("05a_landing_arch", "05b_skid_runner", "HW_RunBolt", "Ref_Battery", "Ref_LiPo_Strap", "Ref_Prop")):
            o.hide_render = True
    aim_camera(cam, (0.18, 0.18, -0.27), (0.0, 0.01, 0.0))
    p_bot = os.path.join(RENDERS_DIR, "_tmp_bottom.png")
    sc.render.filepath = p_bot
    bpy.ops.render.render(write_still=True)

    tile_images([p_int, p_bot], os.path.join(RENDERS_DIR, "bottom_and_interior.png"), cols=2, w=750, h=750)
    for tmp in (p_int, p_bot):
        if os.path.exists(tmp):
            os.remove(tmp)

    # 4. PRINT BED LAYOUT (3x 220x220 mm PEI plates)
    for o in list(sc.objects):
        if o.type == "MESH":
            bpy.data.objects.remove(o, do_unlink=True)

    bm_bed = bmesh.new()
    bmesh.ops.create_cube(bm_bed, size=1.0)
    bmesh.ops.scale(bm_bed, vec=(220.0 * MM, 220.0 * MM, 2.0 * MM), verts=bm_bed.verts[:])
    bmesh.ops.translate(bm_bed, vec=(0.0, 0.0, -1.2 * MM), verts=bm_bed.verts[:])
    bed_mesh = bpy.data.meshes.new("PrintBed220")
    bm_bed.to_mesh(bed_mesh)
    bm_bed.free()
    bed_ob = bpy.data.objects.new("PrintBed220", bed_mesh)
    sc.collection.objects.link(bed_ob)
    bed_mat = bpy.data.materials.new("Bed_PEI")
    bed_mat.use_nodes = True
    bsdf = bed_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.76, 0.72, 0.56, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.45
    bed_ob.data.materials.append(bed_mat)

    bed_ob2 = bed_ob.copy()
    bed_ob2.data = bed_ob.data.copy()
    sc.collection.objects.link(bed_ob2)
    bed_ob3 = bed_ob.copy()
    bed_ob3.data = bed_ob.data.copy()
    sc.collection.objects.link(bed_ob3)
    bed_ob.location = (-240.0 * MM, 0.0, 0.0)
    bed_ob2.location = (0.0, 0.0, 0.0)
    bed_ob3.location = (+240.0 * MM, 0.0, 0.0)

    placements = [
        ("01_lower_chassis.stl", (-272.0, 0.0, 0.0), 0.0, "CF_Twill_Chassis"),
        ("06_gps_mast.stl", (-165.0, -45.0, 0.0), 0.0, "CF_Slate_Structure"),
        ("07_nose_camera_pod.stl", (-165.0, 45.0, 0.0), 0.0, "CF_3K_Canopy"),
        ("02_upper_deck.stl", (-52.0, 0.0, 0.0), 0.0, "CF_Slate_Structure"),
        ("03_aero_canopy.stl", (52.0, 0.0, 0.0), 0.0, "CF_3K_Canopy"),
        ("04_cf_truss_arm_x4.stl", (240.0, 76.0, 0.0), 0.0, "CF_Twill_Chassis"),
        ("05b_skid_runner_x2.stl", (240.0, 38.0, 0.0), 90.0, "CF_Twill_Chassis"),
        ("05b_skid_runner_x2.stl", (240.0, 12.0, 0.0), 90.0, "CF_Twill_Chassis"),
        ("05a_landing_arch_x2.stl", (240.0, -56.0, 0.0), 0.0, "CF_Slate_Structure"),
    ]

    for fname, (px, py, pz), rotz, mname in placements:
        bpy.ops.wm.stl_import(filepath=os.path.join(STL_DIR, fname), global_scale=0.001)
        imp = bpy.context.selected_objects[0]
        imp.rotation_euler = Euler((0.0, 0.0, math.radians(rotz)), "XYZ")
        imp.location = (px * MM, py * MM, pz * MM)
        m = bpy.data.materials.get(mname)
        if m:
            imp.data.materials.append(m)

    sc.render.resolution_x = 1600
    sc.render.resolution_y = 650
    cam.data.lens = 35.0
    aim_camera(cam, (0.0, -0.34, 0.82), (0.0, 0.0, 0.0))
    sc.render.filepath = os.path.join(RENDERS_DIR, "print_bed_layout.png")
    bpy.ops.render.render(write_still=True)
    print("[OK] Rendered Cycles OPTIX showcase images to:", RENDERS_DIR)


if __name__ == "__main__":
    main()
