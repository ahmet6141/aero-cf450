"""
AERO-CF450 v2 Pro Aerospace Edition
===================================
Parametric 100% 3D-Printable Carbon-Fiber Filament Quadcopter Platform
Integrated with Blender Skills Repo (apply_stack, smart_material, decal, qa_check),
DECALmachine Aircraft stencils, procedural 3K Carbon PBR shaders, real M3 hardware,
vented 2810 brushless motors, and twisted 3D airfoil 10x4.5" propellers.

Runs inside Blender 4.5+ headless (`blender --factory-startup -b -P build_aero_cf450.py`).
Works internally in meters (MM = 0.001) and exports binary STLs in exact millimeters.
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

MM = 0.001

# Add Blender Skills scripts to path
SKILLS_ROOT = r"C:\Users\ahmet\.gemini\config\skills"
for skill_dir in (
    "blender-hardsurface-modeling",
    "blender-texturing",
    "blender-pbr-materials",
    "blender-asset-qa",
):
    p = os.path.join(SKILLS_ROOT, skill_dir, "scripts")
    if p not in sys.path:
        sys.path.insert(0, p)

import apply_stack  # noqa: E402
import decal as skill_decal  # noqa: E402
from mathutils.kdtree import KDTree  # noqa: E402

DECALMACHINE_AIRCRAFT = r"C:\Users\ahmet\AppData\Roaming\Blender Foundation\Blender\4.5\scripts\addons\DECALmachine\assets\Decals\Aircraft"

# =============================================================================
# CENTRALIZED PARAMETRIC DIMENSIONS (all lengths in mm before * MM)
# =============================================================================
PARAMS = {
    "wheelbase_diag_mm": 450.0,        # 225 mm motor radius -> 10" prop (R=127 mm)
    "prop_diameter_mm": 254.0,         # 10x4.5 propeller
    "arm_angle_deg": 45.0,
    # Arm socket interface
    "socket_r_inner_mm": 58.0,
    "socket_r_outer_mm": 74.0,
    "socket_w_mm": 28.4,               # 0.2 mm/side slip fit over 28.0 mm tenon
    "socket_h_mm": 16.4,               # 0.2 mm/side slip fit over 16.0 mm tenon
    "tenon_w_mm": 28.0,
    "tenon_h_mm": 16.0,
    "arm_z_bottom_mm": 5.2,            # socket floor at z=5.0 mm
    # Fasteners (3D-print calibrated)
    "m3_clear_d_mm": 3.3,
    "m3_insert_d_mm": 4.2,
    "m3_nut_flat_mm": 5.8,
    "m25_clear_d_mm": 2.7,
    "m2_clear_d_mm": 2.2,
    # Chassis envelope
    "chassis_len_mm": 188.0,           # y in [-94, +94]
    "chassis_waist_w_mm": 108.0,       # x in [-54, +54]
    "chassis_tip_w_mm": 54.0,          # x in [-27, +27] at y=+-94
    "chassis_h_mm": 26.0,              # z in [0, 26]
    "chassis_floor_mm": 3.2,
    # Upper deck & canopy
    "upper_z_mm": 26.0,
    "upper_plate_h_mm": 2.8,
    "upper_rim_h_mm": 11.0,
    "canopy_h_mm": 35.0,
    # Wide-stance anti-tip landing system (192 mm track, 51 deg roll margin, 51 mm LiPo portal)
    "skid_x_mm": 30.5,
    "arch_y_mm": 57.0,                 # symmetric +-57 mm front/rear arches
    "skid_track_half_mm": 96.0,        # 192 mm center-to-center track (210 mm outer)
    "skid_height_mm": 78.0,            # 78 mm ground clearance under chassis
    "skid_len_mm": 198.0,
}

R_MOTOR = (PARAMS["wheelbase_diag_mm"] * 0.5) * MM
MOTOR_POSITIONS = [
    ("FR", +1, +1),
    ("FL", -1, +1),
    ("RL", -1, -1),
    ("RR", +1, -1),
]

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CAD_DIR = os.path.join(ROOT_DIR, "cad")
STL_DIR = os.path.join(CAD_DIR, "stl")
TEX_DECAL_DIR = os.path.join(ROOT_DIR, "textures", "decals")
BLEND_PATH = os.path.join(CAD_DIR, "aero_cf450_assembly.blend")


# =============================================================================
# SCENE & PBR MATERIAL LIBRARY (blender-pbr-materials rules)
# =============================================================================
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


def ensure_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def make_carbon_pbr(name, base_rgb=(0.032, 0.036, 0.042), weave_scale=180.0, coat=0.22, rough=0.34, style="twill"):
    """Procedural 3K Twill / Forged Carbon-Fiber PBR shader (dielectric Metallic=0)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Specular IOR Level"].default_value = 0.55
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.16

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    if style == "twill":
        # Diagonal 3K twill weave using rotated wave/checker pattern
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(45.0))
        nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

        wave_u = nt.nodes.new("ShaderNodeTexWave")
        wave_u.wave_type = "BANDS"
        wave_u.bands_direction = "X"
        wave_u.wave_profile = "SIN"
        wave_u.inputs["Scale"].default_value = weave_scale
        wave_u.inputs["Distortion"].default_value = 0.4
        nt.links.new(mapping.outputs["Vector"], wave_u.inputs["Vector"])

        wave_v = nt.nodes.new("ShaderNodeTexWave")
        wave_v.wave_type = "BANDS"
        wave_v.bands_direction = "Y"
        wave_v.wave_profile = "SIN"
        wave_v.inputs["Scale"].default_value = weave_scale
        wave_v.inputs["Distortion"].default_value = 0.4
        nt.links.new(mapping.outputs["Vector"], wave_v.inputs["Vector"])

        mix_pat = nt.nodes.new("ShaderNodeMix")
        mix_pat.data_type = "FLOAT"
        mix_pat.inputs["Factor"].default_value = 0.5
        nt.links.new(wave_u.outputs["Fac"], mix_pat.inputs["A"])
        nt.links.new(wave_v.outputs["Fac"], mix_pat.inputs["B"])
        pat_out = mix_pat.outputs["Result"]
    else:
        # Fine authentic forged carbon micro-flake Voronoi (1.5-3 mm flakes)
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.feature = "F1"
        vor.inputs["Scale"].default_value = weave_scale * 4.2
        nt.links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])
        pat_out = vor.outputs["Color"]

    # Color modulation (subtle charcoal-to-graphite fiber sheen)
    ramp_col = nt.nodes.new("ShaderNodeValToRGB")
    ramp_col.color_ramp.elements[0].position = 0.25
    ramp_col.color_ramp.elements[0].color = (base_rgb[0] * 0.82, base_rgb[1] * 0.82, base_rgb[2] * 0.82, 1.0)
    ramp_col.color_ramp.elements[1].position = 0.80
    ramp_col.color_ramp.elements[1].color = (base_rgb[0] * 1.22, base_rgb[1] * 1.22, base_rgb[2] * 1.22, 1.0)
    nt.links.new(pat_out, ramp_col.inputs["Fac"])
    nt.links.new(ramp_col.outputs["Color"], bsdf.inputs["Base Color"])

    # Roughness variation (+-0.08)
    ramp_r = nt.nodes.new("ShaderNodeMapRange")
    ramp_r.inputs["To Min"].default_value = max(0.15, rough - 0.08)
    ramp_r.inputs["To Max"].default_value = min(0.85, rough + 0.09)
    nt.links.new(pat_out, ramp_r.inputs["Value"])
    nt.links.new(ramp_r.outputs["Result"], bsdf.inputs["Roughness"])

    # Subtle micro-bump for weave / CF texture
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.0004
    nt.links.new(pat_out, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mat.diffuse_color = (*base_rgb, 1.0)
    return mat


def make_pbr_solid(name, rgba, roughness=0.40, metallic=0.0, coat=0.0, emission=None, emission_strength=0.0, transmission=0.0, ior=1.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["IOR"].default_value = ior
        bsdf.inputs["Transmission Weight"].default_value = transmission
        if emission is not None:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    mat.diffuse_color = rgba
    return mat


def setup_materials():
    return {
        "cf_dark": make_carbon_pbr("CF_Twill_Chassis", (0.032, 0.036, 0.044), weave_scale=180.0, coat=0.18, rough=0.36, style="forged"),
        "cf_slate": make_carbon_pbr("CF_Slate_Structure", (0.055, 0.062, 0.072), weave_scale=160.0, coat=0.14, rough=0.40, style="forged"),
        "cf_canopy": make_carbon_pbr("CF_3K_Canopy", (0.028, 0.032, 0.038), weave_scale=220.0, coat=0.32, rough=0.28, style="twill"),
        "prop_carbon": make_carbon_pbr("Prop_3K_Carbon", (0.024, 0.026, 0.032), weave_scale=280.0, coat=0.42, rough=0.22, style="twill"),
        "accent_amber": make_pbr_solid("Anodized_Amber", (0.88, 0.42, 0.08, 1.0), roughness=0.26, metallic=0.92, coat=0.1),
        "metal_titanium": make_pbr_solid("Metal_Titanium_Bolt", (0.38, 0.40, 0.44, 1.0), roughness=0.28, metallic=1.0),
        "metal_alu": make_pbr_solid("Metal_CNC_Alu", (0.72, 0.74, 0.78, 1.0), roughness=0.22, metallic=1.0),
        "metal_copper": make_pbr_solid("Motor_Copper_Coil", (0.82, 0.40, 0.16, 1.0), roughness=0.24, metallic=1.0),
        "metal_brass": make_pbr_solid("Brass_Standoff", (0.78, 0.62, 0.24, 1.0), roughness=0.28, metallic=1.0),
        "pcb_green": make_pbr_solid("PCB_Green", (0.04, 0.30, 0.12, 1.0), roughness=0.38, metallic=0.0, coat=0.25),
        "pcb_blue": make_pbr_solid("PCB_Blue", (0.04, 0.16, 0.48, 1.0), roughness=0.36, metallic=0.0, coat=0.25),
        "pcb_black": make_pbr_solid("PCB_Matte_Black", (0.03, 0.032, 0.038, 1.0), roughness=0.48, metallic=0.0),
        "battery_wrap": make_pbr_solid("LiPo_Wrap_Blue", (0.06, 0.28, 0.62, 1.0), roughness=0.34, metallic=0.0, coat=0.2),
        "strap_nylon": make_pbr_solid("Velcro_Strap", (0.025, 0.025, 0.028, 1.0), roughness=0.78, metallic=0.0),
        "lens_glass": make_pbr_solid("Optics_Coated_Glass", (0.04, 0.18, 0.32, 1.0), roughness=0.06, metallic=0.0, coat=0.6, transmission=0.65, ior=1.52),
        "gps_ceramic": make_pbr_solid("GPS_Ceramic_Patch", (0.74, 0.68, 0.56, 1.0), roughness=0.42, metallic=0.0),
        "led_green": make_pbr_solid("LED_Nav_Green", (0.1, 0.95, 0.35, 1.0), roughness=0.2, emission=(0.1, 0.95, 0.35, 1.0), emission_strength=6.0),
        "led_red": make_pbr_solid("LED_Nav_Red", (0.95, 0.12, 0.08, 1.0), roughness=0.2, emission=(0.95, 0.12, 0.08, 1.0), emission_strength=6.0),
    }


# =============================================================================
# BMESH & MANIFOLD BOOLEAN HYGIENE HELPERS
# =============================================================================
def bmesh_to_object(bm, name, col, mat=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    col.objects.link(ob)
    if mat is not None:
        ob.data.materials.append(mat)
    return ob


def clean_object_mesh(ob, merge_dist=3e-5, degen_dist=3e-5, triangulate=False):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if triangulate:
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=merge_dist)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=degen_dist)
    loose_v = [v for v in bm.verts if not v.link_edges]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    loose_e = [e for e in bm.edges if not e.link_faces]
    if loose_e:
        bmesh.ops.delete(bm, geom=loose_e, context="EDGES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def set_smooth_shading(ob):
    """Blender 4.5+ smooth shading assignment (never uses removed use_auto_smooth)."""
    me = ob.data
    if me.polygons:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()


def apply_transform(ob, loc=False, rot=True, scale=True):
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.transform_apply(location=loc, rotation=rot, scale=scale)
    ob.select_set(False)


def apply_bool_ops(target_ob, ops):
    bpy.ops.object.select_all(action="DESELECT")
    for idx, (mode, cutter) in enumerate(ops):
        mod = target_ob.modifiers.new(name=f"Bool_{idx}", type="BOOLEAN")
        mod.operation = mode
        mod.solver = "MANIFOLD"
        mod.object = cutter
        bpy.context.view_layer.objects.active = target_ob
        target_ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        target_ob.select_set(False)
        c_mesh = cutter.data
        bpy.data.objects.remove(cutter, do_unlink=True)
        if c_mesh and c_mesh.users == 0:
            bpy.data.meshes.remove(c_mesh)
    clean_object_mesh(target_ob)


def make_prism_from_xy(name, pts_xy, z0, z1, col, mat=None):
    bm = bmesh.new()
    v_bot = [bm.verts.new((x * MM, y * MM, z0 * MM)) for x, y in pts_xy]
    v_top = [bm.verts.new((x * MM, y * MM, z1 * MM)) for x, y in pts_xy]
    bm.faces.new(list(reversed(v_bot)))
    bm.faces.new(v_top)
    n = len(pts_xy)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v_bot[i], v_bot[j], v_top[j], v_top[i]])
    return bmesh_to_object(bm, name, col, mat)


