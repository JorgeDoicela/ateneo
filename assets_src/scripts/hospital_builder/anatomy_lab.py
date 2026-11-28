"""Estación Interactiva de Anatomía Humana 3D (Maqueta Médica Cardiopulmonar de Alta Fidelidad)."""

import math
import bmesh
from mathutils import Vector

from .mesh_kit import (
    add_beveled_box,
    add_cylinder_clean,
    add_3d_text,
    create_bezier_tube,
    create_closed_loft,
    finalize_mesh_object,
)
from .materials import make_material

COLLECTION_EQUIP = "04_Clinical_Equipment"
COLLECTION_SIGNAGE = "08_Signage"


def _build_open_chest_torso_shell(ax: float, ay: float, z0: float, mat_skin, mat_inner):
    """
    Construye un busto anatómico médico (tipo modelo 3B Scientific / facultad de medicina)
    con espalda, flancos, hombros deltoideos y cuello definidos, y cavidad torácica anterior
    abierta para exponer los pulmones, tráquea, corazón y diafragma.
    Orientado mirando hacia +Y (hacia el pasillo central del pabellón).
    """
    bm = bmesh.new()
    # Secciones horizontales desde la cintura (z0) hasta la base del cuello (z0 + 0.56)
    # Cada sección: (z_rel, half_width_x, depth_back_y, depth_front_y, open_front_angle_deg)
    # En Blender: frente del busto apunta a +Y (ángulo +90° en plano XY).
    # Dejamos una abertura anterior centrada en +90° (entre 90°-ang y 90°+ang) en la zona torácica.
    levels = [
        (0.00, 0.165, 0.110, 0.105, 0.0),    # Base cintura cerrada
        (0.06, 0.172, 0.115, 0.112, 0.0),    # Abdomen bajo cerrado
        (0.13, 0.184, 0.120, 0.122, 42.0),   # Inicio ventana torácica (borde costal)
        (0.22, 0.205, 0.128, 0.132, 54.0),   # Tórax medio abierto
        (0.32, 0.226, 0.132, 0.138, 56.0),   # Pectoral / parrilla costal superior abierta
        (0.42, 0.248, 0.125, 0.125, 48.0),   # Línea axilar / deltoides
        (0.49, 0.232, 0.110, 0.102, 34.0),   # Hombros y clavículas
        (0.54, 0.135, 0.088, 0.075, 22.0),   # Trapecio / base cervical
    ]

    segs = 26
    thickness = 0.018
    outer_rings = []
    inner_rings = []

    for z_rel, rx, ry_back, ry_front, open_deg in levels:
        # Recorremos un arco continuo que va desde el borde izquierdo de la ventana frontal
        # (90° + open_deg) pasando por espalda (-90°) hasta el borde derecho (90° - open_deg).
        eff_open = max(14.0, open_deg) if open_deg > 0.0 else 0.0
        o_ring = []
        i_ring = []
        for i in range(segs + 1):
            t = i / float(segs)
            if eff_open > 0.0:
                ang_deg = (90.0 + eff_open) + t * (360.0 - 2.0 * eff_open)
            else:
                ang_deg = 90.0 + t * 360.0
            ang = math.radians(ang_deg)
            ca = math.cos(ang)
            sa = math.sin(ang)
            ry = ry_front if sa >= 0.0 else ry_back
            # Suave esculpido dorsal (surco vertebral posterior)
            spine_dip = 0.014 * max(0.0, -sa) * math.exp(-(ca * ca) * 10.0)
            px = ax + ca * rx
            py = ay + sa * (ry - spine_dip)
            pz = z0 + z_rel
            o_ring.append(bm.verts.new((px, py, pz)))

            ix = ax + ca * max(0.02, rx - thickness)
            iy = ay + sa * max(0.02, ry - spine_dip - thickness)
            i_ring.append(bm.verts.new((ix, iy, pz)))
        outer_rings.append((o_ring, eff_open > 0.0))
        inner_rings.append((i_ring, eff_open > 0.0))

    # Conectar anillos exteriores e interiores + bordes del corte torácico
    for lv in range(len(levels) - 1):
        o0, open0 = outer_rings[lv]
        o1, open1 = outer_rings[lv + 1]
        i0, _ = inner_rings[lv]
        i1, _ = inner_rings[lv + 1]
        for s in range(segs):
            bm.faces.new((o0[s], o0[s + 1], o1[s + 1], o1[s]))
            bm.faces.new((i0[s], i1[s], i1[s + 1], i0[s + 1]))
        # Cerrar el espesor de los bordes izquierdo y derecho de la abertura torácica
        if open0 or open1:
            bm.faces.new((o0[0], o1[0], i1[0], i0[0]))
            bm.faces.new((o0[segs], i0[segs], i1[segs], o1[segs]))

    # Cerrar tapa inferior (cintura) y anillo superior (hombros/cuello)
    base_o = outer_rings[0][0]
    base_c = bm.verts.new((ax, ay, z0))
    for s in range(segs):
        bm.faces.new((base_o[s + 1], base_o[s], base_c))

    top_o = outer_rings[-1][0]
    top_i = inner_rings[-1][0]
    for s in range(segs):
        bm.faces.new((top_o[s], top_o[s + 1], top_i[s + 1], top_i[s]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    torso_obj = finalize_mesh_object(
        "AnatomyLab_TorsoModel",
        bm,
        (0.0, 0.0, 0.0),
        mat_skin,
        smooth=True,
        collection=COLLECTION_EQUIP,
    )

    # Fondo interno oscuro anatómico de la cavidad torácica para dar profundidad
    back_panel = create_closed_loft(
        "AnatomyLab_ThoraxCavityBack",
        [
            (0.00, 0.0, 0.0, 0.135, 0.065),
            (0.14, 0.0, 0.0, 0.155, 0.072),
            (0.28, 0.0, 0.0, 0.165, 0.070),
            (0.38, 0.0, 0.0, 0.140, 0.058),
        ],
        mat=mat_inner,
        loc_xyz=(ax, ay - 0.035, z0 + 0.11),
        segs=18,
        subdiv=0,
        collection=COLLECTION_EQUIP,
    )
    return torso_obj, back_panel


def _build_anatomical_head_and_shoulders(ax: float, ay: float, z0: float, mat_skin, mat_trachea):
    """Construye muñones de hombros deltoideos, cuello anatómico y cabeza esculpida de maqueta médica."""
    # Muñones de hombros/brazos superiores (cortados limpios como busto anatómico clásico)
    for tag, sx in (("R", -1.0), ("L", 1.0)):
        create_closed_loft(
            f"AnatomyLab_Shoulder_{tag}",
            [
                (0.00, 0.0, 0.0, 0.056, 0.062),
                (0.05, 0.0, 0.0, 0.066, 0.072),
                (0.11, 0.0, 0.0, 0.062, 0.066),
                (0.15, 0.0, 0.0, 0.044, 0.048),
            ],
            mat=mat_skin,
            loc_xyz=(ax + sx * 0.225, ay - 0.008, z0 + 0.34),
            rot_xyz=(0.0, sx * math.radians(-16.0), 0.0),
            segs=16,
            subdiv=0,
            collection=COLLECTION_EQUIP,
        )

    # Cuello ergonómico esculpido
    create_closed_loft(
        "AnatomyLab_NeckModel",
        [
            (0.00, 0.0, 0.0, 0.076, 0.072),
            (0.04, 0.0, 0.0, 0.064, 0.064),
            (0.09, 0.0, 0.0, 0.062, 0.064),
            (0.13, 0.0, 0.0, 0.068, 0.070),
        ],
        mat=mat_skin,
        loc_xyz=(ax, ay - 0.008, z0 + 0.52),
        segs=18,
        subdiv=0,
        collection=COLLECTION_EQUIP,
    )

    # Cabeza anatómica esculpida (cráneo, mentón, puente nasal y bóveda craneal)
    create_closed_loft(
        "AnatomyLab_HeadModel",
        [
            (0.00, 0.0, 0.024, 0.042, 0.048),   # Mentón
            (0.04, 0.0, 0.016, 0.072, 0.086),   # Mandíbula
            (0.09, 0.0, 0.010, 0.084, 0.104),   # Pómulos / maxilar
            (0.14, 0.0, 0.000, 0.088, 0.112),   # Frente / sienes
            (0.19, 0.0, -0.008, 0.084, 0.108),  # Parietales
            (0.23, 0.0, -0.012, 0.062, 0.082),  # Coronilla
            (0.25, 0.0, -0.010, 0.024, 0.032),  # Vértice craneal
        ],
        mat=mat_skin,
        loc_xyz=(ax, ay + 0.004, z0 + 0.635),
        segs=20,
        subdiv=0,
        collection=COLLECTION_EQUIP,
    )

    # Perfil nasal sutil mirando hacia +Y
    create_bezier_tube(
        "AnatomyLab_NoseBridge",
        [
            (ax, ay + 0.106, z0 + 0.770),
            (ax, ay + 0.122, z0 + 0.742),
            (ax, ay + 0.114, z0 + 0.728),
        ],
        bevel_radius=0.011,
        mat=mat_skin,
        resolution=4,
        bevel_res=3,
        collection=COLLECTION_EQUIP,
    )

    # Clavículas marcadas en la parte superior de la ventana torácica
    for tag, sx in (("R", -1.0), ("L", 1.0)):
        create_bezier_tube(
            f"AnatomyLab_Clavicle_{tag}",
            [
                (ax + sx * 0.025, ay + 0.082, z0 + 0.495),
                (ax + sx * 0.115, ay + 0.088, z0 + 0.502),
                (ax + sx * 0.205, ay + 0.042, z0 + 0.490),
            ],
            bevel_radius=0.011,
            mat=mat_trachea,
            resolution=5,
            bevel_res=3,
            collection=COLLECTION_EQUIP,
        )


def _build_ribcage_and_organs(ax: float, ay: float, z0: float, mats_anat: dict):
    """
    Construye el contenido interno visible del busto:
    - 5 pares de costillas recortadas rodeando el tórax abierto
    - Tráquea con bifurcación bronquial
    - Pulmón Derecho (3 lóbulos) y Pulmón Izquierdo (2 lóbulos con escotadura cardíaca)
    - Corazón anatómico inclinado con cayado aórtico, tronco pulmonar, VCS y coronaria ADA
    - Cúpula diafragmática muscular en la base del tórax
    """
    # 1. Arcos costales laterales recortados (marco óseo marfil del tórax abierto)
    for r_idx in range(5):
        rz = z0 + 0.18 + r_idx * 0.056
        rx_out = 0.192 + math.sin((r_idx / 4.0) * math.pi) * 0.022
        for tag, sx in (("R", -1.0), ("L", 1.0)):
            pts = [
                (ax + sx * (rx_out * 0.72), ay - 0.075, rz + 0.012),
                (ax + sx * rx_out, ay - 0.005, rz),
                (ax + sx * (rx_out * 0.88), ay + 0.082, rz - 0.012),
                (ax + sx * (rx_out * 0.66), ay + 0.108, rz - 0.015),
            ]
            create_bezier_tube(
                f"AnatomyLab_Rib_{tag}_{r_idx}",
                pts,
                bevel_radius=0.0075,
                mat=mats_anat["bone"],
                resolution=5,
                bevel_res=3,
                collection=COLLECTION_EQUIP,
            )

    # 2. Tráquea central + bronquios principales
    create_bezier_tube(
        "AnatomyLab_Trachea",
        [
            (ax, ay + 0.025, z0 + 0.575),
            (ax, ay + 0.022, z0 + 0.485),
            (ax, ay + 0.018, z0 + 0.415),
        ],
        bevel_radius=0.018,
        mat=mats_anat["trachea"],
        resolution=4,
        bevel_res=4,
        collection=COLLECTION_EQUIP,
    )
    for tag, sx in (("R", -1.0), ("L", 1.0)):
        create_bezier_tube(
            f"AnatomyLab_Bronchus_{tag}",
            [
                (ax, ay + 0.018, z0 + 0.415),
                (ax + sx * 0.055, ay + 0.014, z0 + 0.375),
                (ax + sx * 0.095, ay + 0.012, z0 + 0.345),
            ],
            bevel_radius=0.013,
            mat=mats_anat["trachea"],
            resolution=4,
            bevel_res=3,
            collection=COLLECTION_EQUIP,
        )

    # 3. Pulmones anatómicos izquierdo y derecho en rosa PBR orgánico (abiertos en el mediastino)
    # Pulmón Derecho (lado -X desde vista frontal +Y)
    create_closed_loft(
        "AnatomyLab_LungRight",
        [
            (0.00, 0.0, 0.0, 0.068, 0.072),
            (0.06, 0.0, 0.0, 0.074, 0.078),
            (0.14, 0.0, 0.0, 0.070, 0.075),
            (0.22, 0.008, 0.0, 0.056, 0.062),
            (0.28, 0.014, 0.0, 0.032, 0.036),
        ],
        mat=mats_anat["lung"],
        loc_xyz=(ax - 0.102, ay + 0.018, z0 + 0.185),
        segs=18,
        subdiv=0,
        collection=COLLECTION_EQUIP,
    )
    # Pulmón Izquierdo (lado +X, desplazado levemente lateral para dejar espacio al corazón)
    create_closed_loft(
        "AnatomyLab_LungLeft",
        [
            (0.00, 0.0, 0.0, 0.060, 0.068),
            (0.06, 0.0, 0.0, 0.064, 0.072),
            (0.14, 0.0, 0.0, 0.062, 0.070),
            (0.22, -0.008, 0.0, 0.052, 0.058),
            (0.28, -0.014, 0.0, 0.030, 0.034),
        ],
        mat=mats_anat["lung"],
        loc_xyz=(ax + 0.112, ay + 0.016, z0 + 0.190),
        segs=18,
        subdiv=0,
        collection=COLLECTION_EQUIP,
    )

    # 4. Corazón Humano Esculpido en el Mediastino Anterior-Izquierdo (+X, +Y)
    hx = ax + 0.028
    hy = ay + 0.058
    hz = z0 + 0.245
    create_closed_loft(
        "AnatomyLab_HeartVentricles",
        [
            (0.00, 0.0, 0.0, 0.016, 0.014),   # Ápex cardíaco
            (0.04, 0.0, 0.0, 0.042, 0.038),
            (0.09, 0.0, 0.0, 0.058, 0.050),   # Cuerpo biventricular
            (0.13, 0.0, 0.0, 0.052, 0.046),   # Base cardíaca
            (0.15, 0.0, 0.0, 0.036, 0.032),
        ],
        mat=mats_anat["heart"],
        loc_xyz=(hx + 0.014, hy, hz - 0.025),
        rot_xyz=(math.radians(10.0), math.radians(-26.0), 0.0),
        segs=18,
        subdiv=0,
        collection=COLLECTION_EQUIP,
    )
    # Cayado Aórtico rojo arterial emergiendo superiormente
    create_bezier_tube(
        "AnatomyLab_HeartAorta",
        [
            (hx - 0.008, hy - 0.004, hz + 0.085),
            (hx - 0.004, hy + 0.004, hz + 0.145),
            (hx + 0.026, hy - 0.012, hz + 0.158),
            (hx + 0.032, hy - 0.038, hz + 0.110),
        ],
        bevel_radius=0.0155,
        mat=mats_anat["aorta"],
        resolution=6,
        bevel_res=4,
        collection=COLLECTION_EQUIP,
    )
    # Tronco Pulmonar azul venoso cruzando anterior a la aorta
    create_bezier_tube(
        "AnatomyLab_HeartPulmonary",
        [
            (hx + 0.006, hy + 0.018, hz + 0.075),
            (hx + 0.020, hy + 0.016, hz + 0.118),
            (hx + 0.056, hy - 0.004, hz + 0.122),
        ],
        bevel_radius=0.013,
        mat=mats_anat["vein"],
        resolution=5,
        bevel_res=4,
        collection=COLLECTION_EQUIP,
    )
    # Vena Cava Superior azul a la derecha del cayado aórtico
    create_bezier_tube(
        "AnatomyLab_HeartVenaCava",
        [
            (hx - 0.042, hy - 0.004, hz + 0.075),
            (hx - 0.044, hy - 0.004, hz + 0.152),
        ],
        bevel_radius=0.0125,
        mat=mats_anat["vein"],
        resolution=4,
        bevel_res=4,
        collection=COLLECTION_EQUIP,
    )
    # Arteria Coronaria Descendente Anterior (ADA) visible sobre la cara anterior del corazón
    create_bezier_tube(
        "AnatomyLab_HeartCoronaryLAD",
        [
            (hx - 0.004, hy + 0.042, hz + 0.082),
            (hx + 0.008, hy + 0.052, hz + 0.044),
            (hx + 0.016, hy + 0.044, hz + 0.006),
        ],
        bevel_radius=0.0038,
        mat=mats_anat["aorta"],
        resolution=5,
        bevel_res=3,
        collection=COLLECTION_EQUIP,
    )

    # 5. Cúpula Diafragmática Muscular debajo de los pulmones y corazón
    create_closed_loft(
        "AnatomyLab_Diaphragm",
        [
            (0.00, 0.0, 0.0, 0.172, 0.098),
            (0.03, 0.0, 0.0, 0.158, 0.088),
            (0.06, 0.0, 0.0, 0.095, 0.052),
        ],
        mat=mats_anat["diaphragm"],
        loc_xyz=(ax, ay + 0.010, z0 + 0.135),
        segs=20,
        subdiv=0,
        collection=COLLECTION_EQUIP,
    )


def build_anatomy_station(ax: float, ay: float, mats: dict):
    """
    Construye la Estación Interactiva de Anatomía Humana 3D dentro del pabellón hospitalario:
    - Pedestal clínico ergonómico con acento LED cyan y base giratoria metálica.
    - Busto anatómico médico esculpido en bmesh con tórax abierto, costillas, pulmones,
      tráquea, diafragma y corazón con grandes vasos y coronaria ADA.
    - Rótulo 3D 'ANATOMIA 3D' perfectamente horizontal y legible mirando al pasillo (+Y).
    - Consola táctil lateral inclinada con pantalla multiparamétrica.
    Coordenadas en Blender Z-Up (ax=-10.4, ay=-4.8 -> Three.js X=-10.4, Z=+4.8).
    """
    mats_anat = {
        "skin_model": make_material(
            "Mat_Anatomy_MedicalResin",
            (0.86, 0.79, 0.73),
            roughness=0.46,
            coat_weight=0.14,
        ),
        "cavity_inner": make_material(
            "Mat_Anatomy_CavityInner",
            (0.28, 0.14, 0.15),
            roughness=0.58,
        ),
        "bone": make_material(
            "Mat_Anatomy_BoneIvory",
            (0.92, 0.89, 0.82),
            roughness=0.34,
            coat_weight=0.18,
        ),
        "trachea": make_material(
            "Mat_Anatomy_Trachea",
            (0.84, 0.73, 0.67),
            roughness=0.36,
            coat_weight=0.22,
        ),
        "lung": make_material(
            "Mat_Anatomy_LungPBR",
            (0.76, 0.45, 0.47),
            roughness=0.32,
            coat_weight=0.38,
        ),
        "heart": make_material(
            "Mat_Anatomy_HeartPBR",
            (0.64, 0.11, 0.13),
            roughness=0.24,
            coat_weight=0.55,
            emission=(0.75, 0.10, 0.12),
            emission_strength=0.18,
        ),
        "aorta": make_material(
            "Mat_Anatomy_AortaRed",
            (0.82, 0.14, 0.14),
            roughness=0.22,
            coat_weight=0.52,
        ),
        "vein": make_material(
            "Mat_Anatomy_VeinBlue",
            (0.20, 0.30, 0.58),
            roughness=0.26,
            coat_weight=0.45,
        ),
        "diaphragm": make_material(
            "Mat_Anatomy_Diaphragm",
            (0.54, 0.19, 0.21),
            roughness=0.42,
            coat_weight=0.20,
        ),
        "backplate": make_material(
            "Mat_Anatomy_BackPanelGlass",
            (0.82, 0.89, 0.95),
            roughness=0.22,
            alpha=0.55,
            coat_weight=0.35,
        ),
        "cyan_led": make_material(
            "Mat_Anatomy_CyanLED",
            (0.04, 0.72, 0.88),
            roughness=0.2,
            emission=(0.06, 0.76, 0.94),
            emission_strength=2.4,
        ),
    }

    # 1. Pedestal clínico base (altura 0.92 m)
    add_beveled_box("AnatomyLab_BasePlinth", (ax, ay, 0.055), (1.42, 0.98, 0.11), mats["steel"], bevel_width=0.012, collection=COLLECTION_EQUIP)
    add_beveled_box("AnatomyLab_Cabinet", (ax, ay, 0.48), (1.30, 0.86, 0.75), mats["white_plastic"], bevel_width=0.018, collection=COLLECTION_EQUIP)
    add_beveled_box("AnatomyLab_FrontRecess", (ax, ay + 0.435, 0.46), (1.06, 0.016, 0.56), mats["teal_plastic"], bevel_width=0.006, collection=COLLECTION_EQUIP)
    add_beveled_box("AnatomyLab_CounterTop", (ax, ay, 0.89), (1.40, 0.96, 0.06), mats["steel"], bevel_width=0.012, collection=COLLECTION_EQUIP)
    add_beveled_box("AnatomyLab_DownlightStrip", (ax, ay + 0.465, 0.845), (1.26, 0.022, 0.022), mats_anat["cyan_led"], bevel_width=0.004, collection=COLLECTION_EQUIP)

    # 2. Soporte giratorio graduado para la maqueta anatómica (Z = 0.92 a 1.07 m)
    add_cylinder_clean("AnatomyLab_StandBase", (ax, ay, 0.945), 0.25, 0.045, mats["dark_metal"], vertices=28, collection=COLLECTION_EQUIP)
    add_cylinder_clean("AnatomyLab_StandRing", (ax, ay, 0.972), 0.21, 0.014, mats["steel"], vertices=28, collection=COLLECTION_EQUIP)
    add_cylinder_clean("AnatomyLab_StandPost", (ax, ay, 1.03), 0.036, 0.12, mats["steel"], vertices=18, collection=COLLECTION_EQUIP)

    # 3. Busto Anatómico Humano Esculpido con Tórax Abierto + Órganos Cardiopulmonares (Z = 1.07 a 1.96 m)
    bust_z0 = 1.07
    _build_open_chest_torso_shell(ax, ay, bust_z0, mats_anat["skin_model"], mats_anat["cavity_inner"])
    _build_anatomical_head_and_shoulders(ax, ay, bust_z0, mats_anat["skin_model"], mats_anat["trachea"])
    _build_ribcage_and_organs(ax, ay, bust_z0, mats_anat)

    # 4. Panel expositivo posterior elegante con cabecera y rótulo 3D HORIZONTAL 'ANATOMIA 3D'
    add_beveled_box("AnatomyLab_CaseGlassBack", (ax, ay - 0.36, 1.54), (1.18, 0.025, 1.18), mats_anat["backplate"], bevel_width=0.0, collection=COLLECTION_EQUIP)
    add_beveled_box("AnatomyLab_CasePostL", (ax - 0.60, ay - 0.36, 1.54), (0.045, 0.045, 1.20), mats["steel"], bevel_width=0.006, collection=COLLECTION_EQUIP)
    add_beveled_box("AnatomyLab_CasePostR", (ax + 0.60, ay - 0.36, 1.54), (0.045, 0.045, 1.20), mats["steel"], bevel_width=0.006, collection=COLLECTION_EQUIP)
    add_beveled_box("AnatomyLab_CaseHeader", (ax, ay - 0.32, 2.16), (1.28, 0.14, 0.15), mats["teal_plastic"], bevel_width=0.014, collection=COLLECTION_EQUIP)

    # add_3d_text genera el texto vertical orientado hacia -X; rotar -90° en Z lo orienta horizontal mirando a +Y
    txt_obj = add_3d_text(
        "AnatomyLab_3DText",
        "ANATOMIA 3D",
        (ax, ay - 0.242, 2.16),
        size=0.095,
        extrude=0.010,
        mat=mats["white_plastic"],
        collection=COLLECTION_SIGNAGE,
    )
    txt_obj.rotation_euler = (0.0, 0.0, -math.pi / 2.0)

    # 5. Consola táctil lateral con monitor de signos cardiopulmonares
    add_beveled_box("AnatomyLab_MonitorArm", (ax - 0.56, ay + 0.14, 1.10), (0.045, 0.045, 0.38), mats["dark_metal"], bevel_width=0.006, collection=COLLECTION_EQUIP)
    mon_body = add_beveled_box(
        "AnatomyLab_MonitorBody",
        (ax - 0.56, ay + 0.19, 1.29),
        (0.38, 0.036, 0.25),
        mats["dark_metal"],
        bevel_width=0.008,
        rot_xyz=(-0.16, 0.0, 0.22),
        collection=COLLECTION_EQUIP,
    )
    mon_screen = add_beveled_box(
        "AnatomyLab_ScreenPlane",
        (ax - 0.555, ay + 0.212, 1.29),
        (0.34, 0.008, 0.21),
        mats["ecg_screen"],
        bevel_width=0.0,
        rot_xyz=(-0.16, 0.0, 0.22),
        collection=COLLECTION_EQUIP,
    )
    return mon_body, mon_screen
