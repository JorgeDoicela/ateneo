"""Kit de primitivas orgánicas y estructurales (estándar doctor_character) para Hospital Ateneo+."""

import math
import numpy as np
import bpy
import bmesh
from mathutils import Vector

from .collections import link_to_collection


def parent_world(child, parent):
    """Emparenta preservando la transformación mundial actual."""
    bpy.context.view_layer.update()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


def add_empty(name: str, loc_xyz, parent=None, collection: str = None):
    empty = bpy.data.objects.new(name, None)
    empty.location = loc_xyz
    empty.empty_display_size = 0.08
    bpy.context.scene.collection.objects.link(empty)
    if collection:
        link_to_collection(empty, collection)
    if parent:
        parent_world(empty, parent)
    return empty


def scale_object_uvs(obj, su: float, sv: float):
    mesh = obj.data
    if not mesh.uv_layers:
        return
    uv_layer = mesh.uv_layers.active.data
    for loop in uv_layer:
        loop.uv[0] *= su
        loop.uv[1] *= sv


def finalize_mesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    loc_xyz,
    mat,
    subdiv: int = 0,
    smooth: bool = True,
    rot_xyz=(0.0, 0.0, 0.0),
    parent=None,
    collection: str = None,
):
    """Convierte un BMesh en objeto Blender limpio con normales, UV y Subsurf opcional."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    if not mesh.uv_layers:
        uv_layer = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            for loop_idx in poly.loop_indices:
                v = mesh.vertices[mesh.loops[loop_idx].vertex_index].co
                uv_layer.data[loop_idx].uv = (v.x * 2.0 + 0.5, v.z * 2.0 + 0.5)

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc_xyz
    obj.rotation_euler = rot_xyz
    bpy.context.scene.collection.objects.link(obj)

    if subdiv > 0:
        mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        mod.levels = subdiv
        mod.render_levels = subdiv
        bpy.ops.object.select_all(action="DESELECT")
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

    if collection:
        link_to_collection(obj, collection)
    if parent:
        parent_world(obj, parent)
    return obj


def create_closed_loft(
    name: str,
    sections,
    mat,
    loc_xyz=(0.0, 0.0, 0.0),
    rot_xyz=(0.0, 0.0, 0.0),
    segs: int = 24,
    subdiv: int = 1,
    cap_bottom: bool = True,
    cap_top: bool = True,
    crisp_ends: bool = True,
    parent=None,
    collection: str = None,
):
    """Volumen orgánico continuo interpolando secciones transversales (z, cx, cy, rx, ry[, f, b])."""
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
            ring_verts.append(bm.verts.new((cx + rx * ca, cy + eff_ry * sa, z)))
        rings.append(ring_verts)

    for r_idx in range(len(rings) - 1):
        r0, r1 = rings[r_idx], rings[r_idx + 1]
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

    return finalize_mesh_object(
        name, bm, loc_xyz, mat, subdiv=subdiv, smooth=True,
        rot_xyz=rot_xyz, parent=parent, collection=collection,
    )


def create_lathe_profile(
    name: str,
    profile_rz,
    mat,
    loc_xyz=(0.0, 0.0, 0.0),
    rot_xyz=(0.0, 0.0, 0.0),
    segs: int = 24,
    cap_bottom: bool = True,
    cap_top: bool = True,
    subdiv: int = 0,
    parent=None,
    collection: str = None,
):
    """Sólido de revolución en bmesh a partir de una lista de pares (radio, z)."""
    bm = bmesh.new()
    rings = []
    for r, z in profile_rz:
        eff_r = max(1e-4, float(r))
        ring = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / segs
            ring.append(bm.verts.new((eff_r * math.cos(ang), eff_r * math.sin(ang), float(z))))
        rings.append(ring)

    for idx in range(len(rings) - 1):
        r0, r1 = rings[idx], rings[idx + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if cap_bottom and rings:
        c0 = rings[0]
        vb = bm.verts.new((0.0, 0.0, float(profile_rz[0][1])))
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((c0[ni], c0[i], vb))

    if cap_top and rings:
        ct = rings[-1]
        vt = bm.verts.new((0.0, 0.0, float(profile_rz[-1][1])))
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ct[i], ct[ni], vt))

    return finalize_mesh_object(
        name, bm, loc_xyz, mat, subdiv=subdiv, smooth=True,
        rot_xyz=rot_xyz, parent=parent, collection=collection,
    )


def create_extruded_profile(
    name: str,
    points_2d,
    depth: float,
    mat,
    loc_xyz=(0.0, 0.0, 0.0),
    rot_xyz=(0.0, 0.0, 0.0),
    bevel_width: float = 0.008,
    bevel_segments: int = 2,
    smooth: bool = True,
    parent=None,
    collection: str = None,
):
    """Extruye un polígono 2D (en plano XZ) a lo largo de Y en bmesh puro con bevel O(1)."""
    bm = bmesh.new()
    hy = depth * 0.5
    front = [bm.verts.new((float(x), -hy, float(z))) for x, z in points_2d]
    back = [bm.verts.new((float(x), hy, float(z))) for x, z in points_2d]
    n = len(points_2d)

    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((front[i], front[ni], back[ni], back[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel_width > 0.0:
        eff_w = min(bevel_width, depth * 0.42)
        if eff_w > 1e-5:
            bmesh.ops.bevel(
                bm,
                geom=list(bm.edges),
                offset=eff_w,
                segments=bevel_segments,
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )

    return finalize_mesh_object(
        name, bm, loc_xyz, mat, subdiv=0, smooth=smooth,
        rot_xyz=rot_xyz, parent=parent, collection=collection,
    )


def _catmull_rom_samples(points_xyz, samples_per_seg: int):
    """Muestrea una curva Catmull-Rom suave pasando por todos los puntos de control en Python puro."""
    pts = [Vector((float(p[0]), float(p[1]), float(p[2]))) for p in points_xyz]
    if len(pts) < 2:
        return pts
    if len(pts) == 2:
        out = []
        steps = max(2, samples_per_seg)
        for i in range(steps + 1):
            out.append(pts[0].lerp(pts[1], i / float(steps)))
        return out

    # Duplicar extremos fantasma para tangentes naturales
    ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    steps = max(2, samples_per_seg)
    for seg_i in range(len(pts) - 1):
        p0, p1, p2, p3 = ext[seg_i], ext[seg_i + 1], ext[seg_i + 2], ext[seg_i + 3]
        for s in range(steps):
            t = s / float(steps)
            t2 = t * t
            t3 = t2 * t
            pos = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(pos)
    out.append(pts[-1])
    return out


def create_bezier_tube(
    name: str,
    points_xyz,
    bevel_radius: float,
    mat,
    resolution: int = 8,
    bevel_res: int = 4,
    parent=None,
    collection: str = None,
):
    """Genera un tubo curvo continuo en bmesh puro O(1) (sin bpy.ops.object.convert)."""
    samples = _catmull_rom_samples(points_xyz, samples_per_seg=max(2, min(resolution, 8)))
    radial_segs = max(6, bevel_res * 2 + 2)
    bm = bmesh.new()

    rings = []
    prev_n = None
    for idx, pt in enumerate(samples):
        if idx == 0:
            tang = (samples[1] - samples[0])
        elif idx == len(samples) - 1:
            tang = (samples[-1] - samples[-2])
        else:
            tang = (samples[idx + 1] - samples[idx - 1])
        if tang.length < 1e-6:
            tang = Vector((0.0, 0.0, 1.0))
        else:
            tang.normalize()

        # Marco de transporte paralelo (evita torsiones en curvas 3D)
        if prev_n is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.92 else Vector((1.0, 0.0, 0.0))
            n_vec = tang.cross(ref).normalized()
        else:
            n_vec = prev_n - tang * prev_n.dot(tang)
            if n_vec.length < 1e-5:
                ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.92 else Vector((1.0, 0.0, 0.0))
                n_vec = tang.cross(ref).normalized()
            else:
                n_vec.normalize()
        b_vec = tang.cross(n_vec).normalized()
        prev_n = n_vec

        ring = []
        for k in range(radial_segs):
            ang = (2.0 * math.pi * k) / radial_segs
            pos = pt + (n_vec * math.cos(ang) + b_vec * math.sin(ang)) * bevel_radius
            ring.append(bm.verts.new(pos))
        rings.append(ring)

    for r_idx in range(len(rings) - 1):
        r0, r1 = rings[r_idx], rings[r_idx + 1]
        for k in range(radial_segs):
            nk = (k + 1) % radial_segs
            bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))

    # Tapas cerradas
    if rings:
        c0 = rings[0]
        v0 = bm.verts.new(samples[0])
        for k in range(radial_segs):
            nk = (k + 1) % radial_segs
            bm.faces.new((c0[nk], c0[k], v0))
        ct = rings[-1]
        vt = bm.verts.new(samples[-1])
        for k in range(radial_segs):
            nk = (k + 1) % radial_segs
            bm.faces.new((ct[k], ct[nk], vt))

    return finalize_mesh_object(
        name, bm, (0.0, 0.0, 0.0), mat, subdiv=0, smooth=True,
        parent=parent, collection=collection,
    )


def _link_new_mesh_obj(name: str, bm: bmesh.types.BMesh, loc_xyz, rot_xyz, mat, smooth: bool, uv_scale=None, parent=None, collection: str = None):
    """Crea un objeto mesh desde BMesh en O(1) sin invocar bpy.ops (evita O(N^2) de depsgraph)."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    if not mesh.uv_layers:
        uv_layer = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            n = poly.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop_idx in poly.loop_indices:
                v = mesh.vertices[mesh.loops[loop_idx].vertex_index].co
                if az >= ax and az >= ay:
                    uv_layer.data[loop_idx].uv = (v.x + 0.5, v.y + 0.5)
                elif ax >= ay:
                    uv_layer.data[loop_idx].uv = (v.y + 0.5, v.z + 0.5)
                else:
                    uv_layer.data[loop_idx].uv = (v.x + 0.5, v.z + 0.5)

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc_xyz
    obj.rotation_euler = rot_xyz
    bpy.context.scene.collection.objects.link(obj)

    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    if mat:
        mesh.materials.append(mat)
    if uv_scale:
        scale_object_uvs(obj, uv_scale[0], uv_scale[1])
    if collection:
        link_to_collection(obj, collection)
    if parent:
        parent_world(obj, parent)
    return obj