def make_loft_solid(name, stations, col, mat=None):
    bm = bmesh.new()
    rings = []
    for z_mm, pts_xy in stations:
        ring = [bm.verts.new((x * MM, y * MM, z_mm * MM)) for x, y in pts_xy]
        rings.append(ring)
    n = len(rings[0])
    bm.faces.new(list(reversed(rings[0])))
    for r_idx in range(len(rings) - 1):
        r0, r1 = rings[r_idx], rings[r_idx + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([r0[i], r0[j], r1[j], r1[i]])
    bm.faces.new(rings[-1])
    return bmesh_to_object(bm, name, col, mat)


def make_box(name, cx, cy, cz, sx, sy, sz, col, rot_deg=(0.0, 0.0, 0.0), mat=None, bevel_mm=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx * MM, sy * MM, sz * MM), verts=bm.verts[:])
    if bevel_mm > 0.0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel_mm * MM, segments=1, affect="EDGES", clamp_overlap=True)
    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=rot_m, verts=bm.verts[:])
    bmesh.ops.translate(bm, vec=(cx * MM, cy * MM, cz * MM), verts=bm.verts[:])
    return bmesh_to_object(bm, name, col, mat)


def make_cyl(name, cx, cy, cz, diameter, height, col, axis="Z", segs=32, mat=None, rot_deg=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=(diameter * 0.5) * MM, radius2=(diameter * 0.5) * MM, depth=height * MM,
    )
    if rot_deg is not None:
        rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=rot_m, verts=bm.verts[:])
    elif axis == "X":
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.pi / 2, 4, "Y"), verts=bm.verts[:])
    elif axis == "Y":
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.pi / 2, 4, "X"), verts=bm.verts[:])
    bmesh.ops.translate(bm, vec=(cx * MM, cy * MM, cz * MM), verts=bm.verts[:])
    return bmesh_to_object(bm, name, col, mat)


def make_hex_nut(name, cx, cy, cz, flat_to_flat, height, col):
    radius = flat_to_flat / math.sqrt(3.0)
    return make_cyl(name, cx, cy, cz, radius * 2.0, height, col, axis="Z", segs=6)


