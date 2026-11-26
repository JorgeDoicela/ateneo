"""Modelado industrial de camas clínicas UCI articuladas Semi-Fowler (32°) en bmesh."""

import math
import bmesh
from mathutils import Vector

from .mesh_kit import (
    finalize_mesh_object,
    create_bezier_tube,
    create_lathe_profile,
    create_extruded_profile,
    add_beveled_box,
    add_cylinder_clean,
)

COLLECTION_BEDS = "03_Beds"


def _build_continuous_fowler_mattress(bay_id: str, bx: float, by: float, dir_sign: float, mats: dict):
    """
    Colchón viscoelástico continuo de una sola pieza en posición Semi-Fowler (32°).
    Elimina las 3 cajas rígidas y el hueco en la bisagra lumbar manteniendo la altura exacta
    de apoyo para los pacientes orgánicos (z_surf = 0.61 en pelvis/pies, 32° desde y = 0.25).
    """
    ang = math.radians(32.0)
    cos_f, sin_f = math.cos(ang), math.sin(ang)

    # Puntos centrales longitudinales (s desde pies hasta cabecera)
    # Tramo plano: y in [-1.06, 0.20], transición suave en [0.20, 0.34], respaldo 32° hasta s = 0.85
    spine_pts = []
    # 1. Tramo pies + pelvis (10 segmentos)
    for i in range(11):
        t = i / 10.0
        y = -1.06 + t * (0.20 - (-1.06))
        spine_pts.append((Vector((0.0, y, 0.475)), Vector((0.0, 0.0, 1.0))))

    # 2. Transición curva lumbar suave (4 segmentos de 0° a 32°)
    hinge_y, hinge_z = 0.20, 0.475
    bend_r = 0.14
    for i in range(1, 5):
        a = ang * (i / 4.0)
        # Arco suave tangente al plano y al respaldo
        py = hinge_y + bend_r * math.sin(a)
        pz = hinge_z + bend_r * (1.0 - math.cos(a))
        n_vec = Vector((0.0, -math.sin(a), math.cos(a)))
        spine_pts.append((Vector((0.0, py, pz)), n_vec))

    # 3. Tramo respaldo inclinado a 32° (8 segmentos hasta el cabecero)
    last_p = spine_pts[-1][0]
    rem_len = 0.78
    for i in range(1, 9):
        d = rem_len * (i / 8.0)
        py = last_p.y + d * cos_f
        pz = last_p.z + d * sin_f
        spine_pts.append((Vector((0.0, py, pz)), Vector((0.0, -sin_f, cos_f))))

    nx = 10
    w_half = 0.48
    thick = 0.142  # z_bot = 0.475 -> z_top = 0.617 (exacto para el paciente y manta)

    bm = bmesh.new()
    top_grid = []
    bot_grid = []
    ny = len(spine_pts)

    for iy, (p_bot_c, n_vec) in enumerate(spine_pts):
        ty = iy / float(ny - 1)
        # Redondeo sutil en extremos de pies y cabecera
        end_crown = 1.0
        if iy == 0 or iy == ny - 1:
            end_crown = 0.84
        elif iy == 1 or iy == ny - 2:
            end_crown = 0.96

        t_row = []
        b_row = []
        for ix in range(nx):
            u = (ix / float(nx - 1)) * 2.0 - 1.0  # -1..1
            x = u * w_half
            # Abombamiento acolchado sutil en la cara superior del colchón
            edge_soft = max(0.0, 1.0 - (u * u) ** 3.0)
            h_top = thick * (0.86 + 0.14 * (edge_soft ** 0.5)) * end_crown
            h_bot = 0.012 * (1.0 - edge_soft)

            pt_top = p_bot_c + Vector((x, 0.0, 0.0)) + n_vec * h_top
            pt_bot = p_bot_c + Vector((x, 0.0, 0.0)) + n_vec * h_bot

            t_row.append(bm.verts.new((bx + pt_top.x, by + pt_top.y * dir_sign, pt_top.z)))
            b_row.append(bm.verts.new((bx + pt_bot.x, by + pt_bot.y * dir_sign, pt_bot.z)))
        top_grid.append(t_row)
        bot_grid.append(b_row)

    for iy in range(ny - 1):
        for ix in range(nx - 1):
            bm.faces.new((top_grid[iy][ix], top_grid[iy][ix + 1], top_grid[iy + 1][ix + 1], top_grid[iy + 1][ix]))
            bm.faces.new((bot_grid[iy][ix + 1], bot_grid[iy][ix], bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1]))

    for ix in range(nx - 1):
        bm.faces.new((bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix]))
        bm.faces.new((top_grid[-1][ix], top_grid[-1][ix + 1], bot_grid[-1][ix + 1], bot_grid[-1][ix]))
    for iy in range(ny - 1):
        bm.faces.new((top_grid[iy][0], top_grid[iy + 1][0], bot_grid[iy + 1][0], bot_grid[iy][0]))
        bm.faces.new((bot_grid[iy][-1], bot_grid[iy + 1][-1], top_grid[iy + 1][-1], top_grid[iy][-1]))

    finalize_mesh_object(
        f"{bay_id}_MattressContinuous", bm, (0.0, 0.0, 0.0), mats["mattress"],
        subdiv=1, smooth=True, collection=COLLECTION_BEDS,
    )