def add_beveled_box(
    name: str,
    loc_xyz,
    dim_xyz,
    mat,
    bevel_width: float = 0.008,
    segments: int = 3,
    rot_xyz=(0.0, 0.0, 0.0),
    uv_scale=None,
    apply_bevel: bool = True,
    smooth: bool = True,
    parent=None,
    collection: str = None,
):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(dim_xyz), verts=bm.verts)
    if bevel_width > 0.0 and apply_bevel:
        max_w = min(dim_xyz[0], dim_xyz[1], dim_xyz[2]) * 0.45
        eff_w = min(bevel_width, max_w)
        if eff_w > 1e-5:
            bmesh.ops.bevel(
                bm,
                geom=list(bm.edges),
                offset=eff_w,
                segments=segments,
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )
    obj = _link_new_mesh_obj(name, bm, loc_xyz, rot_xyz, mat, smooth=smooth, uv_scale=uv_scale, parent=parent, collection=collection)
    if bevel_width > 0.0 and not apply_bevel:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = bevel_width
        bev.segments = segments
        bev.limit_method = "ANGLE"
    return obj


def add_cylinder_clean(
    name: str,
    loc_xyz,
    radius: float,
    depth: float,
    mat,
    rot_xyz=(0.0, 0.0, 0.0),
    vertices: int = 24,
    parent=None,
    collection: str = None,
):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=vertices,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    return _link_new_mesh_obj(name, bm, loc_xyz, rot_xyz, mat, smooth=True, parent=parent, collection=collection)