def chamfer_z_edges(ob, offset_mm=0.8, z_filter=None, angle_min_deg=25.0):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    ang_rad = math.radians(angle_min_deg)
    edges = []
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > ang_rad:
            if z_filter is not None:
                mz = 0.5 * (e.verts[0].co.z + e.verts[1].co.z) / MM
                if not z_filter(mz):
                    continue
            edges.append(e)
    if edges:
        bmesh.ops.bevel(bm, geom=edges, offset=offset_mm * MM, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=3e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=2e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def fillet_polygon_2d(pts_ccw, radius_mm=8.0, arc_steps=3):
    """Smoothly round corners of a CCW 2D polygon into a sleek multi-segment profile."""
    out = []
    n = len(pts_ccw)
    for i in range(n):
        p_prev = Vector(pts_ccw[(i - 1) % n])
        p_curr = Vector(pts_ccw[i])
        p_next = Vector(pts_ccw[(i + 1) % n])
        v1 = (p_prev - p_curr)
        v2 = (p_next - p_curr)
        l1, l2 = v1.length, v2.length
        d = min(radius_mm, l1 * 0.35, l2 * 0.35)
        a = p_curr + v1.normalized() * d
        b = p_curr + v2.normalized() * d
        for k in range(arc_steps + 1):
            t = k / arc_steps
            # Quadratic Bezier corner blend
            q = ((1 - t) ** 2) * a + 2 * (1 - t) * t * p_curr + (t ** 2) * b
            out.append((q.x, q.y))
    return out


# =============================================================================
# SMOOTH 36-VERTEX FUSELAGE PROFILE
# =============================================================================
def fuselage_outer_poly(scale_offset_mm=0.0):
    wx = 54.0 + scale_offset_mm
    wy = 30.0 + scale_offset_mm * 0.4
    tx = 28.0 + scale_offset_mm
    ty = 94.0 + scale_offset_mm
    nx = 16.0 + scale_offset_mm * 0.6
    base_12 = [
        (+nx, +ty), (-nx, +ty), (-tx, +ty - 6.0),
        (-wx, +wy), (-wx, -wy), (-tx, -ty + 6.0),
        (-nx, -ty), (+nx, -ty), (+tx, -ty + 6.0),
        (+wx, -wy), (+wx, +wy), (+tx, +ty - 6.0),
    ]
    return fillet_polygon_2d(base_12, radius_mm=7.5, arc_steps=2)


# =============================================================================
# PART 1: 01_lower_chassis
# =============================================================================
def build_lower_chassis(col, tmp_col, mats):
    pts_bot = fuselage_outer_poly(-1.2)
    pts_mid = fuselage_outer_poly(0.0)
    pts_seam = fuselage_outer_poly(-0.8)
    chassis = make_loft_solid(
        "01_lower_chassis",
        [
            (0.0, pts_bot),
            (2.2, pts_mid),
            (24.4, pts_mid),
            (26.0, pts_seam),
        ],
        col,
        mats["cf_dark"],
    )

    ops = []
    # 1. 4x sculpted chamfered arm socket shoulders at +-45 deg
    for tag, sx, sy in MOTOR_POSITIONS:
        ang = math.degrees(math.atan2(sy, sx))
        lug = make_box(
            f"lug_{tag}",
            64.0 * math.cos(math.radians(ang)),
            64.0 * math.sin(math.radians(ang)),
            13.0, 24.0, 35.0, 25.6, tmp_col,
            rot_deg=(0.0, 0.0, ang), bevel_mm=1.6,
        )
        ops.append(("UNION", lug))

    # 2. Hollow interior pockets
    ops.append(("DIFFERENCE", make_box("cav_center", 0.0, 0.0, 16.5, 48.0, 174.0, 26.6, tmp_col, bevel_mm=2.2)))
    ops.append(("DIFFERENCE", make_box("cav_waist", 0.0, 0.0, 16.5, 100.0, 44.0, 26.6, tmp_col, bevel_mm=2.2)))
    ops.append(("DIFFERENCE", make_box("cav_nose_wire", 0.0, 89.0, 20.0, 18.0, 14.0, 15.0, tmp_col)))

    # 3. Internal raised standoffs & cradles
    for sx in (-15.25, 15.25):
        for sy in (-15.25, 15.25):
            ops.append(("UNION", make_cyl(f"fc30_{sx}_{sy}", sx, sy, 4.7, 7.2, 5.0, tmp_col, segs=24)))
    for sx in (-10.0, 10.0):
        for sy in (-10.0, 10.0):
            ops.append(("UNION", make_cyl(f"fc20_{sx}_{sy}", sx, sy, 4.7, 5.4, 5.0, tmp_col, segs=20)))

    deck_bosses = [(-24.0, 77.0), (24.0, 77.0), (-46.5, 0.0), (46.5, 0.0), (-24.0, -77.0), (24.0, -77.0)]
    for i, (bx, by) in enumerate(deck_bosses):
        ops.append(("UNION", make_cyl(f"uboss_{i}", bx, by, 14.1, 8.2, 23.8, tmp_col, segs=24)))

    for sx in (-46.0, -26.0):
        for sy in (-10.0, 10.0):
            ops.append(("UNION", make_cyl(f"vtx_{sx}_{sy}", sx, sy, 4.7, 5.2, 5.0, tmp_col, segs=18)))

    ops.append(("UNION", make_box("elrs_rail_l", 23.0, 0.0, 5.0, 2.2, 17.0, 4.0, tmp_col)))
    ops.append(("UNION", make_box("elrs_rail_r", 47.0, 0.0, 5.0, 2.2, 17.0, 4.0, tmp_col)))
    ops.append(("UNION", make_box("elrs_rail_f", 35.0, 9.5, 5.0, 26.0, 2.2, 4.0, tmp_col)))
    ops.append(("UNION", make_box("elrs_rail_b", 35.0, -9.5, 5.0, 26.0, 2.2, 4.0, tmp_col)))

    ops.append(("UNION", make_box("opt_bezel", 0.0, 71.0, 4.2, 37.0, 16.0, 3.6, tmp_col)))
    ops.append(("UNION", make_box("cap_cradle", -13.0, -62.0, 6.5, 14.0, 22.0, 8.0, tmp_col)))
    ops.append(("UNION", make_cyl("buz_collar", 13.0, -62.0, 7.5, 16.0, 10.0, tmp_col, segs=28)))

    for sx in (-19.0, 19.0):
        ops.append(("UNION", make_box(f"t_ant_blk_{sx}", sx, -92.0, 15.0, 6.0, 7.0, 10.0, tmp_col, bevel_mm=0.8)))

    # 4. Subtractions
    for tag, sx, sy in MOTOR_POSITIONS:
        ang = math.degrees(math.atan2(sy, sx))
        rad = math.radians(ang)
        ux, uy = math.cos(rad), math.sin(rad)
        sock_cz = PARAMS["arm_z_bottom_mm"] - 0.2 + PARAMS["socket_h_mm"] * 0.5
        ops.append((
            "DIFFERENCE",
            make_box(f"sock_cut_{tag}", 67.25 * ux, 67.25 * uy, sock_cz, 21.5, PARAMS["socket_w_mm"], PARAMS["socket_h_mm"], tmp_col, rot_deg=(0.0, 0.0, ang)),
        ))
        ops.append((
            "DIFFERENCE",
            make_box(f"wire_tun_{tag}", 48.0 * ux, 48.0 * uy, 11.5, 26.0, 12.0, 9.5, tmp_col, rot_deg=(0.0, 0.0, ang)),
        ))
        for r_bolt in (62.5, 70.0):
            bx, by = r_bolt * ux, r_bolt * uy
            ops.append(("DIFFERENCE", make_cyl(f"arm_m3_{tag}_{r_bolt}", bx, by, 13.0, PARAMS["m3_clear_d_mm"], 30.0, tmp_col, segs=20)))
            ops.append(("DIFFERENCE", make_hex_nut(f"arm_nut_{tag}_{r_bolt}", bx, by, 1.0, PARAMS["m3_nut_flat_mm"], 3.6, tmp_col)))

    for sx in (-15.25, 15.25):
        for sy in (-15.25, 15.25):
            ops.append(("DIFFERENCE", make_cyl(f"fc30_h_{sx}_{sy}", sx, sy, 3.5, PARAMS["m3_clear_d_mm"], 12.0, tmp_col, segs=18)))
            ops.append(("DIFFERENCE", make_hex_nut(f"fc30_n_{sx}_{sy}", sx, sy, 0.8, PARAMS["m3_nut_flat_mm"], 2.8, tmp_col)))
    for sx in (-10.0, 10.0):
        for sy in (-10.0, 10.0):
            ops.append(("DIFFERENCE", make_cyl(f"fc20_h_{sx}_{sy}", sx, sy, 3.5, PARAMS["m2_clear_d_mm"], 12.0, tmp_col, segs=16)))
    for sy in (-8.0, -4.0, 0.0, 4.0, 8.0):
        ops.append(("DIFFERENCE", make_box(f"esc_vent_{sy}", 0.0, sy, 1.6, 16.0, 2.2, 6.0, tmp_col)))

    ops.append(("DIFFERENCE", make_box("opt_win", 0.0, 71.0, 2.0, 26.0, 10.5, 10.0, tmp_col)))
    ops.append(("DIFFERENCE", make_box("opt_pkt", 0.0, 71.0, 5.2, 34.0, 13.8, 3.6, tmp_col)))
    for mx in (-15.0, -12.0, 12.0, 15.0):
        ops.append(("DIFFERENCE", make_cyl(f"opt_m2_{mx}", mx, 71.0, 3.0, PARAMS["m2_clear_d_mm"], 12.0, tmp_col, segs=16)))

    for sx in (-46.0, -26.0):
        for sy in (-10.0, 10.0):
            ops.append(("DIFFERENCE", make_cyl(f"vtx_h_{sx}_{sy}", sx, sy, 3.5, PARAMS["m2_clear_d_mm"], 10.0, tmp_col, segs=16)))

    ops.append(("DIFFERENCE", make_cyl("cap_bore", -13.0, -62.0, 10.2, 10.6, 25.0, tmp_col, axis="Y", segs=24)))
    ops.append(("DIFFERENCE", make_cyl("buz_bore", 13.0, -62.0, 9.0, 12.6, 12.0, tmp_col, axis="Z", segs=24)))

    ops.append(("DIFFERENCE", make_box("xt60_cut", 0.0, -91.5, 13.0, 16.2, 10.0, 8.4, tmp_col)))
    for sx in (-10.8, 10.8):
        ops.append(("DIFFERENCE", make_cyl(f"xt60_m25_{sx}", sx, -91.5, 13.0, PARAMS["m25_clear_d_mm"], 10.0, tmp_col, axis="Y", segs=18)))
    for sx in (-19.0, 19.0):
        ops.append(("DIFFERENCE", make_cyl(f"t_ant_hole_{sx}", sx, -93.2, 15.0, 3.4, 10.0, tmp_col, axis="X", segs=18)))
        ops.append(("DIFFERENCE", make_box(f"t_ant_slot_{sx}", sx, -95.5, 15.0, 8.0, 4.0, 2.0, tmp_col)))

    # 4 sculpted cooling louver gills per waist side
    for sx in (-52.5, 52.5):
        for sy in (-14.0, -5.0, 4.0, 13.0):
            ops.append(("DIFFERENCE", make_box(f"louver_{sx}_{sy}", sx, sy, 15.0, 8.0, 4.8, 10.5, tmp_col, rot_deg=(28.0, 0.0, 0.0))))

    for sx in (-23.5, 23.5):
        for sy in (-36.0, 24.0):
            ops.append(("DIFFERENCE", make_box(f"strap_{sx}_{sy}", sx, sy, 1.5, 3.4, 24.0, 6.0, tmp_col)))

    for i, (bx, by) in enumerate(deck_bosses):
        ops.append(("DIFFERENCE", make_cyl(f"uboss_h_{i}", bx, by, 21.8, PARAMS["m3_insert_d_mm"], 10.0, tmp_col, segs=20)))

    for sx in (-PARAMS["skid_x_mm"], PARAMS["skid_x_mm"]):
        for sy in (-PARAMS["arch_y_mm"], PARAMS["arch_y_mm"]):
            ops.append(("DIFFERENCE", make_box(f"arch_pkt_{sx}_{sy}", sx, sy, -0.4, 10.4, 12.4, 5.2, tmp_col)))
            ops.append(("DIFFERENCE", make_cyl(f"arch_ins_{sx}_{sy}", sx, sy, 6.2, PARAMS["m3_insert_d_mm"], 10.5, tmp_col, segs=20)))

    for sx in (-14.0, 14.0):
        ops.append(("DIFFERENCE", make_cyl(f"nose_ins_{sx}", sx, 90.0, 13.0, PARAMS["m3_insert_d_mm"], 10.0, tmp_col, axis="Y", segs=20)))

    apply_bool_ops(chassis, ops)
    return chassis


# =============================================================================
# PART 2: 02_upper_deck
# =============================================================================
def build_upper_deck(col, tmp_col, mats):
    pts_bot = fuselage_outer_poly(-2.0)
    pts_outer = fuselage_outer_poly(-1.3)
    pts_top = fuselage_outer_poly(-2.2)
    deck = make_loft_solid(
        "02_upper_deck",
        [
            (0.0, pts_bot),
            (1.4, pts_outer),
            (8.5, pts_outer),
            (10.5, pts_top),
        ],
        col,
        mats["cf_slate"],
    )

    ops = []
    pts_inner = fuselage_outer_poly(-4.5)
    ops.append(("DIFFERENCE", make_prism_from_xy("deck_pocket", pts_inner, 2.8, 12.5, tmp_col)))

    for sx in (-11.5, 11.5):
        for sy in (-19.0, 39.0):
            ops.append(("UNION", make_cyl(f"pi_boss_{sx}_{sy}", sx, sy, 4.6, 6.2, 4.4, tmp_col, segs=20)))

    deck_bosses = [(-24.0, 77.0), (24.0, 77.0), (-46.5, 0.0), (46.5, 0.0), (-24.0, -77.0), (24.0, -77.0)]
    for i, (bx, by) in enumerate(deck_bosses):
        ops.append(("UNION", make_cyl(f"dboss_{i}", bx, by, 2.8, 8.2, 5.6, tmp_col, segs=20)))

    canopy_bosses = [(-22.0, 56.0), (22.0, 56.0), (-30.0, -44.0), (30.0, -44.0)]
    for i, (bx, by) in enumerate(canopy_bosses):
        ops.append(("UNION", make_cyl(f"cboss_{i}", bx, by, 5.25, 8.2, 10.5, tmp_col, segs=20)))

    ops.append(("UNION", make_box("ubec_box", 33.0, 2.0, 5.0, 24.5, 22.0, 5.5, tmp_col)))
    ops.append(("UNION", make_box("gps_pad", 0.0, -66.0, 5.2, 27.0, 21.0, 6.0, tmp_col, bevel_mm=1.0)))
    ops.append(("UNION", make_box("sma_tab", -20.0, -82.0, 8.0, 14.0, 4.0, 16.0, tmp_col, bevel_mm=0.8)))

    for sx in (-11.5, 11.5):
        for sy in (-19.0, 39.0):
            ops.append(("DIFFERENCE", make_cyl(f"pi_h_{sx}_{sy}", sx, sy, 3.0, PARAMS["m25_clear_d_mm"], 10.0, tmp_col, segs=18)))
    for sx in (-17.0, 17.0):
        ops.append(("DIFFERENCE", make_box(f"fpga_slot_{sx}", sx, 10.0, 1.4, 3.0, 54.0, 6.0, tmp_col)))
    for sy in (-2.0, 22.0):
        ops.append(("DIFFERENCE", make_box(f"deck_vent_{sy}", 0.0, sy, 1.4, 18.0, 14.0, 6.0, tmp_col, bevel_mm=1.2)))
    ops.append(("DIFFERENCE", make_box("ubec_cav", 33.0, 2.0, 6.0, 20.0, 18.0, 5.5, tmp_col)))

    for i, (bx, by) in enumerate(deck_bosses):
        ops.append(("DIFFERENCE", make_cyl(f"dh_{i}", bx, by, 2.8, PARAMS["m3_clear_d_mm"], 12.0, tmp_col, segs=18)))
        ops.append(("DIFFERENCE", make_cyl(f"dcb_{i}", bx, by, 5.5, 6.2, 4.0, tmp_col, segs=18)))

    for i, (bx, by) in enumerate(canopy_bosses):
        ops.append(("DIFFERENCE", make_cyl(f"cb_ins_{i}", bx, by, 7.0, PARAMS["m3_insert_d_mm"], 8.5, tmp_col, segs=18)))

    ops.append(("DIFFERENCE", make_box("gps_rec", 0.0, -66.0, 7.2, 23.0, 17.0, 3.2, tmp_col)))
    for sx in (-7.0, 7.0):
        ops.append(("DIFFERENCE", make_cyl(f"gps_m3_{sx}", sx, -66.0, 3.5, PARAMS["m3_clear_d_mm"], 12.0, tmp_col, segs=18)))
    ops.append(("DIFFERENCE", make_cyl("gps_wire", 0.0, -66.0, 3.5, 6.0, 12.0, tmp_col, segs=20)))
    ops.append(("DIFFERENCE", make_cyl("sma_hole", -20.0, -82.0, 12.0, 6.5, 10.0, tmp_col, axis="Y", segs=20)))

    apply_bool_ops(deck, ops)
    return deck


# =============================================================================
# PART 3: 03_aero_canopy (Smooth 12-station x 32-segment curved aerodynamic shell)
# =============================================================================
def build_aero_canopy(col, tmp_col, mats):
    def smooth_canopy_ring(z_frac, inset_mm=0.0, segs=32):
        # Super-ellipse / teardrop aerodynamic planform shrinking smoothly with height
        # At z=0: y in [-56, +72], half-width = 43.5 mm (wider toward rear/mid, sleek nose)
        t_curve = math.cos(z_frac * math.pi * 0.5) ** 0.72
        rx = max(4.0, 43.5 * t_curve - inset_mm)
        yf = 72.0 - 38.0 * (z_frac ** 1.35) - inset_mm
        yb = -56.0 + 16.0 * (z_frac ** 1.45) + inset_mm
        ym = 0.5 * (yf + yb)
        ry = 0.5 * (yf - yb)
        pts = []
        for k in range(segs):
            th = 2.0 * math.pi * k / segs
            ct, st = math.cos(th), math.sin(th)
            # Sleek superellipse n=2.4 + slight nose taper when sin(th)>0
            taper = 1.0 - 0.14 * max(0.0, st)
            px = math.copysign(abs(ct) ** 0.85, ct) * rx * taper
            py = ym + math.copysign(abs(st) ** 0.85, st) * ry
            pts.append((px, py))
        return pts

    h_tot = PARAMS["canopy_h_mm"]
    n_stat = 10
    outer_stations = []
    inner_stations = []
    for s in range(n_stat + 1):
        zf = s / n_stat
        z_mm = zf * h_tot
        outer_stations.append((z_mm, smooth_canopy_ring(zf, inset_mm=0.0, segs=32)))

    # Inner hollow cutter spans z = -2.0 up to h_tot - 2.8
    for s in range(n_stat + 1):
        zf = s / n_stat
        z_mm = -2.0 + zf * (h_tot - 0.8)
        inner_stations.append((z_mm, smooth_canopy_ring(zf * 0.96, inset_mm=2.7, segs=32)))

    canopy = make_loft_solid("03_aero_canopy", outer_stations, col, mats["cf_canopy"])

    ops = []
    canopy_ears = [(-22.0, 56.0), (22.0, 56.0), (-30.0, -44.0), (30.0, -44.0)]
    for i, (ex, ey) in enumerate(canopy_ears):
        ops.append(("UNION", make_cyl(f"cear_{i}", ex, ey, 2.2, 10.5, 4.4, tmp_col, segs=24)))
        ops.append(("UNION", make_box(f"cear_b_{i}", ex * 0.84, ey, 2.2, 11.0, 8.0, 4.4, tmp_col)))

    ops.append(("DIFFERENCE", make_loft_solid("canopy_inner", inner_stations, tmp_col)))

    # Sculpted spine groove along top ridge (y=-28..+24)
    ops.append(("DIFFERENCE", make_box("spine_groove", 0.0, -2.0, h_tot + 0.3, 9.0, 46.0, 3.0, tmp_col, bevel_mm=0.8)))

    # Front NACA-style ram-air intake scoop (y=+65..+74, z=4..14)
    ops.append(("DIFFERENCE", make_box("intake_cut", 0.0, 68.0, 9.0, 22.0, 22.0, 9.0, tmp_col, rot_deg=(-12.0, 0.0, 0.0))))

    # Rear exhaust / GPS mast clearance arch
    ops.append(("DIFFERENCE", make_box("rear_exhaust", 0.0, -54.0, 10.0, 32.0, 22.0, 18.0, tmp_col)))

    # 3 pairs of swept cooling louver vents
    for side in (-1.0, 1.0):
        for gy in (26.0, 9.0, -8.0):
            ops.append((
                "DIFFERENCE",
                make_box(f"gill_{side}_{gy}", side * 34.0, gy, 18.5, 24.0, 4.6, 13.0, tmp_col, rot_deg=(35.0, side * 28.0, 0.0)),
            ))

    for i, (ex, ey) in enumerate(canopy_ears):
        ops.append(("DIFFERENCE", make_cyl(f"cear_h_{i}", ex, ey, 2.5, PARAMS["m3_clear_d_mm"], 8.0, tmp_col, segs=18)))

    apply_bool_ops(canopy, ops)
    return canopy


# =============================================================================
# PART 4: 04_cf_truss_arm (Octagonal-airfoil beam + 48-seg CNC pod + LED pocket)
# =============================================================================
def build_arm_master(col, tmp_col, mats):
    # Lofted octagonal-airfoil beam x=74 (half_w=16) -> x=210 (half_w=11), height=16 mm
    def oct_section(x_mm, hw, h=16.0, ch=3.0):
        # YZ polygon rotated/built in YZ at X=x_mm
        return [
            (-hw + ch, 0.0), (+hw - ch, 0.0),
            (+hw, ch), (+hw, h - ch),
            (+hw - ch, h), (-hw + ch, h),
            (-hw, h - ch), (-hw, ch),
        ]

    bm = bmesh.new()
    s0 = oct_section(74.0, 16.0)
    s1 = oct_section(210.0, 11.0)
    r0 = [bm.verts.new((74.0 * MM, py * MM, pz * MM)) for py, pz in s0]
    r1 = [bm.verts.new((210.0 * MM, py * MM, pz * MM)) for py, pz in s1]
    bm.faces.new(list(reversed(r0)))
    bm.faces.new(r1)
    for i in range(8):
        j = (i + 1) % 8
        bm.faces.new([r0[i], r0[j], r1[j], r1[i]])
    arm = bmesh_to_object(bm, "04_cf_truss_arm", col, mats["cf_dark"])

    ops = []
    # Root tenon x=58..75 (28.0 x 16.0 mm)
    ops.append(("UNION", make_box("tenon", 66.5, 0.0, 8.0, 17.0, PARAMS["tenon_w_mm"], PARAMS["tenon_h_mm"], tmp_col, bevel_mm=0.6)))

    # 48-segment CNC-style motor pod at x=225 mm
    ops.append(("UNION", make_cyl("mpod_base", 225.0, 0.0, 8.0, 38.0, 16.0, tmp_col, segs=48)))
    ops.append(("UNION", make_cyl("mpod_lip", 225.0, 0.0, 9.5, 38.0, 19.0, tmp_col, segs=48)))

    ops.append(("DIFFERENCE", make_cyl("mpod_dish", 225.0, 0.0, 13.0, 32.0, 14.0, tmp_col, segs=48)))
    ops.append(("DIFFERENCE", make_box("mpod_open", 213.0, 0.0, 13.0, 22.0, 24.0, 14.0, tmp_col)))

    ops.append(("DIFFERENCE", make_cyl("m_shaft", 225.0, 0.0, 3.0, 9.5, 10.0, tmp_col, segs=32)))
    for ang_deg in (45.0, 135.0, 225.0, 315.0):
        rad = math.radians(ang_deg)
        ops.append((
            "DIFFERENCE",
            make_box(f"mslot_{ang_deg}", 225.0 + 8.75 * math.cos(rad), 8.75 * math.sin(rad), 3.0, 4.2, 3.2, 10.0, tmp_col, rot_deg=(0.0, 0.0, ang_deg)),
        ))
    for ang_deg in (0.0, 90.0, 180.0, 270.0):
        rad = math.radians(ang_deg)
        ops.append((
            "DIFFERENCE",
            make_box(f"mcool_{ang_deg}", 225.0 + 11.5 * math.cos(rad), 11.5 * math.sin(rad), 3.0, 5.0, 2.5, 10.0, tmp_col, rot_deg=(0.0, 0.0, ang_deg)),
        ))

    # Outer pod navigation LED pocket (x=242.8, z=10.5)
    ops.append(("DIFFERENCE", make_box("led_pocket", 243.5, 0.0, 10.5, 3.5, 10.0, 4.2, tmp_col)))

    for bx in (62.5, 70.0):
        ops.append(("DIFFERENCE", make_cyl(f"arm_h_{bx}", bx, 0.0, 8.0, PARAMS["m3_clear_d_mm"], 20.0, tmp_col, segs=20)))

    # Chamfered Warren Truss cutouts (rounded stress-relief corners!)
    truss_bays = [
        (88.0, 112.0, True),
        (117.0, 141.0, False),
        (146.0, 170.0, True),
        (175.0, 198.0, False),
    ]
    for i, (x0, x1, flip) in enumerate(truss_bays):
        xm = 0.5 * (x0 + x1)
        tri = [(x0, 3.3), (x1, 3.3), (xm, 12.7)] if flip else [(x0, 12.7), (x1, 12.7), (xm, 3.3)]
        tri_smooth = fillet_polygon_2d(tri, radius_mm=1.6, arc_steps=2)
        bm_t = bmesh.new()
        v0 = [bm_t.verts.new((px * MM, -20.0 * MM, pz * MM)) for px, pz in tri_smooth]
        v1 = [bm_t.verts.new((px * MM, +20.0 * MM, pz * MM)) for px, pz in tri_smooth]
        bm_t.faces.new(list(reversed(v0)))
        bm_t.faces.new(v1)
        nt = len(tri_smooth)
        for k in range(nt):
            nk = (k + 1) % nt
            bm_t.faces.new([v0[k], v0[nk], v1[nk], v1[k]])
        ops.append(("DIFFERENCE", bmesh_to_object(bm_t, f"truss_cut_{i}", tmp_col)))

    # Underside 45-deg pitched wire groove
    bm_w = bmesh.new()
    prof = [(-4.4, -0.5), (+4.4, -0.5), (0.0, 4.0)]
    w0 = [bm_w.verts.new((56.0 * MM, py * MM, pz * MM)) for py, pz in prof]
    w1 = [bm_w.verts.new((216.0 * MM, py * MM, pz * MM)) for py, pz in prof]
    bm_w.faces.new(list(reversed(w0)))
    bm_w.faces.new(w1)
    for k in range(3):
        nk = (k + 1) % 3
        bm_w.faces.new([w0[k], w0[nk], w1[nk], w1[k]])
    ops.append(("DIFFERENCE", bmesh_to_object(bm_w, "wire_groove", tmp_col)))

    apply_bool_ops(arm, ops)
    return arm


# =============================================================================
# PART 5A: 05a_landing_arch (Splayed 192 mm anti-tip arch)
# =============================================================================
def build_landing_arch_master(col, tmp_col, mats):
    sx_top = PARAMS["skid_x_mm"]
    sx_bot = PARAMS["skid_track_half_mm"]

    arch_pts = [
        (-sx_top - 5.0, -1.0),
        (-sx_top + 5.0, -1.0),
        (-sx_top + 5.0, 9.0),
        (-sx_top - 1.5, 9.0),
        (-sx_bot + 16.0, 53.0),
        (+sx_bot - 16.0, 53.0),
        (+sx_top + 1.5, 9.0),
        (+sx_top - 5.0, 9.0),
        (+sx_top - 5.0, -1.0),
        (+sx_top + 5.0, -1.0),
        (+sx_top + 5.0, 5.0),
        (+sx_bot + 6.0, 58.0),
        (+sx_bot + 6.0, 73.5),
        (+sx_bot - 6.0, 73.5),
        (+sx_bot - 6.0, 60.5),
        (-sx_bot + 6.0, 60.5),
        (-sx_bot + 6.0, 73.5),
        (-sx_bot - 6.0, 73.5),
        (-sx_bot - 6.0, 58.0),
        (-sx_top - 5.0, 5.0),
    ]
    arch = make_prism_from_xy("05a_landing_arch", arch_pts, 0.0, 12.0, col, mats["cf_slate"])

    ops = []
    for sx in (-sx_top, sx_top):
        ops.append(("DIFFERENCE", make_cyl(f"arch_top_m3_{sx}", sx, 4.0, 6.0, PARAMS["m3_clear_d_mm"], 14.0, tmp_col, axis="Y", segs=20)))
    for sx in (-sx_bot, sx_bot):
        ops.append(("DIFFERENCE", make_cyl(f"arch_bot_m3_{sx}", sx, 69.0, 6.0, PARAMS["m3_clear_d_mm"], 16.0, tmp_col, axis="X", segs=20)))
    for side in (-1.0, 1.0):
        slot = make_box(
            f"leg_slot_{side}", side * 64.0, 32.0, 6.0, 3.2, 22.0, 16.0,
            tmp_col, rot_deg=(0.0, 0.0, -side * 47.0), bevel_mm=0.8,
        )
        ops.append(("DIFFERENCE", slot))

    apply_bool_ops(arch, ops)
    chamfer_z_edges(arch, offset_mm=0.7)
    return arch


# =============================================================================
# PART 5B: 05b_skid_runner (4-point anti-rock ski runner)
# =============================================================================
def build_skid_runner_master(col, tmp_col, mats):
    side_pts = [
        (-99.0, 7.5), (-82.0, 0.0), (-42.0, 0.0), (-34.0, 2.5),
        (+34.0, 2.5), (+42.0, 0.0), (+82.0, 0.0), (+99.0, 7.5),
        (+96.0, 14.0), (-96.0, 14.0),
    ]
    bm = bmesh.new()
    v_l = [bm.verts.new((-9.0 * MM, py * MM, pz * MM)) for py, pz in side_pts]
    v_r = [bm.verts.new((+9.0 * MM, py * MM, pz * MM)) for py, pz in side_pts]
    bm.faces.new(list(reversed(v_l)))
    bm.faces.new(v_r)
    n = len(side_pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v_l[i], v_l[j], v_r[j], v_r[i]])
    runner = bmesh_to_object(bm, "05b_skid_runner", col, mats["cf_dark"])

    ops = []
    for sy in (-PARAMS["arch_y_mm"], PARAMS["arch_y_mm"]):
        ops.append(("DIFFERENCE", make_box(f"run_sock_{sy}", 0.0, sy, 9.75, 12.4, 12.4, 12.5, tmp_col)))
        ops.append(("DIFFERENCE", make_cyl(f"run_m3_{sy}", 0.0, sy, 9.0, PARAMS["m3_clear_d_mm"], 22.0, tmp_col, axis="X", segs=20)))
        bm_hex = bmesh.new()
        r_hex = (PARAMS["m3_nut_flat_mm"] / math.sqrt(3.0)) * MM
        bmesh.ops.create_cone(bm_hex, cap_ends=True, cap_tris=False, segments=6, radius1=r_hex, radius2=r_hex, depth=4.0 * MM)
        bmesh.ops.transform(bm_hex, matrix=Matrix.Rotation(math.pi / 2, 4, "Y"), verts=bm_hex.verts[:])
        bmesh.ops.translate(bm_hex, vec=(8.0 * MM, sy * MM, 9.0 * MM), verts=bm_hex.verts[:])
        ops.append(("DIFFERENCE", bmesh_to_object(bm_hex, f"run_hex_{sy}", tmp_col)))

    for sy in (-70.0, -54.0, 54.0, 70.0):
        for sx in (-8.8, 8.8):
            ops.append(("DIFFERENCE", make_box(f"grip_{sx}_{sy}", sx, sy, 2.0, 2.4, 4.0, 5.0, tmp_col)))

    apply_bool_ops(runner, ops)
    chamfer_z_edges(runner, offset_mm=0.6, z_filter=lambda z: z > 13.0)
    return runner


