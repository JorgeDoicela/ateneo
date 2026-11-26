"""Utilidad rápida de render de verificación (Cycles CPU bajo muestreo) para Blender 5.3 CLI."""

import sys
import math
from pathlib import Path
import bpy
from mathutils import Vector


def setup_fast_verify_scene(samples: int = 16, width: int = 768, height: int = 432):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.image_settings.file_format = "PNG"

    if scene.world is None:
        scene.world = bpy.data.worlds.new("VerifyWorld")
    scene.world.use_nodes = True
    bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value = (0.72, 0.82, 0.92, 1.0)
        bg.inputs[1].default_value = 0.85

    sun_data = bpy.data.lights.new("VerifySun", type="SUN")
    sun_data.energy = 3.2
    sun = bpy.data.objects.new("VerifySun", sun_data)
    sun.rotation_euler = (math.radians(48), math.radians(18), math.radians(-35))
    scene.collection.objects.link(sun)

    # Luz interior suave para inspección del pabellón
    for lx in (-6.0, 0.0, 6.0):
        pt_data = bpy.data.lights.new(f"VerifyFill_{lx}", type="POINT")
        pt_data.energy = 350.0
        pt_data.shadow_soft_size = 0.8
        pt = bpy.data.objects.new(f"VerifyFill_{lx}", pt_data)
        pt.location = (lx, 0.0, 3.2)
        scene.collection.objects.link(pt)

    cam_data = bpy.data.cameras.new("VerifyCam")
    cam_data.lens = 28
    cam = bpy.data.objects.new("VerifyCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene, cam


def render_shot(scene, cam, pos, target, out_path: Path, lens: float = 28.0):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cam.data.lens = lens
    cam.location = Vector(pos)
    direction = Vector(target) - Vector(pos)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    # Uso: blender -b hospital_ward.blend -P render_verify.py -- <out_dir> <preset>
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    out_dir = Path(extra[0]) if len(extra) >= 1 else Path(".")
    preset = extra[1] if len(extra) >= 2 else "session1"

    scene, cam = setup_fast_verify_scene(samples=14, width=768, height=432)

    if preset == "session1":
        render_shot(scene, cam, (-36.0, 0.0, 3.2), (-12.0, 0.0, 4.2), out_dir / "s1_exterior.png", lens=28.0)
        render_shot(scene, cam, (-8.5, 0.0, 1.65), (6.0, 0.0, 1.35), out_dir / "s1_interior.png", lens=26.0)
    elif preset == "session2":
        # Close-up Bed_01 (Choque 1 adulto con O2, bx=-7.0, by=5.2, is_north=True)
        render_shot(scene, cam, (-5.7, 3.55, 1.55), (-7.0, 5.45, 0.90), out_dir / "s2_bed01_closeup.png", lens=36.0)
        # Close-up Bed_06 (Box 6 pediátrico, bx=7.0, by=-5.2, is_north=False)
        render_shot(scene, cam, (5.75, -3.55, 1.50), (7.0, -5.45, 0.88), out_dir / "s2_bed06_pediatric.png", lens=36.0)
    elif preset == "session3":
        # Vista 3/4 completa de Bed_03 (Box 3, bx=0.0, by=5.2, sin O2 para ver cama/barandales/ruedas/cabecero limpio)
        render_shot(scene, cam, (1.85, 3.15, 1.28), (0.0, 5.20, 0.62), out_dir / "s3_bed03_threequarter.png", lens=32.0)
        # Vista baja lateral de ruedas, chasis, pistones y barandales
        render_shot(scene, cam, (1.55, 4.40, 0.58), (0.0, 5.15, 0.42), out_dir / "s3_bed03_chassis.png", lens=34.0)
    elif preset == "session4":
        # Close-up Carro de Paro ACLS (-3.9, 7.8)
        render_shot(scene, cam, (-4.65, 6.20, 1.25), (-3.85, 7.80, 0.72), out_dir / "s4_crash_cart.png", lens=36.0)
        # Vista de equipamiento UCI en Bed_01 (monitor, headwall, portasueros, lámpara cialítica)
        render_shot(scene, cam, (-5.15, 2.85, 1.75), (-7.0, 6.60, 1.80), out_dir / "s4_uci_equipment.png", lens=26.0)
    elif preset == "session5":
        # Vista pasillo central hacia central de enfermería, difusores HVAC y cortinas
        render_shot(scene, cam, (2.2, 0.0, 1.65), (10.2, 0.0, 1.20), out_dir / "s5_corridor_nursing.png", lens=28.0)
        # Close-up 3/4 de la estación de enfermería y sillas ergonómicas
        render_shot(scene, cam, (11.2, -2.9, 1.55), (9.8, 0.0, 0.88), out_dir / "s5_nursing_chairs.png", lens=30.0)
    elif preset == "session6":
        # Vista 3/4 delantera-lateral de la Ambulancia SVA (ax=-21.8, ay=-6.8)
        render_shot(scene, cam, (-26.8, -1.6, 1.85), (-21.8, -6.2, 1.30), out_dir / "s6_ambulance_front.png", lens=32.0)
        # Vista 3/4 trasera de la Ambulancia SVA
        render_shot(scene, cam, (-26.5, -12.0, 1.85), (-21.8, -7.2, 1.35), out_dir / "s6_ambulance_rear.png", lens=32.0)
    elif preset == "session7":
        # Render oficial actualizado de fachada + explanada + ambulancia + árboles orgánicos + bancos
        scene.render.resolution_x = 1280
        scene.render.resolution_y = 720
        render_shot(scene, cam, (-37.5, 0.0, 3.0), (-12.0, 0.0, 4.2), out_dir / "preview_render.png", lens=26.0)
        scene.render.resolution_x = 768
        scene.render.resolution_y = 432
        render_shot(scene, cam, (-34.5, 6.2, 2.1), (-22.5, 5.2, 1.8), out_dir / "s7_plaza_detail.png", lens=28.0)
    print("VERIFY_RENDERS_OK")
