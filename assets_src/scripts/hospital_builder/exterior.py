"""Fachada hospitalaria, marquesina de urgencias, tótem, mobiliario urbano y paisajismo orgánico."""

import math
import numpy as np
import bmesh
from mathutils import Vector

from .mesh_kit import (
    finalize_mesh_object,
    create_closed_loft,
    create_bezier_tube,
    create_lathe_profile,
    create_extruded_profile,
    add_beveled_box,
    add_cylinder_clean,
    add_box,
    add_3d_text,
)
from .ambulance import build_emergency_ambulance

COLLECTION_ARCH = "01_Architecture"
COLLECTION_EXT = "07_Exterior_Landscape"
COLLECTION_SIGNAGE = "08_Signage"


def _build_single_mesh_cross(name: str, x_pos: float, y_center: float, z_center: float, arm_len: float, arm_thick: float, depth: float, mat, collection: str):
    """Cruz médica de polígono único de 12 vértices (elimina z-fighting en tótem, marquesina y coronamiento)."""
    a = arm_len * 0.5
    t = arm_thick * 0.5
    pts_2d = [
        (-t,  a), ( t,  a), ( t,  t),
        ( a,  t), ( a, -t), ( t, -t),
        ( t, -a), (-t, -a), (-t, -t),
        (-a, -t), (-a,  t), (-t,  t),
    ]
    create_extruded_profile(
        name, pts_2d, depth=depth, mat=mat,
        loc_xyz=(x_pos, y_center, z_center),
        rot_xyz=(0.0, 0.0, math.pi / 2.0),
        bevel_width=0.005, bevel_segments=2, smooth=False,
        collection=collection,
    )


def _build_organic_tree(idx: int, tx: float, ty: float, t_scale: float, mats: dict):
    """Árbol arquitectónico orgánico: alcorque biselado, tronco cónico con raíces, ramas curvas y copa esculpida."""
    # Alcorque de hormigón + tierra
    add_cylinder_clean(
        f"Tree_PlanterRim_{idx}", (tx, ty, 0.09), radius=0.80 * t_scale, depth=0.14,
        mat=mats["facade_white"], vertices=20, collection=COLLECTION_EXT,
    )
    add_cylinder_clean(
        f"Tree_SoilRing_{idx}", (tx, ty, 0.11), radius=0.68 * t_scale, depth=0.10,
        mat=mats["soil"], vertices=18, collection=COLLECTION_EXT,
    )

    # Tronco orgánico ahusado con ensanchamiento basal (create_closed_loft)
    trunk_secs = [
        (0.08 * t_scale, 0.0, 0.0, 0.25 * t_scale, 0.24 * t_scale),
        (0.45 * t_scale, 0.02 * t_scale, -0.01 * t_scale, 0.17 * t_scale, 0.17 * t_scale),
        (1.35 * t_scale, -0.02 * t_scale, 0.02 * t_scale, 0.145 * t_scale, 0.14 * t_scale),
        (2.35 * t_scale, 0.01 * t_scale, 0.0, 0.115 * t_scale, 0.115 * t_scale),
        (2.75 * t_scale, 0.0, 0.0, 0.075 * t_scale, 0.075 * t_scale),
    ]
    create_closed_loft(
        f"Tree_Trunk_{idx}", trunk_secs, mats["wood_trunk"],
        loc_xyz=(tx, ty, 0.0), segs=12, subdiv=0, crisp_ends=False,
        collection=COLLECTION_EXT,
    )

    # 3 Ramas estructurales curvas saliendo del tronco
    for br_i, br_ang in enumerate((0.4 + idx * 0.5, 2.5 + idx * 0.5, 4.6 + idx * 0.5)):
        ca, sa = math.cos(br_ang), math.sin(br_ang)
        br_pts = [
            (tx, ty, 2.10 * t_scale),
            (tx + ca * 0.34 * t_scale, ty + sa * 0.34 * t_scale, 2.52 * t_scale),
            (tx + ca * 0.68 * t_scale, ty + sa * 0.68 * t_scale, 2.95 * t_scale),
        ]
        create_bezier_tube(
            f"Tree_Branch_{idx}_{br_i}", br_pts, bevel_radius=0.055 * t_scale,
            mat=mats["wood_trunk"], resolution=5, bevel_res=3, collection=COLLECTION_EXT,
        )

    # Copa orgánica multicapa con desplazamiento sinusoidal sutil (evita esferas lisas sintéticas)
    canopy_clusters = [
        ( 0.00,  0.00, 3.35, 1.24, (1.06, 1.04, 0.86), mats["foliage"]),
        ( 0.62,  0.38, 3.08, 0.92, (1.02, 0.94, 0.84), mats["foliage_light"]),
        (-0.58,  0.32, 3.16, 0.94, (0.98, 1.04, 0.86), mats["foliage"]),
        ( 0.22, -0.62, 3.04, 0.88, (0.96, 1.02, 0.82), mats["foliage_light"]),
        (-0.36, -0.48, 3.12, 0.86, (1.04, 0.96, 0.84), mats["foliage"]),
        ( 0.08,  0.06, 4.12, 0.96, (1.00, 1.00, 0.84), mats["foliage_light"]),
    ]
    for c_i, (cx_o, cy_o, cz_o, cr, csc, cmat) in enumerate(canopy_clusters):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=cr * t_scale)
        phase = idx * 1.7 + c_i * 2.3
        for v in bm.verts:
            # Deformación orgánica suave en hojas/racimos
            wobble = 1.0 + 0.08 * math.sin(v.co.x * 3.1 + phase) * math.cos(v.co.y * 3.1 - phase) + 0.05 * math.sin(v.co.z * 4.2 + phase)
            v.co.x *= csc[0] * wobble
            v.co.y *= csc[1] * wobble
            v.co.z *= csc[2] * wobble
        finalize_mesh_object(
            f"Tree_Canopy_{idx}_{c_i}", bm,
            (tx + cx_o * t_scale, ty + cy_o * t_scale, cz_o * t_scale),
            cmat, subdiv=0, smooth=True, collection=COLLECTION_EXT,
        )


