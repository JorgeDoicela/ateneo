"""Modelado orgánico de pacientes hospitalizados, almohadas y mantas drapeadas (estándar doctor_character)."""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix

from .mesh_kit import (
    finalize_mesh_object,
    create_bezier_tube,
)

COLLECTION_PATIENTS = "02_Patients"

# Perfiles clínicos canónicos por cama (coherentes con useSpatialStore.ts)
PATIENT_PROFILES = {
    "Bed_01": {"scale": 0.94, "skin": "skin_0", "hair": "hair_0", "hair_style": "long_tied", "shock_o2": True},
    "Bed_02": {"scale": 0.95, "skin": "skin_1", "hair": "hair_1", "hair_style": "medium", "shock_o2": True},
    "Bed_03": {"scale": 1.02, "skin": "skin_1", "hair": "hair_0", "hair_style": "short", "shock_o2": False},
    "Bed_04": {"scale": 1.00, "skin": "skin_0", "hair": "hair_2", "hair_style": "short", "shock_o2": False},
    "Bed_05": {"scale": 0.96, "skin": "skin_2", "hair": "hair_2", "hair_style": "medium", "shock_o2": False},
    "Bed_06": {"scale": 0.68, "skin": "skin_1", "hair": "hair_1", "hair_style": "short", "shock_o2": False},
}


def _build_loft_along_frames(bm: bmesh.types.BMesh, frames, segs: int = 18, cap_start: bool = True, cap_end: bool = True):
    """
    Construye un tubo/volumen orgánico cerrado a lo largo de marcos 3D arbitrarios.
    Cada frame: (center_vec, right_vec, up_vec, rx, ry[, up_scale, down_scale]).
    """
    rings = []
    for f in frames:
        center, right, up, rx, ry = f[:5]
        up_scale = f[5] if len(f) > 5 else 1.0
        down_scale = f[6] if len(f) > 6 else 1.0
        ring = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / segs
            ca = math.cos(ang)
            sa = math.sin(ang)
            eff_ry = ry * (up_scale if sa >= 0 else down_scale)
            pos = center + right * (rx * ca) + up * (eff_ry * sa)
            ring.append(bm.verts.new(pos))
        rings.append(ring)

    for r_idx in range(len(rings) - 1):
        r0, r1 = rings[r_idx], rings[r_idx + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if cap_start and rings:
        c0 = rings[0]
        mid = sum((v.co for v in c0), Vector()) / len(c0)
        vc = bm.verts.new(mid)
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((c0[ni], c0[i], vc))

    if cap_end and rings:
        ct = rings[-1]
        mid = sum((v.co for v in ct), Vector()) / len(ct)
        vc = bm.verts.new(mid)
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ct[i], ct[ni], vc))


def _world_pt(bx: float, by: float, dir_sign: float, lx: float, ly: float, lz: float) -> Vector:
    """Convierte punto local de cama (ly > 0 hacia cabecero) a coordenadas mundo Blender."""
    return Vector((bx + lx, by + ly * dir_sign, lz))


