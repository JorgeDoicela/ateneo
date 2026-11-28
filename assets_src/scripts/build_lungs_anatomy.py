"""
Ateneo+ Respiratory System 3D Processor (Blender 5.2 CLI)
Procesa el modelo anatómico pulmonar de alta resolución (assets_src/raw_anatomy/human_lung.glb):
1. Separa las islas anatómicas reales en sub-mallas canónicas para raycasting y vista explosionada:
   - Pulmón Derecho (3 lóbulos): Lung_RUL, Lung_RML, Lung_RLL
   - Pulmón Izquierdo (2 lóbulos): Lung_LUL, Lung_LLL
   - Vía Aérea: Lung_Larynx, Lung_Trachea, Lung_Carina, Lung_Bronchus_Right, Lung_Bronchus_Left
   - Envolturas y Mecánica: Lung_Pleura_Right, Lung_Pleura_Left, Lung_Diaphragm, Lung_PulmonaryVessels
2. Optimiza texturas PBR 2K -> 1024px para mantener anatomy_lungs.glb <= 5 MB (PWA offline).
3. Exporta anatomy_lungs.blend, frontend/public/models/anatomy_lungs.glb y dos renders Cycles
   (ensamblado y vista explosionada al 85%) para verificación visual obligatoria.
"""

import os
import sys
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from hospital_builder.materials import get_principled_bsdf, srgb_tuple
from hospital_builder.mesh_kit import create_bezier_tube, finalize_mesh_object


# Vectores de despiece calibrados (Three.js Y-Up -> convertidos a Blender Z-Up en render de prueba)
LUNGS_EXPLODE_THREE = {
    "Lung_Larynx": (0.0, 0.96, 0.06),
    "Lung_Trachea": (0.0, 0.56, -0.02),
    "Lung_Carina": (0.0, 0.20, -0.06),
    "Lung_Bronchus_Right": (-0.52, 0.10, -0.14),
    "Lung_Bronchus_Left": (0.52, 0.10, -0.14),
    "Lung_RUL": (-0.82, 0.52, 0.12),
    "Lung_RML": (-0.98, -0.04, 0.42),
    "Lung_RLL": (-0.84, -0.46, -0.16),
    "Lung_LUL": (0.86, 0.44, 0.18),
    "Lung_LLL": (0.86, -0.46, -0.16),
    "Lung_PulmonaryVessels": (0.0, -0.06, 0.46),
    "Lung_Diaphragm": (0.0, -0.94, 0.05),
    "Lung_Pleura_Right": (-1.30, 0.06, 0.18),
    "Lung_Pleura_Left": (1.30, 0.06, 0.18),
}


def get_world_bbox(obj):
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    mx = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    return (mn + mx) * 0.5, (mx - mn), mn, mx


def join_objects(objs, target_name: str):
    objs = [o for o in objs if o is not None]
    if not objs:
        return None
    if len(objs) == 1:
        objs[0].name = target_name
        objs[0].data.name = target_name
        return objs[0]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = target_name
    joined.data.name = target_name
    return joined