def _build_modern_bench(bench_idx: int, bx_bench: float, by_bench: float, mats: dict):
    """Banco urbano moderno con listones de madera biselados, patas metálicas y apoyabrazos."""
    back_sign = 1.0 if by_bench > 0 else -1.0
    # 4 listones de asiento
    for s_i, dy in enumerate((-0.18, -0.06, 0.06, 0.18)):
        add_beveled_box(
            f"PlazaBench_SeatSlat_{bench_idx}_{s_i}",
            (bx_bench, by_bench + dy, 0.45), (1.82, 0.095, 0.036),
            mats["wood_trunk"], bevel_width=0.008, segments=2, collection=COLLECTION_EXT,
        )
    # 3 listones de respaldo ligeramente inclinados
    back_rot = math.radians(-12.0 * back_sign)
    for b_i, dz in enumerate((0.62, 0.74, 0.86)):
        add_beveled_box(
            f"PlazaBench_BackSlat_{bench_idx}_{b_i}",
            (bx_bench, by_bench + back_sign * (0.25 + b_i * 0.025), dz), (1.82, 0.036, 0.092),
            mats["wood_trunk"], bevel_width=0.008, segments=2,
            rot_xyz=(back_rot, 0.0, 0.0), collection=COLLECTION_EXT,
        )
    # 2 Bastidores metálicos laterales con patas y apoyabrazos
    for l_idx, lx in enumerate((-0.76, 0.76)):
        add_beveled_box(
            f"PlazaBench_Leg_{bench_idx}_{l_idx}",
            (bx_bench + lx, by_bench, 0.22), (0.065, 0.50, 0.44),
            mats["dark_metal"], bevel_width=0.012, segments=2, collection=COLLECTION_EXT,
        )
        add_beveled_box(
            f"PlazaBench_BackPost_{bench_idx}_{l_idx}",
            (bx_bench + lx, by_bench + back_sign * 0.25, 0.66), (0.055, 0.055, 0.46),
            mats["dark_metal"], bevel_width=0.010, segments=2,
            rot_xyz=(back_rot, 0.0, 0.0), collection=COLLECTION_EXT,
        )
        add_beveled_box(
            f"PlazaBench_Arm_{bench_idx}_{l_idx}",
            (bx_bench + lx, by_bench - back_sign * 0.02, 0.62), (0.060, 0.48, 0.032),
            mats["dark_metal"], bevel_width=0.008, segments=2, collection=COLLECTION_EXT,
        )


