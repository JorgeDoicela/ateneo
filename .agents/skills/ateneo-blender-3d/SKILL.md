---
name: ateneo-blender-3d
description: Activa esta skill para tareas de modelado 3D procedural en Blender 5.3 CLI/MCP, mantenimiento del paquete hospital_builder/, materiales PBR, exportación glTF/GLB e integración espacial con Three.js / React Three Fiber en Ateneo+.
---

# Pipeline Modular 3D en Blender y Contratos WebGL — Ateneo+

Esta habilidad establece las directrices técnicas, módulos y contratos inmutables para construir, modificar y validar los activos 3D de **Ateneo+** (`hospital_ward.blend/.glb` y `doctor_character.blend/.glb`).

---

## 1. Arquitectura Modular de Fuentes 3D (`assets_src/`)

* **Avatar médico:** `assets_src/scripts/build_doctor_character.py` → `assets_src/blender/doctor_character.blend` y `frontend/public/models/doctor_character.glb`.
* **Complejo hospitalario:** `assets_src/scripts/build_master_hospital.py` (orquestador CLI) + paquete `assets_src/scripts/hospital_builder/`:
  - `mesh_kit.py`: primitivas orgánicas y estructurales en `bmesh` puro O(1) (`create_closed_loft`, `create_lathe_profile`, `create_extruded_profile`, `create_bezier_tube`, `add_beveled_box`, `add_cylinder_clean`, `add_ellipsoid`, `add_3d_text` optimizado).
  - `materials.py`: fábrica Principled BSDF buscando nodos por `n.type == "BSDF_PRINCIPLED"` (inmune a idioma) y conectando `ShaderNodeNormalMap` (`Non-Color`) y mapas de rugosidad.
  - `collections.py`: clasificación determinista en 8 colecciones canónicas (`01_Architecture`, `02_Patients`, `03_Beds`, `04_Clinical_Equipment`, `05_Nursing_Station`, `06_Ambulance`, `07_Exterior_Landscape`, `08_Signage`).
  - `patients.py`: 6 pacientes anatómicos diferenciados (incl. pediátrico en `Bed_06`), almohadas acolchadas, mantas drapeadas continuas y oxigenoterapia en `Bed_01`/`Bed_02`.
  - `beds.py`: 6 camas UCI Semi-Fowler (32°) con colchón continuo, cabeceros/pieceros moldeados, barandales tubulares y ruedas Tente.
  - `clinical_equipment.py`: monitores multiparamétricos de 5 patas, portasueros con bolsa orgánica y bomba digital, mesas sobrecama con riñonera torneada, headwalls, cialíticas parabólicas y carros ACLS.
  - `nursing_station.py`: central de enfermería de doble altura con LED indirecto, sillas ergonómicas de 5 patas, cortinas con riel suspendido y difusores HVAC.
  - `ambulance.py`: ambulancia SVA automotriz perfilada en `bmesh` con rines de 5 radios y cruces sin z-fighting.
  - `exterior.py`: fachada hospitalaria, marquesina, tótem, farolas curvas, bolardos, bancos de listones y árboles orgánicos ramificados.
  - `render_verify.py`: renders rápidos Cycles CPU (14 muestras + denoiser) por preset (`session1`..`session7`).

---

## 2. Contratos Inmutables con Three.js (`HospitalWardScene.tsx` / `CharacterController.tsx`)

1. **Nodos animados por nombre exacto (MeshStandardMaterial emisivo):**
   - `Amb_SirenRed`, `Amb_SirenBlue` (balizas estroboscópicas de la ambulancia).
   - `Bed_01_AlarmLamp`, `Bed_02_AlarmLamp` (alarmas de Código Rojo).
2. **Clasificación de sombras por subcadena en el nombre:**
   - Transparencias (`castShadow = false`): incluir `Glass`, `Window`, `Windshield`, `O2Mask`, `Rotameter`, `Canister` o `WaterCup`.
   - Solo emisivos (`castShadow = false`, `receiveShadow = false`): incluir `Troffer_LED`, `Downlight`, `ScreenPlane` o `3DText`.
   - Superficies horizontales sin proyección de sombra: incluir `Floor`, `Asphalt`, `Lawn` o `Ceiling`.
3. **Coordenadas maestras (Z-Up Blender → Y-Up Three.js via `export_yup=True`):**
   - Pabellón interior: `X ∈ [-12, +12]`, `Y ∈ [-9, +9]`, `Z ∈ [0, 3.8]`.
   - Portal abierto de entrada: `X = -12.0`, `Y ∈ [-1.75, +1.75]`, `Z ∈ [0, 2.70]`.
   - 6 Camas clínicas: `X ∈ [-7.0, 0.0, +7.0]`, `Y ∈ [+5.2, -5.2]`, `Z = 0.0`.
   - Central de enfermería: `X = +9.8`, `Y = 0.0`.
   - Ambulancia SVA: `X = -21.8`, `Y = -6.8` (barra de luces en `Y = ay + 1.25`, `Z = 2.715`).

---

## 3. Reglas de Ingeniería y Validación Obligatoria

* **Cero `bpy.ops` en bucles masivos:** crear geometría en `bmesh` puro + `bpy.data.objects.new` para evitar degradación $O(N^2)$ del depsgraph.
* **Cero z-fighting en cruces médicas:** usar siempre un único polígono extruido de 12 vértices en lugar de dos cajas cruzadas coplanares.
* **Compatibilidad PWA Offline:** exportar `hospital_ward.glb` en glTF 2.0 estándar sin compresión Draco dependiente de CDN externo, manteniendo el peso objetivo ≤ 12 MB.
* **MCP en vivo vs. CLI:** no ejecutar `bpy.ops.wm.open_mainfile()` a través del servidor MCP (reinicia la sesión de Blender y desconecta el socket); reconstruir siempre con `blender -b --python-exit-code 1 -P assets_src/scripts/build_master_hospital.py`.
* **Verificación visual obligatoria:** tras cualquier modificación geométrica, ejecutar `render_verify.py` con Blender CLI e inspeccionar visualmente los PNG resultantes antes de dar la tarea por terminada.
