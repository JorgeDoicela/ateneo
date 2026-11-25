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
import math
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector


# ===========================================================================
# 1. UTILIDADES CROMÁTICAS Y GENERACIÓN DE TEXTURAS PBR EN ALTA DEFINICIÓN
# ===========================================================================

def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb_tuple(rgb):
    return (srgb_to_linear(rgb[0]), srgb_to_linear(rgb[1]), srgb_to_linear(rgb[2]), 1.0)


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
# 2. PRIMITIVAS, TEXTO 3D Y MATERIALES PBR ESTANDARIZADOS
# ===========================================================================

def make_material(name, srgb, metallic=0.0, roughness=0.4, emission=None, emission_strength=0.0, alpha=1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = srgb_tuple(srgb)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if alpha < 1.0:
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = alpha
            if hasattr(mat, "blend_method"):
                mat.blend_method = 'BLEND'
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = 'BLENDED'
        if emission is not None and emission_strength > 0:
            esock = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
            if esock in bsdf.inputs:
                bsdf.inputs[esock].default_value = srgb_tuple(emission)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_textured_material(name, albedo_path, rough_path=None, emissive=False, emission_strength=2.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")

    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(albedo_path))
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if emissive:
        esock = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
        if esock in bsdf.inputs:
            links.new(tex.outputs["Color"], bsdf.inputs[esock])
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength

    if rough_path and os.path.exists(rough_path):
        rtex = nodes.new("ShaderNodeTexImage")
        rtex.image = bpy.data.images.load(str(rough_path))
        rtex.image.colorspace_settings.name = 'Non-Color'
        links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.25

    return mat


def scale_object_uvs(obj, su, sv):
    mesh = obj.data
    if not mesh.uv_layers:
        return
    uv_layer = mesh.uv_layers.active.data
    for loop in uv_layer:
        loop.uv[0] *= su
        loop.uv[1] *= sv


def add_3d_text(name, text_str, loc_xyz, size, extrude, mat):
    font_curve = bpy.data.curves.new(type="FONT", name=f"{name}_Curve")
    font_curve.body = text_str
    font_curve.size = size
    font_curve.extrude = extrude
    font_curve.bevel_depth = 0.003
    font_curve.align_x = 'CENTER'
    font_curve.align_y = 'CENTER'

    text_obj = bpy.data.objects.new(name=name, object_data=font_curve)
    bpy.context.collection.objects.link(text_obj)

    bpy.ops.object.select_all(action='DESELECT')
    text_obj.select_set(True)
    bpy.context.view_layer.objects.active = text_obj

    bpy.ops.object.convert(target='MESH')
    mesh_obj = bpy.context.active_object
    mesh_obj.name = name

    mesh_obj.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    mesh_obj.rotation_euler = (0.0, 0.0, -math.pi / 2.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    mesh_obj.location = loc_xyz
    if mat:
        mesh_obj.data.materials.append(mat)
    return mesh_obj


def add_screen_plane(name, loc_xyz, width, height, mat, rot_z=0.0):
    mesh = bpy.data.meshes.new(name=name)
    obj = bpy.data.objects.new(name=name, object_data=mesh)
    bpy.context.collection.objects.link(obj)

    hw = width / 2.0
    hh = height / 2.0
    verts = [(-hw, 0.0, -hh), (hw, 0.0, -hh), (hw, 0.0, hh), (-hw, 0.0, hh)]
    faces = [(0, 1, 2, 3)]
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    uv_layer = mesh.uv_layers.new(name="UVMap")
    mesh.uv_layers.active = uv_layer
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for i, loop in enumerate(uv_layer.data):
        loop.uv = uvs[i]

    obj.location = loc_xyz
    obj.rotation_euler = (0.0, 0.0, rot_z)
    if mat:
        obj.data.materials.append(mat)
    return obj


def add_box(name, loc_xyz, dim_xyz, mat, bevel_width=0.01, rot_z=0.0, rot_x=0.0, uv_scale=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc_xyz, rotation=(rot_x, 0.0, rot_z))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (dim_xyz[0], dim_xyz[1], dim_xyz[2])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    if mat:
        obj.data.materials.append(mat)

    if bevel_width > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_width
        bev.segments = 2
        bev.limit_method = 'ANGLE'

    if uv_scale:
        scale_object_uvs(obj, uv_scale[0], uv_scale[1])

    return obj


def add_cylinder(name, loc_xyz, radius, length, mat, rot_xyz=(0.0, 0.0, 0.0), vertices=16):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=length,
        location=loc_xyz,
        rotation=rot_xyz
    )
    obj = bpy.context.active_object
    obj.name = name
    if mat:
        obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return obj


def add_sphere(name, loc_xyz, radius, scale_xyz, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, radius=radius, location=loc_xyz)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale_xyz
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if mat:
        obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return obj


def add_tube_curve(name, points, radius, mat):
    """Genera un tubo continuo (línea IV, cable o conducto) siguiendo una polilínea suave."""
    curve_data = bpy.data.curves.new(name=f"{name}_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.resolution_u = 8
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new('NURBS')
    spline.points.add(len(points) - 1)
    for idx, pt in enumerate(points):
        spline.points[idx].co = (pt[0], pt[1], pt[2], 1.0)
    spline.use_endpoint_u = True

    obj = bpy.data.objects.new(name=name, object_data=curve_data)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')
    mesh_obj = bpy.context.active_object
    mesh_obj.name = name
    if mat:
        mesh_obj.data.materials.append(mat)
    return mesh_obj


def create_pleated_curtain(name, x_pos, y_start, y_end, z_bottom, z_top, mat):
    mesh = bpy.data.meshes.new(name=name)
    obj = bpy.data.objects.new(name=name, object_data=mesh)
    bpy.context.collection.objects.link(obj)

    steps_y = 36
    steps_z = 6
    ys = np.linspace(y_start, y_end, steps_y)
    zs = np.linspace(z_bottom, z_top, steps_z)

    verts = []
    for z in zs:
        for i, y in enumerate(ys):
            wx = x_pos + math.sin(i * 1.35) * 0.065
            verts.append((wx, float(y), float(z)))

    faces = []
    for j in range(steps_z - 1):
        for i in range(steps_y - 1):
            p1 = j * steps_y + i
            p2 = p1 + 1
            p3 = (j + 1) * steps_y + (i + 1)
            p4 = (j + 1) * steps_y + i
            faces.append((p1, p2, p3, p4))

    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for p in mesh.polygons:
        p.use_smooth = True
    if mat:
        obj.data.materials.append(mat)
    return obj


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

    # 1. Chasis Inferior, Actuadores y Ruedas Dobles con Frenos de Pedal
    add_box(f"{bay_id}_ChassisBase", (bx, by, 0.20), (0.94, 2.05, 0.08), mats["steel"], bevel_width=0.015)
    # 2 Columnas elevadoras telescópicas
    add_box(f"{bay_id}_ActuatorCol1", (bx, by - 0.55 * dir_sign, 0.34), (0.16, 0.16, 0.26), mats["steel"], bevel_width=0.01)
    add_box(f"{bay_id}_ActuatorCol2", (bx, by + 0.55 * dir_sign, 0.34), (0.16, 0.16, 0.26), mats["steel"], bevel_width=0.01)

    # 4 Ruedas dobles con horquilla y pedal de freno rojo/verde
    for wx_off in [-0.42, 0.42]:
        for wy_off in [-0.88, 0.88]:
            add_cylinder(
                f"{bay_id}_Wheel_{wx_off}_{wy_off}",
                (bx + wx_off, by + wy_off, 0.08),
                0.08, 0.06, mats["rubber"],
                rot_xyz=(0.0, math.pi / 2, 0.0),
                vertices=20
            )
            add_cylinder(
                f"{bay_id}_Fork_{wx_off}_{wy_off}",
                (bx + wx_off, by + wy_off, 0.15),
                0.026, 0.10, mats["steel"]
            )
            # Pedal de freno
            add_box(
                f"{bay_id}_BrakePedal_{wx_off}_{wy_off}",
                (bx + wx_off + (0.04 if wx_off > 0 else -0.04), by + wy_off, 0.12),
                (0.04, 0.08, 0.02),
                mats["crash_red"] if abs(wy_off) > 0.5 else mats["teal_plastic"],
                bevel_width=0.003
            )

    # 2. Bastidor Articulado y Colchón en Posición Semi-Fowler (32° de inclinación)
    fowler_rad = math.radians(32.0 * dir_sign)
    cos_f = math.cos(math.radians(32.0))
    sin_f = math.sin(math.radians(32.0))

    # Sección Pélvica / Central Fija (Y en [-0.25, 0.25] relativo)
    add_box(f"{bay_id}_DeckPelvis", (bx, by, 0.46), (1.02, 0.50, 0.06), mats["white_plastic"], bevel_width=0.01)
    add_box(f"{bay_id}_MattressPelvis", (bx, by, 0.54), (0.96, 0.48, 0.14), mats["mattress"], bevel_width=0.02)

    # Sección Cabecero Articulada (Respaldo inclinado hacia la pared)
    back_len = 0.85
    back_center_dist = 0.25 + (back_len * 0.5 * cos_f)
    back_center_y = by + back_center_dist * dir_sign
    back_center_z = 0.46 + (back_len * 0.5 * sin_f)

    add_box(
        f"{bay_id}_DeckBackrest",
        (bx, back_center_y, back_center_z),
        (1.02, back_len, 0.06),
        mats["white_plastic"],
        bevel_width=0.015,
        rot_x=fowler_rad
    )
    add_box(
        f"{bay_id}_MattressBackrest",
        (bx, back_center_y, back_center_z + 0.08 * cos_f),
        (0.96, back_len - 0.02, 0.14),
        mats["mattress"],
        bevel_width=0.025,
        rot_x=fowler_rad
    )

    # Almohada viscoelástica apoyada en el respaldo inclinado
    pillow_dist = 0.25 + (0.70 * cos_f)
    pillow_y = by + pillow_dist * dir_sign
    pillow_z = 0.54 + (0.70 * sin_f)
    add_box(
        f"{bay_id}_Pillow",
        (bx, pillow_y, pillow_z),
        (0.66, 0.38, 0.10),
        mats["sheet"],
        bevel_width=0.035,
        rot_x=fowler_rad
    )

    # Sección Inferior (Muslos y Pies) con ligera flexión poplítea (8° para soporte circulatorio)
    foot_len = 0.90
    foot_y = by - 0.65 * dir_sign
    add_box(f"{bay_id}_DeckFoot", (bx, foot_y, 0.46), (1.02, foot_len, 0.06), mats["white_plastic"], bevel_width=0.015)
    add_box(f"{bay_id}_MattressFoot", (bx, foot_y, 0.54), (0.96, foot_len - 0.02, 0.14), mats["mattress"], bevel_width=0.02)
    add_box(f"{bay_id}_BlanketFoot", (bx, by - 0.40 * dir_sign, 0.64), (0.98, 1.05, 0.08), mats["blanket"], bevel_width=0.02)

    # Cabecero y Piecero Ergonómicos con Asideros y Porta-Historias Clínicas
    hb_y = by + 1.15 * dir_sign
    fb_y = by - 1.15 * dir_sign
    add_box(f"{bay_id}_Headboard", (bx, hb_y, 0.82), (1.05, 0.07, 0.55), mats["white_plastic"], bevel_width=0.025)
    add_box(f"{bay_id}_HeadboardAccent", (bx, hb_y - 0.01 * dir_sign, 0.88), (0.82, 0.075, 0.24), mats["teal_plastic"], bevel_width=0.01)

    add_box(f"{bay_id}_Footboard", (bx, fb_y, 0.72), (1.05, 0.07, 0.44), mats["white_plastic"], bevel_width=0.025)
    add_box(f"{bay_id}_FootboardChart", (bx, fb_y - 0.03 * dir_sign, 0.74), (0.44, 0.04, 0.26), mats["teal_plastic"], bevel_width=0.008)

    # Barandillas de Seguridad Divididas (2 por lado)
    for sx in [-0.52, 0.52]:
        for sy_off, rail_len in [(-0.45, 0.72), (0.45, 0.72)]:
            add_box(
                f"{bay_id}_Rail_{sx}_{sy_off}",
                (bx + sx, by + sy_off * dir_sign, 0.78),
                (0.035, rail_len, 0.26),
                mats["white_plastic"],
                bevel_width=0.015
            )
            add_box(
                f"{bay_id}_RailTop_{sx}_{sy_off}",
                (bx + sx, by + sy_off * dir_sign, 0.91),
                (0.042, rail_len + 0.02, 0.035),
                mats["teal_plastic"],
                bevel_width=0.01
            )

    # 3. Paciente Anatómico en Posición Semi-Fowler con diferenciación y volumen bajo manta
    bay_num = int(bay_id.split("_")[1])
    skin_mat = mats.get(f"skin_{(bay_num - 1) % 3}", mats["skin"])
    hair_mat = mats.get(f"hair_{(bay_num - 1) % 3}", mats["hair"])

    p_scale = 0.65 if is_pediatric else 1.0
    p_head_y = by + (0.25 + 0.68 * cos_f) * dir_sign
    p_head_z = 0.58 + (0.68 * sin_f)

    # Cabeza, cuello y cabello anatómico
    add_sphere(f"{bay_id}_PatientHead", (bx, p_head_y, p_head_z + 0.12 * p_scale), 0.112 * p_scale, (0.90, 1.06, 1.02), skin_mat)
    add_sphere(f"{bay_id}_PatientHair", (bx, p_head_y + 0.032 * dir_sign, p_head_z + 0.155 * p_scale), 0.110 * p_scale, (0.94, 1.02, 0.85), hair_mat)
    add_cylinder(
        f"{bay_id}_PatientNeck",
        (bx, p_head_y - 0.07 * dir_sign, p_head_z + 0.02 * p_scale),
        0.048 * p_scale, 0.10 * p_scale, skin_mat,
        rot_xyz=(fowler_rad + math.pi / 2.0, 0.0, 0.0)
    )

    # Mascarilla de oxígeno transparente en Boxes de Choque (Bed 01 y Bed 02)
    if is_shock_room:
        add_sphere(
            f"{bay_id}_O2Mask",
            (bx, p_head_y - 0.095 * dir_sign, p_head_z + 0.085),
            0.052, (0.85, 0.70, 0.95), mats["clear_glass"]
        )

    # Torso inclinado reclinado sobre el respaldo (hombros suaves + pecho)
    p_torso_y = by + (0.25 + 0.32 * cos_f) * dir_sign
    p_torso_z = 0.54 + (0.32 * sin_f)
    add_box(
        f"{bay_id}_PatientTorso",
        (bx, p_torso_y, p_torso_z),
        (0.42 * p_scale, 0.50 * p_scale, 0.17 * p_scale),
        mats["gown"],
        bevel_width=0.055,
        rot_x=fowler_rad
    )
    # Volumen suave de rodillas y pies bajo la manta clínica
    for leg_x in [-0.12 * p_scale, 0.12 * p_scale]:
        add_sphere(
            f"{bay_id}_BlanketKnee_{leg_x:.2f}",
            (bx + leg_x, by - 0.32 * dir_sign, 0.67),
            0.095 * p_scale, (0.95, 2.6, 0.78), mats["blanket"]
        )
        add_sphere(
            f"{bay_id}_BlanketFoot_{leg_x:.2f}",
            (bx + leg_x, by - 0.82 * dir_sign, 0.69),
            0.075 * p_scale, (0.85, 1.1, 1.35), mats["blanket"]
        )

    for arm_x in [-0.27 * p_scale, 0.27 * p_scale]:
        add_sphere(
            f"{bay_id}_PatientShoulder_{arm_x:.2f}",
            (bx + arm_x * 0.88, by + (0.25 + 0.45 * cos_f) * dir_sign, 0.58 + 0.45 * sin_f),
            0.068 * p_scale, (1.0, 1.0, 0.85), mats["gown"]
        )
        add_cylinder(
            f"{bay_id}_PatientArm_{arm_x:.2f}",
            (bx + arm_x, by + 0.15 * dir_sign, 0.68),
            0.044 * p_scale, 0.44 * p_scale, mats["gown"],
            rot_xyz=(math.pi / 2, 0, 0)
        )
        add_sphere(
            f"{bay_id}_PatientHand_{arm_x:.2f}",
            (bx + arm_x, by - 0.10 * dir_sign, 0.67),
            0.042 * p_scale, (0.8, 1.2, 0.6), skin_mat
        )

    # 4. Monitor Multiparamétrico UCI en Pantalla de Alta Resolución (1024px)
    mon_x = bx + 0.82
    mon_y = by + 0.68 * dir_sign
    add_cylinder(f"{bay_id}_MonitorStand", (mon_x, mon_y, 0.74), 0.026, 1.48, mats["steel"])
    add_cylinder(f"{bay_id}_MonitorBase", (mon_x, mon_y, 0.02), 0.24, 0.04, mats["steel"])
    mon_angle = -0.32 if is_north_wall else (math.pi + 0.32)

    # Chasis de monitor moderno con bisel estilizado
    add_box(f"{bay_id}_MonitorBody", (mon_x, mon_y, 1.50), (0.52, 0.08, 0.38), mats["dark_metal"], bevel_width=0.015, rot_z=mon_angle)
    dx_norm = math.sin(mon_angle) * 0.045
    dy_norm = -math.cos(mon_angle) * 0.045
    add_screen_plane(
        f"{bay_id}_MonitorScreenPlane",
        (mon_x + dx_norm, mon_y + dy_norm, 1.50),
        0.48, 0.33,
        mats["ecg_screen"],
        rot_z=mon_angle
    )
    # Lámpara LED superior de estado de alarma
    add_cylinder(
        f"{bay_id}_AlarmLamp",
        (mon_x, mon_y, 1.72),
        0.032, 0.06,
        mats["red_alarm"] if is_shock_room else mats["cyan_led"]
    )

    # 5. Portasuero Telescópico con Bomba de Infusión Volumétrica y Línea IV
    iv_x = bx - 0.74
    iv_y = by + 0.82 * dir_sign
    add_cylinder(f"{bay_id}_IVBase", (iv_x, iv_y, 0.02), 0.22, 0.035, mats["steel"])
    add_cylinder(f"{bay_id}_IVPole", (iv_x, iv_y, 1.05), 0.016, 2.05, mats["steel"])
    # Cruceta de 4 ganchos superior
    for ga in [0, math.pi / 2, math.pi, 3 * math.pi / 2]:
        gx = iv_x + math.cos(ga) * 0.12
        gy = iv_y + math.sin(ga) * 0.12
        add_cylinder(f"{bay_id}_IVHook_{ga:.1f}", (gx, gy, 2.04), 0.005, 0.08, mats["steel"], rot_xyz=(0, math.pi / 6, 0))

    # Bolsa de solución salina IV con cámara de goteo
    add_box(f"{bay_id}_IVBag", (iv_x + 0.09, iv_y, 1.90), (0.09, 0.045, 0.22), mats["iv_bag"], bevel_width=0.015)
    add_cylinder(f"{bay_id}_IVDripChamber", (iv_x + 0.09, iv_y, 1.76), 0.012, 0.06, mats["iv_bag"])

    # Bomba de infusión volumétrica digitalizada (pantalla LED + teclado de programación)
    add_box(f"{bay_id}_IVPumpBody", (iv_x, iv_y, 1.34), (0.16, 0.14, 0.24), mats["white_plastic"], bevel_width=0.01)
    add_box(f"{bay_id}_IVPumpScreen", (iv_x + 0.075, iv_y, 1.37), (0.015, 0.10, 0.08), mats["cyan_led"], bevel_width=0.002)
    add_box(f"{bay_id}_IVPumpKeypad", (iv_x + 0.075, iv_y, 1.27), (0.015, 0.10, 0.07), mats["teal_plastic"], bevel_width=0.002)

    # Línea de venoclisis IV continua (Cámara de goteo -> Bomba -> Brazo del paciente)
    add_tube_curve(
        f"{bay_id}_IVLineTube",
        [
            (iv_x + 0.09, iv_y, 1.73),
            (iv_x + 0.06, iv_y, 1.46),
            (iv_x + 0.06, iv_y, 1.22),
            (iv_x + 0.18, by + 0.40 * dir_sign, 0.92),
            (bx - 0.27 * p_scale, by + 0.02 * dir_sign, 0.69),
        ],
        radius=0.0045,
        mat=mats["iv_bag"]
    )

    # 6. Mesa Puente Sobrecama (Overbed Table) con Bandeja Clínica e Historia
    table_x = bx - 0.20
    table_y = by - 0.15 * dir_sign
    add_box(f"{bay_id}_OverbedBase", (table_x - 0.40, table_y, 0.04), (0.45, 0.70, 0.05), mats["steel"], bevel_width=0.01)
    add_cylinder(f"{bay_id}_OverbedCol", (table_x - 0.54, table_y, 0.52), 0.035, 0.95, mats["steel"])
    add_box(f"{bay_id}_OverbedTop", (table_x, table_y, 0.98), (0.50, 0.88, 0.035), mats["teal_plastic"], bevel_width=0.01)
    # Expediente clínico y riñonera quirúrgica sobre la mesa
    add_box(f"{bay_id}_ChartClipboard", (table_x + 0.04, table_y + 0.16 * dir_sign, 1.005), (0.24, 0.32, 0.012), mats["dark_metal"], bevel_width=0.003, rot_z=0.14)
    add_box(f"{bay_id}_ChartPaper", (table_x + 0.04, table_y + 0.16 * dir_sign, 1.013), (0.21, 0.28, 0.006), mats["sheet"], bevel_width=0.001, rot_z=0.14)
    add_cylinder(f"{bay_id}_KidneyTray", (table_x - 0.06, table_y - 0.22 * dir_sign, 1.015), 0.09, 0.032, mats["steel"], vertices=20)
    add_cylinder(f"{bay_id}_WaterCup", (table_x + 0.14, table_y - 0.26 * dir_sign, 1.05), 0.034, 0.10, mats["clear_glass"], vertices=16)

    # 7. Consola Headwall de Gases Medicinales Completa + Bioseguridad + Señalética de Box
    wall_y = by + 3.55 * dir_sign
    add_box(f"{bay_id}_HeadwallConsole", (bx, wall_y, 1.54), (1.95, 0.09, 0.36), mats["steel"], bevel_width=0.01)
    # Luz indirecta de lectura superior sobre la cabecera
    add_box(f"{bay_id}_HeadwallLamp", (bx, wall_y - 0.04 * dir_sign, 1.74), (1.60, 0.06, 0.04), mats["led_panel"], bevel_width=0.005)

    # Señalética mural del número de Box sobre la consola
    add_box(f"{bay_id}_BoxSignPlate", (bx, wall_y - 0.02 * dir_sign, 2.38), (0.90, 0.03, 0.26), mats["facade_blue"], bevel_width=0.008)
    box_label = f"CHOQUE {bay_num}" if is_shock_room else f"BOX {bay_num}"
    sign_txt = add_3d_text(f"{bay_id}_BoxSignText", box_label, (bx, wall_y - 0.045 * dir_sign, 2.38), size=0.15, extrude=0.012, mat=mats["led_panel"])
    sign_txt.rotation_euler = (0.0, 0.0, math.pi / 2.0 if not is_north_wall else -math.pi / 2.0)

    # Dispensador de gel hidroalcohólico en pared + Contenedor de residuos biológicos
    disp_x = bx - 1.25
    add_box(f"{bay_id}_SanitizerBody", (disp_x, wall_y - 0.06 * dir_sign, 1.32), (0.12, 0.10, 0.24), mats["white_plastic"], bevel_width=0.012)
    add_box(f"{bay_id}_SanitizerWindow", (disp_x, wall_y - 0.11 * dir_sign, 1.34), (0.05, 0.01, 0.12), mats["cyan_led"], bevel_width=0.002)

    bin_x = bx + 1.25
    add_box(f"{bay_id}_BioBinBody", (bin_x, wall_y - 0.26 * dir_sign, 0.30), (0.34, 0.30, 0.56), mats["crash_red"], bevel_width=0.02)
    add_box(f"{bay_id}_BioBinLid", (bin_x, wall_y - 0.26 * dir_sign, 0.60), (0.36, 0.32, 0.04), mats["dark_metal"], bevel_width=0.01)

    # 3 Tomas de gases con instrumental real
    # O2 (Verde): Flujómetro de columna transparente + frasco humidificador
    o2_x = bx - 0.45
    add_cylinder(f"{bay_id}_GasO2_Outlet", (o2_x, wall_y - 0.05 * dir_sign, 1.54), 0.035, 0.04, mats["gas_o2"], rot_xyz=(math.pi / 2, 0, 0))
    add_cylinder(f"{bay_id}_GasO2_Rotameter", (o2_x, wall_y - 0.10 * dir_sign, 1.62), 0.018, 0.14, mats["clear_glass"])
    add_cylinder(f"{bay_id}_GasO2_Humidifier", (o2_x, wall_y - 0.10 * dir_sign, 1.44), 0.038, 0.12, mats["clear_glass"])

    # Aire medicinal (Amarillo)
    add_cylinder(f"{bay_id}_GasAir_Outlet", (bx, wall_y - 0.05 * dir_sign, 1.54), 0.035, 0.04, mats["gas_air"], rot_xyz=(math.pi / 2, 0, 0))

    # Vacío clínico (Blanco): Regulador de succión y frasco recolector graduado
    vac_x = bx + 0.45
    add_cylinder(f"{bay_id}_GasVac_Outlet", (vac_x, wall_y - 0.05 * dir_sign, 1.54), 0.035, 0.04, mats["gas_vac"], rot_xyz=(math.pi / 2, 0, 0))
    add_cylinder(f"{bay_id}_GasVac_Canister", (vac_x, wall_y - 0.11 * dir_sign, 1.45), 0.048, 0.18, mats["clear_glass"])

    # Tomas eléctricas grado hospitalario (Rojas para respaldo UPS de emergencia)
    for ex_off in [-0.75, 0.75]:
        add_box(f"{bay_id}_ElectricOutlet_{ex_off:.2f}", (bx + ex_off, wall_y - 0.05 * dir_sign, 1.54), (0.12, 0.02, 0.12), mats["crash_red"], bevel_width=0.003)

    # 8. Lámpara Cialítica Quirúrgica de Techo en Boxes de Choque (Bed 01 y Bed 02)
    if is_shock_room:
        c_x, c_y, c_z = bx, by + 0.20 * dir_sign, 3.65
        add_cylinder(f"{bay_id}_SurgLamp_Mount", (c_x, c_y, c_z), 0.14, 0.08, mats["steel"])
        add_cylinder(f"{bay_id}_SurgLamp_Arm1", (c_x, c_y - 0.35 * dir_sign, c_z - 0.18), 0.035, 0.75, mats["steel"], rot_xyz=(math.pi / 4 * dir_sign, 0, 0))
        # Cúpula cialítica multiled orientada hacia la cama
        add_cylinder(f"{bay_id}_SurgLamp_Dome", (c_x, c_y - 0.65 * dir_sign, c_z - 0.42), 0.32, 0.10, mats["white_plastic"], rot_xyz=(-math.pi / 8 * dir_sign, 0, 0))
        add_cylinder(f"{bay_id}_SurgLamp_LED", (c_x, c_y - 0.65 * dir_sign, c_z - 0.47), 0.28, 0.02, mats["led_panel"], rot_xyz=(-math.pi / 8 * dir_sign, 0, 0))


# ===========================================================================
# 4. AMBULANCIA SVA MODELADA CON PERFIL AERODINÁMICO Y CARACTERIZACIÓN
# ===========================================================================

def build_emergency_ambulance(ax, ay, mats):
    """Construye Ambulancia de Soporte Vital Avanzado (SVA) con frente perfilado y equipamiento exterior."""
    # 1. Carrocería Sanitaria Principal (Caja clínica modulada)
    add_box("Amb_BoxBody", (ax, ay - 0.65, 1.52), (2.35, 4.25, 2.18), mats["facade_white"], bevel_width=0.035)
    # Franjas institucionales perimetrales
    add_box("Amb_StripeRed", (ax, ay - 0.65, 1.15), (2.37, 4.27, 0.26), mats["crash_red"], bevel_width=0.01)
    add_box("Amb_StripeBlue", (ax, ay - 0.65, 1.90), (2.37, 4.27, 0.16), mats["facade_blue"], bevel_width=0.01)

    # Cruces médicas y estrella de la vida en laterales
    for side_x in [-1.19, 1.19]:
        add_box(f"Amb_CrossV_{side_x:.2f}", (ax + side_x, ay - 0.85, 1.54), (0.02, 0.18, 0.54), mats["crash_red"], bevel_width=0.005)
        add_box(f"Amb_CrossH_{side_x:.2f}", (ax + side_x, ay - 0.85, 1.54), (0.02, 0.54, 0.18), mats["crash_red"], bevel_width=0.005)

    # Puertas dobles traseras de acceso a camilla con lunetas y manetas de apertura
    add_box("Amb_RearDoor_L", (ax - 0.56, ay - 2.78, 1.48), (1.08, 0.04, 2.05), mats["facade_white"], bevel_width=0.02)
    add_box("Amb_RearDoor_R", (ax + 0.56, ay - 2.78, 1.48), (1.08, 0.04, 2.05), mats["facade_white"], bevel_width=0.02)
    add_box("Amb_RearWindow_L", (ax - 0.56, ay - 2.80, 1.82), (0.75, 0.02, 0.65), mats["curtain_glass"], bevel_width=0.005)
    add_box("Amb_RearWindow_R", (ax + 0.56, ay - 2.80, 1.82), (0.75, 0.02, 0.65), mats["curtain_glass"], bevel_width=0.005)

    # 2. Cabina Aerodinámica con Parabrisas Inclinado hacia +Y
    add_box("Amb_Cabin", (ax, ay + 2.15, 1.24), (2.18, 1.68, 1.62), mats["facade_white"], bevel_width=0.04)
    # Parabrisas inclinado a 48°
    add_box("Amb_Windshield", (ax, ay + 2.72, 1.46), (1.95, 0.58, 0.72), mats["curtain_glass"], bevel_width=0.015, rot_x=math.radians(-38))
    # Capó en pendiente suave
    add_box("Amb_Hood", (ax, ay + 3.32, 0.86), (2.12, 0.98, 0.84), mats["facade_white"], bevel_width=0.04, rot_x=math.radians(-6))

    # Espejos retrovisores exteriores de alta visibilidad
    for mx_sign, mx_val in [("L", -1.18), ("R", 1.18)]:
        add_cylinder(f"Amb_MirrorArm_{mx_sign}", (ax + mx_val, ay + 2.45, 1.42), 0.016, 0.22, mats["dark_metal"], rot_xyz=(0, math.pi / 2, 0))
        add_box(f"Amb_MirrorHead_{mx_sign}", (ax + mx_val + (0.12 if mx_val > 0 else -0.12), ay + 2.45, 1.42), (0.04, 0.14, 0.28), mats["dark_metal"], bevel_width=0.01)
        add_box(f"Amb_MirrorGlass_{mx_sign}", (ax + mx_val + (0.10 if mx_val > 0 else -0.10), ay + 2.44, 1.42), (0.01, 0.12, 0.26), mats["steel"], bevel_width=0.003)

    # Parachoques reforzado y rejilla frontal de ventilación
    add_box("Amb_Grille", (ax, ay + 3.82, 0.76), (1.45, 0.06, 0.44), mats["dark_metal"], bevel_width=0.01)
    add_box("Amb_BumperFront", (ax, ay + 3.86, 0.44), (2.22, 0.18, 0.24), mats["dark_metal"], bevel_width=0.02)
    add_box("Amb_BumperRear", (ax, ay - 2.82, 0.44), (2.36, 0.16, 0.24), mats["dark_metal"], bevel_width=0.02)

    # Faros LED frontales de alta potencia
    for lx in [-0.82, 0.82]:
        add_box(f"Amb_Headlight_{lx:.2f}", (ax + lx, ay + 3.84, 0.84), (0.34, 0.06, 0.20), mats["led_panel"], bevel_width=0.01)

    # Barra Estroboscópica LED de Perfil Bajo en el Techo (Bicolor Rojo/Azul)
    add_box("Amb_LightbarBase", (ax, ay + 1.25, 2.65), (1.55, 0.26, 0.06), mats["steel"], bevel_width=0.008)
    add_box("Amb_SirenRed", (ax - 0.40, ay + 1.25, 2.71), (0.62, 0.22, 0.09), mats["red_alarm"], bevel_width=0.015)
    add_box("Amb_SirenBlue", (ax + 0.40, ay + 1.25, 2.71), (0.62, 0.22, 0.09), mats["cyan_led"], bevel_width=0.015)

    # 4 Ruedas de gran diámetro con neumáticos de caucho y llantas de acero
    for wx in [-1.06, 1.06]:
        for wy in [ay + 2.65, ay - 1.45]:
            add_cylinder(f"Amb_Tire_{wx:.2f}_{wy:.2f}", (ax + wx, wy, 0.44), 0.44, 0.28, mats["rubber"], rot_xyz=(0.0, math.pi / 2, 0.0), vertices=24)
            add_cylinder(f"Amb_Rim_{wx:.2f}_{wy:.2f}", (ax + wx + (0.02 if wx > 0 else -0.02), wy, 0.44), 0.26, 0.29, mats["steel"], rot_xyz=(0.0, math.pi / 2, 0.0), vertices=16)


# ===========================================================================
# 5. CONSTRUCCIÓN DE LA FACHADA HOSPITALARIA, ACCESO Y ENTORNO URBANO
# ===========================================================================

def build_hospital_exterior_and_plaza(RX, RY, RZ, mats):
    west_x = -RX / 2.0  # X = -12.0

    # Dintel superior continuo de fachada Oeste
    add_box("Wall_West_Lintel", (west_x, 0.0, 3.275), (0.28, RY, 1.05), mats["facade_white"], bevel_width=0.01)

    # Pilares esquineros
    for side_tag, y_c in [("South", -8.40), ("North", 8.40)]:
        add_box(f"Wall_West_CornerWainscot_{side_tag}", (west_x, y_c, 0.55), (0.28, 1.20, 1.10), mats["wall_wainscot"], bevel_width=0.01)
        add_box(f"Wall_West_CornerUpper_{side_tag}", (west_x, y_c, 1.925), (0.28, 1.20, 1.65), mats["facade_white"], bevel_width=0.01)

    # Antepechos bajo ventanales de planta baja
    for side_tag, y_c in [("South", -5.625), ("North", 5.625)]:
        add_box(f"Wall_West_WindowSill_{side_tag}", (west_x, y_c, 0.55), (0.28, 4.35, 1.10), mats["wall_wainscot"], bevel_width=0.01)
        add_box(f"Baseboard_West_{side_tag}", (west_x + 0.15, y_c, 0.08), (0.04, 4.35, 0.16), mats["baseboard"], bevel_width=0.005)
        add_box(f"BumperRail_West_{side_tag}", (west_x + 0.16, y_c, 0.92), (0.04, 4.20, 0.14), mats["steel"], bevel_width=0.01)

    # Pilares intermedios del portal
    for side_tag, y_c in [("South", -3.625), ("North", 3.625)]:
        add_box(f"Wall_West_MidPier_{side_tag}", (west_x, y_c, 1.925), (0.30, 0.35, 1.65), mats["facade_white"], bevel_width=0.01)

    # Ventanales de planta baja
    for side_tag, y_c in [("South", -5.80), ("North", 5.80)]:
        add_box(f"GroundWin_FrameTop_{side_tag}", (west_x, y_c, 2.72), (0.16, 3.95, 0.06), mats["steel"], bevel_width=0.005)
        add_box(f"GroundWin_FrameBot_{side_tag}", (west_x, y_c, 1.12), (0.16, 3.95, 0.06), mats["steel"], bevel_width=0.005)
        add_box(f"GroundWin_Glass_{side_tag}", (west_x, y_c, 1.92), (0.04, 3.90, 1.56), mats["clear_glass"], bevel_width=0.0)
        for mul_y in [y_c - 1.30, y_c, y_c + 1.30]:
            add_box(f"GroundWin_Mullion_{side_tag}_{mul_y:.1f}", (west_x, mul_y, 1.92), (0.10, 0.05, 1.58), mats["steel"], bevel_width=0.005)

    # Puertas automáticas corredizas abiertas
    add_box("AutoDoor_HeaderBox", (west_x - 0.06, 0.0, 2.70), (0.24, 7.00, 0.18), mats["steel"], bevel_width=0.01)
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

    # Alas laterales de Planta Baja (28m de ancho total)
    for wing_tag, wy_c in [("SouthWing", -11.5), ("NorthWing", 11.5)]:
        add_box(f"Hospital_GroundWing_{wing_tag}", (-2.0, wy_c, 2.0), (20.0, 5.0, 4.0), mats["facade_white"], bevel_width=0.02)
        add_box(f"Hospital_WingPlinth_{wing_tag}", (-2.05, wy_c, 0.55), (20.1, 5.05, 1.10), mats["wall_wainscot"], bevel_width=0.01)
        add_box(f"Hospital_WingWindow_{wing_tag}", (west_x - 0.04, wy_c, 2.05), (0.12, 3.20, 1.55), mats["curtain_glass"], bevel_width=0.01)

    # Volumen Superior del Hospital y Muro Cortina
    add_box("Hospital_UpperCore", (0.0, 0.0, 7.30), (23.8, 27.6, 6.60), mats["facade_white"], bevel_width=0.02)
    add_box("Hospital_CurtainWall_West", (west_x - 0.06, 0.0, 7.30), (0.12, 26.4, 6.10), mats["curtain_glass"], bevel_width=0.0)

    for f_idx, fz in enumerate([4.02, 7.30, 10.55]):
        add_box(f"Hospital_SlabBand_{f_idx}", (west_x - 0.22, 0.0, fz), (0.55, 28.2, 0.48), mats["facade_white"], bevel_width=0.02)
        add_box(f"Hospital_SlabAccent_{f_idx}", (west_x - 0.48, 0.0, fz), (0.08, 28.25, 0.14), mats["facade_blue"], bevel_width=0.01)

    for col_y in [-13.6, -9.0, -4.4, 4.4, 9.0, 13.6]:
        add_box(f"Hospital_FacadeColumn_{col_y}", (west_x - 0.22, col_y, 5.35), (0.48, 0.56, 10.70), mats["facade_white"], bevel_width=0.02)
        add_box(f"Hospital_ColumnFin_{col_y}", (west_x - 0.48, col_y, 7.30), (0.08, 0.16, 6.40), mats["facade_blue"], bevel_width=0.01)

    for mul_y in np.linspace(-12.4, 12.4, 15):
        add_box(f"Hospital_CurtainMullion_{mul_y:.1f}", (west_x - 0.14, float(mul_y), 7.30), (0.06, 0.05, 6.20), mats["steel"], bevel_width=0.005)

    # Frontis Superior y Tipografía Vectorial 3D "HOSPITAL ATENEO+"
    add_box("Hospital_CrownTower", (west_x - 0.18, 0.0, 11.65), (2.20, 15.2, 1.90), mats["facade_white"], bevel_width=0.02)
    add_box("Hospital_CrownCap", (west_x - 0.28, 0.0, 12.68), (2.45, 15.5, 0.22), mats["facade_blue"], bevel_width=0.01)
    add_box("Hospital_CrownSignBoard", (west_x - 1.30, 0.0, 11.65), (0.10, 11.4, 1.35), mats["facade_blue"], bevel_width=0.02)

    add_3d_text("Hospital_Crown3DText", "HOSPITAL ATENEO+", (west_x - 1.36, 0.0, 11.65), size=0.82, extrude=0.05, mat=mats["led_panel"])

    for cy_cross in [-6.45, 6.45]:
        add_box(f"Hospital_CrownCrossV_{cy_cross}", (west_x - 1.34, cy_cross, 11.65), (0.12, 0.30, 1.02), mats["cyan_led"], bevel_width=0.01)
        add_box(f"Hospital_CrownCrossH_{cy_cross}", (west_x - 1.34, cy_cross, 11.65), (0.12, 1.02, 0.30), mats["cyan_led"], bevel_width=0.01)

    # Marquesina de Urgencias (Porte-Cochère)
    canopy_x = -15.10
    add_box("Canopy_RoofDeck", (canopy_x, 0.0, 3.62), (6.40, 11.2, 0.34), mats["facade_white"], bevel_width=0.02)
    add_box("Canopy_UpperTrim", (canopy_x, 0.0, 3.83), (6.50, 11.4, 0.10), mats["facade_blue"], bevel_width=0.01)

    add_box("Canopy_SignFrame", (-18.32, 0.0, 3.68), (0.12, 6.80, 0.76), mats["facade_white"], bevel_width=0.015)
    add_box("Canopy_SignRedBoard", (-18.36, 0.0, 3.68), (0.10, 6.60, 0.62), mats["crash_red"], bevel_width=0.01)
    add_3d_text("Canopy_Urgencias3DText", "URGENCIAS 24H", (-18.42, 0.0, 3.68), size=0.46, extrude=0.04, mat=mats["led_panel"])

    for cy_u in [-2.75, 2.75]:
        add_box(f"Canopy_UrgCrossV_{cy_u}", (-18.42, cy_u, 3.68), (0.06, 0.12, 0.38), mats["led_panel"], bevel_width=0.005)
        add_box(f"Canopy_UrgCrossH_{cy_u}", (-18.42, cy_u, 3.68), (0.06, 0.38, 0.12), mats["led_panel"], bevel_width=0.005)

    for cx_col in [-17.6, -14.2]:
        for cy_col in [-4.8, 4.8]:
            add_cylinder(f"Canopy_Column_{cx_col}_{cy_col}", (cx_col, cy_col, 1.75), 0.20, 3.50, mats["satin_pillar"], vertices=24)
            add_cylinder(f"Canopy_ColBase_{cx_col}_{cy_col}", (cx_col, cy_col, 0.18), 0.26, 0.36, mats["facade_blue"], vertices=24)

    for lx_c in [-17.0, -15.0, -13.2]:
        for ly_c in [-2.4, 0.0, 2.4]:
            add_box(f"Canopy_Downlight_{lx_c}_{ly_c}", (lx_c, ly_c, 3.44), (0.65, 0.65, 0.03), mats["led_panel"], bevel_width=0.005)

    # Explanada Urbana y Calzada Asfáltica
    add_box("Exterior_SidewalkPlaza", (-15.5, 0.0, -0.10), (7.0, 20.0, 0.20), mats["floor"], bevel_width=0.0, uv_scale=(6.0, 14.0))
    add_box("Exterior_GuideCarpet", (-15.5, 0.0, 0.003), (7.0, 2.20, 0.004), mats["corridor_stripe"], bevel_width=0.0)
    add_box("Exterior_GuideBorderN", (-15.5, 1.15, 0.004), (7.0, 0.08, 0.004), mats["corridor_border"], bevel_width=0.0)
    add_box("Exterior_GuideBorderS", (-15.5, -1.15, 0.004), (7.0, 0.08, 0.004), mats["corridor_border"], bevel_width=0.0)

    add_box("Exterior_AsphaltRoad", (-32.5, 0.0, -0.11), (27.0, 19.2, 0.20), mats["asphalt"], bevel_width=0.0, uv_scale=(14.0, 10.0))

    # Paso de Cebra
    for zebra_y in np.linspace(-2.1, 2.1, 7):
        add_box(f"Road_Crosswalk_{zebra_y:.2f}", (-24.2, float(zebra_y), 0.002), (7.5, 0.36, 0.004), mats["corridor_border"], bevel_width=0.0)

    add_box("Exterior_ArrivalPlaza", (-33.3, 0.0, -0.095), (9.4, 8.4, 0.20), mats["floor"], bevel_width=0.0, uv_scale=(6.0, 6.0))

    # Parterres de Césped del Campus
    add_box("Campus_Lawn_FrontLeft", (-35.7, 21.2, -0.04), (20.6, 34.0, 0.22), mats["grass"], bevel_width=0.0, uv_scale=(11.0, 18.0))
    add_box("Campus_Curb_FrontLeft", (-35.7, 4.18, 0.06), (20.6, 0.24, 0.14), mats["facade_white"], bevel_width=0.01)

    add_box("Campus_Lawn_FrontRight", (-35.7, -21.2, -0.04), (20.6, 34.0, 0.22), mats["grass"], bevel_width=0.0, uv_scale=(11.0, 18.0))
    add_box("Campus_Curb_FrontRight", (-35.7, -4.18, 0.06), (20.6, 0.24, 0.14), mats["facade_white"], bevel_width=0.01)

    add_box("Campus_Lawn_MainLeft", (-5.7, 23.8, -0.04), (39.4, 28.4, 0.22), mats["grass"], bevel_width=0.0, uv_scale=(20.0, 15.0))
    add_box("Campus_Lawn_MainRight", (-5.7, -23.8, -0.04), (39.4, 28.4, 0.22), mats["grass"], bevel_width=0.0, uv_scale=(20.0, 15.0))

    # Ambulancia SVA en la bahía
    build_emergency_ambulance(-21.8, -6.8, mats)

    # Tótem Institucional
    add_box("Totem_Base", (-22.5, 5.8, 0.22), (0.65, 1.45, 0.40), mats["dark_metal"], bevel_width=0.02)
    add_box("Totem_Body", (-22.5, 5.8, 1.85), (0.32, 1.25, 2.90), mats["facade_blue"], bevel_width=0.02)
    add_box("Totem_WhiteAccent", (-22.5, 5.8, 1.85), (0.34, 1.05, 2.60), mats["facade_white"], bevel_width=0.01)
    add_box("Totem_CrossV", (-22.68, 5.8, 2.45), (0.04, 0.16, 0.52), mats["crash_red"], bevel_width=0.005)
    add_box("Totem_CrossH", (-22.68, 5.8, 2.45), (0.04, 0.52, 0.16), mats["crash_red"], bevel_width=0.005)
    add_3d_text("Totem_Text", "ATENEO+", (-22.69, 5.8, 1.65), size=0.22, extrude=0.02, mat=mats["facade_blue"])

    # Arboleda Orgánica Multicapa del Campus, Bolardos LED, Bancos y Farolas
    tree_positions = [
        (-28.8, -6.8, 1.05), (-28.8, 6.8, 1.05),
        (-24.8, -11.2, 1.15), (-24.8, 10.6, 1.15),
        (-19.2, -13.2, 1.20), (-19.2, 13.2, 1.20),
        (-15.2, -11.2, 1.10), (-15.2, 11.2, 1.10),
    ]
    for idx, (tx, ty, t_scale) in enumerate(tree_positions):
        add_cylinder(f"Tree_SoilRing_{idx}", (tx, ty, 0.06), 0.72 * t_scale, 0.08, mats["soil"], vertices=16)
        add_cylinder(f"Tree_Trunk_{idx}", (tx, ty, 1.35 * t_scale), 0.16 * t_scale, 2.55 * t_scale, mats["wood_trunk"], vertices=12)
        # Ramas estructurales principales
        for br_i, br_ang in enumerate([0.4, 2.5, 4.6]):
            bx_o = tx + math.cos(br_ang) * 0.28 * t_scale
            by_o = ty + math.sin(br_ang) * 0.28 * t_scale
            add_cylinder(
                f"Tree_Branch_{idx}_{br_i}",
                (bx_o, by_o, 2.45 * t_scale),
                0.065 * t_scale, 0.85 * t_scale, mats["wood_trunk"],
                rot_xyz=(math.sin(br_ang) * 0.55, -math.cos(br_ang) * 0.55, 0.0),
                vertices=8
            )
        # Copa orgánica de 5 volúmenes con 2 matices de follaje
        canopy_clusters = [
            (0.0, 0.0, 3.25, 1.30, (1.05, 1.05, 0.88), mats["foliage"]),
            (0.55, 0.35, 3.05, 0.92, (1.0, 0.95, 0.85), mats["foliage_light"]),
            (-0.52, 0.28, 3.12, 0.95, (1.0, 1.0, 0.86), mats["foliage"]),
            (0.18, -0.58, 3.02, 0.88, (0.95, 1.05, 0.84), mats["foliage_light"]),
            (-0.15, -0.10, 4.02, 0.98, (1.0, 1.0, 0.85), mats["foliage_light"]),
        ]
        for c_i, (cx_o, cy_o, cz_o, cr, csc, cmat) in enumerate(canopy_clusters):
            add_sphere(
                f"Tree_Canopy_{idx}_{c_i}",
                (tx + cx_o * t_scale, ty + cy_o * t_scale, cz_o * t_scale),
                cr * t_scale, csc, cmat
            )

    # Bolardos arquitectónicos de acero con anillo LED flanqueando el paso peatonal
    for b_idx, (bx_p, by_p) in enumerate([
        (-19.5, -2.4), (-19.5, 2.4),
        (-28.8, -2.4), (-28.8, 2.4),
    ]):
        add_cylinder(f"Bollard_Post_{b_idx}", (bx_p, by_p, 0.45), 0.08, 0.90, mats["steel"], vertices=16)
        add_cylinder(f"Bollard_Ring_{b_idx}", (bx_p, by_p, 0.80), 0.083, 0.07, mats["cyan_led"], vertices=16)

    # Bancos modernos de espera exterior en la plaza de llegada
    for bench_idx, by_bench in enumerate([-3.4, 3.4]):
        bx_bench = -31.5
        add_box(f"PlazaBench_Seat_{bench_idx}", (bx_bench, by_bench, 0.44), (1.80, 0.52, 0.07), mats["wood_trunk"], bevel_width=0.012)
        add_box(f"PlazaBench_Back_{bench_idx}", (bx_bench, by_bench + (0.24 if by_bench > 0 else -0.24), 0.76), (1.80, 0.06, 0.40), mats["wood_trunk"], bevel_width=0.01)
        for leg_x in [-0.72, 0.72]:
            add_box(f"PlazaBench_Leg_{bench_idx}_{leg_x:.2f}", (bx_bench + leg_x, by_bench, 0.22), (0.08, 0.48, 0.44), mats["dark_metal"], bevel_width=0.008)

    for idx, (lx, ly) in enumerate([(-26.2, -4.5), (-26.2, 4.5), (-19.2, -9.8), (-19.2, 9.8)]):
        add_cylinder(f"StreetLight_Pole_{idx}", (lx, ly, 2.15), 0.065, 4.30, mats["satin_pillar"], vertices=12)
        add_box(f"StreetLight_Arm_{idx}", (lx + 0.40, ly, 4.25), (0.95, 0.15, 0.09), mats["satin_pillar"], bevel_width=0.01)
        add_box(f"StreetLight_Lamp_{idx}", (lx + 0.65, ly, 4.19), (0.44, 0.22, 0.04), mats["led_panel"], bevel_width=0.005)


# ===========================================================================
# 6. CONSTRUCCIÓN GENERAL DEL PABELLÓN CLÍNICO E INTEGRACIÓN
# ===========================================================================

def build_master_hospital(tex_dir: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)

    mats = {
        "floor": make_textured_material("Mat_FloorVinyl", tex_dir / "floor_basecolor.png", tex_dir / "floor_roughness.png"),
        "asphalt": make_textured_material("Mat_AsphaltRoad", tex_dir / "asphalt_basecolor.png"),
        "grass": make_textured_material("Mat_CampusGrass", tex_dir / "grass_basecolor.png", tex_dir / "grass_roughness.png", emissive=False),
        "corridor_stripe": make_material("Mat_CorridorStripe", (0.12, 0.42, 0.66), metallic=0.05, roughness=0.22),
        "corridor_border": make_material("Mat_CorridorBorder", (0.95, 0.97, 0.99), metallic=0.0, roughness=0.25),
        "wall_upper": make_material("Mat_WallUpper", (0.93, 0.95, 0.97), metallic=0.0, roughness=0.58),
        "wall_wainscot": make_material("Mat_WallWainscot", (0.20, 0.36, 0.47), metallic=0.04, roughness=0.35),
        "baseboard": make_material("Mat_Baseboard", (0.16, 0.20, 0.25), metallic=0.08, roughness=0.42),
        "ceiling": make_textured_material("Mat_CeilingAcoustic", tex_dir / "ceiling_basecolor.png"),
        "led_panel": make_material("Mat_LedPanel", (1.0, 1.0, 1.0), emission=(0.96, 0.99, 1.0), emission_strength=2.8),
        "steel": make_material("Mat_SurgicalSteel", (0.82, 0.85, 0.88), metallic=0.85, roughness=0.20),
        "satin_pillar": make_material("Mat_SatinAluminum", (0.86, 0.90, 0.94), metallic=0.55, roughness=0.26),
        "dark_metal": make_material("Mat_DarkChassis", (0.14, 0.18, 0.23), metallic=0.52, roughness=0.32),
        "white_plastic": make_material("Mat_WhitePolymer", (0.94, 0.96, 0.98), metallic=0.04, roughness=0.28),
        "teal_plastic": make_material("Mat_MedicalTeal", (0.10, 0.44, 0.60), metallic=0.06, roughness=0.30),
        "facade_white": make_textured_material("Mat_FacadeAlucobond", tex_dir / "facade_basecolor.png"),
        "facade_blue": make_material("Mat_FacadeMedicalBlue", (0.07, 0.34, 0.66), metallic=0.18, roughness=0.26),
        "curtain_glass": make_material("Mat_CurtainWallGlass", (0.18, 0.44, 0.68), metallic=0.72, roughness=0.06),
        "clear_glass": make_material("Mat_ClearPortalGlass", (0.78, 0.92, 0.98), metallic=0.10, roughness=0.05, alpha=0.24),
        "mattress": make_material("Mat_Mattress", (0.13, 0.30, 0.50), metallic=0.0, roughness=0.48),
        "sheet": make_material("Mat_SheetWhite", (0.96, 0.97, 0.99), metallic=0.0, roughness=0.78),
        "blanket": make_material("Mat_BlanketBlue", (0.58, 0.77, 0.90), metallic=0.0, roughness=0.74),
        "curtain": make_material("Mat_PrivacyCurtain", (0.66, 0.82, 0.85), metallic=0.0, roughness=0.82),
        "skin": make_material("Mat_PatientSkin", (0.88, 0.72, 0.62), metallic=0.0, roughness=0.52),
        "skin_0": make_material("Mat_PatientSkin_0", (0.90, 0.74, 0.64), metallic=0.0, roughness=0.52),
        "skin_1": make_material("Mat_PatientSkin_1", (0.78, 0.58, 0.46), metallic=0.0, roughness=0.54),
        "skin_2": make_material("Mat_PatientSkin_2", (0.62, 0.44, 0.34), metallic=0.0, roughness=0.55),
        "hair": make_material("Mat_PatientHair", (0.17, 0.12, 0.09), metallic=0.0, roughness=0.75),
        "hair_0": make_material("Mat_PatientHair_0", (0.14, 0.10, 0.08), metallic=0.0, roughness=0.76),
        "hair_1": make_material("Mat_PatientHair_1", (0.34, 0.24, 0.16), metallic=0.0, roughness=0.74),
        "hair_2": make_material("Mat_PatientHair_2", (0.58, 0.58, 0.60), metallic=0.0, roughness=0.72),
        "gown": make_material("Mat_HospitalGown", (0.48, 0.73, 0.88), metallic=0.0, roughness=0.74),
        "rubber": make_material("Mat_RubberCaster", (0.09, 0.10, 0.12), metallic=0.05, roughness=0.72),
        "ecg_screen": make_textured_material("Mat_ECGMonitor", tex_dir / "ecg_screen.png", emissive=True, emission_strength=2.0),
        "red_alarm": make_material("Mat_RedAlarm", (0.95, 0.12, 0.12), emission=(1.0, 0.15, 0.15), emission_strength=3.6),
        "cyan_led": make_material("Mat_CyanStatus", (0.10, 0.75, 0.95), emission=(0.10, 0.82, 1.0), emission_strength=2.8),
        "exit_green": make_material("Mat_ExitSign", (0.08, 0.78, 0.32), emission=(0.10, 0.90, 0.38), emission_strength=2.6),
        "iv_bag": make_material("Mat_SalineBag", (0.85, 0.93, 0.98), metallic=0.0, roughness=0.14),
        "glass_window": make_material("Mat_DaylightWindow", (0.88, 0.95, 1.0), roughness=0.1, emission=(0.82, 0.93, 1.0), emission_strength=1.8),
        "crash_red": make_material("Mat_CrashCartRed", (0.82, 0.10, 0.14), metallic=0.18, roughness=0.26),
        "gas_o2": make_material("Mat_GasO2", (0.12, 0.68, 0.28), metallic=0.4, roughness=0.3),
        "gas_air": make_material("Mat_GasAir", (0.92, 0.76, 0.12), metallic=0.4, roughness=0.3),
        "gas_vac": make_material("Mat_GasVac", (0.95, 0.95, 0.95), metallic=0.4, roughness=0.3),
        "foliage": make_material("Mat_TreeFoliage", (0.16, 0.44, 0.20), metallic=0.0, roughness=0.82),
        "foliage_light": make_material("Mat_TreeFoliageLight", (0.24, 0.56, 0.26), metallic=0.0, roughness=0.80),
        "wood_trunk": make_material("Mat_TreeTrunk", (0.34, 0.23, 0.15), metallic=0.0, roughness=0.88),
        "soil": make_material("Mat_PlanterSoil", (0.20, 0.16, 0.13), metallic=0.0, roughness=0.92),
    }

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
    # Rejillas difusoras HVAC de flujo laminar en el pasillo
    for hx in [-5.0, 0.0, 5.0]:
        add_box(f"HVAC_DiffuserFrame_{hx}", (hx, 0.0, RZ - 0.015), (0.64, 0.64, 0.03), mats["steel"], bevel_width=0.005)
        add_box(f"HVAC_DiffuserCore_{hx}", (hx, 0.0, RZ - 0.028), (0.48, 0.48, 0.015), mats["dark_metal"], bevel_width=0.003)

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

    # 6. Cortinas Divisorias de Privacidad entre Cubículos
    for div_x in [-3.5, 3.5]:
        add_box(f"CurtainRail_North_{div_x}", (div_x, 5.5, RZ - 0.18), (0.04, 6.2, 0.04), mats["steel"], bevel_width=0.005)
        add_box(f"CurtainRail_South_{div_x}", (div_x, -5.5, RZ - 0.18), (0.04, 6.2, 0.04), mats["steel"], bevel_width=0.005)
        create_pleated_curtain(f"Curtain_North_{div_x}", div_x, 4.4, 8.6, 0.35, RZ - 0.20, mats["curtain"])
        create_pleated_curtain(f"Curtain_South_{div_x}", div_x, -8.6, -4.4, 0.35, RZ - 0.20, mats["curtain"])

    # 7. Estación de Control y Triaje de Enfermería Ampliada + Reloj Clínico Mural
    st_x, st_y = 9.8, 0.0
    add_box("NurseStation_Body", (st_x, st_y, 0.52), (1.3, 3.4, 1.04), mats["white_plastic"], bevel_width=0.02)
    add_box("NurseStation_FrontPanel", (st_x - 0.66, st_y, 0.50), (0.04, 3.2, 0.85), mats["teal_plastic"], bevel_width=0.01)
    add_box("NurseStation_Counter", (st_x, st_y, 1.06), (1.45, 3.6, 0.05), mats["steel"], bevel_width=0.01)

    # Reloj clínico digital en el muro Este sobre la central de enfermería
    add_box("Ward_ClockFrame", (x_east - 0.16, 0.0, 3.15), (0.06, 0.95, 0.34), mats["dark_metal"], bevel_width=0.01)
    add_3d_text("Ward_ClockDigits", "URGENCIAS", (x_east - 0.20, 0.0, 3.15), size=0.14, extrude=0.01, mat=mats["cyan_led"])

    for m_dy in [-0.75, 0.75]:
        add_box(f"Desk_Monitor_{m_dy}", (st_x - 0.20, st_y + m_dy, 1.28), (0.08, 0.52, 0.34), mats["dark_metal"], bevel_width=0.01)
        add_screen_plane(
            f"Desk_ScreenPlane_{m_dy}",
            (st_x - 0.25, st_y + m_dy, 1.28),
            0.46, 0.29,
            mats["ecg_screen"],
            rot_z=-math.pi / 2
        )
        # Silla ergonómica giratoria con respaldo de malla
        s_y = st_y + m_dy
        add_cylinder(f"NurseChair_Base_{m_dy}", (st_x + 0.42, s_y, 0.06), 0.28, 0.05, mats["dark_metal"])
        add_cylinder(f"NurseChair_Stem_{m_dy}", (st_x + 0.42, s_y, 0.26), 0.03, 0.36, mats["steel"])
        add_box(f"NurseChair_Seat_{m_dy}", (st_x + 0.42, s_y, 0.46), (0.45, 0.45, 0.08), mats["dark_metal"], bevel_width=0.015)
        add_box(f"NurseChair_Back_{m_dy}", (st_x + 0.62, s_y, 0.74), (0.06, 0.42, 0.48), mats["teal_plastic"], bevel_width=0.015)

    # 8. Carros de Paro Cardiorrespiratorio (ACLS Crash Carts)
    for cart_idx, (cx, cy) in enumerate([(-3.9, 7.8), (3.9, 7.8)]):
        add_box(f"CrashCart_Body_{cart_idx}", (cx, cy, 0.52), (0.72, 0.56, 0.88), mats["crash_red"], bevel_width=0.015)
        add_box(f"CrashCart_Top_{cart_idx}", (cx, cy, 0.98), (0.76, 0.60, 0.04), mats["steel"], bevel_width=0.01)
        # Desfibrilador bifásico con paletas
        add_box(f"CrashCart_Defib_{cart_idx}", (cx, cy, 1.14), (0.36, 0.30, 0.26), mats["dark_metal"], bevel_width=0.01)
        add_box(f"CrashCart_DefibScreen_{cart_idx}", (cx - 0.12, cy, 1.15), (0.02, 0.18, 0.14), mats["cyan_led"], bevel_width=0.002)
        add_cylinder(f"CrashCart_O2_{cart_idx}", (cx + 0.42, cy, 0.55), 0.07, 0.68, mats["gas_o2"])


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