def _build_street_lamp(idx: int, lx: float, ly: float, mats: dict):
    """Farola LED arquitectónica con poste cónico torneado, brazo curvo y cabezal aerodinámico."""
    pole_prof = [
        (0.14, 0.00),
        (0.14, 0.14),
        (0.085, 0.22),
        (0.068, 2.20),
        (0.050, 4.15),
    ]
    create_lathe_profile(
        f"StreetLight_Pole_{idx}", pole_prof, mats["satin_pillar"],
        loc_xyz=(lx, ly, 0.0), segs=16, collection=COLLECTION_EXT,
    )
    arm_pts = [
        (lx, ly, 4.05),
        (lx + 0.15, ly, 4.30),
        (lx + 0.52, ly, 4.34),
        (lx + 0.85, ly, 4.30),
    ]
    create_bezier_tube(
        f"StreetLight_Arm_{idx}", arm_pts, bevel_radius=0.036,
        mat=mats["satin_pillar"], resolution=6, bevel_res=4, collection=COLLECTION_EXT,
    )
    add_beveled_box(
        f"StreetLight_Head_{idx}", (lx + 0.88, ly, 4.28), (0.52, 0.26, 0.075),
        mats["dark_metal"], bevel_width=0.020, segments=3, collection=COLLECTION_EXT,
    )
    add_beveled_box(
        f"StreetLight_Lamp_{idx}", (lx + 0.88, ly, 4.238), (0.42, 0.18, 0.018),
        mats["led_panel"], bevel_width=0.004, segments=1, collection=COLLECTION_EXT,
    )


def _build_led_bollard(b_idx: int, bx_p: float, by_p: float, mats: dict):
    """Bolardo arquitectónico torneado de acero inoxidable con cabezal redondeado y anillo LED cyan."""
    bol_prof = [
        (0.105, 0.00),
        (0.105, 0.05),
        (0.082, 0.07),
        (0.082, 0.74),
        (0.078, 0.74),
    ]
    create_lathe_profile(
        f"Bollard_Post_{b_idx}", bol_prof, mats["steel"],
        loc_xyz=(bx_p, by_p, 0.0), segs=20, collection=COLLECTION_EXT,
    )
    add_cylinder_clean(
        f"Bollard_Ring_{b_idx}", (bx_p, by_p, 0.785), radius=0.080, depth=0.08,
        mat=mats["cyan_led"], vertices=20, collection=COLLECTION_EXT,
    )
    cap_prof = [(0.082, 0.00), (0.082, 0.06), (0.070, 0.095), (0.040, 0.11)]
    create_lathe_profile(
        f"Bollard_Cap_{b_idx}", cap_prof, mats["steel"],
        loc_xyz=(bx_p, by_p, 0.825), segs=20, collection=COLLECTION_EXT,
    )


