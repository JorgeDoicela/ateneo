"""Modelado automotriz de la Ambulancia de Soporte Vital Avanzado (SVA) en bmesh."""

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

COLLECTION_AMBULANCE = "06_Ambulance"


def _build_automotive_wheel(prefix: str, wx: float, wy: float, is_right: bool, mats: dict):
    """Neumático automotriz torneado con flanco redondeado, rin cóncavo de 5 radios y tapa central (Z=0.0)."""
    # Perfil de revolución del neumático (radio exterior 0.44m -> centro en Z=0.44 toca Z=0.0)
    tire_prof = [
        (0.24, -0.145),
        (0.36, -0.145),
        (0.42, -0.132),
        (0.44, -0.095),
        (0.44,  0.095),
        (0.42,  0.132),
        (0.36,  0.145),
        (0.24,  0.145),
    ]
    create_lathe_profile(
        f"{prefix}_Tire", tire_prof, mats["rubber"],
        loc_xyz=(wx, wy, 0.44), rot_xyz=(0.0, math.pi / 2.0, 0.0),
        segs=28, cap_bottom=False, cap_top=False, collection=COLLECTION_AMBULANCE,
    )

    # Rin cóncavo de aleación metálica
    sign_out = 1.0 if is_right else -1.0
    rim_prof = [
        (0.06, -0.11),
        (0.245, -0.11),
        (0.255,  0.115),
        (0.235,  0.130),
        (0.210,  0.125),
        (0.185,  0.065),
        (0.075,  0.075),
        (0.055,  0.105),
    ]
    create_lathe_profile(
        f"{prefix}_Rim", rim_prof, mats["steel"],
        loc_xyz=(wx, wy, 0.44), rot_xyz=(0.0, math.pi / 2.0 * sign_out, 0.0),
        segs=24, cap_bottom=True, cap_top=True, collection=COLLECTION_AMBULANCE,
    )

    # 5 radios de aleación en la cara exterior del rin
    spoke_x = wx + sign_out * 0.105
    for i in range(5):
        ang = (2.0 * math.pi * i) / 5.0
        sy = wy + math.cos(ang) * 0.135
        sz = 0.44 + math.sin(ang) * 0.135
        add_beveled_box(
            f"{prefix}_Spoke_{i}", (spoke_x, sy, sz), (0.032, 0.15, 0.044),
            mats["steel"], bevel_width=0.006, segments=2,
            rot_xyz=(ang, 0.0, 0.0), collection=COLLECTION_AMBULANCE,
        )

    # Guardabarros / paso de rueda arqueado rodeando la mitad superior del neumático
    arch_pts = []
    for k in range(9):
        a = math.radians(-10.0 + k * 25.0)
        arch_pts.append((wx + sign_out * 0.03, wy + math.cos(a) * 0.495, 0.44 + math.sin(a) * 0.495))
    create_bezier_tube(
        f"{prefix}_FenderArch", arch_pts, bevel_radius=0.042,
        mat=mats["dark_metal"], resolution=6, bevel_res=4, collection=COLLECTION_AMBULANCE,
    )


def _build_medical_cross_single_mesh(name: str, x_pos: float, y_center: float, z_center: float, arm_len: float, arm_thick: float, depth: float, mat):
    """Cruz médica como un único polígono de 12 vértices extruido (cero z-fighting en la intersección)."""
    a = arm_len * 0.5
    t = arm_thick * 0.5
    # Polígono en plano XZ -> luego rotado 90° en Z para quedar en plano YZ mirando hacia +-X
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
        bevel_width=0.004, bevel_segments=2, smooth=False,
        collection=COLLECTION_AMBULANCE,
    )


