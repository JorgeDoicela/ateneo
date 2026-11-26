"""Modelado industrial del equipamiento clínico UCI (monitores, portasueros, headwalls, cialíticas, carros ACLS)."""

import math
from mathutils import Vector

from .mesh_kit import (
    create_closed_loft,
    create_bezier_tube,
    create_lathe_profile,
    add_beveled_box,
    add_cylinder_clean,
    add_screen_plane,
    add_3d_text,
)

COLLECTION_EQUIP = "04_Clinical_Equipment"
COLLECTION_SIGNAGE = "08_Signage"


def _build_five_star_base(prefix: str, cx: float, cy: float, radius: float, mats: dict):
    """Base rodante hospitalaria de 5 patas estrella con rueditas de goma (Z=0.0)."""
    # Cubo central
    add_cylinder_clean(
        f"{prefix}_StarHub", (cx, cy, 0.085), radius=0.042, depth=0.055,
        mat=mats["dark_metal"], vertices=16, collection=COLLECTION_EQUIP,
    )
    for i in range(5):
        ang = (2.0 * math.pi * i) / 5.0
        ca, sa = math.cos(ang), math.sin(ang)
        p0 = (cx + ca * 0.03, cy + sa * 0.03, 0.085)
        p1 = (cx + ca * (radius * 0.65), cy + sa * (radius * 0.65), 0.068)
        p2 = (cx + ca * radius, cy + sa * radius, 0.055)
        create_bezier_tube(
            f"{prefix}_StarLeg_{i}", [p0, p1, p2], bevel_radius=0.014,
            mat=mats["steel"], resolution=4, bevel_res=3, collection=COLLECTION_EQUIP,
        )
        # Ruedita de goma apoyada en Z = 0.0
        add_cylinder_clean(
            f"{prefix}_StarWheel_{i}", (cx + ca * radius, cy + sa * radius, 0.025),
            radius=0.025, depth=0.022, mat=mats["rubber"],
            rot_xyz=(math.pi / 2.0, 0.0, ang), vertices=14, collection=COLLECTION_EQUIP,
        )


