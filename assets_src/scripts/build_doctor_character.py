"""
Ateneo+ 3D Doctor Character Builder (Blender 5.2 Z-Up -> Y-Up GLTF Architecture)
Construye el avatar anatómico tridimensional del médico mediante modelado por perfiles
transversales (bmesh lofting), conversión cromática físicamente exacta sRGB -> Linear RGB,
uniones articulares sin pellizco en hombros/codos/rodillas, curvas 3D para estetoscopio
y accesorios clínicos, y jerarquía limpia de pivotes para animación en Three.js.
"""

import os
import math
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector


def srgb_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def srgb_tuple(rgb):
    return (srgb_to_linear(rgb[0]), srgb_to_linear(rgb[1]), srgb_to_linear(rgb[2]), 1.0)


def clean_blender_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve)


def save_rgba_png(name: str, width: int, height: int, rgba: np.ndarray, filepath: Path) -> Path:
    os.makedirs(filepath.parent, exist_ok=True)
    img = bpy.data.images.new(name=name, width=width, height=height, alpha=True, float_buffer=False)
    flat = np.clip(rgba, 0.0, 1.0).astype(np.float32).flatten()
    img.pixels.foreach_set(flat)
    img.filepath_raw = str(filepath)
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    return filepath


def generate_doctor_textures(tex_dir: Path) -> dict:
    os.makedirs(tex_dir, exist_ok=True)

    # 1. Credencial Institucional Ateneo+ en alta definición (256x384)
    W, H = 256, 384
    badge = np.ones((H, W, 4), dtype=np.float32)
    badge[:, :, :3] = np.array([0.96, 0.98, 1.00], dtype=np.float32)

    for y in range(300, H):
        for x in range(W):
            t = x / float(W - 1)
            if t < 0.5:
                u = t * 2.0
                c = (1 - u) * np.array([0.02, 0.71, 0.83]) + u * np.array([0.15, 0.39, 0.92])
            else:
                u = (t - 0.5) * 2.0
                c = (1 - u) * np.array([0.15, 0.39, 0.92]) + u * np.array([0.48, 0.23, 0.93])
            badge[y, x, :3] = c

    badge[332:352, 206:214, :3] = 1.0
    badge[338:346, 200:220, :3] = 1.0

    badge[185:278, 28:112, :3] = np.array([0.84, 0.90, 0.96], dtype=np.float32)
    yy, xx = np.ogrid[:H, :W]
    head_mask = ((xx - 70) ** 2 + (yy - 246) ** 2) <= 18 ** 2
    shld_mask = (((xx - 70) / 32.0) ** 2 + ((yy - 196) / 24.0) ** 2 <= 1.0) & (yy >= 185) & (yy <= 220)
    badge[shld_mask, :3] = np.array([0.08, 0.44, 0.74], dtype=np.float32)
    badge[head_mask, :3] = np.array([0.85, 0.67, 0.56], dtype=np.float32)

    badge[252:266, 126:228, :3] = np.array([0.10, 0.16, 0.26], dtype=np.float32)
    badge[230:240, 126:212, :3] = np.array([0.08, 0.42, 0.76], dtype=np.float32)
    badge[208:216, 126:198, :3] = np.array([0.45, 0.52, 0.62], dtype=np.float32)
    badge[190:198, 126:184, :3] = np.array([0.45, 0.52, 0.62], dtype=np.float32)
    badge[136:162, 24:232, :3] = np.array([0.06, 0.36, 0.68], dtype=np.float32)

    rng = np.random.default_rng(42)
    x_cur = 34
    while x_cur < 222:
        bw = int(rng.choice([2, 3, 5]))
        if x_cur + bw < 222:
            badge[44:102, x_cur:x_cur + bw, :3] = np.array([0.12, 0.15, 0.20], dtype=np.float32)
        x_cur += bw + int(rng.choice([2, 3, 4]))

    badge_path = save_rgba_png("Doctor_Badge_Tex", W, H, badge, tex_dir / "doctor_badge.png")

    # 2. Micro-trama textil de sarga clínica para la bata médica (256x256)
    TW = 256
    yy_t, xx_t = np.meshgrid(np.arange(TW), np.arange(TW), indexing='ij')
    weave = (((xx_t + yy_t) % 4 == 0).astype(np.float32) * 0.016 - 0.008)[:, :, None]
    grain = rng.normal(0.0, 0.007, (TW, TW, 1)).astype(np.float32)
    coat_rgb = np.clip(np.array([0.96, 0.972, 0.99], dtype=np.float32) + weave + grain, 0.88, 1.0)
    coat_rgba = np.dstack([coat_rgb, np.ones((TW, TW, 1), dtype=np.float32)])
    coat_path = save_rgba_png("Doctor_Coat_Tex", TW, TW, coat_rgba, tex_dir / "doctor_coat_fabric.png")

    return {"badge": badge_path, "coat": coat_path}