def build_hospital_exterior_and_plaza(RX: float, RY: float, RZ: float, mats: dict):
    """Construye fachada hospitalaria, portal automático, marquesina, tótem, plaza, ambulancia y paisajismo."""
    west_x = -RX / 2.0  # X = -12.0

    # 1. Dintel superior, pilares y ventanales de planta baja (muro Oeste)
    add_box("Wall_West_Lintel", (west_x, 0.0, 3.275), (0.28, RY, 1.05), mats["facade_white"], bevel_width=0.01)

    for side_tag, y_c in [("South", -8.40), ("North", 8.40)]:
        add_box(f"Wall_West_CornerWainscot_{side_tag}", (west_x, y_c, 0.55), (0.28, 1.20, 1.10), mats["wall_wainscot"], bevel_width=0.01)
        add_box(f"Wall_West_CornerUpper_{side_tag}", (west_x, y_c, 1.925), (0.28, 1.20, 1.65), mats["facade_white"], bevel_width=0.01)

    for side_tag, y_c in [("South", -5.625), ("North", 5.625)]:
        add_box(f"Wall_West_WindowSill_{side_tag}", (west_x, y_c, 0.55), (0.28, 4.35, 1.10), mats["wall_wainscot"], bevel_width=0.01)
        add_box(f"Baseboard_West_{side_tag}", (west_x + 0.15, y_c, 0.08), (0.04, 4.35, 0.16), mats["baseboard"], bevel_width=0.005)
        add_box(f"BumperRail_West_{side_tag}", (west_x + 0.16, y_c, 0.92), (0.04, 4.20, 0.14), mats["steel"], bevel_width=0.01)

    for side_tag, y_c in [("South", -3.625), ("North", 3.625)]:
        add_box(f"Wall_West_MidPier_{side_tag}", (west_x, y_c, 1.925), (0.30, 0.35, 1.65), mats["facade_white"], bevel_width=0.01)

    for side_tag, y_c in [("South", -5.80), ("North", 5.80)]:
        add_box(f"GroundWin_FrameTop_{side_tag}", (west_x, y_c, 2.72), (0.16, 3.95, 0.06), mats["steel"], bevel_width=0.005)
        add_box(f"GroundWin_FrameBot_{side_tag}", (west_x, y_c, 1.12), (0.16, 3.95, 0.06), mats["steel"], bevel_width=0.005)
        add_box(f"GroundWin_Glass_{side_tag}", (west_x, y_c, 1.92), (0.04, 3.90, 1.56), mats["clear_glass"], bevel_width=0.0)
        for mul_y in [y_c - 1.30, y_c, y_c + 1.30]:
            add_box(f"GroundWin_Mullion_{side_tag}_{mul_y:.1f}", (west_x, mul_y, 1.92), (0.10, 0.05, 1.58), mats["steel"], bevel_width=0.005)

    # Puertas automáticas corredizas abiertas (vano libre Y in [-1.75, +1.75])
    add_beveled_box("AutoDoor_HeaderBox", (west_x - 0.06, 0.0, 2.70), (0.26, 7.00, 0.20), mats["steel"], bevel_width=0.012, segments=2, collection=COLLECTION_ARCH)
    add_beveled_box("AutoDoor_Sensor", (west_x - 0.20, 0.0, 2.72), (0.06, 0.26, 0.06), mats["dark_metal"], bevel_width=0.008, segments=2, collection=COLLECTION_ARCH)
    for side_tag, jy in [("Left", -1.80), ("Right", 1.80)]:
        add_box(f"AutoDoor_Jamb_{side_tag}", (west_x, jy, 1.35), (0.28, 0.08, 2.70), mats["steel"], bevel_width=0.01)

    for side_tag, fy in [("Left", -2.65), ("Right", 2.65)]:
        add_box(f"AutoDoor_FixedGlass_{side_tag}", (west_x, fy, 1.32), (0.04, 1.60, 2.60), mats["clear_glass"], bevel_width=0.0)
        add_box(f"AutoDoor_FixedRailBot_{side_tag}", (west_x, fy, 0.06), (0.08, 1.62, 0.12), mats["steel"], bevel_width=0.005)

    for side_tag, oy in [("OpenLeft", -2.55), ("OpenRight", 2.55)]:
        dx = west_x - 0.10
        add_box(f"AutoDoor_SlidingGlass_{side_tag}", (dx, oy, 1.32), (0.04, 1.65, 2.56), mats["clear_glass"], bevel_width=0.0)
        add_box(f"AutoDoor_SlidingFrameTop_{side_tag}", (dx, oy, 2.58), (0.07, 1.68, 0.08), mats["steel"], bevel_width=0.005)
        add_box(f"AutoDoor_SlidingFrameBot_{side_tag}", (dx, oy, 0.08), (0.07, 1.68, 0.14), mats["steel"], bevel_width=0.005)
        add_box(f"AutoDoor_SafetyBar_{side_tag}", (dx - 0.03, oy, 1.05), (0.03, 1.45, 0.05), mats["steel"], bevel_width=0.005)

    # 2. Alas laterales y Volumen Superior con Muro Cortina y Perfilería Profunda
    for wing_tag, wy_c in [("SouthWing", -11.5), ("NorthWing", 11.5)]:
        add_box(f"Hospital_GroundWing_{wing_tag}", (-2.0, wy_c, 2.0), (20.0, 5.0, 4.0), mats["facade_white"], bevel_width=0.02)
        add_box(f"Hospital_WingPlinth_{wing_tag}", (-2.05, wy_c, 0.55), (20.1, 5.05, 1.10), mats["wall_wainscot"], bevel_width=0.01)
        add_box(f"Hospital_WingWindow_{wing_tag}", (west_x - 0.04, wy_c, 2.05), (0.12, 3.20, 1.55), mats["curtain_glass"], bevel_width=0.01)

    add_box("Hospital_UpperCore", (0.0, 0.0, 7.30), (23.8, 27.6, 6.60), mats["facade_white"], bevel_width=0.02)
    add_box("Hospital_CurtainWall_West", (west_x - 0.06, 0.0, 7.30), (0.12, 26.4, 6.10), mats["curtain_glass"], bevel_width=0.0)

    for f_idx, fz in enumerate([4.02, 7.30, 10.55]):
        add_box(f"Hospital_SlabBand_{f_idx}", (west_x - 0.22, 0.0, fz), (0.55, 28.2, 0.48), mats["facade_white"], bevel_width=0.02)
        add_box(f"Hospital_SlabAccent_{f_idx}", (west_x - 0.48, 0.0, fz), (0.08, 28.25, 0.14), mats["facade_blue"], bevel_width=0.01)

    for col_y in [-13.6, -9.0, -4.4, 4.4, 9.0, 13.6]:
        add_box(f"Hospital_FacadeColumn_{col_y}", (west_x - 0.22, col_y, 5.35), (0.48, 0.56, 10.70), mats["facade_white"], bevel_width=0.02)
        add_box(f"Hospital_ColumnFin_{col_y}", (west_x - 0.48, col_y, 7.30), (0.08, 0.16, 6.40), mats["facade_blue"], bevel_width=0.01)

    for mul_y in np.linspace(-12.4, 12.4, 15):
        add_box(f"Hospital_CurtainMullion_{mul_y:.1f}", (west_x - 0.14, float(mul_y), 7.30), (0.08, 0.06, 6.20), mats["steel"], bevel_width=0.006)

    # Frontis Superior y Tipografía Vectorial 3D "HOSPITAL ATENEO+"
    add_beveled_box("Hospital_CrownTower", (west_x - 0.18, 0.0, 11.65), (2.20, 15.2, 1.90), mats["facade_white"], bevel_width=0.03, segments=2, collection=COLLECTION_ARCH)
    add_beveled_box("Hospital_CrownCap", (west_x - 0.28, 0.0, 12.68), (2.45, 15.5, 0.24), mats["facade_blue"], bevel_width=0.02, segments=2, collection=COLLECTION_ARCH)
    add_beveled_box("Hospital_CrownSignBoard", (west_x - 1.30, 0.0, 11.65), (0.10, 11.4, 1.35), mats["facade_blue"], bevel_width=0.02, segments=2, collection=COLLECTION_SIGNAGE)

    add_3d_text("Hospital_Crown3DText", "HOSPITAL ATENEO+", (west_x - 1.36, 0.0, 11.65), size=0.82, extrude=0.05, mat=mats["led_panel"])

    for c_idx, cy_cross in enumerate((-6.45, 6.45)):
        _build_single_mesh_cross(
            f"Hospital_CrownCross_{c_idx}", west_x - 1.35, cy_cross, 11.65,
            arm_len=1.02, arm_thick=0.30, depth=0.10, mat=mats["cyan_led"], collection=COLLECTION_SIGNAGE,
        )

    # 3. Marquesina de Urgencias (Porte-Cochère) con columnas con base/capitel y cruces sin z-fighting
    canopy_x = -15.10
    add_beveled_box("Canopy_RoofDeck", (canopy_x, 0.0, 3.62), (6.40, 11.2, 0.34), mats["facade_white"], bevel_width=0.025, segments=2, collection=COLLECTION_ARCH)
    add_beveled_box("Canopy_UpperTrim", (canopy_x, 0.0, 3.83), (6.52, 11.42, 0.10), mats["facade_blue"], bevel_width=0.014, segments=2, collection=COLLECTION_ARCH)

    add_beveled_box("Canopy_SignFrame", (-18.32, 0.0, 3.68), (0.12, 6.80, 0.76), mats["facade_white"], bevel_width=0.018, segments=2, collection=COLLECTION_SIGNAGE)
    add_beveled_box("Canopy_SignRedBoard", (-18.36, 0.0, 3.68), (0.10, 6.60, 0.62), mats["crash_red"], bevel_width=0.012, segments=2, collection=COLLECTION_SIGNAGE)
    add_3d_text("Canopy_Urgencias3DText", "URGENCIAS 24H", (-18.42, 0.0, 3.68), size=0.46, extrude=0.04, mat=mats["led_panel"])

    for u_idx, cy_u in enumerate((-2.75, 2.75)):
        _build_single_mesh_cross(
            f"Canopy_UrgCross_{u_idx}", -18.42, cy_u, 3.68,
            arm_len=0.38, arm_thick=0.12, depth=0.05, mat=mats["led_panel"], collection=COLLECTION_SIGNAGE,
        )

    for cx_col in (-17.6, -14.2):
        for cy_col in (-4.8, 4.8):
            add_cylinder_clean(f"Canopy_Column_{cx_col}_{cy_col}", (cx_col, cy_col, 1.75), 0.20, 3.40, mats["satin_pillar"], vertices=24, collection=COLLECTION_ARCH)
            add_cylinder_clean(f"Canopy_ColBase_{cx_col}_{cy_col}", (cx_col, cy_col, 0.18), 0.27, 0.36, mats["facade_blue"], vertices=24, collection=COLLECTION_ARCH)
            add_cylinder_clean(f"Canopy_ColCap_{cx_col}_{cy_col}", (cx_col, cy_col, 3.40), 0.26, 0.14, mats["steel"], vertices=24, collection=COLLECTION_ARCH)

    for lx_c in (-17.0, -15.0, -13.2):
        for ly_c in (-2.4, 0.0, 2.4):
            add_box(f"Canopy_Downlight_{lx_c}_{ly_c}", (lx_c, ly_c, 3.44), (0.65, 0.65, 0.03), mats["led_panel"], bevel_width=0.005)

    # 4. Explanada Urbana, Calzada Asfáltica, Paso de Cebra y Parterres
    add_box("Exterior_SidewalkPlaza", (-15.5, 0.0, -0.10), (7.0, 20.0, 0.20), mats["floor"], bevel_width=0.0, uv_scale=(6.0, 14.0))
    add_box("Exterior_GuideCarpet", (-15.5, 0.0, 0.003), (7.0, 2.20, 0.004), mats["corridor_stripe"], bevel_width=0.0)
    add_box("Exterior_GuideBorderN", (-15.5, 1.15, 0.004), (7.0, 0.08, 0.004), mats["corridor_border"], bevel_width=0.0)
    add_box("Exterior_GuideBorderS", (-15.5, -1.15, 0.004), (7.0, 0.08, 0.004), mats["corridor_border"], bevel_width=0.0)

    add_box("Exterior_AsphaltRoad", (-32.5, 0.0, -0.11), (27.0, 19.2, 0.20), mats["asphalt"], bevel_width=0.0, uv_scale=(14.0, 10.0))

    for zebra_y in np.linspace(-2.1, 2.1, 7):
        add_box(f"Road_Crosswalk_{zebra_y:.2f}", (-24.2, float(zebra_y), 0.002), (7.5, 0.36, 0.004), mats["corridor_border"], bevel_width=0.0)

    add_box("Exterior_ArrivalPlaza", (-33.3, 0.0, -0.095), (9.4, 8.4, 0.20), mats["floor"], bevel_width=0.0, uv_scale=(6.0, 6.0))

    add_box("Campus_Lawn_FrontLeft", (-35.7, 21.2, -0.04), (20.6, 34.0, 0.22), mats["grass"], bevel_width=0.0, uv_scale=(11.0, 18.0))
    add_box("Campus_Curb_FrontLeft", (-35.7, 4.18, 0.06), (20.6, 0.24, 0.14), mats["facade_white"], bevel_width=0.01)

    add_box("Campus_Lawn_FrontRight", (-35.7, -21.2, -0.04), (20.6, 34.0, 0.22), mats["grass"], bevel_width=0.0, uv_scale=(11.0, 18.0))
    add_box("Campus_Curb_FrontRight", (-35.7, -4.18, 0.06), (20.6, 0.24, 0.14), mats["facade_white"], bevel_width=0.01)

    add_box("Campus_Lawn_MainLeft", (-5.7, 23.8, -0.04), (39.4, 28.4, 0.22), mats["grass"], bevel_width=0.0, uv_scale=(20.0, 15.0))
    add_box("Campus_Lawn_MainRight", (-5.7, -23.8, -0.04), (39.4, 28.4, 0.22), mats["grass"], bevel_width=0.0, uv_scale=(20.0, 15.0))

    # 5. Ambulancia SVA (hospital_builder/ambulance.py)
    build_emergency_ambulance(-21.8, -6.8, mats)

    # 6. Tótem Institucional sin z-fighting en la cruz médica
    add_beveled_box("Totem_Plinth", (-22.5, 5.8, 0.12), (0.76, 1.56, 0.24), mats["dark_metal"], bevel_width=0.02, segments=2, collection=COLLECTION_SIGNAGE)
    add_beveled_box("Totem_Base", (-22.5, 5.8, 0.34), (0.58, 1.38, 0.24), mats["steel"], bevel_width=0.016, segments=2, collection=COLLECTION_SIGNAGE)
    add_beveled_box("Totem_Body", (-22.5, 5.8, 1.90), (0.32, 1.26, 2.88), mats["facade_blue"], bevel_width=0.028, segments=3, collection=COLLECTION_SIGNAGE)
    add_beveled_box("Totem_WhiteAccent", (-22.5, 5.8, 1.90), (0.34, 1.04, 2.58), mats["facade_white"], bevel_width=0.016, segments=2, collection=COLLECTION_SIGNAGE)
    _build_single_mesh_cross(
        "Totem_Cross", -22.685, 5.8, 2.50,
        arm_len=0.52, arm_thick=0.16, depth=0.04, mat=mats["crash_red"], collection=COLLECTION_SIGNAGE,
    )
    add_3d_text("Totem_Text", "ATENEO+", (-22.69, 5.8, 1.65), size=0.22, extrude=0.02, mat=mats["facade_blue"])

    # 7. Arboleda Orgánica, Bolardos LED, Bancos Modernos y Farolas
    tree_positions = [
        (-28.8, -6.8, 1.05), (-28.8, 6.8, 1.05),
        (-24.8, -11.2, 1.15), (-24.8, 10.6, 1.15),
        (-19.2, -13.2, 1.20), (-19.2, 13.2, 1.20),
        (-15.2, -11.2, 1.10), (-15.2, 11.2, 1.10),
    ]
    for idx, (tx, ty, t_scale) in enumerate(tree_positions):
        _build_organic_tree(idx, tx, ty, t_scale, mats)

    for b_idx, (bx_p, by_p) in enumerate(((-19.5, -2.4), (-19.5, 2.4), (-28.8, -2.4), (-28.8, 2.4))):
        _build_led_bollard(b_idx, bx_p, by_p, mats)

    for bench_idx, by_bench in enumerate((-3.4, 3.4)):
        _build_modern_bench(bench_idx, -31.5, by_bench, mats)

    for idx, (lx, ly) in enumerate(((-26.2, -4.5), (-26.2, 4.5), (-19.2, -9.8), (-19.2, 9.8))):
        _build_street_lamp(idx, lx, ly, mats)