def _build_patient_monitor(bay_id: str, bx: float, by: float, dir_sign: float, is_north_wall: bool, is_shock_room: bool, mats: dict):
    """Monitor multiparamétrico UCI con base estrella, carcasa biselada, controles y cables ECG."""
    mon_x = bx + 0.82
    mon_y = by + 0.68 * dir_sign
    mon_angle = -0.32 if is_north_wall else (math.pi + 0.32)

    # Base rodante 5 patas + mástil telescópico cromado
    _build_five_star_base(f"{bay_id}_MonitorBase", mon_x, mon_y, radius=0.25, mats=mats)
    add_cylinder_clean(
        f"{bay_id}_MonitorStandLower", (mon_x, mon_y, 0.52), radius=0.026, depth=0.86,
        mat=mats["steel"], vertices=20, collection=COLLECTION_EQUIP,
    )
    add_cylinder_clean(
        f"{bay_id}_MonitorStandCollar", (mon_x, mon_y, 0.95), radius=0.034, depth=0.06,
        mat=mats["dark_metal"], vertices=18, collection=COLLECTION_EQUIP,
    )
    add_cylinder_clean(
        f"{bay_id}_MonitorStandUpper", (mon_x, mon_y, 1.18), radius=0.020, depth=0.44,
        mat=mats["steel"], vertices=18, collection=COLLECTION_EQUIP,
    )

    # Canastilla porta-accesorios bajo el monitor
    add_beveled_box(
        f"{bay_id}_MonitorBasket", (mon_x, mon_y, 1.06), (0.26, 0.16, 0.14),
        mats["white_plastic"], bevel_width=0.012, segments=2, rot_xyz=(0.0, 0.0, mon_angle),
        collection=COLLECTION_EQUIP,
    )

    # Carcasa biselada del monitor + pantalla ECG + controles
    add_beveled_box(
        f"{bay_id}_MonitorBody", (mon_x, mon_y, 1.50), (0.54, 0.11, 0.40),
        mats["dark_metal"], bevel_width=0.020, segments=3, rot_xyz=(0.0, 0.0, mon_angle),
        collection=COLLECTION_EQUIP,
    )
    dx_norm = math.sin(mon_angle)
    dy_norm = -math.cos(mon_angle)
    rx_vec = math.cos(mon_angle)
    ry_vec = math.sin(mon_angle)

    add_screen_plane(
        f"{bay_id}_MonitorScreenPlane",
        (mon_x + dx_norm * 0.058, mon_y + dy_norm * 0.058, 1.515),
        0.48, 0.32, mats["ecg_screen"], rot_z=mon_angle, collection=COLLECTION_EQUIP,
    )

    # Perilla rotatoria de navegación y barra de teclas rápidas bajo la pantalla
    knob_x = mon_x + dx_norm * 0.060 + rx_vec * 0.19
    knob_y = mon_y + dy_norm * 0.060 + ry_vec * 0.19
    add_cylinder_clean(
        f"{bay_id}_MonitorKnob", (knob_x, knob_y, 1.33), radius=0.016, depth=0.018,
        mat=mats["teal_plastic"], rot_xyz=(math.pi / 2.0, 0.0, mon_angle),
        vertices=16, collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{bay_id}_MonitorKeyStrip",
        (mon_x + dx_norm * 0.056 - rx_vec * 0.05, mon_y + dy_norm * 0.056 - ry_vec * 0.05, 1.33),
        (0.32, 0.012, 0.022), mats["white_plastic"], bevel_width=0.004, segments=2,
        rot_xyz=(0.0, 0.0, mon_angle), collection=COLLECTION_EQUIP,
    )

    # Asa superior de transporte
    h_pts = [
        (mon_x - rx_vec * 0.14, mon_y - ry_vec * 0.14, 1.69),
        (mon_x - rx_vec * 0.12, mon_y - ry_vec * 0.12, 1.755),
        (mon_x + rx_vec * 0.12, mon_y + ry_vec * 0.12, 1.755),
        (mon_x + rx_vec * 0.14, mon_y + ry_vec * 0.14, 1.69),
    ]
    create_bezier_tube(
        f"{bay_id}_MonitorHandle", h_pts, bevel_radius=0.010,
        mat=mats["steel"], resolution=6, bevel_res=3, collection=COLLECTION_EQUIP,
    )

    # Lámpara LED superior de estado de alarma (CONTRATO EXACTO: Bed_01_AlarmLamp / Bed_02_AlarmLamp)
    add_cylinder_clean(
        f"{bay_id}_AlarmLamp", (mon_x, mon_y, 1.735), radius=0.032, depth=0.055,
        mat=mats["red_alarm"] if is_shock_room else mats["cyan_led"],
        vertices=18, collection=COLLECTION_EQUIP,
    )

    # Cable de telemetría ECG hacia el paciente
    ecg_pts = [
        (mon_x - rx_vec * 0.24, mon_y - ry_vec * 0.24, 1.38),
        (mon_x - rx_vec * 0.28, mon_y - ry_vec * 0.28, 1.05),
        (bx + 0.52, by + 0.52 * dir_sign, 0.88),
        (bx + 0.26, by + 0.44 * dir_sign, 0.84),
    ]
    create_bezier_tube(
        f"{bay_id}_MonitorECGCable", ecg_pts, bevel_radius=0.005,
        mat=mats["dark_metal"], resolution=7, bevel_res=3, collection=COLLECTION_EQUIP,
    )


