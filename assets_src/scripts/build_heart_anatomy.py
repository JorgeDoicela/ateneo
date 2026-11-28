"""
Ateneo+ Heart Anatomy 3D Processor (Blender 5.2 CLI)
Procesa el modelo anatómico médico BodyParts3D (CC BY 4.0) en assets_src/raw_anatomy/organui_heart.glb:
1. Normaliza escala, centra el órgano en (0, 0, 0) y aplica transformaciones.
2. Mapea sub-mallas a nombres canónicos inmutables para raycasting en Three.js:
   - Heart_Myocardium, Heart_LV, Heart_RV, Heart_LA, Heart_RA, Heart_Septum
   - Heart_Aorta, Heart_PulmonaryArtery, Heart_VenaCavaSup, Heart_VenaCavaInf
   - Heart_Coronary_LAD, Heart_Coronary_LCx, Heart_Coronary_RCA
   - Heart_Valve_Mitral, Heart_Valve_Aortic, Heart_Valve_Tricuspid, Heart_Valve_Pulmonary
   - Heart_Conduction_System
3. Genera texturas orgánicas PBR de fibras miocárdicas y aplica Principled BSDF húmedo (clearcoat).
4. Exporta anatomy_heart.blend, frontend/public/models/anatomy_heart.glb y render de verificación Cycles.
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

from hospital_builder.materials import get_principled_bsdf, srgb_tuple
from hospital_builder.mesh_kit import create_bezier_tube, finalize_mesh_object


def generate_myocardium_textures(tex_dir: Path):
    """Genera textura orgánica PBR (albedo + roughness) de fibras miocárdicas vasculares."""
    os.makedirs(tex_dir, exist_ok=True)
    W, H = 512, 512
    np.random.seed(42)

    u = np.linspace(0, 10 * math.pi, W, dtype=np.float32)
    v = np.linspace(0, 10 * math.pi, H, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # Estriaciones musculares oblicuas (fibras helicoidales del miocardio)
    fibers = (
        np.sin(uu * 2.2 + vv * 1.4 + np.sin(vv * 0.7) * 1.8) * 0.5 + 0.5
    ) * 0.10
    micro_grain = np.random.normal(0.0, 0.018, (H, W)).astype(np.float32)
    capillary_veins = np.exp(-((np.sin(uu * 0.8 - vv * 1.1) ** 2) * 32.0)) * 0.08

    # Tono miocárdico anatómico realista (rojo carmesí profundo con leve grasa epicárdica sutil)
    r = np.clip(0.56 + fibers * 0.65 + micro_grain - capillary_veins * 0.4, 0.28, 0.78)
    g = np.clip(0.14 + fibers * 0.25 + micro_grain * 0.5 - capillary_veins * 0.2, 0.05, 0.30)
    b = np.clip(0.13 + fibers * 0.20 + micro_grain * 0.5 + capillary_veins * 0.15, 0.05, 0.28)

    albedo_rgba = np.dstack([r, g, b, np.ones((H, W), dtype=np.float32)])
    albedo_path = tex_dir / "heart_myocardium_albedo.png"
    img = bpy.data.images.new("Heart_Myo_Albedo", width=W, height=H, alpha=True)
    img.pixels.foreach_set(albedo_rgba.flatten())
    img.filepath_raw = str(albedo_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)

    # Roughness húmedo pericárdico (0.22 a 0.38)
    rough_v = np.clip(0.28 + (0.08 - fibers * 0.6) + micro_grain, 0.18, 0.42)
    rough_rgba = np.dstack([rough_v, rough_v, rough_v, np.ones((H, W), dtype=np.float32)])
    rough_path = tex_dir / "heart_myocardium_roughness.png"
    img_r = bpy.data.images.new("Heart_Myo_Rough", width=W, height=H, alpha=True)
    img_r.pixels.foreach_set(rough_rgba.flatten())
    img_r.filepath_raw = str(rough_path)
    img_r.file_format = "PNG"
    img_r.save()
    bpy.data.images.remove(img_r)

    return albedo_path, rough_path


def make_organic_material(
    name: str,
    base_srgb,
    roughness: float = 0.28,
    coat: float = 0.45,
    subsurface: float = 0.18,
    metallic: float = 0.0,
    emissive_srgb=None,
    emissive_strength: float = 0.0,
    albedo_path: Path = None,
    rough_path: Path = None,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = get_principled_bsdf(mat)

    if albedo_path and albedo_path.exists():
        tex_img = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(albedo_path), check_existing=True)
        img.pack()
        tex_img.image = img
        nt.links.new(tex_img.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = srgb_tuple(base_srgb)

    if rough_path and rough_path.exists():
        tex_r = nt.nodes.new("ShaderNodeTexImage")
        img_r = bpy.data.images.load(str(rough_path), check_existing=True)
        img_r.colorspace_settings.name = "Non-Color"
        img_r.pack()
        tex_r.image = img_r
        nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = roughness

    bsdf.inputs["Metallic"].default_value = metallic

    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.12
    if "Subsurface Weight" in bsdf.inputs and subsurface > 0:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface
    if emissive_srgb and emissive_strength > 0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = srgb_tuple(emissive_srgb)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emissive_strength

    return mat


def get_world_bbox_center_and_size(obj):
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    min_v = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    max_v = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    return (min_v + max_v) * 0.5, (max_v - min_v), min_v, max_v


def create_valve_ring(name: str, center: Vector, radius: float, normal_axis: Vector, mat):
    """Crea una válvula anatómica detallada (anillo fibroso + 3 valvas cónicas internas)."""
    bm = bmesh.new()
    segs = 28
    ring_thick = radius * 0.16

    # Anillo fibroso (toroide)
    minor_segs = 10
    ring_verts = []
    for i in range(segs):
        theta = (i / segs) * 2.0 * math.pi
        ct, st = math.cos(theta), math.sin(theta)
        loop = []
        for j in range(minor_segs):
            phi = (j / minor_segs) * 2.0 * math.pi
            r_local = radius + math.cos(phi) * ring_thick
            z_local = math.sin(phi) * ring_thick
            v = bm.verts.new((ct * r_local, st * r_local, z_local))
            loop.append(v)
        ring_verts.append(loop)

    for i in range(segs):
        ni = (i + 1) % segs
        for j in range(minor_segs):
            nj = (j + 1) % minor_segs
            bm.faces.new((
                ring_verts[i][j],
                ring_verts[ni][j],
                ring_verts[ni][nj],
                ring_verts[i][nj],
            ))

    # Valvas internas ligeramente abombadas hacia el centro
    v_center = bm.verts.new((0.0, 0.0, ring_thick * 0.55))
    inner_ring = []
    for i in range(segs):
        theta = (i / segs) * 2.0 * math.pi
        cusp_wave = 0.85 + 0.15 * abs(math.sin(theta * 1.5))
        v = bm.verts.new((math.cos(theta) * radius * 0.92 * cusp_wave, math.sin(theta) * radius * 0.92 * cusp_wave, 0.0))
        inner_ring.append(v)
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((inner_ring[i], inner_ring[ni], v_center))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = finalize_mesh_object(name, bm, center, mat, smooth=True)
    rot_quat = Vector((0, 0, 1)).rotation_difference(normal_axis.normalized())
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = rot_quat
    return obj


def join_objects(objs, target_name: str):
    if not objs:
        return None
    if len(objs) == 1:
        objs[0].name = target_name
        return objs[0]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = target_name
    return joined


def apply_box_uv_projection(obj, scale: float = 0.6):
    """Genera coordenadas UV limpias por proyección triplanar/box en bmesh para texturas PBR."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ax >= ay and ax >= az:
                loop[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                loop[uv_layer].uv = (co.x * scale, co.z * scale)
    bm.to_mesh(obj.data)
    bm.free()


def build_heart_anatomy(raw_glb: Path, tex_dir: Path, blend_out: Path, glb_out: Path, preview_out: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)

    albedo_path, rough_path = generate_myocardium_textures(tex_dir)

    # 1. Importar modelo anatómico médico real BodyParts3D
    bpy.ops.import_scene.gltf(filepath=str(raw_glb))

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No se encontraron mallas en {raw_glb}")

    # Limpiar jerarquías vacías y aplicar transformaciones al espacio mundial
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Eliminar Empties sobrantes
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)

    # 2. Calcular centro global y normalizar altura a ~2.10 m centrado en (0, 0, 0)
    all_corners = []
    for m in meshes:
        all_corners.extend([m.matrix_world @ Vector(c) for c in m.bound_box])
    g_min = Vector((min(c.x for c in all_corners), min(c.y for c in all_corners), min(c.z for c in all_corners)))
    g_max = Vector((max(c.x for c in all_corners), max(c.y for c in all_corners), max(c.z for c in all_corners)))
    g_center = (g_min + g_max) * 0.5
    g_size = g_max - g_min
    max_dim = max(g_size.x, g_size.y, g_size.z, 1e-4)
    scale_factor = 2.15 / max_dim

    for m in meshes:
        m.location -= g_center
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    for m in meshes:
        m.scale = (scale_factor, scale_factor, scale_factor)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # 3. Mapear y unir sub-mallas a nombres canónicos de Ateneo+
    by_name = {o.name: o for o in bpy.data.objects if o.type == "MESH"}

    aorta_parts = [by_name[k] for k in ("ascending-aorta", "aortic-arch") if k in by_name]
    aorta_obj = join_objects(aorta_parts, "Heart_Aorta")

    rename_map = {
        "ventricular-wall": "Heart_Myocardium",
        "left-ventricle": "Heart_LV",
        "right-ventricle": "Heart_RV",
        "left-atrium": "Heart_LA",
        "right-atrium": "Heart_RA",
        "pulmonary-trunk": "Heart_PulmonaryArtery",
        "superior-vena-cava": "Heart_VenaCavaSup",
        "left-coronary": "Heart_Coronary_LAD",
        "right-coronary": "Heart_Coronary_RCA",
    }
    for old_name, new_name in rename_map.items():
        if old_name in by_name:
            by_name[old_name].name = new_name

    # Re-indexar por nombres canónicos
    canon = {o.name: o for o in bpy.data.objects if o.type == "MESH"}

    # 4. Crear materiales PBR orgánicos de alta fidelidad
    mat_myo = make_organic_material(
        "Mat_Heart_Myocardium",
        (0.58, 0.14, 0.14),
        roughness=0.28,
        coat=0.45,
        subsurface=0.22,
        albedo_path=albedo_path,
        rough_path=rough_path,
    )
    mat_lv = make_organic_material("Mat_Heart_LV", (0.64, 0.13, 0.15), roughness=0.26, coat=0.42, subsurface=0.20)
    mat_rv = make_organic_material("Mat_Heart_RV", (0.50, 0.15, 0.22), roughness=0.29, coat=0.38, subsurface=0.18)
    mat_la = make_organic_material("Mat_Heart_LA", (0.68, 0.18, 0.20), roughness=0.27, coat=0.40, subsurface=0.20)
    mat_ra = make_organic_material("Mat_Heart_RA", (0.44, 0.17, 0.28), roughness=0.30, coat=0.36, subsurface=0.16)
    mat_septum = make_organic_material("Mat_Heart_Septum", (0.55, 0.15, 0.16), roughness=0.32, coat=0.30, subsurface=0.15)
    mat_aorta = make_organic_material("Mat_Heart_Aorta", (0.78, 0.16, 0.15), roughness=0.24, coat=0.50, subsurface=0.16)
    mat_pulm = make_organic_material("Mat_Heart_Pulmonary", (0.24, 0.30, 0.56), roughness=0.27, coat=0.42, subsurface=0.14)
    mat_vena = make_organic_material("Mat_Heart_VenaCava", (0.18, 0.25, 0.50), roughness=0.28, coat=0.40, subsurface=0.12)
    mat_coronary = make_organic_material(
        "Mat_Heart_Coronary",
        (0.86, 0.10, 0.10),
        roughness=0.20,
        coat=0.65,
        subsurface=0.10,
    )
    mat_valve = make_organic_material("Mat_Heart_Valve", (0.91, 0.87, 0.82), roughness=0.22, coat=0.55, subsurface=0.25)
    mat_conduction = make_organic_material(
        "Mat_Heart_Conduction",
        (0.98, 0.78, 0.14),
        roughness=0.25,
        coat=0.30,
        subsurface=0.0,
        emissive_srgb=(1.0, 0.78, 0.15),
        emissive_strength=2.2,
    )

    mat_assign = {
        "Heart_Myocardium": mat_myo,
        "Heart_LV": mat_lv,
        "Heart_RV": mat_rv,
        "Heart_LA": mat_la,
        "Heart_RA": mat_ra,
        "Heart_Aorta": mat_aorta,
        "Heart_PulmonaryArtery": mat_pulm,
        "Heart_VenaCavaSup": mat_vena,
        "Heart_Coronary_LAD": mat_coronary,
        "Heart_Coronary_RCA": mat_coronary,
    }

    for obj_name, mat in mat_assign.items():
        obj = canon.get(obj_name)
        if obj:
            obj.data.materials.clear()
            obj.data.materials.append(mat)
            if obj_name == "Heart_Myocardium":
                apply_box_uv_projection(obj, scale=0.85)
            # Suavizado orgánico de normales
            for poly in obj.data.polygons:
                poly.use_smooth = True

    # 5. Calcular centroides reales de cámaras para situar estructuras complementarias con precisión anatómica
    c_lv, s_lv, min_lv, max_lv = get_world_bbox_center_and_size(canon["Heart_LV"])
    c_rv, s_rv, min_rv, max_rv = get_world_bbox_center_and_size(canon["Heart_RV"])
    c_la, s_la, min_la, max_la = get_world_bbox_center_and_size(canon["Heart_LA"])
    c_ra, s_ra, min_ra, max_ra = get_world_bbox_center_and_size(canon["Heart_RA"])
    c_ao, _, _, _ = get_world_bbox_center_and_size(canon["Heart_Aorta"])
    c_pa, _, _, _ = get_world_bbox_center_and_size(canon["Heart_PulmonaryArtery"])

    # 5A. Vena Cava Inferior (ingresa por polo posteroinferior de AD)
    ivc_start = Vector((c_ra.x - 0.04, c_ra.y + 0.06, min_ra.z - 0.42))
    ivc_mid = Vector((c_ra.x - 0.02, c_ra.y + 0.04, min_ra.z - 0.14))
    ivc_end = Vector((c_ra.x, c_ra.y + 0.02, c_ra.z - 0.10))
    create_bezier_tube("Heart_VenaCavaInf", [ivc_start, ivc_mid, ivc_end], bevel_radius=0.135, mat=mat_vena, resolution=6, bevel_res=6)

    # 5B. Arteria Coronaria Circunfleja (surco AV izquierdo rodeando pared lateral del VI)
    lcx_pts = [
        Vector((c_la.x * 0.55 + c_lv.x * 0.45, min_lv.y + 0.02, (c_la.z + c_lv.z) * 0.5 + 0.12)),
        Vector((max_lv.x + 0.04, c_lv.y - 0.05, (c_la.z + c_lv.z) * 0.5 + 0.02)),
        Vector((max_lv.x + 0.02, max_lv.y - 0.06, c_lv.z + 0.04)),
        Vector((c_lv.x + 0.12, max_lv.y + 0.04, c_lv.z - 0.18)),
    ]
    create_bezier_tube("Heart_Coronary_LCx", lcx_pts, bevel_radius=0.024, mat=mat_coronary, resolution=6, bevel_res=4)

    # 5C. Tabique Interventricular (plano fibromuscular entre VI y VD)
    septum_center = (c_lv + c_rv) * 0.5
    bm_sep = bmesh.new()
    bmesh.ops.create_icosphere(bm_sep, subdivisions=3, radius=1.0)
    for v in bm_sep.verts:
        v.co.x *= 0.08
        v.co.y *= 0.28
        v.co.z *= 0.36
    bmesh.ops.recalc_face_normals(bm_sep, faces=bm_sep.faces)
    finalize_mesh_object("Heart_Septum", bm_sep, septum_center, mat_septum, smooth=True)

    # 5D. Cuatro Válvulas Cardíacas en los planos anatómicos exactos entre cavidades/vasos
    create_valve_ring("Heart_Valve_Mitral", (c_la + c_lv) * 0.5, radius=0.145, normal_axis=(c_lv - c_la), mat=mat_valve)
    create_valve_ring("Heart_Valve_Tricuspid", (c_ra + c_rv) * 0.5, radius=0.155, normal_axis=(c_rv - c_ra), mat=mat_valve)
    create_valve_ring("Heart_Valve_Aortic", (c_lv * 0.6 + c_ao * 0.4), radius=0.120, normal_axis=(c_ao - c_lv), mat=mat_valve)
    create_valve_ring("Heart_Valve_Pulmonary", (c_rv * 0.6 + c_pa * 0.4), radius=0.125, normal_axis=(c_pa - c_rv), mat=mat_valve)

    # 5E. Sistema de Conducción Eléctrica (Nodo SA -> Tractos -> Nodo AV -> Haz de His -> Purkinje)
    sa_pos = Vector((c_ra.x - 0.10, c_ra.y, max_ra.z - 0.12))
    av_pos = Vector(((c_ra.x + c_lv.x) * 0.5, (c_ra.y + c_lv.y) * 0.5, (c_ra.z + c_rv.z) * 0.5))
    his_mid = septum_center + Vector((0.0, 0.0, 0.08))
    lv_apex = Vector((c_lv.x + 0.08, c_lv.y - 0.02, min_lv.z + 0.16))
    rv_apex = Vector((c_rv.x - 0.08, c_rv.y - 0.02, min_rv.z + 0.18))

    cond_parts = [
        create_bezier_tube("Cond_SA_AV", [sa_pos, (sa_pos + av_pos) * 0.5 + Vector((-0.08, -0.05, 0.05)), av_pos], bevel_radius=0.018, mat=mat_conduction, resolution=5, bevel_res=3),
        create_bezier_tube("Cond_His_Left", [av_pos, his_mid, lv_apex, Vector((max_lv.x - 0.06, c_lv.y, c_lv.z + 0.05))], bevel_radius=0.016, mat=mat_conduction, resolution=5, bevel_res=3),
        create_bezier_tube("Cond_His_Right", [av_pos, his_mid, rv_apex, Vector((min_rv.x + 0.06, c_rv.y, c_rv.z + 0.05))], bevel_radius=0.016, mat=mat_conduction, resolution=5, bevel_res=3),
    ]
    # Esferas nodales SA y AV
    for n_name, n_pos, n_rad in [("Node_SA", sa_pos, 0.048), ("Node_AV", av_pos, 0.044)]:
        bm_n = bmesh.new()
        bmesh.ops.create_uvsphere(bm_n, u_segments=14, v_segments=10, radius=n_rad)
        n_obj = finalize_mesh_object(n_name, bm_n, n_pos, mat_conduction, smooth=True)
        cond_parts.append(n_obj)
    join_objects(cond_parts, "Heart_Conduction_System")

    # 6. Guardar .blend y exportar GLB estándar PWA (export_yup=True)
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
    )
    glb_size_mb = glb_out.stat().st_size / (1024 * 1024)
    print(f"GLB del corazón exportado: {glb_out} ({glb_size_mb:.2f} MB)")

    # 7. Render rápido de verificación visual Cycles CPU (14 muestras + denoiser)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 14
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 720
    scene.render.filepath = str(preview_out)

    # Fondo clínico suave y estudio de 3 luces
    world = bpy.data.worlds.new("HeartPreviewWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.85, 0.90, 0.95, 1.0)
        bg.inputs["Strength"].default_value = 0.65

    for lname, lpos, lenergy, lcolor in [
        ("KeyLight", (2.6, -3.2, 2.2), 260, (1.0, 0.97, 0.94)),
        ("FillLight", (-2.8, -2.0, 0.8), 110, (0.85, 0.93, 1.0)),
        ("RimLight", (0.2, 3.0, 2.4), 180, (0.90, 0.96, 1.0)),
    ]:
        ldata = bpy.data.lights.new(name=lname, type="AREA")
        ldata.energy = lenergy
        ldata.color = lcolor
        ldata.size = 1.6
        lobj = bpy.data.objects.new(name=lname, object_data=ldata)
        scene.collection.objects.link(lobj)
        lobj.location = lpos
        direction = Vector((0, 0, 0)) - Vector(lpos)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    cam_data = bpy.data.cameras.new("HeartCam")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("HeartCam", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (0.35, -3.65, 0.25)
    cam_obj.rotation_euler = (Vector((0, 0, 0)) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    bpy.ops.render.render(write_still=True)
    print(f"Render de verificación guardado: {preview_out}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent.parent
    raw_glb = root / "assets_src" / "raw_anatomy" / "organui_heart.glb"
    tex_dir = root / "assets_src" / "textures"
    blend_out = root / "assets_src" / "blender" / "anatomy_heart.blend"
    glb_out = root / "frontend" / "public" / "models" / "anatomy_heart.glb"
    preview_out = root / "assets_src" / "blender" / "preview_heart.png"

    build_heart_anatomy(raw_glb, tex_dir, blend_out, glb_out, preview_out)
