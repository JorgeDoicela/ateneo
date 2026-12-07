import csv
import io
import json
import random
import re
import unicodedata
import uuid
from typing import Generator, List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session

from pathlib import Path
from core.config import settings
from core.llm_gateway import llm_gateway, LLMException, FatalLLMException
from core.logger import get_logger
from modules.anatomy.knowledge_base import (
    ORGAN_CATALOG,
    STRUCTURES_BY_ORGAN,
    QUIZ_BANK_BY_ORGAN,
    QUIZ_BY_ID_ALL,
)
from modules.anatomy.models import (
    AnatomySpatialEventModel,
    AnatomyGeneratedQuestionModel,
    AnatomyQuizAttemptModel,
)
from modules.anatomy.schemas import (
    AnatomyEngineStatusDTO,
    OrganDescriptorDTO,
    OrganSummaryDTO,
    AnatomyTutorRequest,
    AnatomyQuizQuestionDTO,
    AnatomyQuizEvaluateRequest,
    AnatomyQuizEvaluateResponse,
    SpatialDirectiveDTO,
    AnatomyTelemetryEventIn,
    AnatomyTelemetrySummaryResponse,
)

logger = get_logger("ateneo.modules.anatomy.service")

DIRECTIVE_PATTERN = re.compile(r"\[\[\s*DIRECTIVES\s*:\s*(\[.*?\])\s*\]\]", re.DOTALL | re.IGNORECASE)

ORGAN_RELEVANT_GPC_TERMS: Dict[str, Tuple[str, ...]] = {
    "heart": (
        "hipertension arterial",
        "trastornos hipertensivos",
        "enfermedad renal",
        "diabetes mellitus",
    ),
    "lungs": (
        "neumonia adquirida",
        "tuberculosis",
        "fibrosis quistica",
        "dificultad para respirar",
    ),
}

# Términos clínicos mínimos para aceptar una cita GPC Ecuador como pertinente
# (evita citas forzadas de HTA/DM2 en preguntas puramente anatómicas o valvulares).
GPC_RELEVANCE_TRIGGERS: Dict[str, Tuple[str, ...]] = {
    "heart": (
        "hipertension",
        "hta",
        "hipertrofia",
        "hvi",
        "presion arterial",
        "preeclampsia",
        "eclamps",
        "riesgo cardiovascular",
        "diabetes",
        "renal",
        "gpc",
        "guia",
    ),
    "lungs": (
        "neumonia",
        "nac",
        "tuberculosis",
        "tb",
        "bacilo",
        "cavit",
        "consolida",
        "derrame",
        "disnea",
        "epoc",
        "asma",
        "antibiot",
        "gpc",
        "guia",
    ),
}

INTERNAL_VIEW_LAYERS = {"valves", "conduction", "pleura"}
INTERNAL_VIEW_IDS = {
    "Heart_Septum",
    "Lung_Carina",
    "Lung_Bronchus_Right",
    "Lung_Bronchus_Left",
    "Lung_PulmonaryVessels",
}


def _normalize_text(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))

PATHOLOGY_LABELS = {
    # Cardiovascular
    "normal": "Fisiología normal sin alteraciones estructurales",
    "iam_anterior": "Infarto Agudo de Miocardio (IAM) anterior por oclusión proximal de la ADA",
    "hvi": "Hipertrofia Ventricular Izquierda (HVI) por cardiopatía hipertensiva crónica",
    "valvulopatia_aortica": "Estenosis Valvular Aórtica calcificada con sobrecarga de presión del VI",
    # Respiratorio
    "nac_lobar": "Neumonía Adquirida en la Comunidad (NAC) con consolidación lobar inferior/media derecha",
    "tb_apical": "Tuberculosis Pulmonar post-primaria cavitada en ápice pulmonar derecho (LSD)",
    "epoc_obstructivo": "EPOC con hiperinsuflación, atrapamiento aéreo y aplanamiento diafragmático",
    "neumotorax_der": "Neumotórax derecho con colapso pulmonar unilateral y abolición del murmullo vesicular",
}

VALID_PATHOLOGIES_BY_ORGAN = {
    "heart": ("normal", "iam_anterior", "hvi", "valvulopatia_aortica"),
    "lungs": ("normal", "nac_lobar", "tb_apical", "epoc_obstructivo", "neumotorax_der"),
}