def _build_iv_pole_and_pump(bay_id: str, bx: float, by: float, dir_sign: float, p_scale: float, mats: dict):
    """Portasueros de 5 patas con bolsa orgánica llena, bomba de infusión digital y línea IV."""
    iv_x = bx - 0.74
    iv_y = by + 0.82 * dir_sign

    _build_five_star_base(f"{bay_id}_IVBase", iv_x, iv_y, radius=0.23, mats=mats)
    add_cylinder_clean(
        f"{bay_id}_IVPoleLower", (iv_x, iv_y, 0.65), radius=0.017, depth=1.15,
        mat=mats["steel"], vertices=16, collection=COLLECTION_EQUIP,
    )
    add_cylinder_clean(
        f"{bay_id}_IVPoleCollar", (iv_x, iv_y, 1.22), radius=0.024, depth=0.05,
        mat=mats["dark_metal"], vertices=16, collection=COLLECTION_EQUIP,
    )
    add_cylinder_clean(
        f"{bay_id}_IVPoleUpper", (iv_x, iv_y, 1.65), radius=0.012, depth=0.88,
        mat=mats["steel"], vertices=16, collection=COLLECTION_EQUIP,
    )

    # 4 ganchos curvos en J en la corona superior
    for h_idx, ga in enumerate((0.0, math.pi * 0.5, math.pi, math.pi * 1.5)):
        ca, sa = math.cos(ga), math.sin(ga)
        hook_pts = [
            (iv_x, iv_y, 2.08),
            (iv_x + ca * 0.08, iv_y + sa * 0.08, 2.09),
            (iv_x + ca * 0.13, iv_y + sa * 0.13, 2.04),
            (iv_x + ca * 0.11, iv_y + sa * 0.11, 2.00),
            (iv_x + ca * 0.14, iv_y + sa * 0.14, 2.02),
        ]
        create_bezier_tube(
            f"{bay_id}_IVHook_{h_idx}", hook_pts, bevel_radius=0.0045,
            mat=mats["steel"], resolution=5, bevel_res=3, collection=COLLECTION_EQUIP,
        )

    # Bolsa de solución salina orgánica (llena por gravedad)
    bag_sections = [
        (0.00, 0.0, 0.0, 0.018, 0.014),
        (0.03, 0.0, 0.0, 0.048, 0.026),
        (0.11, 0.0, 0.0, 0.050, 0.024),
        (0.18, 0.0, 0.0, 0.044, 0.014),
        (0.21, 0.0, 0.0, 0.036, 0.006),
    ]
    create_closed_loft(
        f"{bay_id}_IVBag", bag_sections, mats["iv_bag"],
        loc_xyz=(iv_x + 0.11, iv_y, 1.79), segs=14, subdiv=1,
        crisp_ends=False, collection=COLLECTION_EQUIP,
    )

    # Cámara de goteo torneada
    drip_prof = [
        (0.004, -0.035),
        (0.011, -0.025),
        (0.013, 0.015),
        (0.006, 0.030),
    ]
    create_lathe_profile(
        f"{bay_id}_IVDripChamber", drip_prof, mats["iv_bag"],
        loc_xyz=(iv_x + 0.11, iv_y, 1.75), segs=14, collection=COLLECTION_EQUIP,
    )

    # Bomba de infusión volumétrica digitalizada
    add_beveled_box(
        f"{bay_id}_IVPumpBody", (iv_x + 0.02, iv_y, 1.34), (0.16, 0.15, 0.25),
        mats["white_plastic"], bevel_width=0.016, segments=3, collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{bay_id}_IVPumpScreen", (iv_x + 0.098, iv_y, 1.39), (0.014, 0.105, 0.085),
        mats["cyan_led"], bevel_width=0.003, segments=2, collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{bay_id}_IVPumpKeypad", (iv_x + 0.098, iv_y, 1.27), (0.014, 0.105, 0.075),
        mats["teal_plastic"], bevel_width=0.003, segments=2, collection=COLLECTION_EQUIP,
    )

    # Línea IV continua conectando cámara -> bomba -> parche IV del brazo del paciente
    create_bezier_tube(
        f"{bay_id}_IVLineTube",
        [
            (iv_x + 0.11, iv_y, 1.72),
            (iv_x + 0.09, iv_y, 1.47),
            (iv_x + 0.09, iv_y, 1.21),
            (iv_x + 0.20, by + 0.42 * dir_sign, 0.92),
            (bx - 0.268 * p_scale, by + 0.02 * dir_sign, 0.715),
        ],
        bevel_radius=0.0042,
        mat=mats["iv_bag"],
        resolution=8,
        bevel_res=4,
        collection=COLLECTION_EQUIP,
    )