def _build_molded_panel(name: str, bx: float, y_pos: float, z_base: float, width: float, height: float, depth: float, mats: dict, accent_mat, is_footboard: bool, dir_sign: float):
    """Cabecero o piecero hospitalario ABS moldeado con perfil arqueado, asas integradas e inserto teal."""
    hw = width * 0.5
    # Perfil 2D arqueado (esquinas superiores redondeadas suavemente)
    pts_2d = [
        (-hw, 0.0),
        (hw, 0.0),
        (hw, height * 0.72),
        (hw * 0.94, height * 0.88),
        (hw * 0.80, height * 0.96),
        (hw * 0.45, height),
        (-hw * 0.45, height),
        (-hw * 0.80, height * 0.96),
        (-hw * 0.94, height * 0.88),
        (-hw, height * 0.72),
    ]
    create_extruded_profile(
        name, pts_2d, depth=depth, mat=mats["white_plastic"],
        loc_xyz=(bx, y_pos, z_base), bevel_width=0.016, bevel_segments=3,
        smooth=True, collection=COLLECTION_BEDS,
    )

    # Panel central teal moldeado empotrado
    aw = width * (0.46 if is_footboard else 0.74)
    ah = height * (0.48 if is_footboard else 0.42)
    az = z_base + height * (0.44 if is_footboard else 0.52)
    add_beveled_box(
        f"{name}Accent",
        (bx, y_pos - 0.012 * dir_sign, az),
        (aw, depth * 0.75, ah),
        accent_mat,
        bevel_width=0.012,
        segments=3,
        collection=COLLECTION_BEDS,
    )

    # Asas ergonómicas laterales integradas (tubo continuo)
    for side_tag, sx in (("L", -1.0), ("R", 1.0)):
        gx = bx + sx * (hw - 0.11)
        g_pts = [
            (gx - sx * 0.06, y_pos, z_base + height * 0.72),
            (gx - sx * 0.05, y_pos, z_base + height * 0.92),
            (gx + sx * 0.05, y_pos, z_base + height * 0.92),
            (gx + sx * 0.06, y_pos, z_base + height * 0.72),
        ]
        create_bezier_tube(
            f"{name}Handle_{side_tag}",
            g_pts,
            bevel_radius=0.013,
            mat=mats["steel"],
            resolution=6,
            bevel_res=4,
            collection=COLLECTION_BEDS,
        )


def _build_split_safety_rail(bay_id: str, side_tag: str, sx_pos: float, y_center: float, rail_len: float, dir_sign: float, mats: dict):
    """Barandal abatible ergonómico con marco tubular continuo, agarre superior teal y brazos de anclaje."""
    hl = rail_len * 0.5
    z_bot = 0.64
    z_top = 0.91
    # Marco perimetral cerrado redondeado en plano YZ
    r_pts = [
        (sx_pos, y_center - hl * 0.85, z_bot),
        (sx_pos, y_center - hl, z_bot + 0.05),
        (sx_pos, y_center - hl, z_top - 0.05),
        (sx_pos, y_center - hl * 0.82, z_top),
        (sx_pos, y_center + hl * 0.82, z_top),
        (sx_pos, y_center + hl, z_top - 0.05),
        (sx_pos, y_center + hl, z_bot + 0.05),
        (sx_pos, y_center + hl * 0.85, z_bot),
        (sx_pos, y_center - hl * 0.85, z_bot),
    ]
    create_bezier_tube(
        f"{bay_id}_RailFrame_{side_tag}",
        r_pts,
        bevel_radius=0.017,
        mat=mats["white_plastic"],
        resolution=6,
        bevel_res=4,
        collection=COLLECTION_BEDS,
    )

    # Agarre superior ergonómico teal con perfil suave
    add_beveled_box(
        f"{bay_id}_RailTop_{side_tag}",
        (sx_pos, y_center, z_top + 0.012),
        (0.044, rail_len * 0.76, 0.030),
        mats["teal_plastic"],
        bevel_width=0.011,
        segments=3,
        collection=COLLECTION_BEDS,
    )

    # Panel central interno de policarbonato/ABS con esquinas suaves (deja agarre ergonómico superior libre)
    add_beveled_box(
        f"{bay_id}_RailPanel_{side_tag}",
        (sx_pos, y_center, (z_bot + z_top) * 0.5 - 0.02),
        (0.022, rail_len * 0.78, 0.14),
        mats["white_plastic"],
        bevel_width=0.008,
        segments=2,
        collection=COLLECTION_BEDS,
    )

    # 2 Brazos articulados metálicos de sujeción al bastidor inferior
    for a_idx, dy in enumerate((-hl * 0.58, hl * 0.58)):
        arm_pts = [
            (sx_pos, y_center + dy, z_bot),
            (sx_pos - (0.04 if sx_pos > 0 else -0.04), y_center + dy, 0.54),
            (sx_pos - (0.05 if sx_pos > 0 else -0.05), y_center + dy, 0.46),
        ]
        create_bezier_tube(
            f"{bay_id}_RailArm_{side_tag}_{a_idx}",
            arm_pts,
            bevel_radius=0.011,
            mat=mats["steel"],
            resolution=5,
            bevel_res=4,
            collection=COLLECTION_BEDS,
        )