# =============================================================================
# PART 6: 06_gps_mast (24-segment airfoil pylon + octagonal M10 GPS shroud)
# =============================================================================
def build_gps_mast(col, tmp_col, mats):
    def rect_chamfer(hx, hy, c=2.5):
        return [
            (hx - c, +hy), (-hx + c, +hy), (-hx, +hy - c), (-hx, -hy + c),
            (-hx + c, -hy), (hx - c, -hy), (hx, -hy + c), (hx, +hy - c),
        ]

    def airfoil_ring(half_x, half_y, y_off=0.0, segs=24):
        pts = []
        for k in range(segs):
            th = 2.0 * math.pi * k / segs
            ct, st = math.cos(th), math.sin(th)
            # Teardrop streamline: fuller front (+Y), sharper trailing edge (-Y)
            taper = 1.0 - 0.35 * max(0.0, -st)
            pts.append((ct * half_x * taper, y_off + st * half_y))
        return pts

    mast = make_prism_from_xy("06_gps_mast", rect_chamfer(11.2, 8.2, 2.0), 0.0, 4.5, col, mats["cf_slate"])

    # 24-point pylon loft transitioning smoothly to 24-point chamfered dish
    dish_24 = []
    d_base = rect_chamfer(14.5, 14.5, 3.0)  # 8 verts -> resample 3 pts per edge = 24 verts
    for i in range(8):
        p0 = Vector(d_base[i])
        p1 = Vector(d_base[(i + 1) % 8])
        for k in range(3):
            p = p0.lerp(p1, k / 3.0)
            dish_24.append((p.x, p.y - 6.0))

    pylon = make_loft_solid(
        "gps_pylon",
        [
            (3.5, airfoil_ring(5.2, 5.0, 0.0, 24)),
            (50.0, airfoil_ring(5.2, 5.0, -5.0, 24)),
            (60.0, dish_24),
            (66.5, dish_24),
        ],
        tmp_col,
    )

    ops = [("UNION", pylon)]
    ops.append(("DIFFERENCE", make_box("gps_pkt", 0.0, -6.0, 65.5, 25.8, 25.8, 4.5, tmp_col, bevel_mm=0.8)))
    for sx in (-7.0, 7.0):
        ops.append(("DIFFERENCE", make_cyl(f"mast_m3_{sx}", sx, 0.0, 2.5, PARAMS["m3_clear_d_mm"], 8.0, tmp_col, segs=18)))
    ops.append(("DIFFERENCE", make_cyl("mast_wire", 0.0, 0.0, 2.5, 5.2, 8.0, tmp_col, segs=18)))
    ops.append(("DIFFERENCE", make_box("dish_notch", 0.0, -19.5, 65.0, 8.0, 6.0, 6.0, tmp_col)))

    apply_bool_ops(mast, ops)
    return mast


