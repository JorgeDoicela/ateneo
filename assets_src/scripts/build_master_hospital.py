"""
Ateneo+ Master 3D Hospital Builder (Blender 5.2 Z-Up Canonical Architecture)
Construye el Complejo Hospitalario Universitario completo sin parches:
1. Pabellón de Urgencias y Choque (X = -12.0 a +12.0, Y = -9.0 a +9.0, Z = 3.8m):
   - 6 Cubículos clínicos completos con camas articuladas en posición semi-Fowler (32° de inclinación),
     pacientes anatómicos en reposo clínico (Cama 6 con adaptación pediátrica),
     mesas puente sobrecama, portasueros con bomba de infusión volumétrica digital y cámara de goteo,
     consolas murales Headwall con caudalímetros transparentes de O2 y frasco de vacío graduado,
     monitores multiparamétricos UCI de 1024px con trazados clínicos nítidos,
     lámparas cialíticas de choque en boxes de emergencia 1 y 2,
     carros de paro ACLS con desfibrilador, paletas y manómetro de oxígeno.
   - Central de enfermería ergonómica con sillas giratorias, estaciones de monitoreo y señalética de cubículos.
   - Techo modular acústico con rejillas difusoras HVAC y plafones LED continuos.
2. Fachada Arquitectónica Exterior y Explanada Urbana (X = -46.0 a -12.0):
   - Portal de admisión de Urgencias con puertas automáticas abiertas conectando exterior e interior.
   - Marquesina estructural (Porte-Cochère) con columnas compuestas y tipografía extruida "URGENCIAS 24H".
   - Ambulancia de Soporte Vital Avanzado (SVA) con capó aerodinámico, parabrisas inclinado, retrovisores y estrobos LED.
   - Calzada asfáltica con paso de cebra peatonal, acera continua a nivel cero, parterres ajardinados y tótem institucional.
"""

import os
import sys
import math
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from hospital_builder import (
    ensure_canonical_collections,
    organize_scene_collections,
    srgb_to_linear,
    srgb_tuple,
    make_material,
    make_textured_material,
    build_hospital_materials,
    scale_object_uvs,
    add_3d_text,
    add_screen_plane,
    add_box,
    add_cylinder,
    add_sphere,
    add_tube_curve,
    create_pleated_curtain,
    build_organic_patient,
    build_semifowler_bed,
    build_bay_clinical_equipment,
    build_crash_cart,
    build_nursing_station,
    build_ward_curtains_and_hvac,
    build_emergency_ambulance,
    build_hospital_exterior_and_plaza,
    build_anatomy_station,
)


# ===========================================================================
# 1. GENERACIÓN DE TEXTURAS PBR EN ALTA DEFINICIÓN
# ===========================================================================


def save_blender_image(name, width, height, rgba_array, filepath):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    img = bpy.data.images.new(name=name, width=width, height=height, alpha=True, float_buffer=False)
    flat = np.clip(rgba_array, 0.0, 1.0).astype(np.float32).flatten()
    img.pixels.foreach_set(flat)
    img.filepath_raw = str(filepath)
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    return filepath


def draw_antialiased_line(img, x0, y0, x1, y1, color_rgb, thickness=2.0):
    dx = x1 - x0
    dy = y1 - y0
    length = math.hypot(dx, dy)
    if length < 1e-4:
        return
    ux = dx / length
    uy = dy / length
    steps = int(max(1, length * 1.5))
    h, w = img.shape[:2]
    rad = int(math.ceil(thickness * 0.75))
    for s in range(steps + 1):
        cx = x0 + ux * (s / float(steps)) * length
        cy = y0 + uy * (s / float(steps)) * length
        ix, iy = int(round(cx)), int(round(cy))
        for j in range(-rad, rad + 1):
            for i in range(-rad, rad + 1):
                px = ix + i
                py = iy + j
                if 0 <= px < w and 0 <= py < h:
                    dist = math.hypot(px - cx, py - cy)
                    if dist <= thickness * 0.6:
                        alpha = min(1.0, max(0.0, 1.0 - (dist - (thickness * 0.3)) / (thickness * 0.3)))
                        img[py, px, :3] = img[py, px, :3] * (1.0 - alpha) + color_rgb * alpha