def _build_cab_hull(ax: float, ay: float, mats: dict):
    """Cabina aerodinámica perfilada en bmesh (capó inclinado, pilar A, techo continuo hacia la caja)."""
    # Perfil lateral en plano (Y_rel, Z) que extruimos a lo largo de X
    # Luego rotamos: create_extruded_profile extruye en Y desde plano XZ -> aquí construimos directo en BMesh en plano YZ extruido en X!
    profile_yz = [
        ( 3.82, 0.46),  # Morro inferior sobre paragolpes
        ( 3.86, 0.88),  # Nariz frontal / faros
        ( 3.74, 1.12),  # Borde delantero del capó
        ( 2.95, 1.32),  # Base del parabrisas
        ( 2.48, 2.08),  # Borde superior del parabrisas (pilar A inclinado)
        ( 2.20, 2.22),  # Curva techo cabina
        ( 1.45, 2.26),  # Enlace con módulo sanitario
        ( 1.45, 0.46),  # Base trasera de cabina
    ]
    bm = bmesh.new()
    hx = 1.04
    left_v = [bm.verts.new((-hx, y, z)) for (y, z) in profile_yz]
    right_v = [bm.verts.new((hx, y, z)) for (y, z) in profile_yz]
    n = len(profile_yz)
    bm.faces.new(list(reversed(left_v)))
    bm.faces.new(right_v)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((left_v[i], left_v[ni], right_v[ni], right_v[i]))

    # Bevel suave en todas las aristas de la carrocería de cabina
    bmesh.ops.bevel(
        bm, geom=list(bm.edges), offset=0.065, segments=3,
        profile=0.55, affect="EDGES", clamp_overlap=True,
    )
    finalize_mesh_object(
        "Amb_CabinHull", bm, (ax, ay, 0.0), mats["white_plastic"],
        subdiv=0, smooth=True, collection=COLLECTION_AMBULANCE,
    )

    # Carenado aerodinámico superior enlazando cabina con techo del módulo médico
    spoiler_yz = [
        (2.28, 2.18),
        (1.52, 2.58),
        (1.42, 2.58),
        (1.42, 2.18),
    ]
    bm_sp = bmesh.new()
    hxs = 1.02
    lv = [bm_sp.verts.new((-hxs, y, z)) for (y, z) in spoiler_yz]
    rv = [bm_sp.verts.new((hxs, y, z)) for (y, z) in spoiler_yz]
    for f in (list(reversed(lv)), rv):
        bm_sp.faces.new(f)
    for i in range(len(spoiler_yz)):
        ni = (i + 1) % len(spoiler_yz)
        bm_sp.faces.new((lv[i], lv[ni], rv[ni], rv[i]))
    bmesh.ops.bevel(
        bm_sp, geom=list(bm_sp.edges), offset=0.04, segments=2,
        profile=0.5, affect="EDGES", clamp_overlap=True,
    )
    finalize_mesh_object(
        "Amb_RoofFairing", bm_sp, (ax, ay, 0.0), mats["white_plastic"],
        subdiv=0, smooth=True, collection=COLLECTION_AMBULANCE,
    )

    # Parabrisas panorámico inclinado alineado exacto con el pilar A (CONTRATO: 'Windshield')
    # Vector del pilar A: de (2.95, 1.32) a (2.48, 2.08) -> rotación +X inclina el borde superior hacia -Y
    ws_ang = math.atan2(0.47, 0.76)
    add_beveled_box(
        "Amb_WindshieldFrame", (ax, ay + 2.71, 1.70), (1.88, 0.05, 0.80),
        mats["dark_metal"], bevel_width=0.014, segments=2, rot_xyz=(ws_ang, 0.0, 0.0),
        collection=COLLECTION_AMBULANCE,
    )
    add_beveled_box(
        "Amb_Windshield", (ax, ay + 2.73, 1.70), (1.78, 0.035, 0.72),
        mats["curtain_glass"], bevel_width=0.008, segments=2, rot_xyz=(ws_ang, 0.0, 0.0),
        collection=COLLECTION_AMBULANCE,
    )

    # Limpiaparabrisas
    for w_idx, wx_off in enumerate((-0.42, 0.22)):
        add_beveled_box(
            f"Amb_Wiper_{w_idx}", (ax + wx_off, ay + 2.94, 1.38), (0.56, 0.02, 0.022),
            mats["dark_metal"], bevel_width=0.004, segments=1,
            rot_xyz=(ws_ang, 0.0, math.radians(-8.0)), collection=COLLECTION_AMBULANCE,
        )

    # Ventanillas laterales de cabina + manijas de puerta + escalones laterales
    for s_tag, sx in (("L", -1.04), ("R", 1.04)):
        sign_s = 1.0 if sx > 0 else -1.0
        add_beveled_box(
            f"Amb_CabWindow_{s_tag}", (ax + sx + sign_s * 0.008, ay + 1.98, 1.66), (0.025, 0.76, 0.56),
            mats["curtain_glass"], bevel_width=0.008, segments=2, collection=COLLECTION_AMBULANCE,
        )
        add_beveled_box(
            f"Amb_DoorHandle_{s_tag}", (ax + sx + sign_s * 0.025, ay + 1.72, 1.18), (0.035, 0.16, 0.042),
            mats["dark_metal"], bevel_width=0.008, segments=2, collection=COLLECTION_AMBULANCE,
        )
        add_beveled_box(
            f"Amb_CabStep_{s_tag}", (ax + sx + sign_s * 0.03, ay + 1.98, 0.42), (0.12, 0.72, 0.045),
            mats["dark_metal"], bevel_width=0.008, segments=2, collection=COLLECTION_AMBULANCE,
        )

        # Retrovisores de brazo doble
        m_pts_top = [
            (ax + sx, ay + 2.48, 1.56),
            (ax + sx + sign_s * 0.22, ay + 2.52, 1.56),
        ]
        m_pts_bot = [
            (ax + sx, ay + 2.48, 1.38),
            (ax + sx + sign_s * 0.22, ay + 2.52, 1.38),
        ]
        create_bezier_tube(
            f"Amb_MirrorArmTop_{s_tag}", m_pts_top, bevel_radius=0.011,
            mat=mats["dark_metal"], resolution=4, bevel_res=3, collection=COLLECTION_AMBULANCE,
        )
        create_bezier_tube(
            f"Amb_MirrorArmBot_{s_tag}", m_pts_bot, bevel_radius=0.011,
            mat=mats["dark_metal"], resolution=4, bevel_res=3, collection=COLLECTION_AMBULANCE,
        )
        add_beveled_box(
            f"Amb_MirrorHead_{s_tag}", (ax + sx + sign_s * 0.24, ay + 2.52, 1.48), (0.055, 0.14, 0.30),
            mats["dark_metal"], bevel_width=0.014, segments=2, collection=COLLECTION_AMBULANCE,
        )
        add_beveled_box(
            f"Amb_MirrorGlass_{s_tag}", (ax + sx + sign_s * 0.24, ay + 2.45, 1.48), (0.042, 0.014, 0.26),
            mats["steel"], bevel_width=0.003, segments=1, collection=COLLECTION_AMBULANCE,
        )

    # Parrilla frontal con 3 lamas cromadas + faros LED + paragolpes delantero envolvente
    add_beveled_box(
        "Amb_Grille", (ax, ay + 3.85, 0.84), (1.32, 0.08, 0.42),
        mats["dark_metal"], bevel_width=0.016, segments=2, collection=COLLECTION_AMBULANCE,
    )
    for g_idx, gz in enumerate((0.74, 0.84, 0.94)):
        add_beveled_box(
            f"Amb_GrilleSlat_{g_idx}", (ax, ay + 3.89, gz), (1.22, 0.025, 0.026),
            mats["steel"], bevel_width=0.005, segments=2, collection=COLLECTION_AMBULANCE,
        )
    # Faros delanteros LED biselados + luz de giro
    for lx in (-0.82, 0.82):
        add_beveled_box(
            f"Amb_HeadlightHousing_{lx:.2f}", (ax + lx, ay + 3.84, 0.88), (0.38, 0.10, 0.24),
            mats["dark_metal"], bevel_width=0.016, segments=2, collection=COLLECTION_AMBULANCE,
        )
        add_beveled_box(
            f"Amb_Headlight_{lx:.2f}", (ax + lx, ay + 3.89, 0.88), (0.32, 0.03, 0.18),
            mats["led_panel"], bevel_width=0.010, segments=2, collection=COLLECTION_AMBULANCE,
        )
    # Paragolpes delantero moldeado con antinieblas
    add_beveled_box(
        "Amb_BumperFront", (ax, ay + 3.88, 0.46), (2.18, 0.24, 0.28),
        mats["dark_metal"], bevel_width=0.032, segments=3, collection=COLLECTION_AMBULANCE,
    )
    for fx in (-0.78, 0.78):
        add_cylinder_clean(
            f"Amb_FogLight_{fx:.2f}", (ax + fx, ay + 4.00, 0.46), radius=0.055, depth=0.025,
            mat=mats["led_panel"], rot_xyz=(math.pi / 2.0, 0.0, 0.0), vertices=16,
            collection=COLLECTION_AMBULANCE,
        )