# =============================================================================
# PART 7: 07_nose_camera_pod
# =============================================================================
def build_nose_camera_pod(col, tmp_col, mats):
    pod = make_box("07_nose_camera_pod", 0.0, 0.0, 2.25, 44.0, 22.0, 4.5, col, mat=mats["cf_canopy"], bevel_mm=1.0)
    ops = []
    for sx in (-11.6, 11.6):
        ops.append(("UNION", make_box(f"cheek_{sx}", sx, -2.0, 16.0, 3.2, 17.0, 25.0, tmp_col, bevel_mm=0.8)))
    ops.append(("UNION", make_box("chin_hood", 0.0, 7.5, 12.5, 25.0, 5.0, 18.0, tmp_col, bevel_mm=0.9)))

    for sx in (-14.0, 14.0):
        ops.append(("DIFFERENCE", make_cyl(f"pod_m3_{sx}", sx, 0.0, 2.25, PARAMS["m3_clear_d_mm"], 8.0, tmp_col, segs=18)))
    for sx in (-11.6, 11.6):
        ops.append(("DIFFERENCE", make_box(f"cam_m2_{sx}", sx, -2.0, 18.5, 6.0, 6.5, 2.3, tmp_col, rot_deg=(-20.0, 0.0, 0.0))))
    ops.append(("DIFFERENCE", make_box("tof_win", 0.0, 7.5, 13.5, 16.0, 8.0, 10.0, tmp_col)))

    apply_bool_ops(pod, ops)
    return pod


