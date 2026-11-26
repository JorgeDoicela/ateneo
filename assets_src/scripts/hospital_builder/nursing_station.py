"""Central de enfermería ergonómica, sillas giratorias, estaciones de telemetría y detalles interiores UCI."""

import math
from mathutils import Vector

from .mesh_kit import (
    create_bezier_tube,
    add_beveled_box,
    add_cylinder_clean,
    add_screen_plane,
    add_3d_text,
    create_pleated_curtain,
)

COLLECTION_NURSING = "05_Nursing_Station"
COLLECTION_ARCH = "01_Architecture"
COLLECTION_SIGNAGE = "08_Signage"


def _build_ergonomic_chair(prefix: str, cx: float, cy: float, mats: dict):
    """Silla ergonómica giratoria clínica orientada hacia -X (el mostrador de enfermería)."""
    # 1. Base estrella de 5 patas con rueditas (Z=0.0)
    add_cylinder_clean(
        f"{prefix}_Hub", (cx, cy, 0.095), radius=0.044, depth=0.06,
        mat=mats["dark_metal"], vertices=16, collection=COLLECTION_NURSING,
    )
    for i in range(5):
        ang = (2.0 * math.pi * i) / 5.0
        ca, sa = math.cos(ang), math.sin(ang)
        create_bezier_tube(
            f"{prefix}_Leg_{i}",
            [
                (cx + ca * 0.03, cy + sa * 0.03, 0.095),
                (cx + ca * 0.18, cy + sa * 0.18, 0.075),
                (cx + ca * 0.28, cy + sa * 0.28, 0.058),
            ],
            bevel_radius=0.015, mat=mats["dark_metal"], resolution=4, bevel_res=3,
            collection=COLLECTION_NURSING,
        )
        add_cylinder_clean(
            f"{prefix}_Wheel_{i}", (cx + ca * 0.28, cy + sa * 0.28, 0.026),
            radius=0.026, depth=0.026, mat=mats["rubber"],
            rot_xyz=(math.pi / 2.0, 0.0, ang), vertices=14, collection=COLLECTION_NURSING,
        )

    # 2. Pistón neumático cromado + fuelle inferior
    add_cylinder_clean(
        f"{prefix}_PistonOuter", (cx, cy, 0.20), radius=0.028, depth=0.18,
        mat=mats["dark_metal"], vertices=16, collection=COLLECTION_NURSING,
    )
    add_cylinder_clean(
        f"{prefix}_PistonInner", (cx, cy, 0.34), radius=0.019, depth=0.16,
        mat=mats["steel"], vertices=16, collection=COLLECTION_NURSING,
    )

    # 3. Mecanismo inferior + Asiento anatómico acolchado biselado
    add_beveled_box(
        f"{prefix}_SeatMech", (cx, cy, 0.42), (0.24, 0.20, 0.045),
        mats["dark_metal"], bevel_width=0.008, segments=2, collection=COLLECTION_NURSING,
    )
    add_beveled_box(
        f"{prefix}_SeatCushion", (cx - 0.02, cy, 0.47), (0.46, 0.46, 0.072),
        mats["dark_metal"], bevel_width=0.028, segments=3, collection=COLLECTION_NURSING,
    )

    # 4. Soporte lumbar curvo en J + Respaldo ergonómico moldeado teal
    spine_pts = [
        (cx + 0.04, cy, 0.42),
        (cx + 0.23, cy, 0.44),
        (cx + 0.26, cy, 0.56),
        (cx + 0.24, cy, 0.72),
    ]
    create_bezier_tube(
        f"{prefix}_BackSpine", spine_pts, bevel_radius=0.018,
        mat=mats["dark_metal"], resolution=6, bevel_res=4, collection=COLLECTION_NURSING,
    )
    add_beveled_box(
        f"{prefix}_BackrestFrame", (cx + 0.215, cy, 0.76), (0.055, 0.43, 0.46),
        mats["dark_metal"], bevel_width=0.020, segments=3, rot_xyz=(0.0, math.radians(-8.0), 0.0),
        collection=COLLECTION_NURSING,
    )
    add_beveled_box(
        f"{prefix}_BackrestMesh", (cx + 0.195, cy, 0.76), (0.032, 0.36, 0.39),
        mats["teal_plastic"], bevel_width=0.012, segments=2, rot_xyz=(0.0, math.radians(-8.0), 0.0),
        collection=COLLECTION_NURSING,
    )

    # 5. Apoyabrazos ergonómicos laterales en C
    for a_tag, ay_s in (("L", -1.0), ("R", 1.0)):
        ay = cy + ay_s * 0.24
        arm_pts = [
            (cx, cy + ay_s * 0.16, 0.44),
            (cx, ay, 0.46),
            (cx + 0.02, ay, 0.64),
            (cx - 0.12, ay, 0.65),
        ]
        create_bezier_tube(
            f"{prefix}_Armrest_{a_tag}", arm_pts, bevel_radius=0.014,
            mat=mats["dark_metal"], resolution=6, bevel_res=3, collection=COLLECTION_NURSING,
        )
        add_beveled_box(
            f"{prefix}_ArmPad_{a_tag}", (cx - 0.05, ay, 0.662), (0.24, 0.055, 0.022),
            mats["dark_metal"], bevel_width=0.008, segments=2, collection=COLLECTION_NURSING,
        )