def generate_digit_bitmap(val_str: str, font_h=28):
    """Generador bitmap compacto para dígitos clínicos nítidos en pantalla del monitor."""
    seg_map = {
        '0': [1, 1, 1, 0, 1, 1, 1],
        '1': [0, 0, 1, 0, 0, 1, 0],
        '2': [1, 0, 1, 1, 1, 0, 1],
        '3': [1, 0, 1, 1, 0, 1, 1],
        '4': [0, 1, 1, 1, 0, 1, 0],
        '5': [1, 1, 0, 1, 0, 1, 1],
        '6': [1, 1, 0, 1, 1, 1, 1],
        '7': [1, 0, 1, 0, 0, 1, 0],
        '8': [1, 1, 1, 1, 1, 1, 1],
        '9': [1, 1, 1, 1, 0, 1, 1],
        '/': [0, 0, 0, 0, 0, 0, 0],
        '-': [0, 0, 0, 1, 0, 0, 0],
        ' ': [0, 0, 0, 0, 0, 0, 0],
    }
    w_digit = int(font_h * 0.62)
    spacing = int(font_h * 0.18)
    total_w = len(val_str) * (w_digit + spacing)
    out = np.zeros((font_h, total_w), dtype=np.float32)

    t_bar = max(2, int(font_h * 0.14))
    for idx, ch in enumerate(val_str):
        ox = idx * (w_digit + spacing)
        if ch == '/':
            for r in range(font_h):
                c = int(ox + (r / float(font_h)) * w_digit)
                if 0 <= c < total_w:
                    out[r, max(0, c - 1):min(total_w, c + 2)] = 1.0
            continue
        segs = seg_map.get(ch, [0] * 7)
        # a: top
        if segs[0]:
            out[font_h - t_bar:font_h, ox:ox + w_digit] = 1.0
        # b: top-left
        if segs[1]:
            out[font_h // 2:font_h, ox:ox + t_bar] = 1.0
        # c: top-right
        if segs[2]:
            out[font_h // 2:font_h, ox + w_digit - t_bar:ox + w_digit] = 1.0
        # d: middle
        if segs[3]:
            out[font_h // 2 - t_bar // 2:font_h // 2 + t_bar // 2 + 1, ox:ox + w_digit] = 1.0
        # e: bot-left
        if segs[4]:
            out[:font_h // 2, ox:ox + t_bar] = 1.0
        # f: bot-right
        if segs[5]:
            out[:font_h // 2, ox + w_digit - t_bar:ox + w_digit] = 1.0
        # g: bottom
        if segs[6]:
            out[:t_bar, ox:ox + w_digit] = 1.0
    return out


def blit_text(img, text_str, ox, oy, color_rgb, font_h=26):
    bmp = generate_digit_bitmap(text_str, font_h=font_h)
    bh, bw = bmp.shape
    h, w = img.shape[:2]
    for r in range(bh):
        for c in range(bw):
            if bmp[r, c] > 0.05:
                px = ox + c
                py = oy + r
                if 0 <= px < w and 0 <= py < h:
                    img[py, px, :3] = color_rgb


def generate_all_textures(tex_dir: Path):
    os.makedirs(tex_dir, exist_ok=True)
    np.random.seed(101)

    # 1. Textura de Suelo Vinílico Hospitalario Interior con Juntas Soldadas Higiénicas (512x512)
    W, H = 512, 512
    tile_px = W // 4
    gx = np.arange(W) % tile_px
    gy = np.arange(H) % tile_px
    xx, yy = np.meshgrid(gx, gy)
    dist_edge = np.minimum(np.minimum(xx, tile_px - xx), np.minimum(yy, tile_px - yy))
    is_seam = dist_edge < 2

    noise = np.random.uniform(-0.012, 0.012, (H, W, 1)).astype(np.float32)
    specks = (np.random.rand(H, W, 1) > 0.97).astype(np.float32) * (-0.035)
    tile_col = np.array([0.90, 0.92, 0.94], dtype=np.float32) + noise + specks
    seam_col = np.array([0.76, 0.80, 0.84], dtype=np.float32)
    floor_rgb = np.where(is_seam[:, :, None], seam_col, tile_col)
    floor_rgba = np.dstack([floor_rgb, np.ones((H, W, 1), dtype=np.float32)])
    save_blender_image("Floor_Albedo", W, H, floor_rgba, tex_dir / "floor_basecolor.png")

    floor_rough_v = np.where(is_seam, 0.65, 0.18).astype(np.float32)
    floor_rough = np.dstack([floor_rough_v] * 3 + [np.ones((H, W), dtype=np.float32)])
    save_blender_image("Floor_Rough", W, H, floor_rough, tex_dir / "floor_roughness.png")

    # 2. Textura de Asfalto Exterior de Calzada (512x512)
    asp_noise = np.random.normal(0.0, 0.022, (H, W, 1)).astype(np.float32)
    asp_pebbles = (np.random.rand(H, W, 1) > 0.92).astype(np.float32) * 0.035
    asp_rgb = np.clip(np.array([0.22, 0.24, 0.27], dtype=np.float32) + asp_noise + asp_pebbles, 0.14, 0.36)
    asp_rgba = np.dstack([asp_rgb, np.ones((H, W, 1), dtype=np.float32)])
    save_blender_image("Asphalt_Albedo", W, H, asp_rgba, tex_dir / "asphalt_basecolor.png")

    # 3. Textura de Césped Natural para el Campus (512x512)
    u_grid = np.linspace(0, 6 * math.pi, W, dtype=np.float32)
    v_grid = np.linspace(0, 6 * math.pi, H, dtype=np.float32)
    uu, vv = np.meshgrid(u_grid, v_grid)
    lawn_wave = (np.sin(uu) * np.cos(vv) * 0.032 + np.sin(uu * 2.3 + vv * 1.7) * 0.018)[:, :, None]
    blade_grain = np.random.normal(0.0, 0.036, (H, W, 1)).astype(np.float32)
    lush_tips = (np.random.rand(H, W, 1) > 0.86).astype(np.float32) * np.array([0.04, 0.09, 0.02], dtype=np.float32)
    clover_shade = (np.random.rand(H, W, 1) > 0.90).astype(np.float32) * np.array([-0.03, -0.05, -0.02], dtype=np.float32)
    grass_base = np.array([0.22, 0.54, 0.20], dtype=np.float32)
    grass_rgb = np.clip(grass_base + lawn_wave + blade_grain + lush_tips + clover_shade, 0.10, 0.75)
    grass_rgba = np.dstack([grass_rgb, np.ones((H, W, 1), dtype=np.float32)])
    save_blender_image("Grass_Albedo", W, H, grass_rgba, tex_dir / "grass_basecolor.png")

    grass_rough_v = np.clip(0.82 + np.random.normal(0.0, 0.05, (H, W)).astype(np.float32), 0.68, 0.95)
    grass_rough = np.dstack([grass_rough_v] * 3 + [np.ones((H, W), dtype=np.float32)])
    save_blender_image("Grass_Rough", W, H, grass_rough, tex_dir / "grass_roughness.png")

    # 4. MONITOR MULTIPARAMÉTRICO UCI DE ALTA DEFINICIÓN (1024x1024)
    MW, MH = 1024, 1024
    mon = np.zeros((MH, MW, 3), dtype=np.float32)
    # Fondo azul noche oscuro con viñeteado técnico
    mon[:] = np.array([0.012, 0.028, 0.048], dtype=np.float32)

    # Retícula médica milimétrica precisa (microcuadrícula cada 16px, mayor cada 64px)
    g16 = ((np.arange(MW) % 16 == 0)[:, None] | (np.arange(MH) % 16 == 0)[None, :]).T
    g64 = ((np.arange(MW) % 64 == 0)[:, None] | (np.arange(MH) % 64 == 0)[None, :]).T
    mon[g16] = np.array([0.025, 0.055, 0.085], dtype=np.float32)
    mon[g64] = np.array([0.045, 0.100, 0.145], dtype=np.float32)

    # Barra superior de estado institucional Ateneo+ (Z=940 a 1020)
    mon[940:1016, 20:1004] = np.array([0.035, 0.075, 0.125], dtype=np.float32)
    # Cruz médica institucional en cabecera
    mon[964:992, 42:50] = np.array([0.00, 0.85, 1.00], dtype=np.float32)
    mon[974:982, 34:58] = np.array([0.00, 0.85, 1.00], dtype=np.float32)

    # Separadores de canales clínicos
    for y_line in [710, 480, 250]:
        mon[y_line:y_line + 2, 24:1000] = np.array([0.08, 0.16, 0.24], dtype=np.float32)

    # Canal 1: Electrocardiograma (ECG DII, Verde Esmeralda #00e676)
    # Generar trazado fisiológico real (Onda P, segmento PR, QRS calibrado a 1.2 mV, segmento ST y onda T asimétrica)
    t_ecg = np.linspace(0, 16 * math.pi, 680)
    wave_ecg = np.zeros_like(t_ecg)
    for cycle in range(5):
        c_center = 70 + cycle * 135
        for i, val in enumerate(t_ecg):
            dx = i - c_center
            if -35 < dx < -15:
                # Onda P
                wave_ecg[i] += math.sin((dx + 35) / 20.0 * math.pi) * 14.0
            elif -10 <= dx <= 10:
                # Complejo QRS
                if dx == -4:
                    wave_ecg[i] -= 18.0  # Onda Q
                elif -2 <= dx <= 2:
                    wave_ecg[i] += 115.0 - abs(dx) * 35.0  # Onda R aguda
                elif dx == 4:
                    wave_ecg[i] -= 32.0  # Onda S
            elif 18 < dx < 55:
                # Onda T
                wave_ecg[i] += math.sin((dx - 18) / 37.0 * math.pi) * 28.0

    ecg_y_base = 810
    green_rgb = np.array([0.00, 0.95, 0.42], dtype=np.float32)
    for ix in range(len(t_ecg) - 1):
        x0 = 40 + ix
        y0 = int(np.clip(ecg_y_base + wave_ecg[ix], 720, 930))
        x1 = 40 + ix + 1
        y1 = int(np.clip(ecg_y_base + wave_ecg[ix + 1], 720, 930))
        draw_antialiased_line(mon, x0, y0, x1, y1, green_rgb, thickness=2.8)

    # Dígitos de Frecuencia Cardíaca: "84" grande en verde
    blit_text(mon, "84", 750, 770, green_rgb, font_h=90)
    blit_text(mon, "50 - 120", 750, 735, green_rgb * 0.65, font_h=20)

    # Canal 2: Pletismografía / SpO2 (Cyan Brillante #00e5ff)
    # Onda de pulso con muesca dicrótica fisiológica
    t_pleth = np.linspace(0, 16 * math.pi, 680)
    wave_pleth = np.zeros_like(t_pleth)
    for cycle in range(5):
        c_center = 70 + cycle * 135
        for i in range(len(t_pleth)):
            dx = i - c_center
            if 0 <= dx < 110:
                u = dx / 110.0
                if u < 0.25:
                    wave_pleth[i] = math.sin(u / 0.25 * (math.pi / 2.0)) * 65.0
                elif u < 0.45:
                    wave_pleth[i] = 65.0 - (u - 0.25) / 0.20 * 22.0
                elif u < 0.58:
                    # Muesca dicrótica
                    wave_pleth[i] = 43.0 + math.sin((u - 0.45) / 0.13 * math.pi) * 9.0
                else:
                    wave_pleth[i] = max(0.0, 43.0 - (u - 0.58) / 0.42 * 43.0)

    pleth_y_base = 530
    cyan_rgb = np.array([0.00, 0.88, 1.00], dtype=np.float32)
    for ix in range(len(t_pleth) - 1):
        x0 = 40 + ix
        y0 = int(np.clip(pleth_y_base + wave_pleth[ix], 490, 700))
        x1 = 40 + ix + 1
        y1 = int(np.clip(pleth_y_base + wave_pleth[ix + 1], 490, 700))
        draw_antialiased_line(mon, x0, y0, x1, y1, cyan_rgb, thickness=2.8)

    # Dígitos de SpO2: "98" grande en cyan
    blit_text(mon, "98", 750, 540, cyan_rgb, font_h=90)
    blit_text(mon, "90 - 100", 750, 505, cyan_rgb * 0.65, font_h=20)

    # Canal 3: Presión Arterial No Invasiva (PANI) / Capnografía EtCO2 (Amarillo #ffd600 y Naranja)
    yellow_rgb = np.array([1.00, 0.84, 0.00], dtype=np.float32)
    t_resp = np.linspace(0, 16 * math.pi, 680)
    wave_resp = np.zeros_like(t_resp)
    for cycle in range(3):
        c_center = 100 + cycle * 220
        for i in range(len(t_resp)):
            dx = i - c_center
            if 0 <= dx < 170:
                wave_resp[i] = max(0.0, math.sin(dx / 170.0 * math.pi) ** 2) * 48.0

    resp_y_base = 310
    for ix in range(len(t_resp) - 1):
        x0 = 40 + ix
        y0 = int(np.clip(resp_y_base + wave_resp[ix], 260, 470))
        x1 = 40 + ix + 1
        y1 = int(np.clip(resp_y_base + wave_resp[ix + 1], 260, 470))
        draw_antialiased_line(mon, x0, y0, x1, y1, yellow_rgb, thickness=2.6)

    # Dígitos de Presión Arterial: "120/80" en amarillo
    blit_text(mon, "120/80", 640, 330, yellow_rgb, font_h=58)
    blit_text(mon, "(93)", 915, 330, yellow_rgb * 0.85, font_h=42)

    # Canal 4 Inferior: Frecuencia Respiratoria y Temperatura
    white_rgb = np.array([0.96, 0.98, 1.00], dtype=np.float32)
    blit_text(mon, "16", 180, 80, white_rgb, font_h=70)
    blit_text(mon, "36.8", 680, 80, np.array([0.98, 0.40, 0.85], dtype=np.float32), font_h=70)

    mon_rgba = np.dstack([mon, np.ones((MH, MW, 1), dtype=np.float32)])
    save_blender_image("ECG_Screen", MW, MH, mon_rgba, tex_dir / "ecg_screen.png")

    # 5. Textura de Techo Acústico Modular 60x60cm con Perfilería T-Bar (512x512)
    ctile = W // 4
    cgx = np.arange(W) % ctile
    cgy = np.arange(H) % ctile
    cxx, cyy = np.meshgrid(cgx, cgy)
    c_edge = np.minimum(np.minimum(cxx, ctile - cxx), np.minimum(cyy, ctile - cyy))
    is_tbar = c_edge < 3
    micro_pores = (np.random.rand(H, W, 1) > 0.88).astype(np.float32) * (-0.04)
    c_base = np.array([0.95, 0.96, 0.97], dtype=np.float32) + micro_pores
    c_bar = np.array([0.82, 0.85, 0.88], dtype=np.float32)
    ceil_rgb = np.where(is_tbar[:, :, None], c_bar, c_base)
    ceil_rgba = np.dstack([ceil_rgb, np.ones((H, W, 1), dtype=np.float32)])
    save_blender_image("Ceiling_Albedo", W, H, ceil_rgba, tex_dir / "ceiling_basecolor.png")

    # 6. Textura de Paneles Arquitectónicos Alucobond para Fachada (512x512)
    f_gx = np.arange(W) % (W // 2)
    f_gy = np.arange(H) % (H // 4)
    fxx, fyy = np.meshgrid(f_gx, f_gy)
    f_edge = np.minimum(np.minimum(fxx, (W // 2) - fxx), np.minimum(fyy, (H // 4) - fyy))
    is_fjoint = f_edge < 2
    f_grain = np.random.uniform(-0.008, 0.008, (H, W, 1)).astype(np.float32)
    f_panel = np.array([0.94, 0.96, 0.98], dtype=np.float32) + f_grain
    f_joint = np.array([0.74, 0.78, 0.83], dtype=np.float32)
    fac_rgb = np.where(is_fjoint[:, :, None], f_joint, f_panel)
    fac_rgba = np.dstack([fac_rgb, np.ones((H, W, 1), dtype=np.float32)])
    save_blender_image("Facade_Albedo", W, H, fac_rgba, tex_dir / "facade_basecolor.png")


# ===========================================================================
# 2. PRIMITIVAS, TEXTO 3D Y MATERIALES PBR -> DELEGADOS A hospital_builder/
# ===========================================================================


# ===========================================================================
# 3. CAMAS HOSPITALARIAS ARTICULADAS EN SEMI-FOWLER Y EQUIPAMIENTO UCI
# ===========================================================================

def build_complete_patient_bay(bay_id, bx, by, is_north_wall, mats):
    """
    Construye cubículo clínico completo de alta fidelidad:
    - Cama articulada en posición semi-Fowler real (cabecera elevada 32°).
    - Paciente en postura reclinada anatómica (Cama 6 con adaptación pediátrica).
    - Portasuero con bomba de infusión volumétrica digital y cámara de goteo.
    - Mesa puente sobrecama posicionada sobre la cama.
    - Consola Headwall con caudalímetros transparentes de O2 y frasco de succión.
    - Monitor multiparamétrico UCI en 1024px con trazados clínicos nítidos.
    - Lámparas cialíticas de techo en Box de Choque 1 y 2.
    """
    dir_sign = 1.0 if is_north_wall else -1.0
    is_pediatric = (bay_id == "Bed_06")
    is_shock_room = (bay_id in ("Bed_01", "Bed_02"))

    # 1-2. Cama Clínica UCI Articulada Semi-Fowler 32° (hospital_builder/beds.py)
    build_semifowler_bed(bay_id, bx, by, is_north_wall, mats)

    # 3. Paciente Anatómico Orgánico (hospital_builder/patients.py)
    bay_num = int(bay_id.split("_")[1])
    p_scale = 0.68 if is_pediatric else 1.0
    build_organic_patient(bay_id, bx, by, is_north_wall, mats)

    # 4-8. Equipamiento Clínico UCI Completo (hospital_builder/clinical_equipment.py)
    build_bay_clinical_equipment(bay_id, bay_num, bx, by, is_north_wall, is_shock_room, p_scale, mats)


# ===========================================================================
# 4. AMBULANCIA SVA -> DELEGADA A hospital_builder/ambulance.py
# ===========================================================================


# ===========================================================================
# 5. FACHADA HOSPITALARIA Y ENTORNO -> DELEGADA A hospital_builder/exterior.py
# ===========================================================================


# ===========================================================================
# 6. CONSTRUCCIÓN GENERAL DEL PABELLÓN CLÍNICO E INTEGRACIÓN
# ===========================================================================

def build_master_hospital(tex_dir: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ensure_canonical_collections()
    mats = build_hospital_materials(tex_dir)

    RX = 24.0
    RY = 18.0
    RZ = 3.8

    # 1. Suelo Interior con baldosas métricas
    add_box("Ward_Floor", (0, 0, -0.10), (RX, RY, 0.20), mats["floor"], bevel_width=0.0, uv_scale=(16.0, 12.0))
    add_box("Corridor_CenterStripe", (-0.5, 0, 0.003), (RX - 1.0, 2.2, 0.004), mats["corridor_stripe"], bevel_width=0.0)
    add_box("Corridor_BorderNorth", (-0.5, 1.15, 0.004), (RX - 1.0, 0.08, 0.004), mats["corridor_border"], bevel_width=0.0)
    add_box("Corridor_BorderSouth", (-0.5, -1.15, 0.004), (RX - 1.0, 0.08, 0.004), mats["corridor_border"], bevel_width=0.0)

    # 2. Techo Acústico Modular con Plafones LED y Difusores HVAC
    add_box("Ward_Ceiling", (0, 0, RZ + 0.10), (RX, RY, 0.20), mats["ceiling"], bevel_width=0.0, uv_scale=(10.0, 8.0))
    for lx in [-7.5, -2.5, 2.5, 7.5]:
        for ly in [-5.0, 0.0, 5.0]:
            add_box(f"Troffer_Frame_{lx}_{ly}", (lx, ly, RZ - 0.01), (1.6, 0.8, 0.03), mats["steel"], bevel_width=0.005)
            add_box(f"Troffer_LED_{lx}_{ly}", (lx, ly, RZ - 0.025), (1.48, 0.68, 0.02), mats["led_panel"], bevel_width=0.0)

    for bx_beam in [-3.5, 3.5]:
        add_box(f"Ceiling_Beam_{bx_beam}", (bx_beam, 0, RZ - 0.08), (0.28, RY, 0.16), mats["wall_upper"], bevel_width=0.01)

    # 3. Muros Perimetrales
    for side, y_pos, in_sign in [("North", RY / 2, -1.0), ("South", -RY / 2, 1.0)]:
        add_box(f"Baseboard_{side}", (0, y_pos + 0.13 * in_sign, 0.08), (RX, 0.04, 0.16), mats["baseboard"], bevel_width=0.005)
        add_box(f"Wall_Wainscot_{side}", (0, y_pos, 0.65), (RX, 0.24, 1.30), mats["wall_wainscot"], bevel_width=0.01)
        add_box(f"Wall_Upper_{side}", (0, y_pos, 2.55), (RX, 0.24, 2.50), mats["wall_upper"], bevel_width=0.01)
        add_box(f"BumperRail_{side}", (0, y_pos + 0.14 * in_sign, 0.92), (RX - 0.6, 0.04, 0.14), mats["steel"], bevel_width=0.01)

    x_east = RX / 2.0
    in_east = -1.0
    add_box("Baseboard_East", (x_east + 0.13 * in_east, 0, 0.08), (0.04, RY, 0.16), mats["baseboard"], bevel_width=0.005)
    add_box("Wall_Wainscot_East", (x_east, 0, 0.65), (0.24, RY, 1.30), mats["wall_wainscot"], bevel_width=0.01)
    add_box("Wall_Upper_East", (x_east, 0, 2.55), (0.24, RY, 2.50), mats["wall_upper"], bevel_width=0.01)
    add_box("BumperRail_East", (x_east + 0.14 * in_east, 0, 0.92), (0.04, RY - 0.6, 0.14), mats["steel"], bevel_width=0.01)

    door_east_x = x_east + 0.15 * in_east
    add_box("DoorFrame_East", (door_east_x, 0, 1.25), (0.08, 2.50, 2.50), mats["steel"], bevel_width=0.01)
    for d_idx, dy in enumerate([-0.58, 0.58]):
        add_box(f"DoorLeaf_East_{d_idx}", (door_east_x + 0.01 * in_east, dy, 1.22), (0.05, 1.12, 2.40), mats["teal_plastic"], bevel_width=0.01)
        add_box(f"DoorWindow_East_{d_idx}", (door_east_x + 0.035 * in_east, dy, 1.62), (0.02, 0.36, 0.55), mats["glass_window"], bevel_width=0.005)
        add_box(f"DoorPushBar_East_{d_idx}", (door_east_x + 0.05 * in_east, dy, 1.02), (0.04, 0.85, 0.04), mats["steel"], bevel_width=0.008)
    add_box("ExitSign_East", (door_east_x + 0.03 * in_east, 0, 2.68), (0.06, 0.85, 0.22), mats["exit_green"], bevel_width=0.005)

    for wy in [-5.2, 5.2]:
        add_box(f"WindowFrame_East_{wy}", (door_east_x, wy, 2.25), (0.08, 2.8, 1.45), mats["steel"], bevel_width=0.01)
        add_box(f"WindowGlass_East_{wy}", (door_east_x + 0.035 * in_east, wy, 2.25), (0.02, 2.65, 1.30), mats["glass_window"], bevel_width=0.0)

    # 4. Construcción de Fachada Exterior, Puertas Abiertas y Plaza
    build_hospital_exterior_and_plaza(RX, RY, RZ, mats)

    # 5. Construcción de las 6 Bahías Clínicas en Posición Semi-Fowler
    bays = [
        ("Bed_01", -7.0, 5.2, True),
        ("Bed_02", -7.0, -5.2, False),
        ("Bed_03", 0.0, 5.2, True),
        ("Bed_04", 0.0, -5.2, False),
        ("Bed_05", 7.0, 5.2, True),
        ("Bed_06", 7.0, -5.2, False),
    ]
    for bay_id, bx, by, is_north in bays:
        build_complete_patient_bay(bay_id, bx, by, is_north, mats)

    # 6. Cortinas Divisorias con Rieles Suspendidos y Difusores HVAC (hospital_builder/nursing_station.py)
    build_ward_curtains_and_hvac(RZ, mats)

    # 7. Estación de Control y Triaje de Enfermería + Sillas Ergonómicas (hospital_builder/nursing_station.py)
    build_nursing_station(st_x=9.8, st_y=0.0, x_east=x_east, mats=mats)

    # 8. Carros de Paro Cardiorrespiratorio (ACLS Crash Carts — hospital_builder/clinical_equipment.py)
    for cart_idx, (cx, cy) in enumerate([(-3.9, 7.8), (3.9, 7.8)]):
        build_crash_cart(cart_idx, cx, cy, mats)

    # 9. Estación Interactiva de Anatomía Humana 3D (zona Oeste-Sur despejada al ingresar al pabellón, sin cortinas)
    build_anatomy_station(ax=-10.4, ay=-4.8, mats=mats)

    col_counts = organize_scene_collections()
    print("Colecciones organizadas:", col_counts)


def export_all(blend_path: Path, glb_path: Path):
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"Archivo .blend guardado en: {blend_path}")

    os.makedirs(os.path.dirname(glb_path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format='GLB',
        use_selection=False,
        export_apply=True,
        export_yup=True
    )
    print(f"GLB final exportado exitosamente a: {glb_path}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent.parent
    tex_dir = root / "assets_src" / "textures"
    blend_out = root / "assets_src" / "blender" / "hospital_ward.blend"
    glb_out = root / "frontend" / "public" / "models" / "hospital_ward.glb"

    generate_all_textures(tex_dir)
    build_master_hospital(tex_dir)
    export_all(blend_out, glb_out)