# =============================================================================
# HIGH-DETAIL HARDWARE, TWISTED PROPS & ELECTRONICS REFERENCE
# =============================================================================
def add_m3_shcs(name, x, y, z, col, mat, rot_deg=(0.0, 0.0, 0.0)):
    """Realistic M3 Socket Head Cap Screw (5.5 mm chamfered head + hex socket)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=20, radius1=2.75 * MM, radius2=2.55 * MM, depth=2.8 * MM)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0.0, 0.0, 1.4 * MM)), verts=bm.verts[:])
    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=rot_m, verts=bm.verts[:])
    bmesh.ops.translate(bm, vec=(x * MM, y * MM, z * MM), verts=bm.verts[:])
    return bmesh_to_object(bm, name, col, mat)


def make_twisted_3d_propeller(name, mx, my, mz, col, mat_blade, mat_hub, cw=True, rot_offset_deg=0.0):
    """Build a realistic multi-station twisted, tapered, cambered 10x4.5" 3D airfoil propeller."""
    # Center hub
    make_cyl(f"{name}_Hub", mx, my, mz, 15.0, 6.5, col, segs=28, mat=mat_hub)
    make_cyl(f"{name}_Nut", mx, my, mz + 4.5, 8.5, 4.0, col, segs=6, mat=mat_hub)

    # Multi-station blade from r=7 mm to r=127 mm (10" = 254 mm)
    stations = [
        (7.0, 11.0, 4.2, 26.0),
        (25.0, 18.0, 3.2, 24.0),
        (52.0, 23.0, 2.4, 19.0),
        (82.0, 21.0, 1.9, 14.0),
        (108.0, 16.0, 1.4, 11.0),
        (124.0, 9.5, 1.0, 9.0),
        (127.0, 4.5, 0.7, 8.0),
    ]
    airfoil_pts = 12
    sign_p = 1.0 if cw else -1.0

    for blade_idx, b_ang in enumerate((rot_offset_deg, rot_offset_deg + 180.0)):
        bm = bmesh.new()
        rings = []
        for r_mm, chord, thick, pitch_deg in stations:
            ang_p = math.radians(pitch_deg * sign_p)
            ring = []
            for k in range(airfoil_pts):
                th = 2.0 * math.pi * k / airfoil_pts
                u = 0.5 * math.cos(th)  # -0.5..+0.5 chord
                # Cambered thin airfoil thickness
                v = 0.5 * thick * math.sin(th) + 0.18 * thick * (1.0 - 4.0 * u * u)
                c_loc = u * chord
                # Rotate by pitch around X (span axis)
                py = c_loc * math.cos(ang_p) - v * math.sin(ang_p)
                pz = c_loc * math.sin(ang_p) + v * math.cos(ang_p)
                ring.append(bm.verts.new((r_mm * MM, py * MM, pz * MM)))
            rings.append(ring)

        bm.faces.new(list(reversed(rings[0])))
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for k in range(airfoil_pts):
                nk = (k + 1) % airfoil_pts
                bm.faces.new([r0[k], r0[nk], r1[nk], r1[k]])
        bm.faces.new(rings[-1])
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.radians(b_ang), 4, "Z"), verts=bm.verts[:])
        bmesh.ops.translate(bm, vec=(mx * MM, my * MM, mz * MM), verts=bm.verts[:])
        ob = bmesh_to_object(bm, f"{name}_Blade{blade_idx}", col, mat_blade)
        set_smooth_shading(ob)