def build_emergency_ambulance(ax: float, ay: float, mats: dict):
    """Construye Ambulancia SVA automotriz perfilada en bmesh preservando contratos Amb_SirenRed/Blue."""
    # 1. Cabina aerodinámica perfilada + frente automotriz
    _build_cab_hull(ax, ay, mats)

    # 2. Módulo Sanitario Trasero con biseles suaves y faldón inferior oscuro
    add_beveled_box(
        "Amb_BoxBody", (ax, ay - 0.65, 1.54), (2.34, 4.24, 2.14),
        mats["white_plastic"], bevel_width=0.055, segments=3, collection=COLLECTION_AMBULANCE,
    )
    # Faldón protector inferior oscuro
    add_beveled_box(
        "Amb_LowerSkirt", (ax, ay - 0.65, 0.48), (2.32, 4.20, 0.22),
        mats["dark_metal"], bevel_width=0.018, segments=2, collection=COLLECTION_AMBULANCE,
    )

    # Franjas institucionales perimetrales limpias (roja + azul)
    add_beveled_box(
        "Amb_StripeRed", (ax, ay - 0.65, 1.14), (2.375, 4.26, 0.24),
        mats["crash_red"], bevel_width=0.010, segments=2, collection=COLLECTION_AMBULANCE,
    )
    add_beveled_box(
        "Amb_StripeBlue", (ax, ay - 0.65, 1.92), (2.375, 4.26, 0.14),
        mats["facade_blue"], bevel_width=0.008, segments=2, collection=COLLECTION_AMBULANCE,
    )

    # Cruces médicas laterales sin z-fighting (polígono único extruido)
    for side_tag, side_x in (("L", -1.185), ("R", 1.185)):
        _build_medical_cross_single_mesh(
            f"Amb_Cross_{side_tag}", ax + side_x, ay - 0.72, 1.54,
            arm_len=0.56, arm_thick=0.18, depth=0.022, mat=mats["crash_red"],
        )
        # Ventanilla lateral superior de cabina médica + luz de escena LED blanca
        add_beveled_box(
            f"Amb_SideWindow_{side_tag}", (ax + side_x, ay + 0.58, 1.88), (0.025, 1.05, 0.52),
            mats["curtain_glass"], bevel_width=0.010, segments=2, collection=COLLECTION_AMBULANCE,
        )
        add_beveled_box(
            f"Amb_SceneLight_{side_tag}", (ax + side_x, ay - 0.65, 2.44), (0.028, 0.34, 0.11),
            mats["led_panel"], bevel_width=0.006, segments=2, collection=COLLECTION_AMBULANCE,
        )

    # 3. Puertas dobles traseras con bisagras, lunetas, pilotos traseros y peldaño antideslizante
    for d_tag, dx_s in (("L", -0.55), ("R", 0.55)):
        add_beveled_box(
            f"Amb_RearDoor_{d_tag}", (ax + dx_s, ay - 2.775, 1.54), (1.06, 0.045, 2.00),
            mats["white_plastic"], bevel_width=0.014, segments=2, collection=COLLECTION_AMBULANCE,
        )
        add_beveled_box(
            f"Amb_RearWindow_{d_tag}", (ax + dx_s, ay - 2.80, 1.86), (0.74, 0.025, 0.64),
            mats["curtain_glass"], bevel_width=0.008, segments=2, collection=COLLECTION_AMBULANCE,
        )
        # Piloto trasero vertical rojo + baliza superior trasera
        add_beveled_box(
            f"Amb_TailLight_{d_tag}", (ax + dx_s * 1.92, ay - 2.78, 0.92), (0.14, 0.04, 0.34),
            mats["red_alarm"], bevel_width=0.008, segments=2, collection=COLLECTION_AMBULANCE,
        )
        add_beveled_box(
            f"Amb_RearStrobe_{d_tag}", (ax + dx_s * 1.55, ay - 2.78, 2.46), (0.28, 0.04, 0.11),
            mats["red_alarm"] if d_tag == "L" else mats["cyan_led"], bevel_width=0.008, segments=2,
            collection=COLLECTION_AMBULANCE,
        )
    # Manija trasera cromada + Paragolpes / peldaño trasero antideslizante
    add_beveled_box(
        "Amb_RearHandle", (ax + 0.06, ay - 2.815, 1.32), (0.05, 0.04, 0.22),
        mats["steel"], bevel_width=0.008, segments=2, collection=COLLECTION_AMBULANCE,
    )
    add_beveled_box(
        "Amb_BumperRear", (ax, ay - 2.88, 0.44), (2.36, 0.26, 0.18),
        mats["steel"], bevel_width=0.018, segments=2, collection=COLLECTION_AMBULANCE,
    )

    # 4. Puente de Luces Estroboscópicas Aerodinámico (CONTRATOS EXACTOS: Amb_SirenRed, Amb_SirenBlue)
    add_beveled_box(
        "Amb_LightbarBase", (ax, ay + 1.25, 2.65), (1.66, 0.30, 0.055),
        mats["steel"], bevel_width=0.012, segments=2, collection=COLLECTION_AMBULANCE,
    )
    add_beveled_box(
        "Amb_LightbarCenter", (ax, ay + 1.25, 2.715), (0.24, 0.24, 0.095),
        mats["white_plastic"], bevel_width=0.018, segments=2, collection=COLLECTION_AMBULANCE,
    )
    add_beveled_box(
        "Amb_SirenRed", (ax - 0.46, ay + 1.25, 2.715), (0.64, 0.24, 0.105),
        mats["red_alarm"], bevel_width=0.026, segments=3, collection=COLLECTION_AMBULANCE,
    )
    add_beveled_box(
        "Amb_SirenBlue", (ax + 0.46, ay + 1.25, 2.715), (0.64, 0.24, 0.105),
        mats["cyan_led"], bevel_width=0.026, segments=3, collection=COLLECTION_AMBULANCE,
    )

    # 5. Tren de Rodaje: 4 Ruedas automotrices torneadas con rines de 5 radios y guardabarros
    for w_side, wx, is_r in (("FL", -1.04, False), ("FR", 1.04, True)):
        _build_automotive_wheel(f"Amb_Wheel_{w_side}", ax + wx, ay + 2.62, is_right=is_r, mats=mats)
    for w_side, wx, is_r in (("RL", -1.08, False), ("RR", 1.08, True)):
        _build_automotive_wheel(f"Amb_Wheel_{w_side}", ax + wx, ay - 1.48, is_right=is_r, mats=mats)