def _build_overbed_table(bay_id: str, bx: float, by: float, dir_sign: float, mats: dict):
    """Mesa puente sobrecama con estructura en C, expediente con clip, riñonera torneada y vaso."""
    table_x = bx - 0.20
    table_y = by - 0.15 * dir_sign

    # Base en U metálica + 4 rueditas pequeñas
    add_beveled_box(
        f"{bay_id}_OverbedBaseSpine", (table_x - 0.54, table_y, 0.045), (0.07, 0.72, 0.045),
        mats["steel"], bevel_width=0.008, segments=2, collection=COLLECTION_EQUIP,
    )
    for dy_leg in (-0.33, 0.33):
        add_beveled_box(
            f"{bay_id}_OverbedBaseLeg_{dy_leg:.2f}", (table_x - 0.34, table_y + dy_leg, 0.045), (0.44, 0.06, 0.04),
            mats["steel"], bevel_width=0.008, segments=2, collection=COLLECTION_EQUIP,
        )
        add_cylinder_clean(
            f"{bay_id}_OverbedWheel_{dy_leg:.2f}", (table_x - 0.16, table_y + dy_leg, 0.022),
            radius=0.022, depth=0.02, mat=mats["rubber"], rot_xyz=(0.0, math.pi / 2.0, 0.0),
            vertices=14, collection=COLLECTION_EQUIP,
        )

    # Columna elevadora con funda telescópica
    add_cylinder_clean(
        f"{bay_id}_OverbedColOuter", (table_x - 0.54, table_y, 0.38), radius=0.036, depth=0.64,
        mat=mats["white_plastic"], vertices=18, collection=COLLECTION_EQUIP,
    )
    add_cylinder_clean(
        f"{bay_id}_OverbedColInner", (table_x - 0.54, table_y, 0.80), radius=0.026, depth=0.34,
        mat=mats["steel"], vertices=18, collection=COLLECTION_EQUIP,
    )

    # Tablero ergonómico biselado con reborde suave
    add_beveled_box(
        f"{bay_id}_OverbedTop", (table_x, table_y, 0.98), (0.52, 0.88, 0.036),
        mats["teal_plastic"], bevel_width=0.014, segments=3, collection=COLLECTION_EQUIP,
    )

    # Expediente clínico con hojas y clip metálico
    add_beveled_box(
        f"{bay_id}_ChartClipboard", (table_x + 0.04, table_y + 0.16 * dir_sign, 1.004), (0.24, 0.32, 0.010),
        mats["dark_metal"], bevel_width=0.003, segments=2, rot_xyz=(0.0, 0.0, 0.14), collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{bay_id}_ChartPaper", (table_x + 0.04, table_y + 0.16 * dir_sign, 1.012), (0.21, 0.27, 0.005),
        mats["sheet"], bevel_width=0.001, segments=1, rot_xyz=(0.0, 0.0, 0.14), collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{bay_id}_ChartClip", (table_x + 0.02, table_y + 0.29 * dir_sign, 1.018), (0.09, 0.028, 0.014),
        mats["steel"], bevel_width=0.003, segments=2, rot_xyz=(0.0, 0.0, 0.14), collection=COLLECTION_EQUIP,
    )

    # Riñonera quirúrgica torneada con cavidad real
    tray_prof = [
        (0.055, 0.000),
        (0.072, 0.004),
        (0.088, 0.030),
        (0.094, 0.034),
        (0.084, 0.034),
        (0.068, 0.008),
        (0.002, 0.006),
    ]
    create_lathe_profile(
        f"{bay_id}_KidneyTray", tray_prof, mats["steel"],
        loc_xyz=(table_x - 0.06, table_y - 0.22 * dir_sign, 0.998), segs=22,
        cap_top=False, collection=COLLECTION_EQUIP,
    )

    # Vaso clínico translúcido torneado (CONTRATO: contiene 'WaterCup')
    cup_prof = [
        (0.026, 0.000),
        (0.035, 0.100),
        (0.032, 0.102),
        (0.024, 0.006),
        (0.002, 0.006),
    ]
    create_lathe_profile(
        f"{bay_id}_WaterCup", cup_prof, mats["clear_glass"],
        loc_xyz=(table_x + 0.14, table_y - 0.26 * dir_sign, 0.998), segs=18,
        cap_top=False, collection=COLLECTION_EQUIP,
    )