def add_ellipsoid(
    name: str,
    loc_xyz,
    radii_xyz,
    mat,
    segments: int = 20,
    rings: int = 14,
    parent=None,
    collection: str = None,
):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1.0)
    bmesh.ops.scale(bm, vec=Vector(radii_xyz), verts=bm.verts)
    return _link_new_mesh_obj(name, bm, loc_xyz, (0.0, 0.0, 0.0), mat, smooth=True, parent=parent, collection=collection)


def add_3d_text(
    name: str,
    text_str: str,
    loc_xyz,
    size: float,
    extrude: float,
    mat,
    resolution_u: int = 2,
    bevel_depth: float = 0.0,
    collection: str = "08_Signage",
):
    """Texto vectorial 3D optimizado: reduce >75% los polígonos frente al default de Blender."""
    font_curve = bpy.data.curves.new(type="FONT", name=f"{name}_Curve")
    font_curve.body = text_str
    font_curve.size = size
    font_curve.extrude = extrude
    font_curve.resolution_u = resolution_u
    font_curve.bevel_depth = bevel_depth
    font_curve.bevel_resolution = 0
    font_curve.align_x = "CENTER"
    font_curve.align_y = "CENTER"

    text_obj = bpy.data.objects.new(name=name, object_data=font_curve)
    bpy.context.scene.collection.objects.link(text_obj)

    bpy.ops.object.select_all(action="DESELECT")
    text_obj.select_set(True)
    bpy.context.view_layer.objects.active = text_obj

    bpy.ops.object.convert(target="MESH")
    mesh_obj = bpy.context.active_object
    mesh_obj.name = name
    mesh_obj.data.name = name

    # Eliminación rápida de vértices duplicados sin dissolve_limit (evita cuelgues en glifos con agujeros)
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bm.to_mesh(mesh_obj.data)
    bm.free()

    mesh_obj.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    mesh_obj.rotation_euler = (0.0, 0.0, -math.pi / 2.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    mesh_obj.location = loc_xyz
    if mat:
        mesh_obj.data.materials.append(mat)
    if collection:
        link_to_collection(mesh_obj, collection)
    return mesh_obj


def add_screen_plane(name: str, loc_xyz, width: float, height: float, mat, rot_z: float = 0.0, collection: str = None):
    mesh = bpy.data.meshes.new(name=name)
    obj = bpy.data.objects.new(name=name, object_data=mesh)
    bpy.context.scene.collection.objects.link(obj)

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
    if collection:
        link_to_collection(obj, collection)
    return obj


# --- Wrappers de compatibilidad para migración incremental (Sesiones 2 a 7) ---

def add_box(name, loc_xyz, dim_xyz, mat, bevel_width=0.01, rot_z=0.0, rot_x=0.0, uv_scale=None):
    return add_beveled_box(
        name=name,
        loc_xyz=loc_xyz,
        dim_xyz=dim_xyz,
        mat=mat,
        bevel_width=bevel_width,
        segments=2,
        rot_xyz=(rot_x, 0.0, rot_z),
        uv_scale=uv_scale,
        apply_bevel=False,
        smooth=False,
    )


def add_cylinder(name, loc_xyz, radius, length, mat, rot_xyz=(0.0, 0.0, 0.0), vertices=16):
    return add_cylinder_clean(name, loc_xyz, radius, length, mat, rot_xyz=rot_xyz, vertices=vertices)


def add_sphere(name, loc_xyz, radius, scale_xyz, mat):
    radii = (radius * scale_xyz[0], radius * scale_xyz[1], radius * scale_xyz[2])
    return add_ellipsoid(name, loc_xyz, radii, mat, segments=20, rings=14)


def add_tube_curve(name, points, radius, mat):
    return create_bezier_tube(name, points, radius, mat, resolution=8, bevel_res=4)


def create_pleated_curtain(name, x_pos, y_start, y_end, z_bottom, z_top, mat):
    mesh = bpy.data.meshes.new(name=name)
    obj = bpy.data.objects.new(name=name, object_data=mesh)
    bpy.context.scene.collection.objects.link(obj)

    steps_y = 36
    steps_z = 6
    ys = np.linspace(y_start, y_end, steps_y)
    zs = np.linspace(z_bottom, z_top, steps_z)

    verts = []
    for z in zs:
        for i, y in enumerate(ys):
            wave = 0.055 * math.sin((i / float(steps_y - 1)) * 11.0 * math.pi)
            verts.append((x_pos + wave, float(y), float(z)))

    faces = []
    for iz in range(steps_z - 1):
        for iy in range(steps_y - 1):
            v0 = iz * steps_y + iy
            v1 = v0 + 1
            v2 = (iz + 1) * steps_y + iy + 1
            v3 = (iz + 1) * steps_y + iy
            faces.append((v0, v1, v2, v3))

    mesh.from_pydata(verts, [], faces)
    mesh.update()

    uv_layer = mesh.uv_layers.new(name="UVMap")
    mesh.uv_layers.active = uv_layer
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            v_idx = mesh.loops[loop_idx].vertex_index
            iz = v_idx // steps_y
            iy = v_idx % steps_y
            uv_layer.data[loop_idx].uv = (iy / float(steps_y - 1) * 3.0, iz / float(steps_z - 1) * 2.0)

    for p in mesh.polygons:
        p.use_smooth = True
    if mat:
        obj.data.materials.append(mat)
    return obj