def build_nursing_station(st_x: float, st_y: float, x_east: float, mats: dict):
    """Central de enfermería de doble altura con LED indirecto, 2 estaciones completas y sillas ergonómicas."""
    # 1. Zócalo retranqueado oscuro + tira LED cyan indirecta inferior
    add_beveled_box(
        "NurseStation_Plinth", (st_x + 0.04, st_y, 0.06), (1.18, 3.26, 0.12),
        mats["baseboard"], bevel_width=0.008, segments=2, collection=COLLECTION_NURSING,
    )
    add_beveled_box(
        "NurseStation_KickLED", (st_x - 0.56, st_y, 0.095), (0.022, 3.16, 0.022),
        mats["cyan_led"], bevel_width=0.004, segments=1, collection=COLLECTION_NURSING,
    )

    # 2. Cuerpo frontal del mostrador (deja espacio inferior abierto para piernas bajo WorkDesk)
    add_beveled_box(
        "NurseStation_Body", (st_x - 0.40, st_y, 0.58), (0.42, 3.44, 0.94),
        mats["white_plastic"], bevel_width=0.024, segments=3, collection=COLLECTION_NURSING,
    )
    # 3 Paneles frontales teal biselados con ranuras arquitectónicas
    for p_idx, py_off in enumerate((-1.06, 0.0, 1.06)):
        add_beveled_box(
            f"NurseStation_FrontPanel_{p_idx}", (st_x - 0.62, st_y + py_off, 0.56), (0.045, 0.98, 0.80),
            mats["teal_plastic"], bevel_width=0.014, segments=3, collection=COLLECTION_NURSING,
        )
    # Moldura horizontal de acero inoxidable en el frente
    add_beveled_box(
        "NurseStation_FrontTrim", (st_x - 0.635, st_y, 0.99), (0.035, 3.38, 0.032),
        mats["steel"], bevel_width=0.008, segments=2, collection=COLLECTION_NURSING,
    )

    # 3. Encimera de trabajo interna (Z=0.78) + Mostrador superior de atención (Z=1.08)
    add_beveled_box(
        "NurseStation_WorkDesk", (st_x + 0.08, st_y, 0.78), (0.86, 3.32, 0.045),
        mats["white_plastic"], bevel_width=0.012, segments=2, collection=COLLECTION_NURSING,
    )
    add_beveled_box(
        "NurseStation_Counter", (st_x - 0.34, st_y, 1.075), (0.58, 3.60, 0.055),
        mats["steel"], bevel_width=0.016, segments=3, collection=COLLECTION_NURSING,
    )
    # Retornos laterales del mostrador
    for s_tag, sy_s in (("S", -1.72), ("N", 1.72)):
        add_beveled_box(
            f"NurseStation_SideWall_{s_tag}", (st_x + 0.05, st_y + sy_s, 0.56), (1.28, 0.08, 1.02),
            mats["white_plastic"], bevel_width=0.018, segments=3, collection=COLLECTION_NURSING,
        )

    # 4. Teléfono IP clínico central sobre el escritorio
    add_beveled_box(
        "NurseStation_PhoneBase", (st_x - 0.14, st_y, 0.83), (0.18, 0.22, 0.055),
        mats["dark_metal"], bevel_width=0.010, segments=2, rot_xyz=(0.0, math.radians(-18.0), 0.0),
        collection=COLLECTION_NURSING,
    )
    add_beveled_box(
        "NurseStation_PhoneScreen", (st_x - 0.12, st_y + 0.03, 0.862), (0.08, 0.09, 0.010),
        mats["cyan_led"], bevel_width=0.002, segments=1, rot_xyz=(0.0, math.radians(-18.0), 0.0),
        collection=COLLECTION_NURSING,
    )
    create_bezier_tube(
        "NurseStation_PhoneHandset",
        [
            (st_x - 0.18, st_y - 0.075, 0.855),
            (st_x - 0.14, st_y - 0.075, 0.885),
            (st_x - 0.08, st_y - 0.075, 0.870),
        ],
        bevel_radius=0.016, mat=mats["dark_metal"], resolution=6, bevel_res=3,
        collection=COLLECTION_NURSING,
    )

    # 5. Dos Estaciones de Telemetría + Teclados/Ratones + Sillas Ergonómicas
    for idx, m_dy in enumerate((-0.82, 0.82)):
        ey = st_y + m_dy
        # Peana y cuello del monitor
        add_beveled_box(
            f"Desk_MonitorBase_{idx}", (st_x - 0.14, ey, 0.812), (0.18, 0.22, 0.018),
            mats["dark_metal"], bevel_width=0.005, segments=2, collection=COLLECTION_NURSING,
        )
        add_cylinder_clean(
            f"Desk_MonitorNeck_{idx}", (st_x - 0.16, ey, 0.98), radius=0.022, depth=0.32,
            mat=mats["steel"], vertices=16, collection=COLLECTION_NURSING,
        )
        # Monitor panorámico biselado (mirando hacia el enfermero en +X, con pantalla visible en el mostrador)
        add_beveled_box(
            f"Desk_Monitor_{idx}", (st_x - 0.20, ey, 1.24), (0.055, 0.56, 0.35),
            mats["dark_metal"], bevel_width=0.014, segments=3, collection=COLLECTION_NURSING,
        )
        # Pantalla mirando hacia el pasillo (-X) para telemetría visible en cámara general (CONTRATO: ScreenPlane)
        add_screen_plane(
            f"Desk_ScreenPlane_{idx}", (st_x - 0.232, ey, 1.24), 0.50, 0.30,
            mats["ecg_screen"], rot_z=-math.pi / 2.0, collection=COLLECTION_NURSING,
        )
        # Teclado, ratón y carpeta sobre la encimera interna
        add_beveled_box(
            f"Desk_Keyboard_{idx}", (st_x + 0.06, ey - 0.04, 0.815), (0.15, 0.42, 0.016),
            mats["dark_metal"], bevel_width=0.004, segments=2, rot_xyz=(0.0, math.radians(-6.0), 0.0),
            collection=COLLECTION_NURSING,
        )
        add_beveled_box(
            f"Desk_Mouse_{idx}", (st_x + 0.06, ey + 0.24, 0.815), (0.095, 0.060, 0.026),
            mats["dark_metal"], bevel_width=0.010, segments=2, collection=COLLECTION_NURSING,
        )
        # Silla ergonómica giratoria
        _build_ergonomic_chair(f"NurseChair_{idx}", st_x + 0.62, ey, mats)

    # 6. Reloj / Rótulo Digital Mural URGENCIAS sobre el muro Este (08_Signage)
    add_beveled_box(
        "Ward_ClockFrame", (x_east - 0.16, 0.0, 3.15), (0.07, 1.10, 0.36),
        mats["dark_metal"], bevel_width=0.014, segments=3, collection=COLLECTION_SIGNAGE,
    )
    add_3d_text(
        "Ward_ClockDigits", "URGENCIAS", (x_east - 0.205, 0.0, 3.15),
        size=0.145, extrude=0.010, mat=mats["cyan_led"], collection=COLLECTION_SIGNAGE,
    )