def build_electronics_and_hardware(col, mats):
    # 1. 4-in-1 ESC + FC Stack + Brass Standoffs + USB-C + SMD Chips
    make_box("Ref_ESC_Board", 0.0, 0.0, 10.5, 36.0, 36.0, 2.4, col, mat=mats["pcb_black"], bevel_mm=0.4)
    make_box("Ref_FC_Board", 0.0, 0.0, 17.5, 36.0, 36.0, 2.0, col, mat=mats["pcb_blue"], bevel_mm=0.4)
    make_box("Ref_FC_MCU", 0.0, 0.0, 19.2, 10.0, 10.0, 1.4, col, mat=mats["pcb_black"])
    make_box("Ref_FC_USBC", -16.0, 0.0, 18.8, 7.5, 9.0, 3.0, col, mat=mats["metal_alu"])
    for sx in (-15.25, 15.25):
        for sy in (-15.25, 15.25):
            make_cyl(f"Ref_FC_Standoff_{sx}_{sy}", sx, sy, 14.0, 5.0, 4.6, col, segs=6, mat=mats["metal_brass"])

    # 2. Raspberry Pi Zero 2 W (SoC + GPIO pins + ports) & 5V UBEC
    make_box("Ref_Pi_Zero_2W", 0.0, 10.0, 34.5, 30.0, 65.0, 1.6, col, mat=mats["pcb_green"], bevel_mm=0.4)
    make_box("Ref_Pi_CPU", 0.0, 14.0, 36.2, 12.0, 12.0, 1.6, col, mat=mats["metal_alu"])
    make_box("Ref_Pi_GPIO", -11.5, 10.0, 37.5, 5.0, 50.0, 5.0, col, mat=mats["pcb_black"])
    make_box("Ref_5V_UBEC", 33.0, 2.0, 32.0, 17.0, 15.0, 5.0, col, mat=mats["pcb_black"])

    # 3. Optical Flow + ToF Sensor (x=0, y=+71, z=5.0)
    make_box("Ref_OpticalFlow", 0.0, 71.0, 4.8, 33.0, 13.0, 2.2, col, mat=mats["pcb_blue"])
    make_cyl("Ref_OpticalLens", 0.0, 71.0, 2.8, 7.5, 3.0, col, mat=mats["lens_glass"])

    # 4. VTX + ELRS RX + Cap + Buzzer + XT60 + T-Antenna
    make_box("Ref_VTX_Module", -36.0, 0.0, 9.5, 28.0, 28.0, 4.5, col, mat=mats["metal_alu"])
    make_box("Ref_ELRS_RX", 35.0, 0.0, 6.2, 18.0, 12.0, 3.0, col, mat=mats["pcb_black"])
    make_cyl("Ref_Cap_1000uF", -13.0, -62.0, 10.2, 10.0, 20.0, col, axis="Y", mat=mats["pcb_black"])
    make_cyl("Ref_Buzzer", 13.0, -62.0, 9.0, 12.0, 9.5, col, mat=mats["pcb_black"])
    make_box("Ref_XT60", 0.0, -93.0, 13.0, 15.8, 12.0, 8.0, col, mat=mats["accent_amber"])
    make_cyl("Ref_ELRS_TAnt", 0.0, -96.0, 15.0, 2.6, 130.0, col, axis="X", mat=mats["pcb_black"])

    # 5. Underside 4S LiPo + 2x Wrap-around Black Velcro Straps + Plugs
    make_box("Ref_Battery_4S_LiPo", 0.0, -13.0, -18.5, 45.0, 138.0, 36.0, col, mat=mats["battery_wrap"], bevel_mm=2.5)
    for sy in (-36.0, 24.0):
        make_box(f"Ref_LiPo_Strap_{sy}", 0.0, sy, -18.5, 47.2, 20.0, 38.2, col, mat=mats["strap_nylon"], bevel_mm=0.6)
    make_box("Ref_Battery_LeadPlug", -6.0, -84.0, -14.0, 14.0, 10.0, 8.0, col, mat=mats["accent_amber"])
    make_box("Ref_Battery_BalPlug", 8.0, -83.5, -14.0, 11.0, 7.0, 5.0, col, mat=mats["metal_alu"])

    # 6. M10 GPS+Compass Module on Mast (ceramic patch)
    make_box("Ref_M10_GPS", 0.0, -72.0, 102.0, 25.0, 25.0, 5.5, col, mat=mats["pcb_black"], bevel_mm=0.8)
    make_box("Ref_GPS_Patch", 0.0, -72.0, 105.0, 18.0, 18.0, 2.2, col, mat=mats["gps_ceramic"], bevel_mm=0.3)

    # 7. Nose Camera + Multi-element Lens + Forward ToF
    make_box("Ref_Nose_Camera", 0.0, 107.0, 13.0, 19.0, 16.0, 19.0, col, mat=mats["pcb_black"], bevel_mm=0.6)
    make_cyl("Ref_Cam_Barrel", 0.0, 116.5, 13.0, 13.0, 7.0, col, axis="Y", mat=mats["metal_titanium"], segs=32)
    make_cyl("Ref_Cam_Lens", 0.0, 120.2, 13.0, 10.0, 2.0, col, axis="Y", mat=mats["lens_glass"], segs=28)

    # 8. 4x Vented 2810 Brushless Motors + Nav LEDs + Twisted 10x4.5" 3D Airfoil Props
    for idx, (tag, sx, sy) in enumerate(MOTOR_POSITIONS):
        ang = math.atan2(sy, sx)
        mx = (PARAMS["wheelbase_diag_mm"] * 0.5) * math.cos(ang)
        my = (PARAMS["wheelbase_diag_mm"] * 0.5) * math.sin(ang)
        mz_base = PARAMS["arm_z_bottom_mm"] + 6.0

        make_cyl(f"Ref_MotorBase_{tag}", mx, my, mz_base + 2.5, 32.0, 5.0, col, mat=mats["metal_alu"], segs=48)
        make_cyl(f"Ref_MotorStator_{tag}", mx, my, mz_base + 8.5, 29.0, 7.0, col, mat=mats["metal_copper"], segs=36)
        make_cyl(f"Ref_MotorBell_{tag}", mx, my, mz_base + 14.0, 34.0, 10.5, col, mat=mats["cf_dark"], segs=48)
        make_cyl(f"Ref_MotorCrown_{tag}", mx, my, mz_base + 19.4, 24.0, 1.4, col, mat=mats["metal_alu"], segs=32)

        # Navigation LED emitter in arm tip pocket (front green, rear red)
        lx = 242.5 * math.cos(ang)
        ly = 242.5 * math.sin(ang)
        led_mat = mats["led_green"] if sy > 0 else mats["led_red"]
        make_box(f"Ref_NavLED_{tag}", lx, ly, PARAMS["arm_z_bottom_mm"] + 10.5, 2.2, 8.5, 3.0, col, rot_deg=(0.0, 0.0, math.degrees(ang)), mat=led_mat)

        make_twisted_3d_propeller(
            f"Ref_Prop_{tag}", mx, my, mz_base + 23.0, col,
            mats["prop_carbon"], mats["metal_alu"],
            cw=(sx * sy > 0), rot_offset_deg=(28.0 if (sx * sy > 0) else -32.0),
        )

    # 9. Real M3 Socket Head Cap Screws across all joints
    # Arm root bolts (8x)
    for tag, sx, sy in MOTOR_POSITIONS:
        ang = math.atan2(sy, sx)
        for r_b in (62.5, 70.0):
            add_m3_shcs(f"HW_ArmBolt_{tag}_{r_b}", r_b * math.cos(ang), r_b * math.sin(ang), 26.0, col, mats["metal_titanium"])
    # Upper deck perimeter bolts (6x)
    for i, (bx, by) in enumerate([(-24.0, 77.0), (24.0, 77.0), (-46.5, 0.0), (46.5, 0.0), (-24.0, -77.0), (24.0, -77.0)]):
        add_m3_shcs(f"HW_DeckBolt_{i}", bx, by, 33.2, col, mats["metal_titanium"])
    # Canopy bolts (4x)
    for i, (bx, by) in enumerate([(-22.0, 56.0), (22.0, 56.0), (-30.0, -44.0), (30.0, -44.0)]):
        add_m3_shcs(f"HW_CanopyBolt_{i}", bx, by, 40.9, col, mats["accent_amber"])
    # Runner cross-bolts (4x)
    for sx in (-PARAMS["skid_x_mm"] * 0.0 + PARAMS["skid_track_half_mm"], -PARAMS["skid_track_half_mm"]):
        for sy in (-PARAMS["arch_y_mm"], PARAMS["arch_y_mm"]):
            rot_y = -90.0 if sx > 0 else 90.0
            add_m3_shcs(f"HW_RunBolt_{sx}_{sy}", sx + (-9.0 if sx > 0 else 9.0), sy, -69.0, col, mats["metal_titanium"], rot_deg=(0.0, rot_y, 0.0))


# =============================================================================
# DECALMACHINE STENCIL EXTRACTION & PLACEMENT
# =============================================================================
def compute_tx_curvature(ob, edge_width=0.004):
    """Compute Blender-skills-style TX_Curvature vertex attribute (convex > 0.5, concave < 0.5)."""
    me = ob.data
    n_verts = len(me.vertices)
    if n_verts == 0:
        return
    coords = np.empty(n_verts * 3, dtype=np.float32)
    normals = np.empty(n_verts * 3, dtype=np.float32)
    me.vertices.foreach_get("co", coords)
    me.vertices.foreach_get("normal", normals)
    co = coords.reshape(n_verts, 3)
    no = normals.reshape(n_verts, 3)

    kd = KDTree(n_verts)
    for i, c in enumerate(co):
        kd.insert(c, i)
    kd.balance()

    curv = np.full(n_verts, 0.5, dtype=np.float32)
    for i in range(n_verts):
        nb = [idx for _, idx, _ in kd.find_range(co[i], edge_width) if idx != i]
        if nb:
            diff = co[nb] - co[i]
            # Negative dot -> neighbours sit behind normal -> convex edge (>0.5)
            mean_h = float(np.mean(diff @ no[i]))
            curv[i] = np.clip(0.5 - mean_h / (edge_width * 0.5), 0.0, 1.0)

    attr = me.attributes.get("TX_Curvature") or me.attributes.new("TX_Curvature", "FLOAT", "POINT")
    attr.data.foreach_set("value", curv)


def wire_curvature_wear_on_carbon(mat, wear=0.14, grime=0.22):
    """Add curvature-driven edge highlights + cavity grime + roughness breakup (Blender 4.5 safe)."""
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return

    attr_n = nt.nodes.new("ShaderNodeAttribute")
    attr_n.attribute_name = "TX_Curvature"

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 35.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

    # Convex edge mask (TX_Curvature > 0.58) * noise -> subtle resin/fiber edge sheen
    edge_ramp = nt.nodes.new("ShaderNodeMapRange")
    edge_ramp.inputs["From Min"].default_value = 0.56
    edge_ramp.inputs["From Max"].default_value = 0.85
    nt.links.new(attr_n.outputs["Fac"], edge_ramp.inputs["Value"])

    edge_mul = nt.nodes.new("ShaderNodeMath")
    edge_mul.operation = "MULTIPLY"
    nt.links.new(edge_ramp.outputs["Result"], edge_mul.inputs[0])
    nt.links.new(noise.outputs["Fac"], edge_mul.inputs[1])

    edge_amt = nt.nodes.new("ShaderNodeMath")
    edge_amt.operation = "MULTIPLY"
    edge_amt.inputs[1].default_value = wear
    nt.links.new(edge_mul.outputs["Value"], edge_amt.inputs[0])

    # Concave grime mask (TX_Curvature < 0.44)
    grime_ramp = nt.nodes.new("ShaderNodeMapRange")
    grime_ramp.inputs["From Min"].default_value = 0.44
    grime_ramp.inputs["From Max"].default_value = 0.15
    nt.links.new(attr_n.outputs["Fac"], grime_ramp.inputs["Value"])

    grime_amt = nt.nodes.new("ShaderNodeMath")
    grime_amt.operation = "MULTIPLY"
    grime_amt.inputs[1].default_value = grime
    nt.links.new(grime_ramp.outputs["Result"], grime_amt.inputs[0])

    # Wrap Base Color
    bc_sock = bsdf.inputs["Base Color"]
    orig_bc_link = bc_sock.links[0].from_socket if bc_sock.is_linked else None
    mix_grime = nt.nodes.new("ShaderNodeMix")
    mix_grime.data_type = "RGBA"
    mix_grime.inputs["B"].default_value = (0.014, 0.015, 0.018, 1.0)
    nt.links.new(grime_amt.outputs["Value"], mix_grime.inputs["Factor"])
    if orig_bc_link:
        nt.links.new(orig_bc_link, mix_grime.inputs["A"])
    else:
        mix_grime.inputs["A"].default_value = bc_sock.default_value

    mix_edge = nt.nodes.new("ShaderNodeMix")
    mix_edge.data_type = "RGBA"
    mix_edge.inputs["B"].default_value = (0.16, 0.18, 0.21, 1.0)
    nt.links.new(edge_amt.outputs["Value"], mix_edge.inputs["Factor"])
    nt.links.new(mix_grime.outputs["Result"], mix_edge.inputs["A"])
    nt.links.new(mix_edge.outputs["Result"], bc_sock)


