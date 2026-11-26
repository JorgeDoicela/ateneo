"""Fábrica de materiales PBR estandarizados para Blender 5.3 y glTF 2.0."""

import os
from pathlib import Path
import bpy


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb_tuple(rgb):
    return (srgb_to_linear(rgb[0]), srgb_to_linear(rgb[1]), srgb_to_linear(rgb[2]), 1.0)


def get_principled_bsdf(mat):
    """Localiza el nodo Principled BSDF por tipo (inmune a localización de idioma)."""
    if not mat or not mat.use_nodes or not mat.node_tree:
        return None
    return next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)


def make_material(
    name: str,
    srgb,
    metallic: float = 0.0,
    roughness: float = 0.4,
    emission=None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    coat_weight: float = 0.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = get_principled_bsdf(mat)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = srgb_tuple(srgb)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if coat_weight > 0.0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat_weight
        if alpha < 1.0:
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = alpha
            if hasattr(mat, "blend_method"):
                mat.blend_method = "BLEND"
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = "BLENDED"
        if emission is not None and emission_strength > 0:
            esock = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
            if esock in bsdf.inputs:
                bsdf.inputs[esock].default_value = srgb_tuple(emission)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_textured_material(
    name: str,
    albedo_path,
    rough_path=None,
    normal_path=None,
    normal_strength: float = 0.8,
    metallic: float = 0.0,
    default_roughness: float = 0.25,
    emissive: bool = False,
    emission_strength: float = 2.0,
):
    """Crea un material Principled BSDF conectando Albedo, Roughness y Normal Map PBR."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = get_principled_bsdf(mat)
    if bsdf is None:
        return mat

    bsdf.inputs["Metallic"].default_value = metallic

    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(albedo_path), check_existing=True)
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if emissive:
        esock = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
        if esock in bsdf.inputs:
            links.new(tex.outputs["Color"], bsdf.inputs[esock])
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength

    if rough_path and os.path.exists(rough_path):
        rtex = nodes.new("ShaderNodeTexImage")
        rtex.image = bpy.data.images.load(str(rough_path), check_existing=True)
        rtex.image.colorspace_settings.name = "Non-Color"
        links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = default_roughness

    if normal_path and os.path.exists(normal_path):
        ntex = nodes.new("ShaderNodeTexImage")
        ntex.image = bpy.data.images.load(str(normal_path), check_existing=True)
        ntex.image.colorspace_settings.name = "Non-Color"
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_hospital_materials(tex_dir: Path) -> dict:
    """Construye el catálogo completo de materiales PBR del complejo hospitalario."""
    return {
        "floor": make_textured_material(
            "Mat_FloorVinyl",
            tex_dir / "floor_basecolor.png",
            rough_path=tex_dir / "floor_roughness.png",
            normal_path=tex_dir / "floor_normal.png",
            normal_strength=0.65,
        ),
        "asphalt": make_textured_material(
            "Mat_AsphaltRoad",
            tex_dir / "asphalt_basecolor.png",
            default_roughness=0.82,
        ),
        "grass": make_textured_material(
            "Mat_CampusGrass",
            tex_dir / "grass_basecolor.png",
            rough_path=tex_dir / "grass_roughness.png",
            emissive=False,
        ),
        "corridor_stripe": make_material("Mat_CorridorStripe", (0.12, 0.42, 0.66), metallic=0.05, roughness=0.22),
        "corridor_border": make_material("Mat_CorridorBorder", (0.95, 0.97, 0.99), metallic=0.0, roughness=0.25),
        "wall_upper": make_material("Mat_WallUpper", (0.93, 0.95, 0.97), metallic=0.0, roughness=0.58),
        "wall_wainscot": make_material("Mat_WallWainscot", (0.20, 0.36, 0.47), metallic=0.04, roughness=0.35),
        "baseboard": make_material("Mat_Baseboard", (0.16, 0.20, 0.25), metallic=0.08, roughness=0.42),
        "ceiling": make_textured_material(
            "Mat_CeilingAcoustic",
            tex_dir / "ceiling_basecolor.png",
            default_roughness=0.72,
        ),
        "led_panel": make_material("Mat_LedPanel", (1.0, 1.0, 1.0), emission=(0.96, 0.99, 1.0), emission_strength=2.8),
        "steel": make_material("Mat_SurgicalSteel", (0.82, 0.85, 0.88), metallic=0.85, roughness=0.20),
        "satin_pillar": make_material("Mat_SatinAluminum", (0.86, 0.90, 0.94), metallic=0.55, roughness=0.26),
        "dark_metal": make_material("Mat_DarkChassis", (0.14, 0.18, 0.23), metallic=0.52, roughness=0.32),
        "white_plastic": make_material("Mat_WhitePolymer", (0.94, 0.96, 0.98), metallic=0.04, roughness=0.28),
        "teal_plastic": make_material("Mat_MedicalTeal", (0.10, 0.44, 0.60), metallic=0.06, roughness=0.30),
        "facade_white": make_textured_material(
            "Mat_FacadeAlucobond",
            tex_dir / "facade_basecolor.png",
            default_roughness=0.34,
        ),
        "facade_blue": make_material("Mat_FacadeMedicalBlue", (0.07, 0.34, 0.66), metallic=0.18, roughness=0.26),
        "curtain_glass": make_material("Mat_CurtainWallGlass", (0.18, 0.44, 0.68), metallic=0.72, roughness=0.06),
        "clear_glass": make_material("Mat_ClearPortalGlass", (0.78, 0.92, 0.98), metallic=0.10, roughness=0.05, alpha=0.24),
        "mattress": make_material("Mat_Mattress", (0.13, 0.30, 0.50), metallic=0.0, roughness=0.48),
        "sheet": make_material("Mat_SheetWhite", (0.96, 0.97, 0.99), metallic=0.0, roughness=0.78),
        "blanket": make_material("Mat_BlanketBlue", (0.58, 0.77, 0.90), metallic=0.0, roughness=0.74),
        "curtain": make_textured_material(
            "Mat_PrivacyCurtain",
            tex_dir / "curtain_basecolor.png",
            normal_path=tex_dir / "curtain_normal.png",
            normal_strength=0.75,
            default_roughness=0.82,
        ),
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
        "ecg_screen": make_textured_material(
            "Mat_ECGMonitor",
            tex_dir / "ecg_screen.png",
            emissive=True,
            emission_strength=2.0,
        ),
        "red_alarm": make_material("Mat_RedAlarm", (0.95, 0.12, 0.12), emission=(1.0, 0.15, 0.15), emission_strength=3.6),
        "cyan_led": make_material("Mat_CyanStatus", (0.10, 0.75, 0.95), emission=(0.10, 0.82, 1.0), emission_strength=2.8),
        "exit_green": make_material("Mat_ExitSign", (0.08, 0.78, 0.32), emission=(0.10, 0.90, 0.38), emission_strength=2.6),
        "iv_bag": make_material("Mat_SalineBag", (0.85, 0.93, 0.98), metallic=0.0, roughness=0.14),
        "glass_window": make_material(
            "Mat_DaylightWindow",
            (0.88, 0.95, 1.0),
            roughness=0.1,
            emission=(0.82, 0.93, 1.0),
            emission_strength=1.8,
        ),
        "crash_red": make_material("Mat_CrashCartRed", (0.82, 0.10, 0.14), metallic=0.18, roughness=0.26, coat_weight=0.35),
        "gas_o2": make_material("Mat_GasO2", (0.12, 0.68, 0.28), metallic=0.4, roughness=0.3),
        "gas_air": make_material("Mat_GasAir", (0.92, 0.76, 0.12), metallic=0.4, roughness=0.3),
        "gas_vac": make_material("Mat_GasVac", (0.95, 0.95, 0.95), metallic=0.4, roughness=0.3),
        "foliage": make_material("Mat_TreeFoliage", (0.16, 0.44, 0.20), metallic=0.0, roughness=0.82),
        "foliage_light": make_material("Mat_TreeFoliageLight", (0.24, 0.56, 0.26), metallic=0.0, roughness=0.80),
        "wood_trunk": make_material("Mat_TreeTrunk", (0.34, 0.23, 0.15), metallic=0.0, roughness=0.88),
        "soil": make_material("Mat_PlanterSoil", (0.20, 0.16, 0.13), metallic=0.0, roughness=0.92),
    }
