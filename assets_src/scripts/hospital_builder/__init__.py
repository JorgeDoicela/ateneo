"""Paquete modular de generación procedural 3D para Hospital Ateneo+."""

from .collections import (
    CANONICAL_COLLECTIONS,
    ensure_canonical_collections,
    link_to_collection,
    classify_object_collection,
    organize_scene_collections,
)
from .materials import (
    srgb_to_linear,
    srgb_tuple,
    get_principled_bsdf,
    make_material,
    make_textured_material,
    build_hospital_materials,
)
from .mesh_kit import (
    parent_world,
    add_empty,
    scale_object_uvs,
    finalize_mesh_object,
    create_closed_loft,
    create_bezier_tube,
    create_lathe_profile,
    create_extruded_profile,
    add_beveled_box,
    add_cylinder_clean,
    add_ellipsoid,
    add_screen_plane,
    add_3d_text,
    add_box,
    add_cylinder,
    add_sphere,
    add_tube_curve,
    create_pleated_curtain,
)
from .patients import build_organic_patient
from .beds import build_semifowler_bed
from .clinical_equipment import build_bay_clinical_equipment, build_crash_cart
from .nursing_station import build_nursing_station, build_ward_curtains_and_hvac
from .ambulance import build_emergency_ambulance
from .exterior import build_hospital_exterior_and_plaza
from .anatomy_lab import build_anatomy_station

__all__ = [
    "CANONICAL_COLLECTIONS",
    "ensure_canonical_collections",
    "link_to_collection",
    "classify_object_collection",
    "organize_scene_collections",
    "srgb_to_linear",
    "srgb_tuple",
    "get_principled_bsdf",
    "make_material",
    "make_textured_material",
    "build_hospital_materials",
    "parent_world",
    "add_empty",
    "scale_object_uvs",
    "finalize_mesh_object",
    "create_closed_loft",
    "create_bezier_tube",
    "create_lathe_profile",
    "create_extruded_profile",
    "add_beveled_box",
    "add_cylinder_clean",
    "add_ellipsoid",
    "add_screen_plane",
    "add_3d_text",
    "add_box",
    "add_cylinder",
    "add_sphere",
    "add_tube_curve",
    "create_pleated_curtain",
    "build_organic_patient",
    "build_semifowler_bed",
    "build_bay_clinical_equipment",
    "build_crash_cart",
    "build_nursing_station",
    "build_ward_curtains_and_hvac",
    "build_emergency_ambulance",
    "build_hospital_exterior_and_plaza",
    "build_anatomy_station",
]