def _build_organic_pillow(bay_id: str, bx: float, by: float, dir_sign: float, mats: dict):
    """Almohada viscoelástica acolchada con hendidura cefálica central y costura perimetral."""
    ang = math.radians(32.0)
    cos_f, sin_f = math.cos(ang), math.sin(ang)

    # Centro de la almohada apoyada sobre el colchón inclinado
    c_local = Vector((0.0, 0.25 + 0.69 * cos_f, 0.565 + 0.69 * sin_f))
    u_dir = Vector((1.0, 0.0, 0.0))
    v_dir = Vector((0.0, cos_f, sin_f))       # a lo largo del respaldo
    n_dir = Vector((0.0, -sin_f, cos_f))      # perpendicular hacia arriba

    nx, ny = 10, 8
    w_half, l_half, h_max = 0.34, 0.20, 0.068

    bm = bmesh.new()
    top_grid = []
    bot_grid = []

    for iy in range(ny):
        v = (iy / float(ny - 1)) * 2.0 - 1.0  # -1..1
        t_row = []
        b_row = []
        for ix in range(nx):
            u = (ix / float(nx - 1)) * 2.0 - 1.0  # -1..1
            # Perfil almohadillado suave (esquinas redondeadas y volumen abombado)
            edge_x = max(0.0, 1.0 - (u * u) ** 2.2)
            edge_y = max(0.0, 1.0 - (v * v) ** 2.2)
            puff = (edge_x * edge_y) ** 0.52

            # Hendidura suave central donde descansa la cabeza
            r2_head = (u / 0.42) ** 2 + ((v - 0.05) / 0.52) ** 2
            indent = 0.026 * math.exp(-r2_head * 1.4)

            z_top = max(0.004, h_max * puff - indent)
            z_bot = -0.020 * puff

            p_top = c_local + u_dir * (u * w_half) + v_dir * (v * l_half) + n_dir * z_top
            p_bot = c_local + u_dir * (u * w_half) + v_dir * (v * l_half) + n_dir * z_bot

            t_row.append(bm.verts.new((bx + p_top.x, by + p_top.y * dir_sign, p_top.z)))
            b_row.append(bm.verts.new((bx + p_bot.x, by + p_bot.y * dir_sign, p_bot.z)))
        top_grid.append(t_row)
        bot_grid.append(b_row)

    for iy in range(ny - 1):
        for ix in range(nx - 1):
            bm.faces.new((top_grid[iy][ix], top_grid[iy][ix + 1], top_grid[iy + 1][ix + 1], top_grid[iy + 1][ix]))
            bm.faces.new((bot_grid[iy][ix + 1], bot_grid[iy][ix], bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1]))

    # Coser perímetro
    for ix in range(nx - 1):
        bm.faces.new((bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix]))
        bm.faces.new((top_grid[-1][ix], top_grid[-1][ix + 1], bot_grid[-1][ix + 1], bot_grid[-1][ix]))
    for iy in range(ny - 1):
        bm.faces.new((top_grid[iy][0], top_grid[iy + 1][0], bot_grid[iy + 1][0], bot_grid[iy][0]))
        bm.faces.new((bot_grid[iy][-1], bot_grid[iy + 1][-1], top_grid[iy + 1][-1], top_grid[iy][-1]))

    return finalize_mesh_object(
        f"{bay_id}_Pillow", bm, (0.0, 0.0, 0.0), mats["sheet"],
        subdiv=1, smooth=True, collection=COLLECTION_PATIENTS,
    )