def make_material(name, srgb, metallic=0.0, roughness=0.5, emission=None, emission_strength=0.0, coat_weight=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = srgb_tuple(srgb)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if coat_weight > 0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat_weight
        if emission is not None and emission_strength > 0:
            esock = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
            if esock in bsdf.inputs:
                bsdf.inputs[esock].default_value = srgb_tuple(emission)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_textured_material(name, img_path: Path, roughness=0.44, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(img_path))
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def parent_world(child, parent):
    """Emparenta sincronizando primero el grafo de escena para preservar la posición exacta en mundo."""
    if not parent:
        return
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    child.matrix_world = mw
    bpy.context.view_layer.update()


def add_empty(name, loc_xyz, parent=None):
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = 'ARROWS'
    empty.empty_display_size = 0.08
    empty.location = loc_xyz
    bpy.context.collection.objects.link(empty)
    if parent:
        parent_world(empty, parent)
    return empty


def finalize_mesh_object(name, bm: bmesh.types.BMesh, loc_xyz, mat, subdiv=1, smooth=True, parent=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    if not mesh.uv_layers:
        uv_layer = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            for loop_idx in poly.loop_indices:
                v = mesh.vertices[mesh.loops[loop_idx].vertex_index].co
                uv_layer.data[loop_idx].uv = (v.x * 3.0 + 0.5, v.z * 3.0 + 0.5)

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc_xyz
    bpy.context.collection.objects.link(obj)

    if subdiv > 0:
        mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        mod.levels = subdiv
        mod.render_levels = subdiv
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)

    obj.data.name = name
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True

    if mat:
        obj.data.materials.append(mat)

    if parent:
        parent_world(obj, parent)
    return obj


def create_closed_loft(
    name,
    sections,
    mat,
    loc_xyz=(0, 0, 0),
    segs=24,
    subdiv=1,
    cap_bottom=True,
    cap_top=True,
    crisp_ends=True,
    parent=None
):
    """
    Construye un volumen orgánico interpolando perfiles transversales.
    Si crisp_ends=True, duplica un anillo de soporte a 2 mm de cada extremo antes de la tapa,
    eliminando al 100% el encogimiento tipo "salchicha" de Catmull-Clark en codos y rodillas.
    """
    bm = bmesh.new()
    expanded = list(sections)
    if crisp_ends and len(expanded) >= 2:
        b0, b1 = expanded[0], expanded[1]
        dz_b = (b1[0] - b0[0]) * 0.06
        support_bot = (b0[0] + dz_b, b0[1], b0[2], b0[3] * 0.995, b0[4] * 0.995) + tuple(b0[5:])
        t0, t1 = expanded[-1], expanded[-2]
        dz_t = (t0[0] - t1[0]) * 0.06
        support_top = (t0[0] - dz_t, t0[1], t0[2], t0[3] * 0.995, t0[4] * 0.995) + tuple(t0[5:])
        expanded = [b0, support_bot] + expanded[1:-1] + [support_top, t0]

    rings = []
    for sec in expanded:
        z, cx, cy, rx, ry = sec[:5]
        front_scale = sec[5] if len(sec) > 5 else 1.0
        back_scale = sec[6] if len(sec) > 6 else 1.0
        ring_verts = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / segs
            ca = math.cos(ang)
            sa = math.sin(ang)
            eff_ry = ry * (front_scale if sa >= 0 else back_scale)
            x = cx + rx * ca
            y = cy + eff_ry * sa
            ring_verts.append(bm.verts.new((x, y, z)))
        rings.append(ring_verts)

    for r_idx in range(len(rings) - 1):
        r0 = rings[r_idx]
        r1 = rings[r_idx + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if cap_bottom:
        c_bot = rings[0]
        mid_b = sum((v.co for v in c_bot), Vector()) / len(c_bot)
        vb = bm.verts.new(mid_b)
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((c_bot[ni], c_bot[i], vb))

    if cap_top:
        c_top = rings[-1]
        mid_t = sum((v.co for v in c_top), Vector()) / len(c_top)
        vt = bm.verts.new(mid_t)
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((c_top[i], c_top[ni], vt))

    return finalize_mesh_object(name, bm, loc_xyz, mat, subdiv=subdiv, smooth=True, parent=parent)


def create_open_coat_shell(name, sections, thickness, mat, loc_xyz=(0, 0, 0), arc_samples=32, subdiv=1, parent=None):
    """Bata médica sartorial continua de una sola pieza con caída natural sobre hombros y faldón."""
    bm = bmesh.new()
    outer_rings = []
    inner_rings = []

    for sec in sections:
        z, cy_off, rx, ry, open_half = sec
        start_a = (math.pi / 2.0) + open_half
        end_a = (2.5 * math.pi) - open_half
        o_row = []
        i_row = []
        for s in range(arc_samples):
            u = s / float(arc_samples - 1)
            ang = start_a + u * (end_a - start_a)
            ca = math.cos(ang)
            sa = math.sin(ang)

            drape = 0.0
            if z < 1.02:
                drape_factor = (1.02 - z) / 0.40
                drape = math.cos(ang * 4.0) * 0.004 * drape_factor

            ox = (rx + drape) * ca
            oy = cy_off + (ry + drape) * sa
            ix = max(0.02, rx - thickness + drape * 0.5) * ca
            iy = cy_off + max(0.02, ry - thickness + drape * 0.5) * sa

            o_row.append(bm.verts.new((ox, oy, z)))
            i_row.append(bm.verts.new((ix, iy, z)))
        outer_rings.append(o_row)
        inner_rings.append(i_row)

    n_rings = len(sections)
    for r in range(n_rings - 1):
        for s in range(arc_samples - 1):
            bm.faces.new((outer_rings[r][s], outer_rings[r][s + 1], outer_rings[r + 1][s + 1], outer_rings[r + 1][s]))
            bm.faces.new((inner_rings[r][s + 1], inner_rings[r][s], inner_rings[r + 1][s], inner_rings[r + 1][s + 1]))

    for r in range(n_rings - 1):
        bm.faces.new((inner_rings[r][0], outer_rings[r][0], outer_rings[r + 1][0], inner_rings[r + 1][0]))
        last = arc_samples - 1
        bm.faces.new((outer_rings[r][last], inner_rings[r][last], inner_rings[r + 1][last], outer_rings[r + 1][last]))

    for s in range(arc_samples - 1):
        bm.faces.new((inner_rings[0][s], inner_rings[0][s + 1], outer_rings[0][s + 1], outer_rings[0][s]))
        top = n_rings - 1
        bm.faces.new((outer_rings[top][s], outer_rings[top][s + 1], inner_rings[top][s + 1], inner_rings[top][s]))

    return finalize_mesh_object(name, bm, loc_xyz, mat, subdiv=subdiv, smooth=True, parent=parent)


def create_bezier_tube(name, points_xyz, bevel_radius, mat, resolution=12, bevel_res=6, parent=None):
    curve_data = bpy.data.curves.new(name=f"{name}_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.resolution_u = resolution
    curve_data.bevel_depth = bevel_radius
    curve_data.bevel_resolution = bevel_res
    curve_data.use_fill_caps = True

    spline_types = [i.identifier for i in bpy.types.Spline.bl_rna.properties['type'].enum_items]
    spline = curve_data.splines.new(type='CATMULL_ROM' if 'CATMULL_ROM' in spline_types else 'NURBS')
    spline.points.add(len(points_xyz) - 1)
    for idx, pt in enumerate(points_xyz):
        spline.points[idx].co = (pt[0], pt[1], pt[2], 1.0)
    if spline.type == 'NURBS':
        spline.use_endpoint_u = True
        spline.order_u = min(4, len(points_xyz))

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')
    mesh_obj = bpy.context.active_object
    mesh_obj.name = name
    mesh_obj.data.name = name
    for p in mesh_obj.data.polygons:
        p.use_smooth = True
    if mat:
        mesh_obj.data.materials.append(mat)
    if parent:
        parent_world(mesh_obj, parent)
    return mesh_obj


def add_beveled_box(name, loc_xyz, dim_xyz, mat, bevel_width=0.006, segments=3, rot_xyz=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc_xyz, rotation=rot_xyz)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = dim_xyz
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel_width > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_width
        bev.segments = segments
        bev.limit_method = 'ANGLE'
        bpy.ops.object.modifier_apply(modifier=bev.name)
    obj.data.name = name
    for p in obj.data.polygons:
        p.use_smooth = True
    if mat:
        obj.data.materials.append(mat)
    if parent:
        parent_world(obj, parent)
    return obj


def add_uv_card(name, loc_xyz, width, height, mat, rot_xyz=(0, 0, 0), parent=None):
    mesh = bpy.data.meshes.new(name)
    hw, hh = width * 0.5, height * 0.5
    # Normal apuntando hacia +Y (frente del médico)
    verts = [(hw, 0.0, -hh), (-hw, 0.0, -hh), (-hw, 0.0, hh), (hw, 0.0, hh)]
    faces = [(0, 1, 2, 3)]
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    uv_layer = mesh.uv_layers.new(name="UVMap")
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for i, loop in enumerate(uv_layer.data):
        loop.uv = uvs[i]
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc_xyz
    obj.rotation_euler = rot_xyz
    bpy.context.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        parent_world(obj, parent)
    return obj


def add_cylinder_clean(name, loc_xyz, radius, depth, mat, rot_xyz=(0, 0, 0), vertices=24, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc_xyz, rotation=rot_xyz)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.name = name
    for p in obj.data.polygons:
        p.use_smooth = True
    if mat:
        obj.data.materials.append(mat)
    if parent:
        parent_world(obj, parent)
    return obj


def add_ellipsoid(name, loc_xyz, radii_xyz, mat, segments=20, rings=14, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1.0, location=loc_xyz)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = radii_xyz
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.name = name
    for p in obj.data.polygons:
        p.use_smooth = True
    if mat:
        obj.data.materials.append(mat)
    if parent:
        parent_world(obj, parent)
    return obj


def build_anatomical_shoe(side_tag: str, sx: float, mats: dict, parent):
    bm_sole = bmesh.new()
    y_stations = [
        (-0.088, 0.000, 0.026, 0.038),
        (-0.055, 0.000, 0.028, 0.047),
        (-0.005, 0.001, 0.025, 0.044),
        (0.060, 0.000, 0.024, 0.052),
        (0.125, 0.003, 0.023, 0.045),
        (0.158, 0.008, 0.024, 0.027),
    ]
    rings_s = []
    segs_s = 18
    for y_p, zb, zt, hw in y_stations:
        zc = 0.5 * (zb + zt)
        rz = max(0.006, 0.5 * (zt - zb))
        asym = (-0.004 if sx < 0 else 0.004) * (1.0 if y_p > 0.02 else 0.0)
        row = []
        for i in range(segs_s):
            a = 2.0 * math.pi * i / segs_s
            vx = sx + asym + hw * math.cos(a)
            vz = zc + rz * math.sin(a)
            if math.sin(a) < 0:
                vz = max(zb, zc + rz * 0.45 * math.sin(a))
            row.append(bm_sole.verts.new((vx, y_p, vz)))
        rings_s.append(row)
    for r in range(len(rings_s) - 1):
        for i in range(segs_s):
            ni = (i + 1) % segs_s
            bm_sole.faces.new((rings_s[r][i], rings_s[r][ni], rings_s[r + 1][ni], rings_s[r + 1][i]))
    for end_r, rev in [(rings_s[0], True), (rings_s[-1], False)]:
        mc = sum((v.co for v in end_r), Vector()) / segs_s
        vc = bm_sole.verts.new(mc)
        for i in range(segs_s):
            ni = (i + 1) % segs_s
            bm_sole.faces.new((end_r[ni], end_r[i], vc) if rev else (end_r[i], end_r[ni], vc))
    finalize_mesh_object(f"Doctor_Shoe_Sole_{side_tag}", bm_sole, (0, 0, 0), mats["sole"], subdiv=1, parent=parent)

    bm_up = bmesh.new()
    up_stations = [
        (-0.084, 0.024, 0.092, 0.036),
        (-0.045, 0.024, 0.098, 0.045),
        (0.005, 0.022, 0.094, 0.045),
        (0.055, 0.020, 0.070, 0.049),
        (0.115, 0.019, 0.052, 0.043),
        (0.152, 0.020, 0.036, 0.024),
    ]
    rings_u = []
    for y_p, zb, zt, hw in up_stations:
        zc = 0.5 * (zb + zt)
        rz = max(0.008, 0.5 * (zt - zb))
        asym = (-0.004 if sx < 0 else 0.004) * (1.0 if y_p > 0.02 else 0.0)
        row = []
        for i in range(segs_s):
            a = 2.0 * math.pi * i / segs_s
            vx = sx + asym + hw * math.cos(a)
            vz = zc + rz * math.sin(a)
            row.append(bm_up.verts.new((vx, y_p, vz)))
        rings_u.append(row)
    for r in range(len(rings_u) - 1):
        for i in range(segs_s):
            ni = (i + 1) % segs_s
            bm_up.faces.new((rings_u[r][i], rings_u[r][ni], rings_u[r + 1][ni], rings_u[r + 1][i]))
    for end_r, rev in [(rings_u[0], True), (rings_u[-1], False)]:
        mc = sum((v.co for v in end_r), Vector()) / segs_s
        vc = bm_up.verts.new(mc)
        for i in range(segs_s):
            ni = (i + 1) % segs_s
            bm_up.faces.new((end_r[ni], end_r[i], vc) if rev else (end_r[i], end_r[ni], vc))
    finalize_mesh_object(f"Doctor_Shoe_Upper_{side_tag}", bm_up, (0, 0, 0), mats["shoes"], subdiv=1, parent=parent)


def build_gloved_hand(side_tag: str, hx: float, mats: dict, parent):
    sign = -1.0 if hx < 0 else 1.0
    create_closed_loft(
        f"Doctor_Glove_Cuff_{side_tag}",
        [
            (0.945, hx, 0.016, 0.028, 0.025),
            (0.960, hx, 0.016, 0.032, 0.029),
            (0.972, hx, 0.014, 0.031, 0.028),
        ],
        mats["gloves"],
        segs=18,
        subdiv=1,
        parent=parent
    )

    create_closed_loft(
        f"Doctor_Palm_{side_tag}",
        [
            (0.888, hx + sign * 0.002, 0.020, 0.016, 0.036),
            (0.918, hx + sign * 0.001, 0.018, 0.020, 0.040),
            (0.950, hx, 0.016, 0.026, 0.028),
        ],
        mats["gloves"],
        segs=18,
        subdiv=1,
        crisp_ends=False,
        parent=parent
    )

    finger_specs = [
        ("Index", 0.026, 0.050, 0.0072),
        ("Middle", 0.009, 0.056, 0.0076),
        ("Ring", -0.008, 0.051, 0.0071),
        ("Pinky", -0.023, 0.041, 0.0063),
    ]
    for f_name, fy_off, f_len, f_rad in finger_specs:
        pts = [
            (hx + sign * 0.002, 0.020 + fy_off, 0.892),
            (hx, 0.021 + fy_off, 0.892 - f_len * 0.55),
            (hx - sign * 0.006, 0.019 + fy_off, 0.892 - f_len),
        ]
        create_bezier_tube(f"Doctor_Finger_{f_name}_{side_tag}", pts, f_rad, mats["gloves"], resolution=6, bevel_res=4, parent=parent)

    thumb_pts = [
        (hx - sign * 0.004, 0.040, 0.930),
        (hx - sign * 0.010, 0.056, 0.908),
        (hx - sign * 0.008, 0.061, 0.888),
    ]
    create_bezier_tube(f"Doctor_Thumb_{side_tag}", thumb_pts, 0.0082, mats["gloves"], resolution=6, bevel_res=4, parent=parent)


def build_sculpted_head_and_accessories(mats: dict, head_pivot):
    """Proporciones craneofaciales humanas exactas (7.5 cabezas, cuello de 5 cm visibles con trapecio)."""
    # 1. Cuello anatómico proporcionado (base trapecio Z=1.425 -> base mandibular Z=1.515)
    create_closed_loft(
        "Doctor_Neck",
        [
            (1.420, 0.0, -0.006, 0.072, 0.064),
            (1.455, 0.0, -0.002, 0.056, 0.054),
            (1.490, 0.0, 0.002, 0.053, 0.053),
            (1.520, 0.0, 0.004, 0.058, 0.058),
        ],
        mats["skin"],
        segs=22,
        subdiv=1,
        crisp_ends=False,
        parent=head_pivot
    )

    # 2. Cabeza anatómica (mentón Z=1.492 -> coronilla Z=1.716: 22.4 cm de altura craneal real)
    dz = -0.026
    create_closed_loft(
        "Doctor_Head",
        [
            (1.518 + dz, 0.0, 0.028, 0.044, 0.052, 1.12, 0.82),
            (1.548 + dz, 0.0, 0.018, 0.073, 0.085, 1.08, 0.92),
            (1.588 + dz, 0.0, 0.010, 0.087, 0.099, 1.04, 0.98),
            (1.632 + dz, 0.0, 0.006, 0.090, 0.105, 1.00, 1.02),
            (1.678 + dz, 0.0, 0.002, 0.087, 0.103, 0.98, 1.02),
            (1.718 + dz, 0.0, -0.004, 0.071, 0.085, 0.96, 1.00),
            (1.742 + dz, 0.0, -0.008, 0.036, 0.044, 0.95, 1.00),
        ],
        mats["skin"],
        segs=28,
        subdiv=1,
        crisp_ends=False,
        parent=head_pivot
    )

    for s_tag, ex in [("L", -0.089), ("R", 0.089)]:
        create_closed_loft(
            f"Doctor_Ear_{s_tag}",
            [
                (1.588 + dz, ex, 0.002, 0.010, 0.014),
                (1.612 + dz, ex * 1.03, -0.002, 0.012, 0.020),
                (1.636 + dz, ex * 1.02, -0.003, 0.011, 0.018),
                (1.648 + dz, ex * 0.98, 0.000, 0.007, 0.011),
            ],
            mats["skin"],
            segs=14,
            subdiv=1,
            crisp_ends=False,
            parent=head_pivot
        )

    for s_tag, ex in [("L", -0.033), ("R", 0.033)]:
        add_ellipsoid(f"Doctor_Eye_{s_tag}", (ex, 0.098, 1.635 + dz), (0.0135, 0.007, 0.0105), mats["eye_white"], segments=16, rings=12, parent=head_pivot)
        add_ellipsoid(f"Doctor_Iris_{s_tag}", (ex, 0.104, 1.635 + dz), (0.0072, 0.0028, 0.0072), mats["iris"], segments=14, rings=10, parent=head_pivot)

        sign = -1.0 if ex < 0 else 1.0
        brow_pts = [
            (ex - sign * 0.015, 0.102, 1.653 + dz),
            (ex, 0.106, 1.657 + dz),
            (ex + sign * 0.018, 0.098, 1.651 + dz),
        ]
        create_bezier_tube(f"Doctor_Brow_{s_tag}", brow_pts, 0.0036, mats["hair"], resolution=6, bevel_res=4, parent=head_pivot)

    for s_tag, gx in [("L", -0.035), ("R", 0.035)]:
        frame_pts = [
            (gx - 0.022, 0.112, 1.646 + dz),
            (gx + 0.022, 0.112, 1.646 + dz),
            (gx + 0.022, 0.111, 1.622 + dz),
            (gx - 0.022, 0.111, 1.622 + dz),
            (gx - 0.022, 0.112, 1.646 + dz),
        ]
        create_bezier_tube(f"Doctor_GlassesRim_{s_tag}", frame_pts, 0.0017, mats["titanium"], resolution=8, bevel_res=4, parent=head_pivot)
        sign = -1.0 if gx < 0 else 1.0
        temple_pts = [
            (gx + sign * 0.022, 0.110, 1.642 + dz),
            (sign * 0.089, 0.045, 1.640 + dz),
            (sign * 0.092, 0.002, 1.636 + dz),
            (sign * 0.089, -0.014, 1.622 + dz),
        ]
        create_bezier_tube(f"Doctor_GlassesTemple_{s_tag}", temple_pts, 0.0016, mats["titanium"], resolution=8, bevel_res=4, parent=head_pivot)
    create_bezier_tube("Doctor_GlassesBridge", [(-0.013, 0.113, 1.640 + dz), (0.0, 0.116, 1.643 + dz), (0.013, 0.113, 1.640 + dz)], 0.0017, mats["titanium"], resolution=5, bevel_res=4, parent=head_pivot)

    bm_mask = bmesh.new()
    mask_z_levels = [
        (1.522 + dz, 0.095, 0.72, 0.069, 0.087),
        (1.548 + dz, 0.113, 0.88, 0.082, 0.099),
        (1.576 + dz, 0.119, 0.92, 0.087, 0.104),
        (1.602 + dz, 0.117, 0.86, 0.086, 0.102),
        (1.618 + dz, 0.113, 0.68, 0.079, 0.099),
    ]
    m_cols = 17
    m_rows = []
    for mz, nose_y, h_ang, mrx, mry in mask_z_levels:
        row = []
        for c in range(m_cols):
            u = (c / float(m_cols - 1)) * 2.0 - 1.0
            ang = (math.pi * 0.5) - u * h_ang
            pleat = math.sin((mz - (1.52 + dz)) * 140.0) * 0.0018 * (1.0 - abs(u) * 0.5)
            nose_peak = math.exp(-(u * 3.2) ** 2) * (nose_y - mry)
            vx = mrx * math.cos(ang)
            vy = 0.012 + (mry + pleat) * math.sin(ang) + max(0.0, nose_peak)
            row.append(bm_mask.verts.new((vx, vy, mz)))
        m_rows.append(row)
    for r in range(len(m_rows) - 1):
        for c in range(m_cols - 1):
            bm_mask.faces.new((m_rows[r][c], m_rows[r][c + 1], m_rows[r + 1][c + 1], m_rows[r + 1][c]))
    mask_obj = finalize_mesh_object("Doctor_Mask", bm_mask, (0, 0, 0), mats["mask"], subdiv=1, smooth=True, parent=head_pivot)
    sol = mask_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = 0.0035
    bpy.context.view_layer.objects.active = mask_obj
    mask_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol.name)
    mask_obj.select_set(False)

    create_bezier_tube(
        "Doctor_Mask_NoseClip",
        [(-0.026, 0.106, 1.615 + dz), (0.0, 0.126, 1.620 + dz), (0.026, 0.106, 1.615 + dz)],
        0.0020,
        mats["badge"],
        resolution=6,
        bevel_res=4,
        parent=head_pivot
    )
    for s_tag, sign in [("L", -1.0), ("R", 1.0)]:
        strap_top = [
            (sign * 0.069, 0.066, 1.602 + dz),
            (sign * 0.089, 0.026, 1.624 + dz),
            (sign * 0.092, -0.006, 1.632 + dz),
        ]
        strap_bot = [
            (sign * 0.063, 0.059, 1.545 + dz),
            (sign * 0.087, 0.020, 1.576 + dz),
            (sign * 0.091, -0.006, 1.594 + dz),
        ]
        create_bezier_tube(f"Doctor_MaskStrapTop_{s_tag}", strap_top, 0.0016, mats["coat_plain"], resolution=6, bevel_res=3, parent=head_pivot)
        create_bezier_tube(f"Doctor_MaskStrapBot_{s_tag}", strap_bot, 0.0016, mats["coat_plain"], resolution=6, bevel_res=3, parent=head_pivot)

    # Cabello castaño-oscuro expreso esculpido con textura orgánica de mechones
    bm_hair = bmesh.new()
    segs_h = 32
    rings_h_verts = []
    full_levels = [
        (1.558 + dz, -0.034, 0.059, 0.061, -0.045),
        (1.592 + dz, -0.026, 0.081, 0.079, -0.025),
        (1.630 + dz, -0.016, 0.093, 0.093, 0.015),
        (1.668 + dz, -0.004, 0.096, 0.105, 0.068),
        (1.702 + dz, 0.006, 0.091, 0.109, 0.103),
        (1.734 + dz, 0.004, 0.073, 0.091, 0.089),
        (1.754 + dz, -0.004, 0.036, 0.048, 0.040),
    ]
    for hz, hcy, hrx, hry, max_front_y in full_levels:
        row = []
        for i in range(segs_h):
            ang = 2.0 * math.pi * i / segs_h
            ca = math.cos(ang)
            sa = math.sin(ang)
            wave = math.sin(ang * 9.0 + hz * 24.0) * 0.0032
            vx = (hrx + wave) * ca
            vy = hcy + (hry + wave) * sa
            if vy > max_front_y:
                excess = vy - max_front_y
                vy = max_front_y
                vz = hz + excess * 0.65
            else:
                vz = hz
            if hz < (1.645 + dz) and abs(ca) > 0.82 and abs(vy) < 0.028:
                vz = max(vz, 1.642 + dz)
            row.append(bm_hair.verts.new((vx, vy, vz)))
        rings_h_verts.append(row)

    for r in range(len(rings_h_verts) - 1):
        for i in range(segs_h):
            ni = (i + 1) % segs_h
            bm_hair.faces.new((rings_h_verts[r][i], rings_h_verts[r][ni], rings_h_verts[r + 1][ni], rings_h_verts[r + 1][i]))
    for end_r, rev in [(rings_h_verts[0], True), (rings_h_verts[-1], False)]:
        mc = sum((v.co for v in end_r), Vector()) / segs_h
        vc = bm_hair.verts.new(mc)
        for i in range(segs_h):
            ni = (i + 1) % segs_h
            bm_hair.faces.new((end_r[ni], end_r[i], vc) if rev else (end_r[i], end_r[ni], vc))

    finalize_mesh_object("Doctor_Hair", bm_hair, (0, 0, 0), mats["hair"], subdiv=1, smooth=True, parent=head_pivot)
    fringe_pts = [
        (-0.058, 0.075, 1.692 + dz),
        (-0.018, 0.105, 1.706 + dz),
        (0.032, 0.103, 1.702 + dz),
        (0.068, 0.073, 1.688 + dz),
    ]
    create_bezier_tube("Doctor_Hair_Fringe", fringe_pts, 0.016, mats["hair"], resolution=10, bevel_res=5, parent=head_pivot)


def build_littmann_stethoscope(mats: dict, hips_pivot):
    main_loop_pts = [
        (-0.095, 0.118, 1.155),
        (-0.108, 0.115, 1.245),
        (-0.104, 0.095, 1.345),
        (-0.090, 0.040, 1.420),
        (-0.076, -0.025, 1.450),
        (0.000, -0.068, 1.456),
        (0.076, -0.025, 1.450),
        (0.090, 0.040, 1.420),
        (0.102, 0.096, 1.345),
        (0.098, 0.114, 1.275),
    ]
    create_bezier_tube("Doctor_Stetho_MainTube", main_loop_pts, 0.0068, mats["stetho_tube"], resolution=14, bevel_res=6, parent=hips_pivot)

    yoke_L_pts = [(0.098, 0.114, 1.275), (0.078, 0.118, 1.215), (0.082, 0.116, 1.158)]
    yoke_R_pts = [(0.098, 0.114, 1.275), (0.118, 0.115, 1.215), (0.112, 0.114, 1.158)]
    create_bezier_tube("Doctor_Stetho_Binaural_A", yoke_L_pts, 0.0038, mats["chrome"], resolution=8, bevel_res=5, parent=hips_pivot)
    create_bezier_tube("Doctor_Stetho_Binaural_B", yoke_R_pts, 0.0038, mats["chrome"], resolution=8, bevel_res=5, parent=hips_pivot)

    for e_idx, (ex, ey, ez) in enumerate([(0.082, 0.116, 1.152), (0.112, 0.114, 1.152)]):
        add_ellipsoid(f"Doctor_Stetho_Eartip_{e_idx}", (ex, ey, ez), (0.0065, 0.0065, 0.0088), mats["shoes"], segments=12, rings=8, parent=hips_pivot)

    cx, cy, cz = -0.095, 0.123, 1.148
    add_cylinder_clean("Doctor_Stetho_DiaphragmRim", (cx, cy, cz), 0.023, 0.008, mats["shoes"], rot_xyz=(math.pi / 2 - 0.12, 0, 0), vertices=24, parent=hips_pivot)
    add_cylinder_clean("Doctor_Stetho_Chestpiece", (cx, cy - 0.003, cz), 0.021, 0.012, mats["chrome"], rot_xyz=(math.pi / 2 - 0.12, 0, 0), vertices=24, parent=hips_pivot)
    add_cylinder_clean("Doctor_Stetho_Face", (cx, cy + 0.004, cz), 0.017, 0.003, mats["badge"], rot_xyz=(math.pi / 2 - 0.12, 0, 0), vertices=24, parent=hips_pivot)
    add_cylinder_clean("Doctor_Stetho_Bell", (cx, cy - 0.010, cz), 0.013, 0.008, mats["chrome"], rot_xyz=(math.pi / 2 - 0.12, 0, 0), vertices=20, parent=hips_pivot)


def build_doctor_character(output_glb: Path, tex_dir: Path):
    clean_blender_scene()
    tex_paths = generate_doctor_textures(tex_dir)

    # Colores definidos en sRGB real y convertidos a Linear RGB físicamente correcto
    mats = {
        "coat": make_textured_material("Mat_DoctorCoat", tex_paths["coat"], roughness=0.48, metallic=0.0),
        "coat_plain": make_material("Mat_DoctorCoatTrim", (0.94, 0.96, 0.985), metallic=0.0, roughness=0.45),
        "scrubs": make_material("Mat_DoctorScrubs", (0.07, 0.44, 0.72), metallic=0.0, roughness=0.64),
        "scrubs_dark": make_material("Mat_ScrubsCollar", (0.05, 0.34, 0.58), metallic=0.0, roughness=0.68),
        "pants": make_material("Mat_DoctorPants", (0.12, 0.19, 0.32), metallic=0.0, roughness=0.72),
        "shoes": make_material("Mat_DoctorShoes", (0.13, 0.15, 0.20), metallic=0.05, roughness=0.40, coat_weight=0.25),
        "sole": make_material("Mat_ShoeSole", (0.91, 0.93, 0.96), metallic=0.0, roughness=0.52),
        "skin": make_material("Mat_DoctorSkin", (0.87, 0.69, 0.58), metallic=0.0, roughness=0.50),
        "hair": make_material("Mat_DoctorHair", (0.17, 0.12, 0.09), metallic=0.02, roughness=0.64),
        "eye_white": make_material("Mat_EyeSclera", (0.96, 0.97, 0.99), metallic=0.0, roughness=0.15),
        "iris": make_material("Mat_EyeIris", (0.18, 0.11, 0.07), metallic=0.0, roughness=0.10, coat_weight=0.8),
        "titanium": make_material("Mat_GlassesTitanium", (0.28, 0.32, 0.38), metallic=0.88, roughness=0.22),
        "gloves": make_material("Mat_DoctorGloves", (0.28, 0.68, 0.92), metallic=0.02, roughness=0.34),
        "stetho_tube": make_material("Mat_StethoscopeTube", (0.10, 0.14, 0.22), metallic=0.05, roughness=0.38),
        "chrome": make_material("Mat_StethoscopeChrome", (0.92, 0.95, 0.98), metallic=0.95, roughness=0.12),
        "badge_tex": make_textured_material("Mat_IDBadgeCard", tex_paths["badge"], roughness=0.25, metallic=0.05),
        "badge": make_material("Mat_IDHolder", (0.92, 0.95, 0.98), metallic=0.08, roughness=0.28),
        "button": make_material("Mat_CoatButton", (0.84, 0.88, 0.93), metallic=0.10, roughness=0.25),
        "mask": make_material("Mat_SurgicalMask", (0.52, 0.81, 0.93), metallic=0.0, roughness=0.62),
    }

    root = add_empty("Doctor_Root", (0.0, 0.0, 0.0))
    hips_pivot = add_empty("Doctor_Hips_Pivot", (0.0, 0.0, 0.90), parent=root)

    # Torso interior anatómico en pijama quirúrgico
    create_closed_loft(
        "Doctor_Torso_Scrubs",
        [
            (0.81, 0.0, -0.004, 0.148, 0.098),
            (0.90, 0.0, 0.000, 0.154, 0.104),
            (1.03, 0.0, 0.004, 0.142, 0.098),
            (1.18, 0.0, 0.008, 0.162, 0.112),
            (1.33, 0.0, 0.006, 0.178, 0.114),
            (1.405, 0.0, 0.000, 0.188, 0.096),
            (1.445, 0.0, 0.000, 0.072, 0.068),
        ],
        mats["scrubs"],
        segs=28,
        subdiv=1,
        parent=hips_pivot
    )

    vneck_pts = [(-0.062, 0.064, 1.430), (0.000, 0.108, 1.325), (0.062, 0.064, 1.430)]
    create_bezier_tube("Doctor_Scrubs_VNeck", vneck_pts, 0.0065, mats["scrubs_dark"], resolution=8, bevel_res=4, parent=hips_pivot)

    # Bata médica sartorial con hombros estructurados que cubren limpiamente la sisa de las mangas
    coat_sections = [
        (0.635, -0.004, 0.194, 0.134, 0.24),
        (0.760, -0.004, 0.185, 0.128, 0.20),
        (0.900, -0.002, 0.175, 0.122, 0.16),
        (1.040, 0.000, 0.163, 0.115, 0.14),
        (1.180, 0.004, 0.180, 0.124, 0.22),
        (1.310, 0.004, 0.198, 0.126, 0.34),
        (1.395, 0.000, 0.214, 0.112, 0.44),  # Hombro sartorial estructurado (abraza el inicio de la manga)
        (1.422, -0.002, 0.162, 0.098, 0.52), # Pendiente natural de trapecio/hombro
        (1.442, -0.004, 0.092, 0.080, 0.60), # Base del cuello sartorial
    ]
    create_open_coat_shell("Doctor_Coat_Body", coat_sections, thickness=0.011, mat=mats["coat"], arc_samples=32, subdiv=1, parent=hips_pivot)

    # Solapas y cuello doblado
    bm_lapel = bmesh.new()
    lapel_profile = [
        (-0.028, 0.118, 1.160, -0.068, 0.122, 1.175),
        (-0.055, 0.118, 1.280, -0.105, 0.120, 1.292),
        (-0.068, 0.082, 1.390, -0.106, 0.085, 1.396),
        (-0.070, 0.010, 1.438, -0.095, 0.012, 1.420),
        (-0.052, -0.048, 1.458, -0.072, -0.064, 1.428),
        (0.000, -0.064, 1.462, 0.000, -0.082, 1.430),
        (0.052, -0.048, 1.458, 0.072, -0.064, 1.428),
        (0.070, 0.010, 1.438, 0.095, 0.012, 1.420),
        (0.068, 0.082, 1.390, 0.106, 0.085, 1.396),
        (0.055, 0.118, 1.280, 0.105, 0.120, 1.292),
        (0.028, 0.118, 1.160, 0.068, 0.122, 1.175),
    ]
    l_rows = [(bm_lapel.verts.new((xi, yi, zi)), bm_lapel.verts.new((xo, yo, zo))) for xi, yi, zi, xo, yo, zo in lapel_profile]
    for r in range(len(l_rows) - 1):
        bm_lapel.faces.new((l_rows[r][0], l_rows[r][1], l_rows[r + 1][1], l_rows[r + 1][0]))
    lapel_obj = finalize_mesh_object("Doctor_Coat_CollarLapel", bm_lapel, (0, 0, 0), mats["coat_plain"], subdiv=1, smooth=True, parent=hips_pivot)
    sol_l = lapel_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol_l.thickness = 0.006
    bpy.context.view_layer.objects.active = lapel_obj
    lapel_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol_l.name)
    lapel_obj.select_set(False)

    # Martingala / Trabilla trasera
    bm_belt = bmesh.new()
    belt_cols = 13
    belt_rows = []
    for bz in [1.015, 1.052]:
        row = []
        for c in range(belt_cols):
            u = (c / float(belt_cols - 1)) * 2.0 - 1.0
            ang = -math.pi * 0.5 + u * 0.58
            row.append(bm_belt.verts.new((0.167 * math.cos(ang), 0.119 * math.sin(ang), bz)))
        belt_rows.append(row)
    for c in range(belt_cols - 1):
        bm_belt.faces.new((belt_rows[0][c], belt_rows[0][c + 1], belt_rows[1][c + 1], belt_rows[1][c]))
    belt_obj = finalize_mesh_object("Doctor_Coat_BackStrap", bm_belt, (0, 0, 0), mats["coat_plain"], subdiv=1, smooth=True, parent=hips_pivot)
    sol_b = belt_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol_b.thickness = 0.006
    bpy.context.view_layer.objects.active = belt_obj
    belt_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol_b.name)
    belt_obj.select_set(False)

    for b_idx, bx_b in enumerate([-0.078, 0.078]):
        add_cylinder_clean(f"Doctor_BackButton_{b_idx}", (bx_b, -0.112, 1.033), 0.0085, 0.005, mats["button"], rot_xyz=(math.pi / 2, 0, 0), vertices=16, parent=hips_pivot)
    for f_idx, fz_b in enumerate([1.11, 1.00, 0.89]):
        add_cylinder_clean(f"Doctor_FrontButton_{f_idx}", (-0.024, 0.118, fz_b), 0.008, 0.005, mats["button"], rot_xyz=(math.pi / 2, 0, 0), vertices=16, parent=hips_pivot)

    for s_tag, sign in [("L", -1.0), ("R", 1.0)]:
        add_beveled_box(
            f"Doctor_SidePocket_{s_tag}",
            (sign * 0.148, 0.072, 0.845),
            (0.068, 0.016, 0.125),
            mats["coat_plain"],
            bevel_width=0.004,
            rot_xyz=(0.0, 0.0, -sign * 0.52),
            parent=hips_pivot
        )

    # Bolsillo pectoral + Gafete Institucional Ateneo+ perfectamente anclado en el pecho izquierdo
    add_beveled_box("Doctor_ChestPocket", (-0.105, 0.120, 1.245), (0.072, 0.012, 0.082), mats["coat_plain"], bevel_width=0.003, rot_xyz=(0, 0, 0.10), parent=hips_pivot)
    add_cylinder_clean("Doctor_Pen_Blue", (-0.082, 0.125, 1.282), 0.0035, 0.055, mats["scrubs"], vertices=12, parent=hips_pivot)
    add_cylinder_clean("Doctor_Penlight_Silver", (-0.094, 0.126, 1.285), 0.0042, 0.062, mats["chrome"], vertices=14, parent=hips_pivot)

    add_beveled_box("Doctor_Badge_Holder", (-0.116, 0.128, 1.218), (0.054, 0.005, 0.078), mats["badge"], bevel_width=0.002, rot_xyz=(0, 0, 0.08), parent=hips_pivot)
    add_uv_card("Doctor_Badge_CardFace", (-0.116, 0.132, 1.218), 0.049, 0.072, mats["badge_tex"], rot_xyz=(0, 0, 0.08), parent=hips_pivot)
    add_cylinder_clean("Doctor_Badge_Reel", (-0.114, 0.129, 1.272), 0.011, 0.006, mats["chrome"], rot_xyz=(math.pi / 2, 0, 0.08), vertices=18, parent=hips_pivot)

    build_littmann_stethoscope(mats, hips_pivot)

    head_pivot = add_empty("Doctor_Head_Pivot", (0.0, 0.0, 1.44), parent=hips_pivot)
    build_sculpted_head_and_accessories(mats, head_pivot)

    # =========================================================================
    # 4. BRAZOS SIN PELLIZCO EN CODOS NI ABULTAMIENTO EN HOMBROS
    # =========================================================================
    for s_tag, sign in [("L", -1.0), ("R", 1.0)]:
        sh_x = sign * 0.194
        arm_pivot = add_empty(f"Doctor_Arm_{s_tag}_Pivot", (sh_x, 0.0, 1.375), parent=hips_pivot)

        # Manga superior que nace limpia dentro de la caída del hombro de la bata (Z = 1.395)
        elbow_x = sh_x + sign * 0.012
        create_closed_loft(
            f"Doctor_Arm_Upper_{s_tag}",
            [
                (1.150, elbow_x, 0.002, 0.045, 0.045),          # extremo exacto de codo (crisp_ends evita pellizco)
                (1.235, sh_x + sign * 0.010, 0.000, 0.049, 0.050),
                (1.325, sh_x + sign * 0.004, -0.002, 0.052, 0.054),
                (1.380, sh_x - sign * 0.008, -0.002, 0.046, 0.050),
                (1.398, sh_x - sign * 0.022, -0.002, 0.028, 0.032),
            ],
            mats["coat"],
            segs=20,
            subdiv=1,
            crisp_ends=True,
            parent=arm_pivot
        )

        # Esfera articular interna de continuidad en el codo (evita abertura al flexionar el antebrazo)
        add_ellipsoid(f"Doctor_ElbowJoint_{s_tag}", (elbow_x, 0.002, 1.150), (0.0445, 0.0445, 0.038), mats["coat"], segments=18, rings=12, parent=arm_pivot)

        forearm_pivot = add_empty(f"Doctor_Forearm_{s_tag}_Pivot", (elbow_x, 0.002, 1.150), parent=arm_pivot)

        # Antebrazo solapado suavemente desde Z = 1.156 hasta el puño Z = 0.955
        create_closed_loft(
            f"Doctor_Arm_Lower_{s_tag}",
            [
                (0.955, elbow_x + sign * 0.002, 0.016, 0.038, 0.035),
                (0.985, elbow_x + sign * 0.002, 0.013, 0.041, 0.038),
                (1.070, elbow_x + sign * 0.001, 0.007, 0.044, 0.043),
                (1.154, elbow_x, 0.002, 0.045, 0.045),
            ],
            mats["coat"],
            segs=20,
            subdiv=1,
            crisp_ends=True,
            parent=forearm_pivot
        )
        add_cylinder_clean(
            f"Doctor_CuffButton_{s_tag}",
            (elbow_x + sign * 0.040, -0.004, 0.980),
            0.0055,
            0.004,
            mats["button"],
            rot_xyz=(0, math.pi / 2, 0),
            vertices=12,
            parent=forearm_pivot
        )

        build_gloved_hand(s_tag, elbow_x + sign * 0.002, mats, forearm_pivot)

    # =========================================================================
    # 5. PIERNAS CONTINUAS SIN PELLIZCO EN RODILLAS + CALZADO CLÍNICO
    # =========================================================================
    for s_tag, sign in [("L", -1.0), ("R", 1.0)]:
        lx = sign * 0.096
        leg_pivot = add_empty(f"Doctor_Leg_{s_tag}_Pivot", (lx, 0.0, 0.86), parent=hips_pivot)

        create_closed_loft(
            f"Doctor_Thigh_{s_tag}",
            [
                (0.465, lx, 0.002, 0.058, 0.060),
                (0.585, lx, 0.004, 0.065, 0.068),
                (0.735, lx, 0.000, 0.074, 0.078),
                (0.865, lx, -0.002, 0.076, 0.080),
            ],
            mats["pants"],
            segs=20,
            subdiv=1,
            crisp_ends=True,
            parent=leg_pivot
        )

        # Esfera articular interna de rodilla para flexión continua sin quiebre
        add_ellipsoid(f"Doctor_KneeJoint_{s_tag}", (lx, 0.002, 0.465), (0.0575, 0.0595, 0.046), mats["pants"], segments=18, rings=12, parent=leg_pivot)

        shin_pivot = add_empty(f"Doctor_Shin_{s_tag}_Pivot", (lx, 0.002, 0.465), parent=leg_pivot)

        create_closed_loft(
            f"Doctor_Calf_{s_tag}",
            [
                (0.080, lx, -0.006, 0.053, 0.057),
                (0.145, lx, -0.008, 0.050, 0.053),
                (0.315, lx, -0.008, 0.059, 0.063),
                (0.469, lx, 0.002, 0.058, 0.060),
            ],
            mats["pants"],
            segs=20,
            subdiv=1,
            crisp_ends=True,
            parent=shin_pivot
        )

        build_anatomical_shoe(s_tag, lx, mats, shin_pivot)

    blend_path = Path("assets_src/blender/doctor_character.blend").resolve()
    os.makedirs(blend_path.parent, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"Archivo .blend guardado en: {blend_path}")

    os.makedirs(output_glb.parent, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(output_glb),
        export_format='GLB',
        use_selection=False,
        export_apply=False,
        export_yup=True
    )
    print(f"Modelo 3D exportado exitosamente a: {output_glb}")


if __name__ == "__main__":
    root_dir = Path(__file__).resolve().parent.parent.parent
    out_glb = root_dir / "frontend" / "public" / "models" / "doctor_character.glb"
    tex_out = root_dir / "assets_src" / "textures"
    build_doctor_character(out_glb, tex_out)