def _build_headwall_and_biosecurity(bay_id: str, bay_num: int, bx: float, by: float, dir_sign: float, is_north_wall: bool, is_shock_room: bool, mats: dict):
    """Consola mural de gases (Headwall), tomas O2/Aire/Vacío, bioseguridad y señalética de box."""
    wall_y = by + 3.55 * dir_sign

    # Cuerpo extruido biselado de aluminio + riel de accesorios inferior
    add_beveled_box(
        f"{bay_id}_HeadwallConsole", (bx, wall_y, 1.54), (1.98, 0.10, 0.36),
        mats["steel"], bevel_width=0.014, segments=3, collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{bay_id}_HeadwallAccentBand", (bx, wall_y - 0.052 * dir_sign, 1.54), (1.90, 0.012, 0.16),
        mats["white_plastic"], bevel_width=0.004, segments=2, collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{bay_id}_HeadwallAccRail", (bx, wall_y - 0.068 * dir_sign, 1.31), (1.88, 0.018, 0.032),
        mats["steel"], bevel_width=0.005, segments=2, collection=COLLECTION_EQUIP,
    )
    # Luz indirecta de lectura superior
    add_beveled_box(
        f"{bay_id}_HeadwallLamp", (bx, wall_y - 0.045 * dir_sign, 1.74), (1.64, 0.065, 0.040),
        mats["led_panel"], bevel_width=0.006, segments=2, collection=COLLECTION_EQUIP,
    )

    # Señalética mural del Box (08_Signage)
    add_beveled_box(
        f"{bay_id}_BoxSignPlate", (bx, wall_y - 0.02 * dir_sign, 2.38), (0.92, 0.032, 0.26),
        mats["facade_blue"], bevel_width=0.010, segments=2, collection=COLLECTION_SIGNAGE,
    )
    box_label = f"CHOQUE {bay_num}" if is_shock_room else f"BOX {bay_num}"
    sign_txt = add_3d_text(
        f"{bay_id}_BoxSignText", box_label, (bx, wall_y - 0.046 * dir_sign, 2.38),
        size=0.15, extrude=0.012, mat=mats["led_panel"], collection=COLLECTION_SIGNAGE,
    )
    # add_3d_text orienta el frente hacia -X; rotar +90° en Z lo orienta hacia -Y (muro Norte) y -90° hacia +Y (muro Sur)
    sign_txt.rotation_euler = (0.0, 0.0, math.pi / 2.0 if is_north_wall else -math.pi / 2.0)

    # Dispensador de gel hidroalcohólico con palanca de codo
    disp_x = bx - 1.25
    add_beveled_box(
        f"{bay_id}_SanitizerBody", (disp_x, wall_y - 0.06 * dir_sign, 1.32), (0.12, 0.10, 0.24),
        mats["white_plastic"], bevel_width=0.016, segments=3, collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{bay_id}_SanitizerWindow", (disp_x, wall_y - 0.112 * dir_sign, 1.35), (0.046, 0.01, 0.11),
        mats["cyan_led"], bevel_width=0.003, segments=2, collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{bay_id}_SanitizerLever", (disp_x, wall_y - 0.13 * dir_sign, 1.19), (0.045, 0.09, 0.016),
        mats["steel"], bevel_width=0.004, segments=2, collection=COLLECTION_EQUIP,
    )

    # Contenedor rojo de residuos biológicos con tapa biselada y pedal
    bin_x = bx + 1.25
    add_beveled_box(
        f"{bay_id}_BioBinBody", (bin_x, wall_y - 0.26 * dir_sign, 0.29), (0.34, 0.30, 0.56),
        mats["crash_red"], bevel_width=0.024, segments=3, collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{bay_id}_BioBinLid", (bin_x, wall_y - 0.26 * dir_sign, 0.59), (0.36, 0.32, 0.045),
        mats["dark_metal"], bevel_width=0.012, segments=2, collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{bay_id}_BioBinPedal", (bin_x, wall_y - 0.43 * dir_sign, 0.045), (0.12, 0.06, 0.020),
        mats["steel"], bevel_width=0.004, segments=2, collection=COLLECTION_EQUIP,
    )

    # Toma O2 (Verde): conector, rotámetro transparente y frasco humidificador torneado
    o2_x = bx - 0.45
    add_cylinder_clean(
        f"{bay_id}_GasO2_Outlet", (o2_x, wall_y - 0.055 * dir_sign, 1.54),
        radius=0.036, depth=0.045, mat=mats["gas_o2"], rot_xyz=(math.pi / 2.0, 0.0, 0.0),
        vertices=18, collection=COLLECTION_EQUIP,
    )
    add_cylinder_clean(
        f"{bay_id}_GasO2_Rotameter", (o2_x, wall_y - 0.105 * dir_sign, 1.62),
        radius=0.017, depth=0.14, mat=mats["clear_glass"], vertices=16, collection=COLLECTION_EQUIP,
    )
    add_cylinder_clean(
        f"{bay_id}_GasO2_Cap", (o2_x, wall_y - 0.105 * dir_sign, 1.50),
        radius=0.036, depth=0.025, mat=mats["gas_o2"], vertices=16, collection=COLLECTION_EQUIP,
    )
    hum_prof = [(0.028, -0.065), (0.036, -0.050), (0.036, 0.045), (0.030, 0.055)]
    create_lathe_profile(
        f"{bay_id}_GasO2_HumidifierCanister", hum_prof, mats["clear_glass"],
        loc_xyz=(o2_x, wall_y - 0.105 * dir_sign, 1.435), segs=18, collection=COLLECTION_EQUIP,
    )

    # Aire medicinal (Amarillo)
    add_cylinder_clean(
        f"{bay_id}_GasAir_Outlet", (bx, wall_y - 0.055 * dir_sign, 1.54),
        radius=0.036, depth=0.045, mat=mats["gas_air"], rot_xyz=(math.pi / 2.0, 0.0, 0.0),
        vertices=18, collection=COLLECTION_EQUIP,
    )

    # Vacío clínico (Blanco): regulador y frasco recolector graduado torneado (CONTRATO: 'Canister')
    vac_x = bx + 0.45
    add_cylinder_clean(
        f"{bay_id}_GasVac_Outlet", (vac_x, wall_y - 0.055 * dir_sign, 1.54),
        radius=0.036, depth=0.045, mat=mats["gas_vac"], rot_xyz=(math.pi / 2.0, 0.0, 0.0),
        vertices=18, collection=COLLECTION_EQUIP,
    )
    add_cylinder_clean(
        f"{bay_id}_GasVac_Lid", (vac_x, wall_y - 0.115 * dir_sign, 1.545),
        radius=0.050, depth=0.024, mat=mats["teal_plastic"], vertices=18, collection=COLLECTION_EQUIP,
    )
    vac_prof = [(0.038, -0.090), (0.048, -0.075), (0.048, 0.075), (0.044, 0.085)]
    create_lathe_profile(
        f"{bay_id}_GasVac_Canister", vac_prof, mats["clear_glass"],
        loc_xyz=(vac_x, wall_y - 0.115 * dir_sign, 1.45), segs=18, collection=COLLECTION_EQUIP,
    )

    # Tomas eléctricas grado hospitalario (Respaldo UPS rojo)
    for ex_off in (-0.75, 0.75):
        add_beveled_box(
            f"{bay_id}_ElectricOutlet_{ex_off:.2f}", (bx + ex_off, wall_y - 0.055 * dir_sign, 1.54),
            (0.13, 0.022, 0.13), mats["crash_red"], bevel_width=0.005, segments=2,
            collection=COLLECTION_EQUIP,
        )