class AnatomyTutorService:
    """
    Servicio de dominio multi-órgano para el Laboratorio de Anatomía 3D Interactiva.
    Integra grounding anatómico determinístico, recuperación RAG sobre GPC Ecuador,
    Modo Socrático Espacial, streaming SSE con directivas 3D y telemetría de investigación.
    """

    def get_engine_status(self) -> AnatomyEngineStatusDTO:
        """Retorna el estado operativo real del motor IA y del índice RAG sin exponer credenciales."""
        runtime = llm_gateway.get_runtime_status()
        chroma_exists = (Path(settings.chroma_persist_path) / "chroma.sqlite3").exists()
        bm25_exists = Path(settings.bm25_index_path).exists()
        return AnatomyEngineStatusDTO(
            llm_configured=runtime["llm_configured"],
            provider=runtime["provider"],
            primary_model=runtime["primary_model"],
            active_model=runtime["active_model"],
            circuit_status=runtime["circuit_status"],
            rag_available=chroma_exists or bm25_exists,
        )

    def list_organs(self) -> List[OrganSummaryDTO]:
        return [
            OrganSummaryDTO(
                id=item["id"],
                name=item["name"],
                subtitle=item["subtitle"],
                model_url=item["model_url"],
                structure_count=len(item["structures"]),
            )
            for item in ORGAN_CATALOG.values()
        ]

    def get_organ(self, organ_id: str) -> Optional[OrganDescriptorDTO]:
        raw = ORGAN_CATALOG.get(organ_id)
        if not raw:
            return None
        return OrganDescriptorDTO(**raw)

    def _retrieve_organ_gpc_context(
        self,
        organ_id: str,
        query: str,
        structure_name: Optional[str] = None,
        pathology_mode: Optional[str] = None,
        knowledge_mode: str = "auto",
    ) -> Tuple[str, Optional[Dict[str, Any]]]:
        """
        Recupera evidencia real del corpus GPC Ecuador filtrada estrictamente al dominio
        clínico del órgano activo según `knowledge_mode`:
          - `anatomy_only`: desacopla el RAG (0 llamadas a ChromaDB/BM25, estudio 3D independiente).
          - `auto`: enrutamiento selectivo; solo consulta RAG si existe pertinencia clínica normada.
          - `gpc_rag`: consulta RAG filtrada estrictamente al órgano activo aunque no haya trigger léxico.
        """
        if knowledge_mode == "anatomy_only":
            return "", None

        allowed_terms = ORGAN_RELEVANT_GPC_TERMS.get(organ_id, ())
        if not allowed_terms:
            return "", None

        enriched_parts = [query.strip()]
        if structure_name:
            enriched_parts.append(structure_name)
        if pathology_mode and pathology_mode != "normal":
            enriched_parts.append(PATHOLOGY_LABELS.get(pathology_mode, pathology_mode))
        enriched_query = " ".join(p for p in enriched_parts if p)

        # En modo `auto`, exigir pertinencia temática clínica antes de vincular una GPC Ecuador
        if knowledge_mode == "auto":
            query_norm = _normalize_text(enriched_query)
            triggers = GPC_RELEVANCE_TRIGGERS.get(organ_id, ())
            if triggers and not any(t in query_norm for t in triggers):
                return "", None

        try:
            from rag.retriever import retrieve_top_k_chunks
            chunks = retrieve_top_k_chunks(enriched_query, top_k=6)
            if not chunks:
                return "", None

            snippets: List[str] = []
            primary_citation: Optional[Dict[str, Any]] = None
            for ch in chunks:
                guia = str(ch.get("guia_fuente") or ch.get("gpc_id") or "").strip()
                guia_norm = _normalize_text(guia)
                if not any(term in guia_norm for term in allowed_terms):
                    continue

                pagina = int(ch.get("pagina") or 1)
                texto = re.sub(r"\s+", " ", (ch.get("texto") or "")).strip()[:550]
                if not texto or "|---|" in texto or texto.count("|") > 4:
                    continue

                snippets.append(f"[{guia}, p. {pagina}]: {texto}")
                if primary_citation is None:
                    primary_citation = {
                        "guia": guia,
                        "pagina": pagina,
                        "excerpt": texto[:280],
                    }
                if len(snippets) >= 2:
                    break

            return "\n".join(snippets), primary_citation
        except Exception as err:
            logger.warning(
                f"No se pudo recuperar contexto GPC para tutoría anatómica: {err}",
                extra={"action": "anatomy_rag_fallback"},
            )
            return "", None

    def _build_tutor_prompts(
        self,
        req: AnatomyTutorRequest,
        gpc_context: str,
    ) -> Tuple[str, str]:
        organ_meta = ORGAN_CATALOG.get(req.organ_id, ORGAN_CATALOG["heart"])
        struct_map = STRUCTURES_BY_ORGAN.get(req.organ_id, STRUCTURES_BY_ORGAN["heart"])
        structure = (
            struct_map.get(req.selected_structure_id)
            if req.selected_structure_id
            else None
        )

        available_ids = ", ".join(struct_map.keys())
        valid_pathologies = "|".join(
            VALID_PATHOLOGIES_BY_ORGAN.get(req.organ_id, ("normal",))
        )

        socratic_block = ""
        if req.socratic_mode:
            socratic_block = (
                "MODO SOCRÁTICO ACTIVO: No entregues la respuesta definitiva de inmediato. "
                "Guía al estudiante con 1 explicación breve de anclaje anatómico y 1 pregunta clínica "
                "precisa que lo invite a razonar y señalar/observar la estructura en el modelo 3D. "
            )

        physio_directive_hint = (
            '"set_rr" (value=8..40 rpm)'
            if req.organ_id == "lungs"
            else '"set_bpm" (value=45..150 lpm)'
        )

        mode_instruction = (
            "MODO ESTUDIO ANATÓMICO INDEPENDIENTE: Concéntrate estrictamente en anatomía descriptiva, "
            "fisiología, hemodinámica/mecánica, semiología y orientación espacial en el modelo 3D. "
            "No cites ni inventes referencias a Guías de Práctica Clínica.\n"
            if req.knowledge_mode == "anatomy_only"
            else ""
        )

        system_instruction = (
            f"Eres el Tutor de Anatomía Clínica 3D de Ateneo+ especializado en {organ_meta['name']}. "
            "Responde siempre en español con rigor anatómico, fisiológico y semiológico, tono sobrio, "
            "sin emojis y sin lenguaje promocional (máximo 3-4 párrafos o viñetas técnicas).\n"
            f"{mode_instruction}"
            f"{socratic_block}"
            "Cuando sea pedagógicamente útil mover, separar o resaltar el modelo 3D, añade AL FINAL "
            "de tu respuesta una única línea con el formato exacto:\n"
            '[[DIRECTIVES:[{"action":"focus_structure","target":"<ID_VALIDO>"}]]]\n'
            f"IDs válidos de estructuras para {req.organ_id}: {available_ids}.\n"
            f'Acciones válidas: "focus_structure" (target=ID), "set_cutaway" (value=true/false), '
            f'{physio_directive_hint}, "set_pathology" (value="{valid_pathologies}"), '
            '"set_explode" (value=0.0..1.0 para separar las secciones en vista explosionada), '
            '"set_isolate" (value=true/false para aislar la estructura seleccionada).\n'
            "No expliques el bloque [[DIRECTIVES:...]] en el texto visible."
        )

        physio_line = (
            f"Frecuencia respiratoria en visor: {req.respiratory_rate} rpm"
            if req.organ_id == "lungs"
            else f"Frecuencia cardíaca en visor: {req.bpm} lpm"
        )
        context_lines = [
            f"Órgano activo: {organ_meta['name']} ({req.organ_id})",
            f"Escenario fisiopatológico en visor: {PATHOLOGY_LABELS.get(req.pathology_mode, req.pathology_mode)}",
            f"{physio_line} | Despiece: {int(req.explode_amount * 100)}% | Corte transversal: {'Sí' if req.cutaway_active else 'No'}",
        ]

        if structure:
            context_lines.extend([
                f"Estructura seleccionada actualmente por el estudiante: {structure['name']} ({structure['latin_name']}, ID={structure['id']})",
                f"Resumen anatómico verificado: {structure['summary']}",
                f"Fisiología/Hemodinámica: {structure['hemodynamics']}",
                f"Irrigación/Inervación: {structure['blood_supply']}",
                f"Correlación clínica: {structure['clinical_correlation']}",
            ])
        else:
            context_lines.append(
                f"Estructura seleccionada: Vista global de {organ_meta['name']}."
            )

        if gpc_context:
            context_lines.append(
                f"\nEvidencia recuperada de Guías de Práctica Clínica (GPC Ecuador):\n{gpc_context}"
            )

        if req.history:
            hist_str = "\n".join(
                f"{'Estudiante' if m.role == 'user' else 'Tutor'}: {m.content}"
                for m in req.history[-6:]
            )
            context_lines.append(f"\nHistorial reciente de conversación:\n{hist_str}")

        prompt = "\n".join(context_lines) + f"\n\nPregunta del estudiante:\n{req.question}"
        return system_instruction, prompt

    def _extract_directives(
        self,
        full_text: str,
        organ_id: str = "heart",
    ) -> Tuple[str, List[Dict[str, Any]]]:
        match = DIRECTIVE_PATTERN.search(full_text)
        if not match:
            return full_text.strip(), []

        clean_text = DIRECTIVE_PATTERN.sub("", full_text).strip()
        raw_json = match.group(1)
        valid_ids = STRUCTURES_BY_ORGAN.get(organ_id, STRUCTURES_BY_ORGAN["heart"])
        validated: List[Dict[str, Any]] = []
        try:
            items = json.loads(raw_json)
            if isinstance(items, list):
                for item in items[:3]:
                    if not isinstance(item, dict):
                        continue
                    dto = SpatialDirectiveDTO(**item)
                    if dto.action == "focus_structure" and dto.target not in valid_ids:
                        continue
                    if dto.action == "set_bpm" and isinstance(dto.value, (int, float)):
                        dto.value = max(35, min(180, round(dto.value)))
                    elif dto.action == "set_rr" and isinstance(dto.value, (int, float)):
                        dto.value = max(8, min(38, round(dto.value)))
                    elif dto.action == "set_explode" and isinstance(dto.value, (int, float)):
                        dto.value = round(max(0.0, min(1.0, float(dto.value))), 2)
                    elif dto.action == "set_pathology" and dto.value not in VALID_PATHOLOGIES_BY_ORGAN.get(organ_id, ("normal",)):
                        continue
                    validated.append(dto.model_dump())
        except Exception as err:
            logger.warning(
                f"Directiva espacial malformada descartada en tutoría anatómica ({organ_id}): {err}",
                extra={"action": "anatomy_directive_parse_warning", "organ_id": organ_id},
            )
        return clean_text, validated

    def _fallback_deterministic_answer(
        self,
        req: AnatomyTutorRequest,
    ) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Respaldo determinístico contextual basado en el atlas curado cuando el LLM no está
        disponible. Detecta intención clínica/espacial explícita para responder con pertinencia
        y ejecutar directivas 3D válidas en lugar de ignorar la consulta.
        """
        struct_map = STRUCTURES_BY_ORGAN.get(req.organ_id, STRUCTURES_BY_ORGAN["heart"])
        q_norm = _normalize_text(req.question)

        # 1. Detección de intenciones espaciales/clínicas frecuentes en Corazón
        if req.organ_id == "heart":
            if any(k in q_norm for k in ("conduccion", "nodo", "his", "purkinje", "ecg", "electric")):
                st = struct_map.get("Heart_Conduction_System")
                if st:
                    return (
                        f"**{st['name']}** (*{st['latin_name']}*)\n\n"
                        f"- **Anatomía:** {st['summary']}\n"
                        f"- **Fisiología:** {st['hemodynamics']}\n"
                        f"- **Correlación ECG:** {st['clinical_correlation']}",
                        [
                            {"action": "focus_structure", "target": "Heart_Conduction_System", "value": None},
                            {"action": "set_cutaway", "target": None, "value": True},
                        ],
                    )
            if any(k in q_norm for k in ("separa", "despiece", "valvula", "tabique", "septo")):
                st = struct_map.get("Heart_Septum")
                summary = st["summary"] if st else "Separa las cavidades y expone el aparato valvular."
                return (
                    "**Vista Seccionada — Válvulas y Tabique Interventricular**\n\n"
                    f"- **Tabique interventricular:** {summary}\n"
                    "- **Aparato valvular:** Las válvulas auriculoventriculares (mitral y tricúspide) "
                    "se cierran en sístole (R1), mientras las semilunares (aórtica y pulmonar) se cierran en diástole (R2).",
                    [
                        {"action": "set_explode", "target": None, "value": 0.75},
                        {"action": "focus_structure", "target": "Heart_Septum", "value": None},
                    ],
                )
            if any(k in q_norm for k in ("iam", "v1", "v4", "infarto", "descendente anterior", "ada", "coronaria")):
                st = struct_map.get("Heart_Coronary_LAD")
                if st:
                    return (
                        f"**{st['name']}** (*{st['latin_name']}*)\n\n"
                        f"- **Territorio:** {st['summary']}\n"
                        f"- **Hemodinámica:** {st['hemodynamics']}\n"
                        f"- **Correlación clínica:** {st['clinical_correlation']}",
                        [
                            {"action": "focus_structure", "target": "Heart_Coronary_LAD", "value": None},
                            {"action": "set_pathology", "target": None, "value": "iam_anterior"},
                        ],
                    )

        # 2. Detección de intenciones en Sistema Respiratorio
        if req.organ_id == "lungs":
            if any(k in q_norm for k in ("carina", "bronquio", "separa", "despiece")):
                st = struct_map.get("Lung_Carina")
                if st:
                    return (
                        f"**{st['name']}** (*{st['latin_name']}*)\n\n"
                        f"- **Anatomía:** {st['summary']}\n"
                        f"- **Correlación clínica:** {st['clinical_correlation']}",
                        [
                            {"action": "set_explode", "target": None, "value": 0.7},
                            {"action": "focus_structure", "target": "Lung_Carina", "value": None},
                        ],
                    )
            if any(k in q_norm for k in ("tuberculosis", "tb", "apical", "superior derecho")):
                st = struct_map.get("Lung_RUL")
                if st:
                    return (
                        f"**{st['name']}** (*{st['latin_name']}*)\n\n"
                        f"- **Fisiología V/Q:** {st['hemodynamics']}\n"
                        f"- **Correlación clínica:** {st['clinical_correlation']}",
                        [
                            {"action": "focus_structure", "target": "Lung_RUL", "value": None},
                            {"action": "set_pathology", "target": None, "value": "tb_apical"},
                        ],
                    )
            if any(k in q_norm for k in ("silueta", "lobulo medio", "nac", "neumonia")):
                st = struct_map.get("Lung_RML")
                if st:
                    return (
                        f"**{st['name']}** (*{st['latin_name']}*)\n\n"
                        f"- **Anatomía:** {st['summary']}\n"
                        f"- **Correlación clínica:** {st['clinical_correlation']}",
                        [
                            {"action": "focus_structure", "target": "Lung_RML", "value": None},
                            {"action": "set_pathology", "target": None, "value": "nac_lobar"},
                        ],
                    )

        # 3. Estructura seleccionada explícitamente
        structure = (
            struct_map.get(req.selected_structure_id)
            if req.selected_structure_id
            else None
        )
        if structure:
            if req.socratic_mode:
                text = (
                    f"Observa **{structure['name']}** (*{structure['latin_name']}*) en el visor 3D.\n\n"
                    f"- **Pista anatómica:** {structure['summary']}\n"
                    f"- **Pregunta guía:** Considerando su fisiología ({structure['hemodynamics']}), "
                    "¿qué signo semiológico o hallazgo esperarías encontrar si esta estructura se compromete?"
                )
            else:
                text = (
                    f"**{structure['name']}** (*{structure['latin_name']}*)\n\n"
                    f"- **Anatomía:** {structure['summary']}\n"
                    f"- **Fisiología:** {structure['hemodynamics']}\n"
                    f"- **Irrigación:** {structure['blood_supply']}\n"
                    f"- **Correlación clínica:** {structure['clinical_correlation']}"
                )
            return text, [{"action": "focus_structure", "target": structure["id"], "value": None}]

        if req.organ_id == "lungs":
            text = (
                "**Orientación Anatómica del Sistema Respiratorio**\n\n"
                "El pulmón derecho posee tres lóbulos (superior, medio e inferior) separados por las "
                "fisuras horizontal y oblicua, mientras el pulmón izquierdo presenta dos lóbulos "
                "(superior con língula e inferior) adaptados a la escotadura cardíaca.\n\n"
                "Utiliza el control de **Despiece** o selecciona cualquier lóbulo, bronquio, pleura "
                "o el diafragma para inspeccionar su fisiología y correlación clínica."
            )
            return text, [{"action": "set_explode", "target": None, "value": 0.65}]

        text = (
            "**Orientación Anatómica del Corazón Humano**\n\n"
            "El corazón actúa como una doble bomba electromecánica en serie: las cavidades derechas "
            "impulsan sangre venosa hacia el circuito pulmonar de baja presión, mientras el ventrículo "
            "izquierdo sostiene la perfusión sistémica y coronaria.\n\n"
            "Selecciona cualquier cavidad, arteria coronaria o válvula del modelo 3D para consultar "
            "su hemodinámica, irrigación y correlación clínica."
        )
        return text, []

    def stream_tutor_response(self, req: AnatomyTutorRequest) -> Generator[str, None, None]:
        struct_map = STRUCTURES_BY_ORGAN.get(req.organ_id, STRUCTURES_BY_ORGAN["heart"])
        selected_struct = (
            struct_map.get(req.selected_structure_id)
            if req.selected_structure_id
            else None
        )
        gpc_context, citation = self._retrieve_organ_gpc_context(
            organ_id=req.organ_id,
            query=req.question,
            structure_name=selected_struct["name"] if selected_struct else None,
            pathology_mode=req.pathology_mode,
            knowledge_mode=req.knowledge_mode,
        )
        system_instruction, prompt = self._build_tutor_prompts(req, gpc_context)

        start_payload: Dict[str, Any] = {
            "event": "start",
            "knowledge_mode": req.knowledge_mode,
        }
        if citation:
            start_payload["guia"] = citation["guia"]
            start_payload["pagina"] = citation["pagina"]
        yield f"data: {json.dumps(start_payload, ensure_ascii=False)}\n\n"

        accumulated = ""
        pending_buffer = ""
        inside_directive = False
        stream_meta: Dict[str, Any] = {}

        try:
            try:
                token_stream = llm_gateway.generate_stream(
                    prompt=prompt,
                    system_instruction=system_instruction,
                    temperature=0.25,
                    stream_meta=stream_meta,
                )
            except TypeError:
                # Compatibilidad con mocks/adaptadores de pruebas que no declaran stream_meta
                token_stream = llm_gateway.generate_stream(
                    prompt=prompt,
                    system_instruction=system_instruction,
                    temperature=0.25,
                )

            for chunk in token_stream:
                accumulated += chunk
                if inside_directive:
                    continue

                pending_buffer += chunk
                marker_match = re.search(r"\[\[\s*DIRECTIVES\s*:", pending_buffer, re.IGNORECASE)
                if marker_match:
                    visible_part = pending_buffer[: marker_match.start()]
                    if visible_part:
                        yield f"data: {json.dumps({'token': visible_part}, ensure_ascii=False)}\n\n"
                    inside_directive = True
                    pending_buffer = ""
                    continue

                if len(pending_buffer) > 18:
                    emit_part = pending_buffer[:-18]
                    pending_buffer = pending_buffer[-18:]
                    yield f"data: {json.dumps({'token': emit_part}, ensure_ascii=False)}\n\n"

            if pending_buffer and not inside_directive:
                yield f"data: {json.dumps({'token': pending_buffer}, ensure_ascii=False)}\n\n"

            _, directives = self._extract_directives(accumulated, organ_id=req.organ_id)
            if directives:
                yield f"data: {json.dumps({'event': 'directives', 'directives': directives}, ensure_ascii=False)}\n\n"

            cascade = settings.get_models_cascade()
            resolved_model = stream_meta.get("model_used") or (cascade[0] if cascade else None)
            done_payload: Dict[str, Any] = {
                "done": True,
                "knowledge_mode": req.knowledge_mode,
                "inference_mode": "llm_rag" if citation else "llm_only",
                "evidence_source_type": "gpc_ecuador" if citation else "clinical_anatomy",
                "model_used": resolved_model,
                "fallback_occurred": bool(stream_meta.get("fallback_occurred", False)),
            }
            if citation:
                done_payload["cita_normativa"] = {
                    "guia": citation["guia"],
                    "pagina": citation["pagina"],
                }
            yield f"data: {json.dumps(done_payload, ensure_ascii=False)}\n\n"

        except (FatalLLMException, LLMException, Exception) as err:
            fallback_reason = (
                "llm_not_configured"
                if isinstance(err, FatalLLMException)
                else "llm_unavailable"
            )
            logger.warning(
                f"Fallback determinístico activado en tutoría anatómica ({req.organ_id}, {fallback_reason}): {err}",
                extra={
                    "action": "anatomy_tutor_fallback",
                    "organ_id": req.organ_id,
                    "fallback_reason": fallback_reason,
                },
            )
            fallback_text, fallback_directives = self._fallback_deterministic_answer(req)
            yield f"data: {json.dumps({'token': fallback_text}, ensure_ascii=False)}\n\n"
            if fallback_directives:
                yield f"data: {json.dumps({'event': 'directives', 'directives': fallback_directives}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'done': True, 'inference_mode': 'deterministic_fallback', 'evidence_source_type': 'clinical_anatomy', 'fallback_reason': fallback_reason, 'model_used': None}, ensure_ascii=False)}\n\n"

    def _structure_requires_internal_view(self, struct: Dict[str, Any]) -> bool:
        return (
            struct.get("layer") in INTERNAL_VIEW_LAYERS
            or struct.get("id") in INTERNAL_VIEW_IDS
        )

    def _generate_ai_quiz_question(
        self,
        organ_id: str,
        difficulty: Optional[str],
        exclude_ids: List[str],
        db: Optional[Session],
    ) -> AnatomyQuizQuestionDTO:
        organ_meta = ORGAN_CATALOG[organ_id]
        struct_map = STRUCTURES_BY_ORGAN[organ_id]
        all_structures = list(struct_map.values())

        recent_struct_ids: set[str] = set()
        if db is not None and exclude_ids:
            recent_rows = (
                db.query(AnatomyGeneratedQuestionModel.expected_structure_id)
                .filter(AnatomyGeneratedQuestionModel.question_id.in_(exclude_ids))
                .all()
            )
            recent_struct_ids = {r[0] for r in recent_rows if r[0]}

        candidates = [s for s in all_structures if s["id"] not in recent_struct_ids]
        if not candidates:
            candidates = all_structures

        target = random.choice(candidates)
        chosen_difficulty = difficulty or random.choice(["Básico", "Intermedio", "Avanzado"])

        gpc_context, citation = self._retrieve_organ_gpc_context(
            organ_id=organ_id,
            query=f"{target['name']} {target['clinical_correlation']}",
            structure_name=target["name"],
        )

        evidence_block = (
            f"Evidencia recuperada de GPC Ecuador:\n{gpc_context}\n"
            if gpc_context
            else "No se recuperó una GPC específica del corpus para esta estructura; enfoca el reto en fisiopatología y semiología clínica verificada.\n"
        )

        gen_prompt = (
            f"Órgano: {organ_meta['name']}\n"
            f"Nivel de dificultad solicitado: {chosen_difficulty}\n"
            f"Estructura anatómica objetivo (NO reveles su nombre literal en la viñeta ni en la consigna): "
            f"{target['name']} ({target['latin_name']})\n"
            f"Anatomía verificada: {target['summary']}\n"
            f"Fisiología/Hemodinámica: {target['hemodynamics']}\n"
            f"Irrigación/Inervación: {target['blood_supply']}\n"
            f"Correlación clínica: {target['clinical_correlation']}\n"
            f"{evidence_block}\n"
            "Genera un reto clínico-anatómico original para estudiantes de medicina que deberán "
            "identificar la estructura objetivo en el modelo 3D y justificar su razonamiento.\n"
            "Reglas estrictas:\n"
            "1. No menciones el nombre literal de la estructura objetivo en clinical_vignette, prompt ni hint.\n"
            "2. Usa datos clínicos, signos vitales, ECG o hallazgos semiológicos realistas y coherentes con el órgano.\n"
            "3. Tono académico sobrio en español, sin emojis.\n"
            "4. Define exactamente 3 criterios concretos en rubric_criteria para calificar la justificación escrita.\n"
            'Responde estrictamente en JSON con estas claves: '
            '{"clinical_vignette": "...", "prompt": "...", "hint": "...", '
            '"clinical_pearl": "...", "rubric_criteria": ["...", "...", "..."]}'
        )

        result = llm_gateway.generate(
            prompt=gen_prompt,
            system_instruction=(
                "Eres un docente senior de anatomía clínica y medicina interna diseñando reactivos "
                "de evaluación formativa 3D para investigación educativa en Ateneo+."
            ),
            temperature=0.45,
            response_mime_type="application/json",
        )
        parsed = result.json_dict()

        vignette = str(parsed.get("clinical_vignette", "")).strip()
        prompt_text = str(parsed.get("prompt", "")).strip()
        hint_text = str(parsed.get("hint", "")).strip()
        pearl_text = str(parsed.get("clinical_pearl", "")).strip()
        raw_criteria = parsed.get("rubric_criteria")
        rubric_criteria = (
            [str(c).strip() for c in raw_criteria if str(c).strip()][:4]
            if isinstance(raw_criteria, list)
            else []
        )

        if not vignette or not prompt_text or not hint_text:
            raise LLMException("El modelo IA devolvió un reto anatómico incompleto.")

        if not pearl_text:
            pearl_text = target["clinical_correlation"]
        if not rubric_criteria:
            rubric_criteria = [
                f"Correlaciona la presentación clínica con {target['name']}.",
                f"Explica el mecanismo fisiopatológico: {target['hemodynamics']}",
            ]

        question_id = f"ai_{organ_id}_{uuid.uuid4().hex[:10]}"
        requires_internal = self._structure_requires_internal_view(target)
        evidence_source_type = "gpc_ecuador" if citation else "clinical_anatomy"
        gpc_reference = (
            f"{citation['guia']} (p. {citation['pagina']}) — GPC Ecuador"
            if citation
            else f"Anatomía y Fisiopatología Clínica — {organ_meta['name']}"
        )

        if db is not None:
            record = AnatomyGeneratedQuestionModel(
                question_id=question_id,
                organ_id=organ_id,
                expected_structure_id=target["id"],
                clinical_vignette=vignette,
                prompt=prompt_text,
                hint=hint_text,
                difficulty=chosen_difficulty,
                evidence_source_type=evidence_source_type,
                gpc_reference=gpc_reference,
                clinical_pearl=pearl_text,
                rubric_criteria_json=json.dumps(rubric_criteria, ensure_ascii=False),
                requires_internal_view=requires_internal,
                model_used=result.model_used,
            )
            db.add(record)
            db.commit()

        return AnatomyQuizQuestionDTO(
            question_id=question_id,
            organ_id=organ_id,
            clinical_vignette=vignette,
            prompt=prompt_text,
            hint=hint_text,
            difficulty=chosen_difficulty,  # type: ignore[arg-type]
            gpc_reference=gpc_reference,
            evidence_source_type=evidence_source_type,  # type: ignore[arg-type]
            source_type="ai_generated",
            requires_internal_view=requires_internal,
            bank_size=len(QUIZ_BANK_BY_ORGAN.get(organ_id, [])),
            model_used=result.model_used,
        )

    def generate_quiz_question(
        self,
        organ_id: str,
        exclude_ids: List[str],
        difficulty: Optional[str] = None,
        mode: str = "curated",
        db: Optional[Session] = None,
    ) -> Optional[AnatomyQuizQuestionDTO]:
        bank = QUIZ_BANK_BY_ORGAN.get(organ_id)
        if not bank:
            return None

        if mode == "ai_generated":
            return self._generate_ai_quiz_question(
                organ_id=organ_id,
                difficulty=difficulty,
                exclude_ids=exclude_ids,
                db=db,
            )

        filtered = (
            [q for q in bank if q["difficulty"] == difficulty]
            if difficulty
            else list(bank)
        )
        if not filtered:
            filtered = list(bank)

        candidates = [q for q in filtered if q["question_id"] not in exclude_ids]
        if not candidates:
            candidates = filtered

        chosen = random.choice(candidates)
        return AnatomyQuizQuestionDTO(
            question_id=chosen["question_id"],
            organ_id=chosen["organ_id"],
            clinical_vignette=chosen["clinical_vignette"],
            prompt=chosen["prompt"],
            hint=chosen["hint"],
            difficulty=chosen["difficulty"],
            gpc_reference=chosen["gpc_reference"],
            evidence_source_type=chosen.get("evidence_source_type", "clinical_anatomy"),
            source_type="curated",
            requires_internal_view=bool(chosen.get("requires_internal_view", False)),
            bank_size=len(filtered),
            model_used=None,
        )

    def _resolve_quiz_question(
        self,
        question_id: str,
        db: Optional[Session],
    ) -> Optional[Dict[str, Any]]:
        curated = QUIZ_BY_ID_ALL.get(question_id)
        if curated:
            return curated

        if db is None:
            return None

        row = (
            db.query(AnatomyGeneratedQuestionModel)
            .filter(AnatomyGeneratedQuestionModel.question_id == question_id)
            .first()
        )
        if not row:
            return None

        rubric_criteria: List[str] = []
        if row.rubric_criteria_json:
            try:
                parsed = json.loads(row.rubric_criteria_json)
                if isinstance(parsed, list):
                    rubric_criteria = [str(x) for x in parsed]
            except Exception:
                rubric_criteria = []

        return {
            "question_id": row.question_id,
            "organ_id": row.organ_id,
            "clinical_vignette": row.clinical_vignette,
            "prompt": row.prompt,
            "expected_structure_id": row.expected_structure_id,
            "hint": row.hint,
            "difficulty": row.difficulty,
            "evidence_source_type": row.evidence_source_type,
            "gpc_reference": row.gpc_reference,
            "clinical_pearl": row.clinical_pearl,
            "rubric_criteria": rubric_criteria,
        }

    def _persist_quiz_attempt_and_xp(
        self,
        db: Optional[Session],
        *,
        user_id: Optional[str],
        organ_id: str,
        question_id: str,
        source_type: str,
        expected_structure_id: str,
        selected_structure_id: str,
        is_structure_correct: bool,
        spatial_score: float,
        reasoning_score: Optional[float],
        final_score: float,
        evaluation_mode: str,
        model_used: Optional[str],
        student_explanation: str,
        gpc_citation: str,
        xp_awarded: int,
    ) -> Tuple[Optional[str], bool]:
        """Persiste atómicamente el intento de Práctica 3D y acredita XP real al perfil del usuario."""
        if db is None:
            return None, False

        attempt_id = str(uuid.uuid4())
        xp_persisted = False
        try:
            attempt = AnatomyQuizAttemptModel(
                id=attempt_id,
                user_id=user_id,
                organ_id=organ_id,
                question_id=question_id,
                source_type=source_type,
                expected_structure_id=expected_structure_id,
                selected_structure_id=selected_structure_id,
                is_structure_correct=is_structure_correct,
                spatial_score=spatial_score,
                reasoning_score=reasoning_score,
                final_score=final_score,
                evaluation_mode=evaluation_mode,
                model_used=model_used,
                student_explanation=student_explanation or None,
                gpc_citation=gpc_citation,
                xp_awarded=xp_awarded,
            )
            db.add(attempt)

            if user_id and xp_awarded > 0:
                from modules.auth.models import UserModel
                from modules.gamification.models import StudentGamificationProfileModel
                from modules.gamification.service import GamificationService

                user_exists = (
                    db.query(UserModel.id)
                    .filter(UserModel.id == user_id)
                    .first()
                )
                if user_exists:
                    profile = (
                        db.query(StudentGamificationProfileModel)
                        .filter(StudentGamificationProfileModel.user_id == user_id)
                        .first()
                    )
                    if profile is None:
                        lvl_info = GamificationService.get_level_info_for_xp(xp_awarded)
                        profile = StudentGamificationProfileModel(
                            user_id=user_id,
                            puntos_xp=xp_awarded,
                            nivel_actual=lvl_info["level"],
                            titulo_rango=lvl_info["title"],
                            casos_resueltos=0,
                            racha_dias=1,
                        )
                        db.add(profile)
                    else:
                        new_xp = int(profile.puntos_xp or 0) + xp_awarded
                        lvl_info = GamificationService.get_level_info_for_xp(new_xp)
                        profile.puntos_xp = new_xp
                        profile.nivel_actual = lvl_info["level"]
                        profile.titulo_rango = lvl_info["title"]
                    xp_persisted = True

            db.commit()
            return attempt_id, xp_persisted
        except Exception as err:
            db.rollback()
            logger.warning(
                f"Error persistiendo intento de quiz anatómico ({question_id}): {err}",
                extra={"action": "anatomy_quiz_persist_error", "question_id": question_id},
            )
            return None, False

    def evaluate_quiz(
        self,
        req: AnatomyQuizEvaluateRequest,
        db: Optional[Session] = None,
        user_id: Optional[str] = None,
    ) -> Optional[AnatomyQuizEvaluateResponse]:
        question = self._resolve_quiz_question(req.question_id, db=db)
        if not question:
            return None

        organ_id = question["organ_id"]
        struct_map = STRUCTURES_BY_ORGAN[organ_id]
        expected_id = question["expected_structure_id"]
        expected_struct = struct_map[expected_id]
        selected_struct = struct_map.get(req.selected_structure_id)
        selected_name = selected_struct["name"] if selected_struct else req.selected_structure_id

        is_correct = req.selected_structure_id == expected_id
        spatial_score = 6.0 if is_correct else 0.0
        explanation = req.student_explanation.strip()

        reasoning_score: Optional[float] = None
        reasoning_evaluated = False
        evaluation_mode = "spatial_only"
        model_used: Optional[str] = None
        feedback_text = ""
        strengths: List[str] = []
        omissions: List[str] = []

        is_gpc_backed = question.get("evidence_source_type") == "gpc_ecuador"
        gpc_context, citation = (
            self._retrieve_organ_gpc_context(
                organ_id=organ_id,
                query=f"{question['clinical_vignette']} {expected_struct['name']}",
                structure_name=expected_struct["name"],
            )
            if is_gpc_backed
            else ("", None)
        )
        gpc_excerpt = citation["excerpt"] if (is_gpc_backed and citation) else None
        gpc_citation_str = question["gpc_reference"]
        if is_gpc_backed and citation:
            gpc_citation_str = f"{citation['guia']} (p. {citation['pagina']}) — GPC Ecuador"

        if explanation:
            rubric_list = question.get("rubric_criteria") or [
                f"Explica el mecanismo fisiopatológico de {expected_struct['name']}.",
                f"Correlaciona con el cuadro clínico: {expected_struct['clinical_correlation']}",
            ]
            rubric_text = "\n".join(f"- {c}" for c in rubric_list)
            evidence_section = (
                f"\nEvidencia recuperada de GPC Ecuador:\n{gpc_context}\n"
                if gpc_context
                else ""
            )

            try:
                eval_prompt = (
                    f"Viñeta clínica: {question['clinical_vignette']}\n"
                    f"Consigna: {question['prompt']}\n"
                    f"Estructura esperada: {expected_struct['name']} ({expected_struct['clinical_correlation']})\n"
                    f"Estructura seleccionada por el estudiante: {selected_name} ({'Correcta' if is_correct else 'Incorrecta'})\n"
                    f"Criterios de rúbrica esperados:\n{rubric_text}\n"
                    f"{evidence_section}"
                    f"Justificación escrita por el estudiante: {explanation}\n\n"
                    "Evalúa rigurosamente la justificación del estudiante usando dos dimensiones independientes:\n"
                    "1. fisiopatologia_score (0.0 a 2.0): precisión del mecanismo anatómico/hemodinámico/ventilatorio.\n"
                    "2. correlacion_clinica_score (0.0 a 2.0): vínculo con semiología, ECG/Rx o evidencia GPC.\n"
                    "Si el texto no contiene razonamiento médico real (texto vacío, sin sentido o ajeno al caso), asigna 0.0 en ambas dimensiones.\n"
                    "Devuelve además fortalezas (máx 2 frases cortas), omisiones formativas (máx 2 frases cortas) y "
                    "una retroalimentación docente sobria (máximo 3 líneas, sin emojis).\n"
                    'Responde estrictamente en JSON: {"fisiopatologia_score": 0.0, "correlacion_clinica_score": 0.0, '
                    '"strengths": ["..."], "omissions": ["..."], "feedback": "..."}'
                )
                result = llm_gateway.generate(
                    prompt=eval_prompt,
                    system_instruction=(
                        "Eres un evaluador docente estricto de anatomía clínica y fisiopatología en Ateneo+. "
                        "Calificas únicamente evidencia clínica real, sin regalar puntaje por longitud."
                    ),
                    temperature=0.1,
                    response_mime_type="application/json",
                )
                parsed = result.json_dict()
                fisio = max(0.0, min(2.0, float(parsed.get("fisiopatologia_score", 0.0))))
                clinica = max(0.0, min(2.0, float(parsed.get("correlacion_clinica_score", 0.0))))
                reasoning_score = round(fisio + clinica, 1)
                reasoning_evaluated = True
                evaluation_mode = "llm_rubric"
                model_used = result.model_used
                feedback_text = str(parsed.get("feedback", "")).strip()
                raw_s = parsed.get("strengths")
                raw_o = parsed.get("omissions")
                if isinstance(raw_s, list):
                    strengths = [str(s).strip() for s in raw_s if str(s).strip()][:2]
                if isinstance(raw_o, list):
                    omissions = [str(o).strip() for o in raw_o if str(o).strip()][:2]
            except Exception as err:
                logger.warning(
                    f"Evaluación IA de justificación no disponible en quiz anatómico: {err}",
                    extra={"action": "anatomy_quiz_llm_unavailable"},
                )
                reasoning_score = None
                reasoning_evaluated = False
                evaluation_mode = "spatial_only_llm_unavailable"

        if not feedback_text:
            if is_correct:
                feedback_text = (
                    f"Identificación anatómica correcta: {expected_struct['name']}. "
                    f"{expected_struct['clinical_correlation']}"
                )
            else:
                feedback_text = (
                    f"Seleccionaste {selected_name}, pero la estructura objetivo en este escenario es "
                    f"{expected_struct['name']}. {expected_struct['clinical_correlation']}"
                )
            if evaluation_mode == "spatial_only_llm_unavailable":
                feedback_text += (
                    " Nota: el evaluador IA no estuvo disponible en este intento, por lo que "
                    "únicamente se calificó la precisión espacial 3D."
                )

        final_score = round(min(10.0, spatial_score + (reasoning_score or 0.0)), 1)
        if is_correct and (reasoning_score or 0.0) >= 3.0:
            xp_awarded = 45
        elif is_correct:
            xp_awarded = 30
        elif (reasoning_score or 0.0) >= 2.0:
            xp_awarded = 15
        else:
            xp_awarded = 5

        directives = [
            SpatialDirectiveDTO(
                action="focus_structure",
                target=expected_id,
                value=None,
            )
        ]
        if expected_struct["layer"] in ("valves", "conduction") or expected_id == "Heart_Septum":
            directives.append(SpatialDirectiveDTO(action="set_cutaway", value=True))
        elif expected_struct["layer"] == "pleura":
            directives.append(SpatialDirectiveDTO(action="toggle_layer", target="pleura", value=True))
        elif expected_id in ("Lung_Carina", "Lung_Bronchus_Right", "Lung_Bronchus_Left"):
            directives.append(SpatialDirectiveDTO(action="set_explode", value=0.65))

        source_type = (
            "ai_generated"
            if str(question.get("question_id", "")).startswith("ai_")
            else "curated"
        )
        attempt_id, xp_persisted = self._persist_quiz_attempt_and_xp(
            db,
            user_id=user_id,
            organ_id=organ_id,
            question_id=req.question_id,
            source_type=source_type,
            expected_structure_id=expected_id,
            selected_structure_id=req.selected_structure_id,
            is_structure_correct=is_correct,
            spatial_score=spatial_score,
            reasoning_score=reasoning_score,
            final_score=final_score,
            evaluation_mode=evaluation_mode,
            model_used=model_used,
            student_explanation=explanation,
            gpc_citation=gpc_citation_str,
            xp_awarded=xp_awarded,
        )

        return AnatomyQuizEvaluateResponse(
            is_structure_correct=is_correct,
            score=final_score,
            spatial_score=spatial_score,
            reasoning_score=reasoning_score,
            reasoning_evaluated=reasoning_evaluated,
            evaluation_mode=evaluation_mode,  # type: ignore[arg-type]
            model_used=model_used,
            expected_structure_id=expected_id,
            expected_structure_name=expected_struct["name"],
            selected_structure_name=selected_name,
            feedback=feedback_text,
            strengths=strengths,
            omissions=omissions,
            clinical_pearl=question["clinical_pearl"],
            gpc_citation=gpc_citation_str,
            gpc_excerpt=gpc_excerpt,
            xp_awarded=xp_awarded,
            xp_persisted=xp_persisted,
            attempt_id=attempt_id,
            directives=directives,
        )

    def record_telemetry_batch(
        self,
        db: Session,
        events: List[AnatomyTelemetryEventIn],
        user_id: Optional[str],
    ) -> int:
        """Persiste eventos de telemetría espacial para análisis científico EDM/Hake."""
        rows = []
        for ev in events:
            rows.append(
                AnatomySpatialEventModel(
                    session_id=ev.session_id,
                    user_id=user_id,
                    organ_id=ev.organ_id,
                    event_type=ev.event_type,
                    structure_id=ev.structure_id,
                    explode_amount=ev.explode_amount,
                    cutaway_active=ev.cutaway_active,
                    isolate_active=ev.isolate_active,
                    pathology_mode=ev.pathology_mode,
                    socratic_mode=ev.socratic_mode,
                    dwell_ms=ev.dwell_ms,
                    is_correct=ev.is_correct,
                    score=ev.score,
                    metadata_json=json.dumps(ev.metadata, ensure_ascii=False)
                    if ev.metadata
                    else None,
                )
            )
        db.add_all(rows)
        db.commit()
        return len(rows)

    def get_telemetry_summary(
        self,
        db: Session,
        organ_id: Optional[str] = None,
    ) -> AnatomyTelemetrySummaryResponse:
        query = db.query(AnatomySpatialEventModel)
        if organ_id:
            query = query.filter(AnatomySpatialEventModel.organ_id == organ_id)
        rows = query.all()

        by_organ: Dict[str, int] = {}
        by_event_type: Dict[str, int] = {}
        sessions = set()
        dwells: List[int] = []
        quiz_results: List[bool] = []
        explode_events = 0
        socratic_events = 0

        for r in rows:
            sessions.add(r.session_id)
            by_organ[r.organ_id] = by_organ.get(r.organ_id, 0) + 1
            by_event_type[r.event_type] = by_event_type.get(r.event_type, 0) + 1
            if r.dwell_ms is not None and r.dwell_ms > 0:
                dwells.append(int(r.dwell_ms))
            if r.event_type == "quiz_attempt" and r.is_correct is not None:
                quiz_results.append(bool(r.is_correct))
            if r.explode_amount and r.explode_amount >= 0.15:
                explode_events += 1
            if r.socratic_mode:
                socratic_events += 1

        accuracy = (
            round(sum(1 for x in quiz_results if x) / len(quiz_results), 4)
            if quiz_results
            else None
        )
        avg_dwell = round(sum(dwells) / len(dwells), 1) if dwells else None

        attempts_query = db.query(AnatomyQuizAttemptModel)
        if organ_id:
            attempts_query = attempts_query.filter(AnatomyQuizAttemptModel.organ_id == organ_id)
        attempt_rows = attempts_query.all()

        spatial_scores = [float(a.spatial_score) for a in attempt_rows]
        reasoning_scores = [
            float(a.reasoning_score) for a in attempt_rows if a.reasoning_score is not None
        ]
        ai_rubric_count = sum(1 for a in attempt_rows if a.evaluation_mode == "llm_rubric")

        return AnatomyTelemetrySummaryResponse(
            total_events=len(rows),
            unique_sessions=len(sessions),
            by_organ=by_organ,
            by_event_type=by_event_type,
            quiz_accuracy_rate=accuracy,
            avg_dwell_ms=avg_dwell,
            explode_usage_events=explode_events,
            socratic_usage_events=socratic_events,
            total_quiz_attempts=len(attempt_rows),
            avg_spatial_score=(
                round(sum(spatial_scores) / len(spatial_scores), 2) if spatial_scores else None
            ),
            avg_reasoning_score=(
                round(sum(reasoning_scores) / len(reasoning_scores), 2)
                if reasoning_scores
                else None
            ),
            ai_rubric_evaluated_count=ai_rubric_count,
        )

    def export_telemetry_csv(
        self,
        db: Session,
        organ_id: Optional[str] = None,
    ) -> str:
        """Exporta el dataset crudo de telemetría espacial en formato CSV listo para R/Python/SPSS."""
        query = db.query(AnatomySpatialEventModel).order_by(
            AnatomySpatialEventModel.created_at.asc()
        )
        if organ_id:
            query = query.filter(AnatomySpatialEventModel.organ_id == organ_id)
        rows = query.all()

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "id",
            "created_at",
            "session_id",
            "user_id",
            "organ_id",
            "event_type",
            "structure_id",
            "explode_amount",
            "cutaway_active",
            "isolate_active",
            "pathology_mode",
            "socratic_mode",
            "dwell_ms",
            "is_correct",
            "score",
            "metadata_json",
        ])
        for r in rows:
            writer.writerow([
                r.id,
                r.created_at.isoformat() if r.created_at else "",
                r.session_id,
                r.user_id or "",
                r.organ_id,
                r.event_type,
                r.structure_id or "",
                r.explode_amount,
                r.cutaway_active,
                r.isolate_active,
                r.pathology_mode,
                r.socratic_mode,
                r.dwell_ms if r.dwell_ms is not None else "",
                r.is_correct if r.is_correct is not None else "",
                r.score if r.score is not None else "",
                r.metadata_json or "",
            ])
        return buf.getvalue()