def _build_draped_blanket_and_sheet(bay_id: str, bx: float, by: float, dir_sign: float, p_scale: float, mats: dict):
    """
    Manta clínica orgánica continua drapeada sobre torso inferior, muslos, rodillas y pies,
    más doblez superior de sábana blanca limpia. Sin esferas ni bloques desconectados.
    """
    nx, ny = 16, 20
    # Rango Y local: desde el pecho (+0.26) hasta el pie de la cama (-0.98)
    y_top = 0.24 * p_scale + 0.06
    y_bot = -0.96
    x_half = 0.485  # Dentro de los barandales (|x| = 0.52)

    def blanket_surface_z(x: float, y: float) -> float:
        # Base sobre el colchón (superficie en z = 0.61)
        z = 0.615
        # Elevación gradual hacia el respaldo cuando y > 0.14
        if y > 0.14:
            z += (y - 0.14) * math.tan(math.radians(28.0))

        # Volumen anatómico de las dos piernas (muslos -> rodillas -> espinillas -> pies)
        leg_sep = 0.125 * p_scale
        knee_y = -0.26 * p_scale
        foot_y = -0.78 * p_scale
        pelvis_y = 0.05 * p_scale

        leg_bump = 0.0
        for side in (-1.0, 1.0):
            lx = side * leg_sep
            dx2 = ((x - lx) / (0.115 * p_scale)) ** 2
            # Muslo y rodilla
            dy_knee = ((y - knee_y) / (0.34 * p_scale)) ** 2
            thigh_h = 0.115 * p_scale * math.exp(-(dx2 * 0.9 + dy_knee * 1.1))
            # Espinilla
            dy_shin = ((y - (knee_y + foot_y) * 0.52) / (0.24 * p_scale)) ** 2
            shin_h = 0.072 * p_scale * math.exp(-(dx2 * 1.1 + dy_shin * 1.2))
            # Pies elevados bajo la manta
            dy_foot = ((y - foot_y) / (0.11 * p_scale)) ** 2
            foot_h = 0.125 * p_scale * math.exp(-(((x - lx * 0.92) / (0.085 * p_scale)) ** 2 + dy_foot * 1.5))
            leg_bump = max(leg_bump, thigh_h, shin_h, foot_h)

        # Cadera/abdomen suave
        pelvis_h = 0.105 * p_scale * math.exp(-((x / (0.23 * p_scale)) ** 2 + ((y - pelvis_y) / (0.24 * p_scale)) ** 2))
        body_h = max(leg_bump, pelvis_h)

        # Caída suave en los bordes laterales (x cerca de +-0.485) abrazando el colchón
        abs_x = abs(x)
        side_drop = 0.0
        if abs_x > 0.42:
            t_side = min(1.0, (abs_x - 0.42) / (x_half - 0.42))
            side_drop = 0.115 * (t_side ** 1.65)
            # Pliegues textiles sutiles en la caída lateral
            side_drop -= 0.008 * math.sin(y * 16.0) * t_side

        # Caída sutil en el borde inferior (pies)
        foot_drop = 0.0
        if y < -0.88:
            t_foot = min(1.0, (-0.88 - y) / 0.08)
            foot_drop = 0.065 * (t_foot ** 1.5)

        # Micro-ondulación textil natural sobre el cuerpo
        ripple = 0.004 * math.sin(x * 14.0 + y * 5.0) * (1.0 - min(1.0, abs_x / x_half))
        return z + body_h - side_drop - foot_drop + ripple

    bm = bmesh.new()
    top_grid = []
    bot_grid = []
    thickness = 0.018

    for iy in range(ny):
        ty = iy / float(ny - 1)
        y = y_top + ty * (y_bot - y_top)
        t_row = []
        b_row = []
        for ix in range(nx):
            tx = ix / float(nx - 1)
            x = -x_half + tx * (2.0 * x_half)
            z = blanket_surface_z(x, y)
            t_row.append(bm.verts.new((bx + x, by + y * dir_sign, z)))
            b_row.append(bm.verts.new((bx + x, by + y * dir_sign, z - thickness)))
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
        f"{bay_id}_BlanketDrape", bm, (0.0, 0.0, 0.0), mats["blanket"],
        subdiv=1, smooth=True, collection=COLLECTION_PATIENTS,
    )

    # Doblez superior de sábana blanca sobre el borde de la manta (pecho)
    bm_s = bmesh.new()
    s_nx, s_ny = 16, 5
    s_y0 = y_top + 0.045
    s_y1 = y_top - 0.13
    s_top, s_bot = [], []
    for iy in range(s_ny):
        ty = iy / float(s_ny - 1)
        y = s_y0 + ty * (s_y1 - s_y0)
        tr, br = [], []
        for ix in range(s_nx):
            tx = ix / float(s_nx - 1)
            x = -(x_half - 0.005) + tx * (2.0 * (x_half - 0.005))
            torso_arch = 0.032 * p_scale * math.exp(-((x / (0.24 * p_scale)) ** 2))
            z = blanket_surface_z(x, y) + 0.014 + torso_arch
            tr.append(bm_s.verts.new((bx + x, by + y * dir_sign, z)))
            br.append(bm_s.verts.new((bx + x, by + y * dir_sign, z - 0.014)))
        s_top.append(tr)
        s_bot.append(br)

    for iy in range(s_ny - 1):
        for ix in range(s_nx - 1):
            bm_s.faces.new((s_top[iy][ix], s_top[iy][ix + 1], s_top[iy + 1][ix + 1], s_top[iy + 1][ix]))
            bm_s.faces.new((s_bot[iy][ix + 1], s_bot[iy][ix], s_bot[iy + 1][ix], s_bot[iy + 1][ix + 1]))
    for ix in range(s_nx - 1):
        bm_s.faces.new((s_bot[0][ix], s_bot[0][ix + 1], s_top[0][ix + 1], s_top[0][ix]))
        bm_s.faces.new((s_top[-1][ix], s_top[-1][ix + 1], s_bot[-1][ix + 1], s_bot[-1][ix]))
    for iy in range(s_ny - 1):
        bm_s.faces.new((s_top[iy][0], s_top[iy + 1][0], s_bot[iy + 1][0], s_bot[iy][0]))
        bm_s.faces.new((s_bot[iy][-1], s_bot[iy + 1][-1], s_top[iy + 1][-1], s_top[iy][-1]))

    finalize_mesh_object(
        f"{bay_id}_SheetFold", bm_s, (0.0, 0.0, 0.0), mats["sheet"],
        subdiv=1, smooth=True, collection=COLLECTION_PATIENTS,
    )