def _build_surgical_lamp(bay_id: str, bx: float, by: float, dir_sign: float, mats: dict):
    """Lámpara cialítica quirúrgica parabólica con brazo articulado, matriz de lentes LED y mango estéril."""
    c_x, c_y, c_z = bx, by + 0.25 * dir_sign, 3.68
    # Brida de techo + columna vertical
    add_cylinder_clean(
        f"{bay_id}_SurgLamp_Mount", (c_x, c_y, c_z), radius=0.16, depth=0.09,
        mat=mats["steel"], vertices=24, collection=COLLECTION_EQUIP,
    )
    # Brazo articulado de 2 segmentos en curva suave
    dome_pos = Vector((c_x, c_y - 0.58 * dir_sign, c_z - 0.56))
    arm_pts = [
        (c_x, c_y, c_z - 0.04),
        (c_x, c_y, c_z - 0.28),
        (c_x, c_y - 0.28 * dir_sign, c_z - 0.34),
        (dome_pos.x, dome_pos.y, dome_pos.z + 0.10),
    ]
    create_bezier_tube(
        f"{bay_id}_SurgLamp_Arm", arm_pts, bevel_radius=0.028,
        mat=mats["steel"], resolution=8, bevel_res=4, collection=COLLECTION_EQUIP,
    )

    # Cúpula parabólica real torneada orientada hacia la cama
    dome_rot = (-math.radians(16.0) * dir_sign, 0.0, 0.0)
    dome_prof = [
        (0.05, 0.115),
        (0.18, 0.105),
        (0.31, 0.065),
        (0.35, 0.022),
        (0.35, 0.000),
        (0.32, -0.008),
    ]
    create_lathe_profile(
        f"{bay_id}_SurgLamp_Dome", dome_prof, mats["white_plastic"],
        loc_xyz=dome_pos, rot_xyz=dome_rot, segs=26, collection=COLLECTION_EQUIP,
    )
    # Aro perimetral ergonómico de posicionamiento
    add_cylinder_clean(
        f"{bay_id}_SurgLamp_Trim", dome_pos, radius=0.355, depth=0.020,
        mat=mats["teal_plastic"], rot_xyz=dome_rot, vertices=26, collection=COLLECTION_EQUIP,
    )
    # Anillo de 6 lentes LED + difusor central
    add_cylinder_clean(
        f"{bay_id}_SurgLamp_LEDCore", dome_pos + Vector((0.0, 0.0, -0.012)),
        radius=0.28, depth=0.018, mat=mats["led_panel"], rot_xyz=dome_rot,
        vertices=24, collection=COLLECTION_EQUIP,
    )
    # Mango estéril central desmontable
    handle_prof = [
        (0.022, 0.00),
        (0.018, -0.05),
        (0.022, -0.11),
        (0.014, -0.13),
    ]
    create_lathe_profile(
        f"{bay_id}_SurgLamp_SterileHandle", handle_prof, mats["teal_plastic"],
        loc_xyz=dome_pos + Vector((0.0, 0.0, -0.015)), rot_xyz=dome_rot, segs=16,
        collection=COLLECTION_EQUIP,
    )


