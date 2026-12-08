"""
verify_stls.py — Binary STL Watertightness, Bounding Box, and CF-Filament Mass Verifier
Usage: python verify_stls.py
"""

import os
import struct
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
STL_DIR = os.path.join(ROOT_DIR, "cad", "stl")

# PETG-CF density: ~1.29 g/cm^3; 3-4 wall perimeters + 25% gyroid infill ≈ 58% effective fill
PETG_CF_DENSITY = 1.29
EFFECTIVE_FILL = 0.58
BED_MAX_XY_MM = 210.0  # Safe print area inside 220x220 mm bed

MULTIPLIERS = {
    "01_lower_chassis.stl": 1,
    "02_upper_deck.stl": 1,
    "03_aero_canopy.stl": 1,
    "04_cf_truss_arm_x4.stl": 4,
    "05a_landing_arch_x2.stl": 2,
    "05b_skid_runner_x2.stl": 2,
    "06_gps_mast.stl": 1,
    "07_nose_camera_pod.stl": 1,
}


def inspect_binary_stl(path):
    with open(path, "rb") as f:
        header = f.read(80)
        tri_count = struct.unpack("<I", f.read(4))[0]
        min_x = min_y = min_z = float("inf")
        max_x = max_y = max_z = float("-inf")
        signed_vol_mm3 = 0.0
        degen = 0
        edge_counts = {}

        def qpt(v):
            return (round(v[0], 4), round(v[1], 4), round(v[2], 4))

        for _ in range(tri_count):
            data = f.read(50)
            if len(data) < 50:
                raise ValueError(f"Truncated STL: {path}")
            vals = struct.unpack("<12fH", data)
            v1 = vals[3:6]
            v2 = vals[6:9]
            v3 = vals[9:12]
            for vx, vy, vz in (v1, v2, v3):
                if vx < min_x: min_x = vx
                if vy < min_y: min_y = vy
                if vz < min_z: min_z = vz
                if vx > max_x: max_x = vx
                if vy > max_y: max_y = vy
                if vz > max_z: max_z = vz

            # Signed tetrahedron volume
            cx = v2[1] * v3[2] - v2[2] * v3[1]
            cy = v2[2] * v3[0] - v2[0] * v3[2]
            cz = v2[0] * v3[1] - v2[1] * v3[0]
            signed_vol_mm3 += (v1[0] * cx + v1[1] * cy + v1[2] * cz) / 6.0

            # Edge area / degeneracy check
            ax, ay, az = v2[0] - v1[0], v2[1] - v1[1], v2[2] - v1[2]
            bx, by, bz = v3[0] - v1[0], v3[1] - v1[1], v3[2] - v1[2]
            nx = ay * bz - az * by
            ny = az * bx - ax * bz
            nz = ax * by - ay * bx
            if nx * nx + ny * ny + nz * nz < 1e-12:
                degen += 1

            p1, p2, p3 = qpt(v1), qpt(v2), qpt(v3)
            for a, b in ((p1, p2), (p2, p3), (p3, p1)):
                key = (a, b) if a < b else (b, a)
                edge_counts[key] = edge_counts.get(key, 0) + 1

    boundary_edges = sum(1 for c in edge_counts.values() if c == 1)
    nonmanif_edges = sum(1 for c in edge_counts.values() if c > 2)
    return {
        "file": os.path.basename(path),
        "tris": tri_count,
        "dx": max_x - min_x,
        "dy": max_y - min_y,
        "dz": max_z - min_z,
        "z_min": min_z,
        "vol_cm3": signed_vol_mm3 / 1000.0,
        "degen": degen,
        "boundary": boundary_edges,
        "nonmanif": nonmanif_edges,
    }


def main():
    files = sorted(f for f in os.listdir(STL_DIR) if f.lower().endswith(".stl"))
    if not files:
        print("[FAIL] No STL files found in", STL_DIR)
        sys.exit(1)

    print(f"{'File':<26} {'Qty':>3} {'Tris':>7} {'X(mm)':>7} {'Y(mm)':>7} {'Z(mm)':>7} {'Vol(cm3)':>9} {'Mass(g)':>8} {'Watertight'}")
    print("-" * 98)

    total_mass = 0.0
    all_ok = True
    for fname in files:
        r = inspect_binary_stl(os.path.join(STL_DIR, fname))
        qty = MULTIPLIERS.get(fname, 1)
        mass_each = r["vol_cm3"] * PETG_CF_DENSITY * EFFECTIVE_FILL
        total_mass += mass_each * qty
        wt = (r["boundary"] == 0 and r["nonmanif"] == 0 and r["vol_cm3"] > 0 and r["degen"] == 0)
        bed_ok = (r["dx"] <= BED_MAX_XY_MM and r["dy"] <= BED_MAX_XY_MM)
        z_ok = abs(r["z_min"]) < 0.05
        if not (wt and bed_ok and z_ok):
            all_ok = False
        status = "PASS" if (wt and bed_ok and z_ok) else f"FAIL(b={r['boundary']},nm={r['nonmanif']},bed={bed_ok},z={r['z_min']:.2f})"
        print(
            f"{fname:<26} {qty:>3} {r['tris']:>7} {r['dx']:>7.1f} {r['dy']:>7.1f} {r['dz']:>7.1f} "
            f"{r['vol_cm3']:>9.2f} {mass_each:>8.1f} {status}"
        )

    print("-" * 98)
    print(f"Estimated Total Printed Airframe Mass (PETG-CF @ {int(EFFECTIVE_FILL*100)}% eff. fill): {total_mass:.1f} g")
    if not all_ok:
        sys.exit(2)


if __name__ == "__main__":
    main()
