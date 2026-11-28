"""Gestión de colecciones canónicas en hospital_ward.blend."""

import bpy

CANONICAL_COLLECTIONS = (
    "01_Architecture",
    "02_Patients",
    "03_Beds",
    "04_Clinical_Equipment",
    "05_Nursing_Station",
    "06_Ambulance",
    "07_Exterior_Landscape",
    "08_Signage",
)


def ensure_canonical_collections() -> dict:
    """Crea y enlaza las colecciones canónicas en la escena activa si no existen."""
    scene_root = bpy.context.scene.collection
    col_map = {}
    for col_name in CANONICAL_COLLECTIONS:
        col = bpy.data.collections.get(col_name)
        if col is None:
            col = bpy.data.collections.new(col_name)
        if col.name not in scene_root.children:
            scene_root.children.link(col)
        col_map[col_name] = col
    return col_map


def link_to_collection(obj, col_name: str):
    """Mueve un objeto exclusivamente a la colección canónica indicada."""
    col = bpy.data.collections.get(col_name)
    if col is None:
        col = bpy.data.collections.new(col_name)
        bpy.context.scene.collection.children.link(col)

    for existing in list(obj.users_collection):
        existing.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def classify_object_collection(name: str) -> str:
    """Clasifica determinísticamente un objeto por su convención de nombres."""
    if name.startswith("Amb_"):
        return "06_Ambulance"

    if any(token in name for token in (
        "3DText", "BoxSign", "Totem", "ExitSign", "Ward_Clock",
    )):
        return "08_Signage"

    if any(token in name for token in (
        "Patient", "Blanket", "O2Mask", "Pillow",
    )):
        return "02_Patients"

    if name.startswith("Bed_") and any(token in name for token in (
        "Frame", "Mattress", "Headboard", "Footboard", "Rail", "Wheel",
        "Fork", "Brake", "Piston", "Backrest", "Sheet", "Base", "Caster",
        "Deck", "Bumper",
    )) and not any(token in name for token in ("Monitor", "IV", "Table")):
        return "03_Beds"

    if any(token in name for token in (
        "CrashCart", "Monitor", "ScreenPlane", "Headwall", "GasO2", "GasVac",
        "GasAir", "Rotameter", "Canister", "IV", "Infusion", "SurgLamp",
        "AlarmLamp", "Dispenser", "Biohazard", "Table", "KidneyTray",
        "WaterCup", "Chart", "Defib", "Oxygen", "AnatomyLab_",
    )):
        if name.startswith("Desk_"):
            return "05_Nursing_Station"
        return "04_Clinical_Equipment"

    if any(token in name for token in (
        "NurseStation", "NurseChair", "Desk_",
    )):
        return "05_Nursing_Station"

    if any(token in name for token in (
        "Tree", "Bush", "Hedge", "Lawn", "Asphalt", "Crosswalk", "Sidewalk",
        "Curb", "Bollard", "LampPost", "StreetLamp", "Bench", "SkyCloud",
        "Planter", "Campus_", "Road_", "Plaza_",
    )):
        return "07_Exterior_Landscape"

    return "01_Architecture"


def organize_scene_collections():
    """Garantiza todas las colecciones canónicas y clasifica cada objeto de la escena."""
    ensure_canonical_collections()
    counts = {name: 0 for name in CANONICAL_COLLECTIONS}
    for obj in list(bpy.data.objects):
        target = classify_object_collection(obj.name)
        link_to_collection(obj, target)
        counts[target] += 1
    return counts