def build_bay_clinical_equipment(bay_id: str, bay_num: int, bx: float, by: float, is_north_wall: bool, is_shock_room: bool, p_scale: float, mats: dict):
    """Construye todo el equipamiento clínico UCI alrededor de una bahía de paciente."""
    dir_sign = 1.0 if is_north_wall else -1.0
    _build_patient_monitor(bay_id, bx, by, dir_sign, is_north_wall, is_shock_room, mats)
    _build_iv_pole_and_pump(bay_id, bx, by, dir_sign, p_scale, mats)
    _build_overbed_table(bay_id, bx, by, dir_sign, mats)
    _build_headwall_and_biosecurity(bay_id, bay_num, bx, by, dir_sign, is_north_wall, is_shock_room, mats)
    if is_shock_room:
        _build_surgical_lamp(bay_id, bx, by, dir_sign, mats)


def build_crash_cart(cart_idx: int, cx: float, cy: float, mats: dict):
    """Carro de paro cardiorrespiratorio ACLS detallado: 5 cajones, desfibrilador con paletas y tanque O2."""
    prefix = f"CrashCart_{cart_idx}"

    # 1. Base con parachoques perimetral de goma y 4 ruedas giratorias
    add_beveled_box(
        f"{prefix}_BumperBase", (cx, cy, 0.11), (0.80, 0.62, 0.055),
        mats["rubber"], bevel_width=0.018, segments=3, collection=COLLECTION_EQUIP,
    )
    for wx in (-0.31, 0.31):
        for wy in (-0.23, 0.23):
            add_cylinder_clean(
                f"{prefix}_Wheel_{wx:.2f}_{wy:.2f}", (cx + wx, cy + wy, 0.048),
                radius=0.048, depth=0.036, mat=mats["rubber"],
                rot_xyz=(0.0, math.pi / 2.0, 0.0), vertices=16, collection=COLLECTION_EQUIP,
            )
            add_cylinder_clean(
                f"{prefix}_WheelFork_{wx:.2f}_{wy:.2f}", (cx + wx, cy + wy, 0.088),
                radius=0.016, depth=0.045, mat=mats["steel"], vertices=12,
                collection=COLLECTION_EQUIP,
            )

    # 2. Gabinete rojo lacado + 5 cajones con tiradores cromados (orientados hacia -Y, el pasillo)
    add_beveled_box(
        f"{prefix}_Body", (cx, cy, 0.545), (0.74, 0.56, 0.83),
        mats["crash_red"], bevel_width=0.022, segments=3, collection=COLLECTION_EQUIP,
    )
    # 5 cajones de altura creciente desde arriba hacia abajo
    drawer_specs = [
        (0.86, 0.095),
        (0.745, 0.105),
        (0.620, 0.115),
        (0.475, 0.145),
        (0.290, 0.190),
    ]
    for d_idx, (dz, dh) in enumerate(drawer_specs):
        add_beveled_box(
            f"{prefix}_Drawer_{d_idx}", (cx, cy - 0.285, dz), (0.64, 0.024, dh),
            mats["crash_red"], bevel_width=0.006, segments=2, collection=COLLECTION_EQUIP,
        )
        # Tirador horizontal cromado + porta-etiqueta blanco
        add_beveled_box(
            f"{prefix}_DrawerHandle_{d_idx}", (cx, cy - 0.305, dz + dh * 0.18), (0.42, 0.022, 0.016),
            mats["steel"], bevel_width=0.005, segments=2, collection=COLLECTION_EQUIP,
        )
        add_beveled_box(
            f"{prefix}_DrawerLabel_{d_idx}", (cx, cy - 0.298, dz - dh * 0.16), (0.16, 0.008, 0.028),
            mats["sheet"], bevel_width=0.002, segments=1, collection=COLLECTION_EQUIP,
        )

    # Barra vertical de bloqueo de seguridad (precinto de paro)
    add_beveled_box(
        f"{prefix}_LockBar", (cx + 0.34, cy - 0.285, 0.55), (0.024, 0.022, 0.78),
        mats["white_plastic"], bevel_width=0.005, segments=2, collection=COLLECTION_EQUIP,
    )

    # Asa ergonómica lateral de empuje (lado -X)
    push_pts = [
        (cx - 0.37, cy - 0.18, 0.88),
        (cx - 0.44, cy - 0.18, 0.90),
        (cx - 0.44, cy + 0.18, 0.90),
        (cx - 0.37, cy + 0.18, 0.88),
    ]
    create_bezier_tube(
        f"{prefix}_PushHandle", push_pts, bevel_radius=0.014,
        mat=mats["steel"], resolution=6, bevel_res=4, collection=COLLECTION_EQUIP,
    )

    # 3. Encimera de acero con reborde antiderrame
    add_beveled_box(
        f"{prefix}_TopTray", (cx, cy, 0.975), (0.78, 0.60, 0.036),
        mats["steel"], bevel_width=0.010, segments=2, collection=COLLECTION_EQUIP,
    )

    # 4. Desfibrilador Bifásico ACLS con pantalla, selector de energía y 2 paletas con cable
    defib_x, defib_y, defib_z = cx - 0.06, cy, 1.13
    add_beveled_box(
        f"{prefix}_DefibBody", (defib_x, defib_y, defib_z), (0.38, 0.30, 0.27),
        mats["dark_metal"], bevel_width=0.022, segments=3, collection=COLLECTION_EQUIP,
    )
    add_beveled_box(
        f"{prefix}_DefibScreen", (defib_x - 0.04, defib_y - 0.148, defib_z + 0.03), (0.20, 0.014, 0.14),
        mats["cyan_led"], bevel_width=0.003, segments=2, collection=COLLECTION_EQUIP,
    )
    # Selector rotatorio de Julios (rojo)
    add_cylinder_clean(
        f"{prefix}_DefibDial", (defib_x + 0.11, defib_y - 0.152, defib_z + 0.01),
        radius=0.032, depth=0.024, mat=mats["crash_red"], rot_xyz=(math.pi / 2.0, 0.0, 0.0),
        vertices=18, collection=COLLECTION_EQUIP,
    )
    # 2 Paletas de desfibrilación alojadas en la parte superior
    for p_tag, px_off in (("Sternum", -0.10), ("Apex", 0.10)):
        px = defib_x + px_off
        add_beveled_box(
            f"{prefix}_PaddlePlate_{p_tag}", (px, defib_y, defib_z + 0.145), (0.11, 0.14, 0.024),
            mats["steel"], bevel_width=0.006, segments=2, collection=COLLECTION_EQUIP,
        )
        add_beveled_box(
            f"{prefix}_PaddleGrip_{p_tag}", (px, defib_y, defib_z + 0.185), (0.045, 0.12, 0.055),
            mats["white_plastic"], bevel_width=0.012, segments=2, collection=COLLECTION_EQUIP,
        )
        create_bezier_tube(
            f"{prefix}_PaddleCable_{p_tag}",
            [
                (px, defib_y + 0.06, defib_z + 0.17),
                (px + (0.06 if px_off > 0 else -0.06), defib_y + 0.14, defib_z + 0.12),
                (px + (0.04 if px_off > 0 else -0.04), defib_y + 0.15, defib_z - 0.02),
            ],
            bevel_radius=0.0055, mat=mats["dark_metal"], resolution=6, bevel_res=3,
            collection=COLLECTION_EQUIP,
        )

    # 5. Cilindro de Oxígeno E-Tank torneado con hombro redondeado, válvula y manómetro
    o2_x, o2_y = cx + 0.44, cy
    o2_prof = [
        (0.068, 0.00),
        (0.072, 0.02),
        (0.072, 0.56),
        (0.064, 0.63),
        (0.042, 0.68),
        (0.022, 0.71),
        (0.022, 0.75),
    ]
    create_lathe_profile(
        f"{prefix}_O2Tank", o2_prof, mats["gas_o2"],
        loc_xyz=(o2_x, o2_y, 0.16), segs=22, collection=COLLECTION_EQUIP,
    )
    # Válvula cromada + manómetro circular
    add_cylinder_clean(
        f"{prefix}_O2Valve", (o2_x, o2_y, 0.94), radius=0.020, depth=0.065,
        mat=mats["steel"], vertices=16, collection=COLLECTION_EQUIP,
    )
    add_cylinder_clean(
        f"{prefix}_O2Gauge", (o2_x, o2_y - 0.036, 0.95), radius=0.026, depth=0.016,
        mat=mats["sheet"], rot_xyz=(math.pi / 2.0, 0.0, 0.0), vertices=16,
        collection=COLLECTION_EQUIP,
    )
    # 2 abrazaderas metálicas sujetando el tanque al carro
    for cz in (0.32, 0.64):
        add_beveled_box(
            f"{prefix}_O2Bracket_{cz:.2f}", (cx + 0.39, o2_y, cz), (0.12, 0.16, 0.028),
            mats["steel"], bevel_width=0.005, segments=2, collection=COLLECTION_EQUIP,
        )