def build_organic_patient(bay_id: str, bx: float, by: float, is_north_wall: bool, mats: dict):
    """
    Construye paciente clínico completo en posición semi-Fowler (32°) con malla orgánica continua:
    almohada viscoelástica, cabeza esculpida + rostro en reposo, cabello diferenciado, cuello,
    torso con bata, brazos/antebrazos/manos con parche IV y manta drapeada continua.
    """
    dir_sign = 1.0 if is_north_wall else -1.0
    profile = PATIENT_PROFILES.get(bay_id, PATIENT_PROFILES["Bed_03"])
    p_scale = profile["scale"]
    skin_mat = mats.get(profile["skin"], mats["skin"])
    hair_mat = mats.get(profile["hair"], mats["hair"])
    hair_style = profile["hair_style"]
    is_shock_room = profile["shock_o2"]

    ang = math.radians(32.0)
    cos_f, sin_f = math.cos(ang), math.sin(ang)

    # Marco ortonormal del respaldo en coordenadas mundo
    right_w = Vector((1.0, 0.0, 0.0))
    spine_w = Vector((0.0, cos_f * dir_sign, sin_f))       # hacia la cabeza a lo largo de la espalda
    chest_w = Vector((0.0, -sin_f * dir_sign, cos_f))      # perpendicular hacia el pecho/frente

    # Punto base del torso sobre el colchón inclinado (cadera/lumbar)
    spine_base = Vector((bx, by + (0.22 * dir_sign), 0.625))

    # 1. Almohada orgánica + Manta drapeada continua
    _build_organic_pillow(bay_id, bx, by, dir_sign, mats)
    _build_draped_blanket_and_sheet(bay_id, bx, by, dir_sign, p_scale, mats)

    # 2. Torso orgánico con bata hospitalaria (reclinado sobre el respaldo)
    torso_specs = [
        # (s_along_spine, chest_offset, rx_width, ry_depth, front_scale, back_scale)
        (0.00, 0.055, 0.165, 0.092, 1.05, 0.72),
        (0.10, 0.062, 0.172, 0.098, 1.08, 0.72),
        (0.24, 0.068, 0.188, 0.105, 1.12, 0.74),
        (0.38, 0.072, 0.212, 0.102, 1.06, 0.76),
        (0.47, 0.068, 0.205, 0.092, 0.98, 0.78),
        (0.53, 0.058, 0.145, 0.074, 0.92, 0.80),
        (0.57, 0.050, 0.072, 0.058, 0.95, 0.85),
    ]
    bm_torso = bmesh.new()
    torso_frames = [
        (
            spine_base + spine_w * (s * p_scale) + chest_w * (co * p_scale),
            right_w,
            chest_w,
            rx * p_scale,
            ry * p_scale,
            fs,
            bs,
        )
        for (s, co, rx, ry, fs, bs) in torso_specs
    ]
    _build_loft_along_frames(bm_torso, torso_frames, segs=20, cap_start=True, cap_end=True)
    finalize_mesh_object(
        f"{bay_id}_PatientTorso", bm_torso, (0.0, 0.0, 0.0), mats["gown"],
        subdiv=1, smooth=True, collection=COLLECTION_PATIENTS,
    )

    # 3. Cuello anatómico continuo
    neck_specs = [
        (0.54, 0.052, 0.058, 0.054),
        (0.60, 0.058, 0.049, 0.048),
        (0.66, 0.064, 0.048, 0.050),
        (0.70, 0.068, 0.054, 0.055),
    ]
    bm_neck = bmesh.new()
    neck_frames = [
        (
            spine_base + spine_w * (s * p_scale) + chest_w * (co * p_scale),
            right_w,
            chest_w,
            rx * p_scale,
            ry * p_scale,
        )
        for (s, co, rx, ry) in neck_specs
    ]
    _build_loft_along_frames(bm_neck, neck_frames, segs=16, cap_start=True, cap_end=True)
    finalize_mesh_object(
        f"{bay_id}_PatientNeck", bm_neck, (0.0, 0.0, 0.0), skin_mat,
        subdiv=1, smooth=True, collection=COLLECTION_PATIENTS,
    )

    # 4. Cabeza anatómica esculpida apoyada en la almohada (ligera inclinación natural hacia adelante)
    head_base = spine_base + spine_w * (0.67 * p_scale) + chest_w * (0.072 * p_scale)
    # Eje craneal ligeramente más erguido (+10°) que el respaldo para reposar mirando al pasillo
    h_ang = math.radians(42.0)
    h_up = Vector((0.0, math.cos(h_ang) * dir_sign, math.sin(h_ang)))     # mentón -> coronilla
    h_fwd = Vector((0.0, -math.sin(h_ang) * dir_sign, math.cos(h_ang)))   # nuca -> nariz

    head_specs = [
        # (along_head, fwd_shift, rx, ry, front_scale, back_scale)
        (0.000,  0.014, 0.040, 0.042, 1.15, 0.85),  # Mentón
        (0.032,  0.012, 0.062, 0.072, 1.12, 0.92),  # Mandíbula
        (0.072,  0.008, 0.076, 0.092, 1.08, 0.96),  # Mejillas / Boca
        (0.112,  0.004, 0.082, 0.098, 1.05, 1.00),  # Pómulos / Ojos
        (0.155,  0.000, 0.083, 0.100, 1.00, 1.02),  # Frente
        (0.195, -0.006, 0.074, 0.090, 0.95, 1.00),  # Cráneo superior
        (0.222, -0.010, 0.048, 0.060, 0.95, 0.95),  # Coronilla
        (0.236, -0.012, 0.016, 0.020, 1.00, 1.00),  # Ápice
    ]
    bm_head = bmesh.new()
    head_frames = [
        (
            head_base + h_up * (u * p_scale) + h_fwd * (fs * p_scale),
            right_w,
            h_fwd,
            rx * p_scale,
            ry * p_scale,
            fsc,
            bsc,
        )
        for (u, fs, rx, ry, fsc, bsc) in head_specs
    ]
    _build_loft_along_frames(bm_head, head_frames, segs=20, cap_start=True, cap_end=True)

    # Nariz anatómica sutil y orejas integradas en el mismo bmesh de piel
    nose_c = head_base + h_up * (0.096 * p_scale) + h_fwd * (0.105 * p_scale)
    nose_frames = [
        (nose_c - h_up * (0.014 * p_scale) - h_fwd * (0.010 * p_scale), right_w, h_fwd, 0.014 * p_scale, 0.012 * p_scale),
        (nose_c + h_fwd * (0.006 * p_scale), right_w, h_fwd, 0.012 * p_scale, 0.014 * p_scale),
        (nose_c + h_up * (0.022 * p_scale) - h_fwd * (0.006 * p_scale), right_w, h_fwd, 0.009 * p_scale, 0.008 * p_scale),
    ]
    _build_loft_along_frames(bm_head, nose_frames, segs=10, cap_start=True, cap_end=True)

    for side in (-1.0, 1.0):
        ear_c = head_base + right_w * (side * 0.081 * p_scale) + h_up * (0.105 * p_scale) - h_fwd * (0.005 * p_scale)
        ear_frames = [
            (ear_c - h_up * (0.022 * p_scale), right_w, h_fwd, 0.008 * p_scale, 0.013 * p_scale),
            (ear_c, right_w, h_fwd, 0.012 * p_scale, 0.018 * p_scale),
            (ear_c + h_up * (0.022 * p_scale), right_w, h_fwd, 0.009 * p_scale, 0.014 * p_scale),
        ]
        _build_loft_along_frames(bm_head, ear_frames, segs=10, cap_start=True, cap_end=True)

    finalize_mesh_object(
        f"{bay_id}_PatientHead", bm_head, (0.0, 0.0, 0.0), skin_mat,
        subdiv=1, smooth=True, collection=COLLECTION_PATIENTS,
    )

    # Cejas suaves en reposo (añaden lectura facial inmediata sin parecer caricaturezco)
    for side_tag, side in (("L", -1.0), ("R", 1.0)):
        brow_pts = [
            head_base + right_w * (side * 0.016 * p_scale) + h_up * (0.128 * p_scale) + h_fwd * (0.095 * p_scale),
            head_base + right_w * (side * 0.032 * p_scale) + h_up * (0.132 * p_scale) + h_fwd * (0.092 * p_scale),
            head_base + right_w * (side * 0.048 * p_scale) + h_up * (0.126 * p_scale) + h_fwd * (0.082 * p_scale),
        ]
        create_bezier_tube(
            f"{bay_id}_PatientBrow_{side_tag}",
            [(p.x, p.y, p.z) for p in brow_pts],
            bevel_radius=0.0038 * p_scale,
            mat=hair_mat,
            resolution=5,
            bevel_res=3,
            collection=COLLECTION_PATIENTS,
        )

    # 5. Cabello orgánico diferenciado por perfil
    bm_hair = bmesh.new()
    hair_specs = [
        (0.085, -0.018, 0.084, 0.092, 0.35, 1.12),
        (0.130, -0.012, 0.090, 0.102, 0.52, 1.14),
        (0.172, -0.008, 0.091, 0.106, 0.88, 1.14),
        (0.208, -0.010, 0.080, 0.096, 0.96, 1.08),
        (0.236, -0.012, 0.050, 0.062, 0.96, 1.02),
        (0.248, -0.014, 0.018, 0.022, 1.00, 1.00),
    ]
    if hair_style in ("medium", "long_tied"):
        # Extensión lateral cayendo sobre la almohada
        hair_specs.insert(0, (0.035, -0.030, 0.092, 0.082, 0.25, 1.18))
    hair_frames = [
        (
            head_base + h_up * (u * p_scale) + h_fwd * (fs * p_scale),
            right_w,
            h_fwd,
            rx * p_scale,
            ry * p_scale,
            fsc,
            bsc,
        )
        for (u, fs, rx, ry, fsc, bsc) in hair_specs
    ]
    _build_loft_along_frames(bm_hair, hair_frames, segs=18, cap_start=True, cap_end=True)

    if hair_style == "long_tied":
        # Moño lateral/posterior suave apoyado en la almohada
        bun_c = head_base + right_w * (0.065 * p_scale) + h_up * (0.135 * p_scale) - h_fwd * (0.088 * p_scale)
        bun_frames = [
            (bun_c - h_up * (0.036 * p_scale), right_w, h_fwd, 0.026 * p_scale, 0.026 * p_scale),
            (bun_c, right_w, h_fwd, 0.044 * p_scale, 0.040 * p_scale),
            (bun_c + h_up * (0.036 * p_scale), right_w, h_fwd, 0.022 * p_scale, 0.022 * p_scale),
        ]
        _build_loft_along_frames(bm_hair, bun_frames, segs=12, cap_start=True, cap_end=True)

    finalize_mesh_object(
        f"{bay_id}_PatientHair", bm_hair, (0.0, 0.0, 0.0), hair_mat,
        subdiv=1, smooth=True, collection=COLLECTION_PATIENTS,
    )

    # 6. Brazos continuos (manga de bata + antebrazo de piel + mano anatómica relajada)
    # El brazo del lado -X conecta exactamente con la línea IV en (bx - 0.27*p_scale, by + 0.02*dir_sign, 0.69)
    for side_tag, sx in (("L", -1.0), ("R", 1.0)):
        shoulder = spine_base + right_w * (sx * 0.172 * p_scale) + spine_w * (0.43 * p_scale) + chest_w * (0.064 * p_scale)
        elbow = _world_pt(bx, by, dir_sign, sx * 0.262 * p_scale, 0.24 * p_scale, 0.725)
        wrist = _world_pt(bx, by, dir_sign, sx * 0.268 * p_scale, -0.02 * p_scale, 0.688)
        hand_tip = _world_pt(bx, by, dir_sign, sx * 0.255 * p_scale, -0.145 * p_scale, 0.678)

        # Manga de bata (hombro -> codo)
        sleeve_pts = [
            shoulder,
            shoulder.lerp(elbow, 0.45) + Vector((sx * 0.018 * p_scale, 0.0, 0.012 * p_scale)),
            elbow,
        ]
        bm_sl = bmesh.new()
        sl_frames = []
        sl_radii = [(0.070, 0.066), (0.058, 0.055), (0.049, 0.047)]
        for idx, pt in enumerate(sleeve_pts):
            tang = (sleeve_pts[min(idx + 1, len(sleeve_pts) - 1)] - sleeve_pts[max(idx - 1, 0)]).normalized()
            r_vec = tang.cross(Vector((0.0, 0.0, 1.0)))
            if r_vec.length < 1e-4:
                r_vec = Vector((1.0, 0.0, 0.0))
            r_vec.normalize()
            u_vec = r_vec.cross(tang).normalized()
            sl_frames.append((pt, r_vec, u_vec, sl_radii[idx][0] * p_scale, sl_radii[idx][1] * p_scale))
        _build_loft_along_frames(bm_sl, sl_frames, segs=14, cap_start=True, cap_end=True)
        finalize_mesh_object(
            f"{bay_id}_PatientSleeve_{side_tag}", bm_sl, (0.0, 0.0, 0.0), mats["gown"],
            subdiv=1, smooth=True, collection=COLLECTION_PATIENTS,
        )

        # Antebrazo anatómico (codo -> muñeca)
        forearm_pts = [
            elbow + (wrist - elbow).normalized() * (-0.02 * p_scale),
            elbow.lerp(wrist, 0.50),
            wrist,
        ]
        bm_fa = bmesh.new()
        fa_frames = []
        fa_radii = [(0.042, 0.040), (0.036, 0.034), (0.028, 0.024)]
        for idx, pt in enumerate(forearm_pts):
            tang = (forearm_pts[min(idx + 1, len(forearm_pts) - 1)] - forearm_pts[max(idx - 1, 0)]).normalized()
            r_vec = tang.cross(Vector((0.0, 0.0, 1.0)))
            if r_vec.length < 1e-4:
                r_vec = Vector((1.0, 0.0, 0.0))
            r_vec.normalize()
            u_vec = r_vec.cross(tang).normalized()
            fa_frames.append((pt, r_vec, u_vec, fa_radii[idx][0] * p_scale, fa_radii[idx][1] * p_scale))
        _build_loft_along_frames(bm_fa, fa_frames, segs=14, cap_start=True, cap_end=True)

        # Mano anatómica relajada (palma + dedos + pulgar)
        hand_dir = (hand_tip - wrist).normalized()
        h_right = hand_dir.cross(Vector((0.0, 0.0, 1.0))).normalized()
        h_up_v = h_right.cross(hand_dir).normalized()
        hand_frames = [
            (wrist, h_right, h_up_v, 0.027 * p_scale, 0.017 * p_scale),
            (wrist.lerp(hand_tip, 0.42), h_right, h_up_v, 0.036 * p_scale, 0.016 * p_scale),
            (wrist.lerp(hand_tip, 0.78), h_right, h_up_v, 0.030 * p_scale, 0.012 * p_scale),
            (hand_tip, h_right, h_up_v, 0.016 * p_scale, 0.008 * p_scale),
        ]
        _build_loft_along_frames(bm_fa, hand_frames, segs=12, cap_start=True, cap_end=True)

        finalize_mesh_object(
            f"{bay_id}_PatientArm_{side_tag}", bm_fa, (0.0, 0.0, 0.0), skin_mat,
            subdiv=1, smooth=True, collection=COLLECTION_PATIENTS,
        )

    # Parche de fijación de catéter venoso periférico (brazo -X, donde entra la línea IV)
    iv_patch_c = _world_pt(bx, by, dir_sign, -0.268 * p_scale, 0.02 * p_scale, 0.715)
    bm_patch = bmesh.new()
    bmesh.ops.create_cube(bm_patch, size=1.0)
    bmesh.ops.scale(bm_patch, vec=Vector((0.042 * p_scale, 0.052 * p_scale, 0.012)), verts=bm_patch.verts)
    finalize_mesh_object(
        f"{bay_id}_PatientIVPatch", bm_patch, iv_patch_c, mats["sheet"],
        subdiv=1, smooth=True, collection=COLLECTION_PATIENTS,
    )

    # 7. Mascarilla de oxígeno anatómica en Boxes de Choque (Bed_01 y Bed_02)
    if is_shock_room:
        mask_base = head_base + h_up * (0.072 * p_scale) + h_fwd * (0.092 * p_scale)
        bm_mask = bmesh.new()
        mask_frames = [
            (mask_base - h_fwd * (0.012 * p_scale), right_w, h_up, 0.044 * p_scale, 0.052 * p_scale),
            (mask_base + h_fwd * (0.018 * p_scale), right_w, h_up, 0.036 * p_scale, 0.042 * p_scale),
            (mask_base + h_fwd * (0.044 * p_scale), right_w, h_up, 0.020 * p_scale, 0.024 * p_scale),
            (mask_base + h_fwd * (0.058 * p_scale), right_w, h_up, 0.010 * p_scale, 0.010 * p_scale),
        ]
        _build_loft_along_frames(bm_mask, mask_frames, segs=16, cap_start=False, cap_end=True)
        finalize_mesh_object(
            f"{bay_id}_O2Mask", bm_mask, (0.0, 0.0, 0.0), mats["clear_glass"],
            subdiv=1, smooth=True, collection=COLLECTION_PATIENTS,
        )

        # Banda elástica verde rodeando las mejillas hacia la nuca
        strap_pts = [
            mask_base + right_w * (-0.042 * p_scale),
            head_base + right_w * (-0.082 * p_scale) + h_up * (0.088 * p_scale) + h_fwd * (0.020 * p_scale),
            head_base + h_up * (0.095 * p_scale) - h_fwd * (0.098 * p_scale),
            head_base + right_w * (0.082 * p_scale) + h_up * (0.088 * p_scale) + h_fwd * (0.020 * p_scale),
            mask_base + right_w * (0.042 * p_scale),
        ]
        create_bezier_tube(
            f"{bay_id}_O2MaskStrap",
            [(p.x, p.y, p.z) for p in strap_pts],
            bevel_radius=0.0028 * p_scale,
            mat=mats["gas_o2"],
            resolution=8,
            bevel_res=3,
            collection=COLLECTION_PATIENTS,
        )

        # Manguera de oxígeno saliendo por debajo de la mascarilla, bajando al costado del hombro y rodeando el cabecero hacia el flujómetro O2
        o2_tube_pts = [
            mask_base + h_fwd * (0.048 * p_scale) - h_up * (0.032 * p_scale),
            mask_base - right_w * (0.10 * p_scale) + h_fwd * (0.015 * p_scale) - h_up * (0.12 * p_scale),
            _world_pt(bx, by, dir_sign, -0.34, 0.56, 0.84),
            _world_pt(bx, by, dir_sign, -0.56, 0.95, 0.86),
            _world_pt(bx, by, dir_sign, -0.56, 1.45, 0.94),
            _world_pt(bx, by, dir_sign, -0.48, 2.65, 1.16),
            _world_pt(bx, by, dir_sign, -0.45, 3.46, 1.44),
        ]
        create_bezier_tube(
            f"{bay_id}_O2MaskTube",
            [(p.x, p.y, p.z) for p in o2_tube_pts],
            bevel_radius=0.0045,
            mat=mats["gas_o2"],
            resolution=8,
            bevel_res=4,
            collection=COLLECTION_PATIENTS,
        )