def _build_hospital_caster(bay_id: str, idx_tag: str, wx: float, wy: float, is_brake_red: bool, mats: dict):
    """Rueda hospitalaria Tente detallada con banda de goma, rin metálico, carenado curvo y pedal de freno."""
    # Rueda de goma torneada (contacto exacto con Z = 0.0, radio = 0.078)
    wheel_prof = [
        (0.025, -0.030),
        (0.068, -0.030),
        (0.078, -0.020),
        (0.078, 0.020),
        (0.068, 0.030),
        (0.025, 0.030),
    ]
    create_lathe_profile(
        f"{bay_id}_Wheel_{idx_tag}",
        wheel_prof,
        mats["rubber"],
        loc_xyz=(wx, wy, 0.078),
        rot_xyz=(0.0, math.pi / 2.0, 0.0),
        segs=20,
        collection=COLLECTION_BEDS,
    )
    # Rin metálico central
    add_cylinder_clean(
        f"{bay_id}_WheelHub_{idx_tag}",
        (wx, wy, 0.078),
        radius=0.040,
        depth=0.064,
        mat=mats["steel"],
        rot_xyz=(0.0, math.pi / 2.0, 0.0),
        vertices=16,
        collection=COLLECTION_BEDS,
    )
    # Carenado protector superior + vástago giratorio
    add_beveled_box(
        f"{bay_id}_CasterHood_{idx_tag}",
        (wx, wy, 0.135),
        (0.076, 0.145, 0.065),
        mats["white_plastic"],
        bevel_width=0.018,
        segments=2,
        collection=COLLECTION_BEDS,
    )
    add_cylinder_clean(
        f"{bay_id}_Fork_{idx_tag}",
        (wx, wy, 0.175),
        radius=0.026,
        depth=0.075,
        mat=mats["steel"],
        vertices=16,
        collection=COLLECTION_BEDS,
    )
    # Pedal ergonómico de freno (rojo/teal)
    pedal_x = wx + (0.052 if wx > 0 else -0.052)
    add_beveled_box(
        f"{bay_id}_BrakePedal_{idx_tag}",
        (pedal_x, wy, 0.125),
        (0.055, 0.075, 0.022),
        mats["crash_red"] if is_brake_red else mats["teal_plastic"],
        bevel_width=0.006,
        segments=2,
        collection=COLLECTION_BEDS,
    )