def build_ward_curtains_and_hvac(RZ: float, mats: dict):
    """Rieles tubulares suspendidos con cortinas textiles PBR y difusores HVAC con lamas concéntricas."""
    # 1. Cortinas divisorias con rieles cromados y varillas de suspensión al techo
    for div_x in (-3.5, 3.5):
        for side_tag, y_start, y_end, y_mid in (
            ("North", 4.4, 8.6, 5.5),
            ("South", -8.6, -4.4, -5.5),
        ):
            rail_z = RZ - 0.20
            add_cylinder_clean(
                f"CurtainRail_{side_tag}_{div_x}", (div_x, y_mid, rail_z),
                radius=0.016, depth=6.2, mat=mats["steel"],
                rot_xyz=(math.pi / 2.0, 0.0, 0.0), vertices=14, collection=COLLECTION_ARCH,
            )
            # 3 varillas verticales de suspensión del riel al techo acústico
            for s_idx, sy in enumerate((y_mid - 2.4, y_mid, y_mid + 2.4)):
                add_cylinder_clean(
                    f"CurtainHanger_{side_tag}_{div_x}_{s_idx}", (div_x, sy, RZ - 0.10),
                    radius=0.008, depth=0.20, mat=mats["steel"], vertices=10,
                    collection=COLLECTION_ARCH,
                )
            create_pleated_curtain(
                f"Curtain_{side_tag}_{div_x}", div_x, y_start, y_end, 0.35, rail_z - 0.02, mats["curtain"]
            )

    # 2. Difusores HVAC de flujo laminar con 3 anillos/lamas escalonadas en el corredor central
    for hx in (-5.0, 0.0, 5.0):
        add_beveled_box(
            f"HVAC_DiffuserFrame_{hx}", (hx, 0.0, RZ - 0.016), (0.66, 0.66, 0.032),
            mats["white_plastic"], bevel_width=0.008, segments=2, collection=COLLECTION_ARCH,
        )
        for ring_i, (sz, dz) in enumerate(((0.52, -0.024), (0.36, -0.032), (0.20, -0.040))):
            add_beveled_box(
                f"HVAC_Louver_{hx}_{ring_i}", (hx, 0.0, RZ + dz), (sz, sz, 0.014),
                mats["steel"] if ring_i % 2 == 0 else mats["dark_metal"],
                bevel_width=0.003, segments=1, collection=COLLECTION_ARCH,
            )