def prepare_decalmachine_pngs():
    """Convert DECALmachine Aircraft masks.png into crisp transparent RGBA stencil PNGs using bpy + numpy."""
    os.makedirs(TEX_DECAL_DIR, exist_ok=True)
    specs = [
        ("001", "stencil_access.png", (215, 220, 226)),
        ("004", "stencil_battery.png", (225, 130, 35)),
        ("008", "stencil_caution_compass.png", (225, 195, 65)),
    ]
    paths = {}
    for folder, out_name, tint in specs:
        mask_p = os.path.join(DECALMACHINE_AIRCRAFT, folder, "masks.png")
        out_p = os.path.join(TEX_DECAL_DIR, out_name)
        if os.path.exists(mask_p):
            im = bpy.data.images.load(mask_p, check_existing=False)
            w, h = im.size[0], im.size[1]
            buf = np.empty(w * h * 4, dtype=np.float32)
            im.pixels.foreach_get(buf)
            bpy.data.images.remove(im)

            rgba = buf.reshape(h, w, 4)
            alpha_band = rgba[:, :, 3] if float(rgba[:, :, 3].min()) < 0.98 else rgba[:, :, 0]

            out_rgba = np.empty((h, w, 4), dtype=np.float32)
            out_rgba[:, :, 0] = tint[0] / 255.0
            out_rgba[:, :, 1] = tint[1] / 255.0
            out_rgba[:, :, 2] = tint[2] / 255.0
            out_rgba[:, :, 3] = alpha_band

            out_im = bpy.data.images.new(out_name, w, h, alpha=True)
            out_im.pixels.foreach_set(out_rgba.ravel())
            out_im.filepath_raw = out_p
            out_im.file_format = "PNG"
            out_im.save()
            bpy.data.images.remove(out_im)
            paths[folder] = out_p
    return paths


# =============================================================================
# STL EXPORT
# =============================================================================
def export_flat_stl(ob, filepath, pre_rot_deg=(0.0, 0.0, 0.0)):
    bpy.ops.object.select_all(action="DESELECT")
    dup = ob.copy()
    dup.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(dup)
    dup.location = (0.0, 0.0, 0.0)
    dup.rotation_euler = Euler([math.radians(a) for a in pre_rot_deg], "XYZ")
    dup.scale = (1.0, 1.0, 1.0)
    apply_transform(dup, loc=False, rot=True, scale=True)

    xs = [v.co.x for v in dup.data.vertices]
    ys = [v.co.y for v in dup.data.vertices]
    zs = [v.co.z for v in dup.data.vertices]
    cx, cy, z0 = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), min(zs)
    for v in dup.data.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= z0
    dup.data.update()

    dup.select_set(True)
    bpy.context.view_layer.objects.active = dup
    clean_object_mesh(dup, merge_dist=5e-5, degen_dist=5e-5, triangulate=True)
    bpy.ops.wm.stl_export(
        filepath=filepath, export_selected_objects=True,
        global_scale=1000.0, ascii_format=False,
        forward_axis="Y", up_axis="Z", apply_modifiers=True,
    )
    dup.select_set(False)
    md = dup.data
    bpy.data.objects.remove(dup, do_unlink=True)
    if md and md.users == 0:
        bpy.data.meshes.remove(md)


def main():
    os.makedirs(CAD_DIR, exist_ok=True)
    os.makedirs(STL_DIR, exist_ok=True)

    reset_scene()
    mats = setup_materials()
    col_frame = ensure_collection("Printable_Frame")
    col_elec = ensure_collection("Electronics_Reference")
    col_decals = ensure_collection("Showcase_Decals")
    col_tmp = ensure_collection("_Temp_Cutters")

    # 1. Build all 8 master printable parts
    lower = build_lower_chassis(col_frame, col_tmp, mats)
    upper = build_upper_deck(col_frame, col_tmp, mats)
    canopy = build_aero_canopy(col_frame, col_tmp, mats)
    arm_master = build_arm_master(col_frame, col_tmp, mats)
    arch_master = build_landing_arch_master(col_frame, col_tmp, mats)
    runner_master = build_skid_runner_master(col_frame, col_tmp, mats)
    gps_mast = build_gps_mast(col_frame, col_tmp, mats)
    nose_pod = build_nose_camera_pod(col_frame, col_tmp, mats)
    bpy.data.collections.remove(col_tmp)

    # 2. Export exact watertight STLs BEFORE adding showcase display modifiers
    export_flat_stl(lower, os.path.join(STL_DIR, "01_lower_chassis.stl"))
    export_flat_stl(upper, os.path.join(STL_DIR, "02_upper_deck.stl"))
    export_flat_stl(canopy, os.path.join(STL_DIR, "03_aero_canopy.stl"))
    export_flat_stl(arm_master, os.path.join(STL_DIR, "04_cf_truss_arm_x4.stl"))
    export_flat_stl(arch_master, os.path.join(STL_DIR, "05a_landing_arch_x2.stl"))
    export_flat_stl(runner_master, os.path.join(STL_DIR, "05b_skid_runner_x2.stl"))
    export_flat_stl(gps_mast, os.path.join(STL_DIR, "06_gps_mast.stl"))
    export_flat_stl(nose_pod, os.path.join(STL_DIR, "07_nose_camera_pod.stl"))

    # 3. Assemble full drone
    upper.location = (0.0, 0.0, PARAMS["upper_z_mm"] * MM)
    canopy.location = (0.0, 0.0, (PARAMS["upper_z_mm"] + 10.5) * MM)
    gps_mast.location = (0.0, -66.0 * MM, (PARAMS["upper_z_mm"] + 6.6) * MM)

    nose_pod.rotation_euler = Euler((math.radians(-90.0), 0.0, 0.0), "XYZ")
    nose_pod.location = (0.0, 94.0 * MM, 13.0 * MM)
    apply_transform(nose_pod, loc=False, rot=True, scale=True)

    arm_objs = [arm_master]
    for _ in range(3):
        c = arm_master.copy()
        c.data = arm_master.data.copy()
        col_frame.objects.link(c)
        arm_objs.append(c)
    for ob_arm, (tag, sx, sy) in zip(arm_objs, MOTOR_POSITIONS):
        ang = math.atan2(sy, sx)
        ob_arm.name = f"04_cf_truss_arm_{tag}"
        ob_arm.location = (0.0, 0.0, PARAMS["arm_z_bottom_mm"] * MM)
        ob_arm.rotation_euler = Euler((0.0, 0.0, ang), "XYZ")
        apply_transform(ob_arm, loc=False, rot=True, scale=True)

    arch_f = arch_master
    arch_r = arch_master.copy()
    arch_r.data = arch_master.data.copy()
    col_frame.objects.link(arch_r)
    for ob_arch, (tag, sy) in zip((arch_f, arch_r), [("F", +PARAMS["arch_y_mm"]), ("R", -PARAMS["arch_y_mm"])]):
        ob_arch.name = f"05a_landing_arch_{tag}"
        ob_arch.rotation_euler = Euler((math.radians(-90.0), 0.0, 0.0), "XYZ")
        ob_arch.location = (0.0, (sy - 6.0) * MM, 0.0)
        apply_transform(ob_arch, loc=False, rot=True, scale=True)

    run_r = runner_master
    run_l = runner_master.copy()
    run_l.data = runner_master.data.copy()
    col_frame.objects.link(run_l)
    run_r.name = "05b_skid_runner_R"
    run_r.location = (+PARAMS["skid_track_half_mm"] * MM, 0.0, -PARAMS["skid_height_mm"] * MM)
    run_l.name = "05b_skid_runner_L"
    run_l.rotation_euler = Euler((0.0, 0.0, math.pi), "XYZ")
    run_l.location = (-PARAMS["skid_track_half_mm"] * MM, 0.0, -PARAMS["skid_height_mm"] * MM)
    apply_transform(run_l, loc=False, rot=True, scale=True)

    # 4. Build High-Detail Hardware, Motors, Twisted Props & Reference Electronics
    build_electronics_and_hardware(col_elec, mats)

    # 5. Apply Blender Skills Repo Hard-Surface Stack + Smart Materials + DECALmachine Decals
    frame_names = [o.name for o in col_frame.objects]
    for ob in col_frame.objects:
        set_smooth_shading(ob)

    # Non-destructive Hard-Surface Stack: Bevel (MITER_ARC, 2 segs, 0.25 mm) + WeightedNormal
    hs_report = apply_stack.run(
        objects=frame_names, preset="midpoly", width=0.00025,
        segments=2, angle=35.0, solver="MANIFOLD", apply=False,
    )
    print("[SKILL apply_stack]", hs_report.get("ok"), len(hs_report.get("objects", {})), "objects")

    # Compute TX_Curvature vertex attributes & wire curvature wear/grime into carbon shaders
    for ob in col_frame.objects:
        compute_tx_curvature(ob, edge_width=0.004)
    for mkey in ("cf_dark", "cf_slate", "cf_canopy"):
        wire_curvature_wear_on_carbon(mats[mkey], wear=0.16, grime=0.22)
    print("[SKILL curvature_wear] Applied TX_Curvature + edge/grime shader layers")

    # DECALmachine Aircraft decals placed via z-fight-safe decal.py (offset=1.8 mm)
    decal_imgs = prepare_decalmachine_pngs()
    decal_placements = [
        ("008", "03_aero_canopy", (0.0, 0.044, 0.062), 0.020, 0.0, "DC_Canopy_Caution"),
        ("001", "01_lower_chassis", (0.024, 0.082, 0.014), 0.018, 0.0, "DC_Chassis_Access_R"),
        ("004", "01_lower_chassis", (-0.024, -0.082, 0.014), 0.018, 0.0, "DC_Chassis_Battery_L"),
    ]
    for dkey, target_name, at_pt, dsize, drot, dname in decal_placements:
        if dkey in decal_imgs:
            dmat = bpy.data.materials.get("M_" + dname) or bpy.data.materials.new("M_" + dname)
            dmat.use_nodes = True
            res = skill_decal.run(
                target=target_name, at=at_pt, image=decal_imgs[dkey],
                size=dsize, rotation=drot, offset=0.0018, subdiv=16, name=dname,
            )
            d_obj = bpy.data.objects.get(dname)
            if d_obj:
                for c in list(d_obj.users_collection):
                    c.objects.unlink(d_obj)
                col_decals.objects.link(d_obj)
            print(f"[SKILL decal {dname}]", res)

    # 6. Save .blend
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"[OK] Saved v2 Pro Aerospace assembly: {BLEND_PATH}")
    print(f"[OK] Exported 8 STLs to: {STL_DIR}")


if __name__ == "__main__":
    main()