def make_respiratory_material(
    name: str,
    srgb,
    roughness: float = 0.34,
    coat: float = 0.35,
    subsurface: float = 0.16,
    alpha: float = 1.0,
    emission_srgb=None,
    emission_strength: float = 0.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = get_principled_bsdf(mat)
    bsdf.inputs["Base Color"].default_value = srgb_tuple(srgb)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.14
    if "Subsurface Weight" in bsdf.inputs and subsurface > 0:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface
    if alpha < 1.0:
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    if emission_srgb and emission_strength > 0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = srgb_tuple(emission_srgb)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def optimize_embedded_textures(max_size: int = 1024):
    """Reduce texturas 2K/4K a 1024px para mantener el GLB ligero (< 5 MB) en PWA."""
    for img in list(bpy.data.images):
        if img.size[0] > max_size or img.size[1] > max_size:
            img.scale(min(img.size[0], max_size), min(img.size[1], max_size))
            try:
                img.pack()
            except Exception:
                pass


def build_diaphragm_mesh(name: str, x_span: float, y_center: float, z_base: float, mat):
    """Construye una cúpula diafragmática anatómica realista (hemidiafragma derecho más elevado por el hígado)."""
    bm = bmesh.new()
    nx, ny = 28, 18
    thickness = 0.045
    top_grid = []
    bot_grid = []

    for j in range(ny + 1):
        v = (j / ny) * 2.0 - 1.0  # -1..1 (anterior a posterior)
        row_t = []
        row_b = []
        for i in range(nx + 1):
            u = (i / nx) * 2.0 - 1.0  # -1..1 (derecha -X a izquierda +X)
            r2 = u * u + v * v
            # Contorno elíptico-reniforme suave del borde costal
            ang = math.atan2(v, u)
            r_norm = min(1.0, math.hypot(u, v))
            # Escotadura vertebral posterior suave
            spine_indent = 0.16 * max(0.0, v) * math.exp(-(u * u) * 8.0)
            rad_eff = max(0.05, r_norm * (1.0 - spine_indent))

            px = math.cos(ang) * rad_eff * (x_span * 0.56)
            py = y_center + math.sin(ang) * rad_eff * (x_span * 0.34)

            # Doble domo fisiológico: derecho (-X) más alto que izquierdo (+X), depresión central cardíaca
            dome_r = math.exp(-((u + 0.45) ** 2 * 3.4 + (v + 0.05) ** 2 * 2.8)) * 0.28
            dome_l = math.exp(-((u - 0.45) ** 2 * 3.4 + (v + 0.05) ** 2 * 2.8)) * 0.21
            arch = max(0.0, 1.0 - r2 * 0.92) * 0.12
            pz = z_base + dome_r + dome_l + arch - (r_norm ** 2) * 0.12

            row_t.append(bm.verts.new((px, py, pz)))
            row_b.append(bm.verts.new((px, py, pz - thickness)))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    for j in range(ny):
        for i in range(nx):
            bm.faces.new((top_grid[j][i], top_grid[j][i + 1], top_grid[j + 1][i + 1], top_grid[j + 1][i]))
            bm.faces.new((bot_grid[j][i], bot_grid[j + 1][i], bot_grid[j + 1][i + 1], bot_grid[j][i + 1]))

    # Cerrar borde perimetral
    for i in range(nx):
        bm.faces.new((top_grid[0][i], bot_grid[0][i], bot_grid[0][i + 1], top_grid[0][i + 1]))
        bm.faces.new((top_grid[ny][i], top_grid[ny][i + 1], bot_grid[ny][i + 1], bot_grid[ny][i]))
    for j in range(ny):
        bm.faces.new((top_grid[j][0], top_grid[j + 1][0], bot_grid[j + 1][0], bot_grid[j][0]))
        bm.faces.new((top_grid[j][nx], bot_grid[j][nx], bot_grid[j + 1][nx], top_grid[j + 1][nx]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finalize_mesh_object(name, bm, (0.0, 0.0, 0.0), mat, smooth=True)


def create_pleura_shell(name: str, source_lobes, scale_factor: float, mat):
    """Genera una membrana pleural translúcida envolviendo suavemente los lóbulos de un hemitórax."""
    valid = [o for o in source_lobes if o is not None]
    if not valid:
        return None
    all_pts = []
    for o in valid:
        all_pts.extend([o.matrix_world @ Vector(c) for c in o.bound_box])
    mn = Vector((min(p.x for p in all_pts), min(p.y for p in all_pts), min(p.z for p in all_pts)))
    mx = Vector((max(p.x for p in all_pts), max(p.y for p in all_pts), max(p.z for p in all_pts)))
    ctr = (mn + mx) * 0.5
    sz = (mx - mn) * 0.5 * scale_factor

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in bm.verts:
        # Perfil cónico-pulmonar (ápice más estrecho arriba, base cóncava abajo)
        taper = 1.0 - max(0.0, v.co.z) * 0.34
        v.co.x *= sz.x * taper
        v.co.y *= sz.y * (0.92 - max(0.0, v.co.z) * 0.18)
        v.co.z *= sz.z
        if v.co.z < -sz.z * 0.55:
            # Concavidad diafragmática basal
            r_xy = math.hypot(v.co.x / max(sz.x, 1e-3), v.co.y / max(sz.y, 1e-3))
            v.co.z += max(0.0, 1.0 - r_xy) * 0.08
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finalize_mesh_object(name, bm, ctr, mat, smooth=True)


def render_preview(out_path: Path, cam_loc, cam_target, lens=42, samples=16):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1040
    scene.render.resolution_y = 760
    scene.render.filepath = str(out_path)

    world = bpy.data.worlds.get("LungsPreviewWorld") or bpy.data.worlds.new("LungsPreviewWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.87, 0.91, 0.95, 1.0)
        bg.inputs["Strength"].default_value = 0.72

    for o in list(bpy.data.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)

    for lname, lpos, lenergy, lcolor in [
        ("KeyLight", (3.8, -4.6, 2.8), 420, (1.0, 0.97, 0.95)),
        ("FillLight", (-3.8, -3.2, 1.2), 200, (0.86, 0.94, 1.0)),
        ("RimLight", (0.2, 4.0, 2.8), 260, (0.90, 0.96, 1.0)),
    ]:
        ldata = bpy.data.lights.new(name=lname, type="AREA")
        ldata.energy = lenergy
        ldata.color = lcolor
        ldata.size = 2.2
        lobj = bpy.data.objects.new(name=lname, object_data=ldata)
        scene.collection.objects.link(lobj)
        lobj.location = lpos
        lobj.rotation_euler = (Vector(cam_target) - Vector(lpos)).to_track_quat("-Z", "Y").to_euler()

    cam_data = bpy.data.cameras.new("LungsCam")
    cam_data.lens = lens
    cam_obj = bpy.data.objects.new("LungsCam", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = cam_loc
    cam_obj.rotation_euler = (Vector(cam_target) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    bpy.ops.render.render(write_still=True)


def build_lungs_anatomy(raw_glb: Path, blend_out: Path, glb_out: Path, preview_assembled: Path, preview_exploded: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # 1. Importar modelo pulmonar anatómico real
    bpy.ops.import_scene.gltf(filepath=str(raw_glb))

    orig_meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not orig_meshes:
        raise RuntimeError(f"No se encontraron mallas en {raw_glb}")

    # Limpiar jerarquías y aplicar transformaciones
    bpy.ops.object.select_all(action="DESELECT")
    for m in orig_meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = orig_meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)

    # 2. Separar por islas desconectadas reales (conservando origen part01=vías aéreas vs part02=parénquima)
    airway_islands = []
    parenchyma_islands = []
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            continue
        is_part1 = "part01" in o.name.lower()
        before_set = set(bpy.data.objects)
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.mesh.separate(type="LOOSE")
        new_objs = [x for x in bpy.data.objects if x.type == "MESH" and (x == o or x not in before_set)]
        if is_part1:
            airway_islands.extend(new_objs)
        else:
            parenchyma_islands.extend(new_objs)

    # 3. Clasificar islas de parénquima en los 5 lóbulos anatómicos reales
    right_lung_parts = [m for m in parenchyma_islands if get_world_bbox(m)[0].x < 0.0]
    left_lung_parts = [m for m in parenchyma_islands if get_world_bbox(m)[0].x >= 0.0]

    # Pulmón derecho (3 lóbulos: RUL más alto en Z, RML más anterior/medial, RLL inferior-posterior)
    right_sorted_z = sorted(right_lung_parts, key=lambda m: -get_world_bbox(m)[0].z)
    rul_parts = right_sorted_z[:1]
    rem_right = right_sorted_z[1:]
    # Entre los restantes derechos, el más grande/lateral-posterior es RLL y los anteriores/mediales RML
    rem_right_sorted = sorted(rem_right, key=lambda m: -len(m.data.polygons))
    rll_parts = rem_right_sorted[:1]
    rml_parts = rem_right_sorted[1:] if len(rem_right_sorted) > 1 else []

    # Pulmón izquierdo (2 lóbulos: LUL superior/anterior con língula, LLL inferior/posterior)
    left_sorted_poly = sorted(left_lung_parts, key=lambda m: -len(m.data.polygons))
    lll_parts = left_sorted_poly[:1]
    lul_parts = left_sorted_poly[1:]

    # 4. Clasificar islas de vía aérea (Tráquea, Laringe, Bronquio Derecho, Bronquio Izquierdo)
    trachea_parts = []
    larynx_parts = []
    bronchus_r_parts = []
    bronchus_l_parts = []

    for m in airway_islands:
        ctr, sz, mn, mx = get_world_bbox(m)
        if ctr.x <= -0.020:
            bronchus_r_parts.append(m)
        elif ctr.x >= 0.020:
            bronchus_l_parts.append(m)
        else:
            # Central: el cilindro más largo vertical es la tráquea; las piezas superiores la laringe/tiroides
            if sz.z > 0.14:
                trachea_parts.append(m)
            else:
                larynx_parts.append(m)

    # Unir cada grupo en su sub-malla canónica
    canon = {}
    groups = [
        ("Lung_RUL", rul_parts),
        ("Lung_RML", rml_parts),
        ("Lung_RLL", rll_parts),
        ("Lung_LUL", lul_parts),
        ("Lung_LLL", lll_parts),
        ("Lung_Trachea", trachea_parts),
        ("Lung_Larynx", larynx_parts),
        ("Lung_Bronchus_Right", bronchus_r_parts),
        ("Lung_Bronchus_Left", bronchus_l_parts),
    ]
    for name, parts in groups:
        obj = join_objects(parts, name)
        if obj is not None:
            canon[name] = obj
            print(f"CANON {name:22s}: {len(obj.data.polygons):6d} polys")

    # 5. Centrar en (0, 0, 0) y normalizar altura a ~2.25 m
    all_objs = list(canon.values())
    all_corners = []
    for o in all_objs:
        all_corners.extend([o.matrix_world @ Vector(c) for c in o.bound_box])
    g_min = Vector((min(c.x for c in all_corners), min(c.y for c in all_corners), min(c.z for c in all_corners)))
    g_max = Vector((max(c.x for c in all_corners), max(c.y for c in all_corners), max(c.z for c in all_corners)))
    g_center = (g_min + g_max) * 0.5
    g_size = g_max - g_min
    scale_factor = 2.25 / max(g_size.x, g_size.y, g_size.z, 1e-4)

    bpy.ops.object.select_all(action="DESELECT")
    for o in all_objs:
        o.location -= g_center
        o.select_set(True)
    bpy.context.view_layer.objects.active = all_objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    for o in all_objs:
        o.scale = (scale_factor, scale_factor, scale_factor)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Optimizar texturas embebidas 2K -> 1024px manteniendo el detalle PBR fotorrealista original
    optimize_embedded_textures(max_size=1024)

    # Asegurar sombreado suave en todas las mallas
    for o in all_objs:
        for p in o.data.polygons:
            p.use_smooth = True

    # 6. Construir estructuras complementarias anatómicas calibradas con los centroides reales
    c_tr, s_tr, mn_tr, mx_tr = get_world_bbox(canon["Lung_Trachea"])
    c_br, _, _, _ = get_world_bbox(canon["Lung_Bronchus_Right"])
    c_bl, _, _, _ = get_world_bbox(canon["Lung_Bronchus_Left"])

    r_lobes = [canon.get("Lung_RUL"), canon.get("Lung_RML"), canon.get("Lung_RLL")]
    l_lobes = [canon.get("Lung_LUL"), canon.get("Lung_LLL")]
    all_lobes = [o for o in (r_lobes + l_lobes) if o is not None]
    lobe_corners = [o.matrix_world @ Vector(c) for o in all_lobes for c in o.bound_box]
    lobe_min = Vector((min(c.x for c in lobe_corners), min(c.y for c in lobe_corners), min(c.z for c in lobe_corners)))
    lobe_max = Vector((max(c.x for c in lobe_corners), max(c.y for c in lobe_corners), max(c.z for c in lobe_corners)))

    # 6A. Carina traqueal (bifurcación entre tráquea y bronquios principales)
    mat_carina = make_respiratory_material("Mat_Lung_Carina", (0.85, 0.68, 0.62), roughness=0.34, coat=0.35)
    carina_pos = Vector(((c_br.x + c_bl.x) * 0.5, (c_br.y + c_bl.y) * 0.5, (c_br.z + c_bl.z) * 0.5 + 0.04))
    carina_parts = [
        create_bezier_tube("Carina_R", [carina_pos + Vector((0, 0, 0.12)), carina_pos, c_br], bevel_radius=0.040, mat=mat_carina, resolution=5, bevel_res=5),
        create_bezier_tube("Carina_L", [carina_pos + Vector((0, 0, 0.12)), carina_pos, c_bl], bevel_radius=0.038, mat=mat_carina, resolution=5, bevel_res=5),
    ]
    canon["Lung_Carina"] = join_objects(carina_parts, "Lung_Carina")

    # 6B. Hilio y Vasos Pulmonares (Arterias pulmonares azul violáceo + Venas pulmonares rojo arterial)
    mat_pa = make_respiratory_material("Mat_Lung_PulmArtery", (0.24, 0.31, 0.58), roughness=0.26, coat=0.45)
    mat_pv = make_respiratory_material("Mat_Lung_PulmVein", (0.76, 0.17, 0.19), roughness=0.26, coat=0.45)
    hilum_z = (lobe_min.z + lobe_max.z) * 0.5 + 0.06
    hilum_y = (lobe_min.y + lobe_max.y) * 0.5 - 0.05
    vessels_parts = [
        create_bezier_tube("PA_Right", [Vector((0.0, hilum_y - 0.10, hilum_z + 0.04)), Vector((-0.18, hilum_y - 0.04, hilum_z + 0.06)), Vector((-0.36, hilum_y + 0.02, hilum_z + 0.02))], bevel_radius=0.042, mat=mat_pa, resolution=5, bevel_res=5),
        create_bezier_tube("PA_Left", [Vector((0.0, hilum_y - 0.10, hilum_z + 0.04)), Vector((0.18, hilum_y - 0.04, hilum_z + 0.07)), Vector((0.36, hilum_y + 0.02, hilum_z + 0.04))], bevel_radius=0.040, mat=mat_pa, resolution=5, bevel_res=5),
        create_bezier_tube("PV_Right", [Vector((0.0, hilum_y - 0.02, hilum_z - 0.08)), Vector((-0.19, hilum_y + 0.02, hilum_z - 0.06)), Vector((-0.38, hilum_y + 0.04, hilum_z - 0.10))], bevel_radius=0.036, mat=mat_pv, resolution=5, bevel_res=5),
        create_bezier_tube("PV_Left", [Vector((0.0, hilum_y - 0.02, hilum_z - 0.08)), Vector((0.19, hilum_y + 0.02, hilum_z - 0.06)), Vector((0.38, hilum_y + 0.04, hilum_z - 0.09))], bevel_radius=0.036, mat=mat_pv, resolution=5, bevel_res=5),
    ]
    canon["Lung_PulmonaryVessels"] = join_objects(vessels_parts, "Lung_PulmonaryVessels")

    # 6C. Cúpula Diafragmática Muscular (estilizada justo bajo las bases pulmonares)
    mat_diaphragm = make_respiratory_material("Mat_Lung_Diaphragm", (0.56, 0.22, 0.23), roughness=0.42, coat=0.22, subsurface=0.16)
    canon["Lung_Diaphragm"] = build_diaphragm_mesh(
        "Lung_Diaphragm",
        x_span=(lobe_max.x - lobe_min.x) * 0.94,
        y_center=(lobe_min.y + lobe_max.y) * 0.5,
        z_base=lobe_min.z - 0.14,
        mat=mat_diaphragm,
    )

    # 6D. Envolturas Pleurales Translúcidas (Visceral/Parietal para enseñanza de neumotórax y derrame)
    mat_pleura = make_respiratory_material("Mat_Lung_Pleura", (0.66, 0.85, 0.96), roughness=0.15, coat=0.60, subsurface=0.0, alpha=0.22)
    canon["Lung_Pleura_Right"] = create_pleura_shell("Lung_Pleura_Right", r_lobes, scale_factor=1.06, mat=mat_pleura)
    canon["Lung_Pleura_Left"] = create_pleura_shell("Lung_Pleura_Left", l_lobes, scale_factor=1.06, mat=mat_pleura)

    # 7. Guardar .blend y exportar GLB estándar PWA (export_yup=True, sin Draco externo)
    os.makedirs(blend_out.parent, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print(f"Archivo .blend guardado: {blend_out}")

    os.makedirs(glb_out.parent, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(glb_out),
        export_format="GLB",
        use_selection=False,
        export_apply=True,
        export_yup=True,
        export_image_format="JPEG",
        export_image_quality=85,
    )
    glb_mb = glb_out.stat().st_size / (1024 * 1024)
    print(f"GLB respiratorio exportado: {glb_out} ({glb_mb:.2f} MB)")

    # 8. Render de verificación 1: Sistema Respiratorio Ensamblado (ocultar pleura para ver textura pulmonar nítida)
    for p_name in ("Lung_Pleura_Right", "Lung_Pleura_Left"):
        if p_name in canon and canon[p_name]:
            canon[p_name].hide_render = True
    render_preview(preview_assembled, cam_loc=(0.25, -4.1, 0.15), cam_target=(0.0, 0.0, -0.05), lens=44, samples=16)
    print(f"Render ensamblado guardado: {preview_assembled}")

    # 9. Render de verificación 2: Vista Explosionada al 85% (mostrando todas las secciones separadas)
    k = 0.85
    for name, obj in canon.items():
        if obj and name in LUNGS_EXPLODE_THREE:
            tx, ty, tz = LUNGS_EXPLODE_THREE[name]
            obj.location.x += tx * k
            obj.location.y += (-tz) * k
            obj.location.z += ty * k
    render_preview(preview_exploded, cam_loc=(0.9, -6.2, 0.55), cam_target=(0.0, 0.0, -0.05), lens=40, samples=16)
    print(f"Render explosionado guardado: {preview_exploded}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent.parent
    raw_glb = root / "assets_src" / "raw_anatomy" / "human_lung.glb"
    blend_out = root / "assets_src" / "blender" / "anatomy_lungs.blend"
    glb_out = root / "frontend" / "public" / "models" / "anatomy_lungs.glb"
    preview_assembled = root / "assets_src" / "blender" / "preview_lungs.png"
    preview_exploded = root / "assets_src" / "blender" / "preview_lungs_exploded.png"

    build_lungs_anatomy(raw_glb, blend_out, glb_out, preview_assembled, preview_exploded)