def build_semifowler_bed(bay_id: str, bx: float, by: float, is_north_wall: bool, mats: dict):
    """Construye una cama clínica UCI Semi-Fowler (32°) completa en la colección 03_Beds."""
    dir_sign = 1.0 if is_north_wall else -1.0
    ang = math.radians(32.0)
    cos_f, sin_f = math.cos(ang), math.sin(ang)
    fowler_rad = math.radians(32.0 * dir_sign)

    # 1. Chasis inferior tubular + carenado ABS redondeado
    add_beveled_box(
        f"{bay_id}_ChassisBase",
        (bx, by, 0.215),
        (0.88, 1.96, 0.075),
        mats["white_plastic"],
        bevel_width=0.024,
        segments=3,
        collection=COLLECTION_BEDS,
    )
    # Largueros de acero del bastidor inferior
    for sx in (-0.42, 0.42):
        add_beveled_box(
            f"{bay_id}_ChassisRail_{sx:.2f}",
            (bx + sx, by, 0.205),
            (0.055, 1.92, 0.055),
            mats["dark_metal"],
            bevel_width=0.010,
            segments=2,
            collection=COLLECTION_BEDS,
        )

    # 2 Columnas telescópicas hidráulicas concéntricas (exterior oscuro + pistón cromado)
    for c_idx, cy_off in enumerate((-0.55 * dir_sign, 0.55 * dir_sign)):
        add_cylinder_clean(
            f"{bay_id}_ActuatorOuter_{c_idx}",
            (bx, by + cy_off, 0.31),
            radius=0.075,
            depth=0.19,
            mat=mats["dark_metal"],
            vertices=20,
            collection=COLLECTION_BEDS,
        )
        add_cylinder_clean(
            f"{bay_id}_ActuatorPiston_{c_idx}",
            (bx, by + cy_off, 0.39),
            radius=0.052,
            depth=0.16,
            mat=mats["steel"],
            vertices=20,
            collection=COLLECTION_BEDS,
        )

    # 4 Ruedas hospitalarias con freno
    for wx_idx, wx_off in enumerate((-0.41, 0.41)):
        for wy_idx, wy_off in enumerate((-0.88, 0.88)):
            _build_hospital_caster(
                bay_id,
                f"{wx_idx}_{wy_idx}",
                bx + wx_off,
                by + wy_off,
                is_brake_red=(wy_idx == 0),
                mats=mats,
            )

    # 2. Bastidor superior articulado + 4 parachoques esquineros amortiguadores
    add_beveled_box(
        f"{bay_id}_DeckPelvis",
        (bx, by - 0.32 * dir_sign, 0.455),
        (1.00, 1.48, 0.055),
        mats["white_plastic"],
        bevel_width=0.014,
        segments=2,
        collection=COLLECTION_BEDS,
    )
    # Bastidor perimetral metálico
    add_beveled_box(
        f"{bay_id}_DeckSubframe",
        (bx, by, 0.43),
        (0.96, 2.22, 0.045),
        mats["dark_metal"],
        bevel_width=0.008,
        segments=2,
        collection=COLLECTION_BEDS,
    )
    # Respaldo articulado a 32°
    back_len = 0.86
    back_center_y = by + (0.25 + back_len * 0.5 * cos_f) * dir_sign
    back_center_z = 0.46 + (back_len * 0.5 * sin_f)
    add_beveled_box(
        f"{bay_id}_DeckBackrest",
        (bx, back_center_y, back_center_z),
        (0.98, back_len, 0.050),
        mats["white_plastic"],
        bevel_width=0.014,
        segments=2,
        rot_xyz=(fowler_rad, 0.0, 0.0),
        collection=COLLECTION_BEDS,
    )

    # 4 Parachoques esquineros circulares de goma (ruedas horizontales anticolisión)
    for bx_s in (-0.51, 0.51):
        for by_s in (-1.12, 1.12):
            add_cylinder_clean(
                f"{bay_id}_CornerBumper_{bx_s:.1f}_{by_s:.1f}",
                (bx + bx_s, by + by_s, 0.455),
                radius=0.048,
                depth=0.032,
                mat=mats["rubber"],
                vertices=16,
                collection=COLLECTION_BEDS,
            )

    # 3. Colchón viscoelástico continuo Semi-Fowler (una sola pieza orgánica)
    _build_continuous_fowler_mattress(bay_id, bx, by, dir_sign, mats)

    # 4. Cabecero y Piecero moldeados ergonómicos con asas integradas
    hb_y = by + 1.15 * dir_sign
    fb_y = by - 1.15 * dir_sign
    _build_molded_panel(
        f"{bay_id}_Headboard", bx, hb_y, 0.46, width=1.04, height=0.64, depth=0.068,
        mats=mats, accent_mat=mats["teal_plastic"], is_footboard=False, dir_sign=dir_sign,
    )
    _build_molded_panel(
        f"{bay_id}_Footboard", bx, fb_y, 0.46, width=1.04, height=0.50, depth=0.068,
        mats=mats, accent_mat=mats["teal_plastic"], is_footboard=True, dir_sign=dir_sign,
    )

    # 5. Barandales abatibles ergonómicos divididos (2 por lado)
    for s_tag, sx in (("L", -0.52), ("R", 0.52)):
        for r_idx, (sy_off, rail_len) in enumerate(((-0.44, 0.72), (0.44, 0.72))):
            _build_split_safety_rail(
                bay_id,
                f"{s_tag}_{r_idx}",
                bx + sx,
                by + sy_off * dir_sign,
                rail_len,
                dir_sign,
                mats,
            )
