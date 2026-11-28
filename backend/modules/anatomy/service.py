import csv
import io
import json
import random
import re
from typing import Generator, List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session

from core.llm_gateway import llm_gateway, LLMException
from core.logger import get_logger
from modules.anatomy.knowledge_base import (
    ORGAN_CATALOG,
    STRUCTURES_BY_ORGAN,
    QUIZ_BANK_BY_ORGAN,
    QUIZ_BY_ID_ALL,
)
from modules.anatomy.models import AnatomySpatialEventModel
from modules.anatomy.schemas import (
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

DIRECTIVE_PATTERN = re.compile(r"\[\[DIRECTIVES:(\[.*?\])\]\]", re.DOTALL)

CLINICAL_RAG_KEYWORDS = (
    "gpc",
    "guia",
    "tratamiento",
    "infarto",
    "iam",
    "hipertension",
    "hta",
    "preeclampsia",
    "embarazo",
    "soplo",
    "insuficiencia",
    "ecg",
    "electrocardiograma",
    "neumonia",
    "nac",
    "tuberculosis",
    "tb",
    "baciloscopia",
    "epoc",
    "asma",
    "neumotorax",
    "derrame",
    "radiografia",
    "rx",
    "auscultacion",
    "crepitantes",
    "sibilancias",
    "farmaco",
    "dosis",
    "manejo",
    "urgencia",
)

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

    def _retrieve_gpc_context(self, query: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        q_lower = query.lower()
        if not any(kw in q_lower for kw in CLINICAL_RAG_KEYWORDS):
            return "", None

        try:
            from rag.retriever import retrieve_relevant_chunks
            chunks = retrieve_relevant_chunks(query, top_k=2)
            if not chunks:
                return "", None

            snippets: List[str] = []
            primary_citation: Optional[Dict[str, Any]] = None
            for idx, ch in enumerate(chunks):
                meta = ch.get("metadata", {}) or {}
                guia = meta.get("guia") or meta.get("source") or "GPC Ecuador"
                pagina = int(meta.get("pagina") or meta.get("page") or 1)
                texto = (ch.get("text") or ch.get("document") or "").strip()[:550]
                if texto:
                    snippets.append(f"[{guia}, p. {pagina}]: {texto}")
                    if idx == 0:
                        primary_citation = {"guia": str(guia), "pagina": pagina}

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

        system_instruction = (
            f"Eres el Tutor de Anatomía Clínica 3D de Ateneo+ especializado en {organ_meta['name']}. "
            "Responde siempre en español con rigor anatómico, fisiológico y semiológico, tono sobrio, "
            "sin emojis y sin lenguaje promocional (máximo 3-4 párrafos o viñetas técnicas).\n"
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
                    validated.append(dto.model_dump())
        except Exception:
            pass
        return clean_text, validated

    def _fallback_deterministic_answer(
        self,
        req: AnatomyTutorRequest,
    ) -> Tuple[str, List[Dict[str, Any]]]:
        struct_map = STRUCTURES_BY_ORGAN.get(req.organ_id, STRUCTURES_BY_ORGAN["heart"])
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
                    "¿qué signo semiológico o radiológico esperarías encontrar si esta estructura se compromete?"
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
                "Utiliza el control de **Despiece** o haz clic sobre cualquier lóbulo, bronquio, pleura "
                "o el diafragma para correlacionar su anatomía con las GPC de NAC y Tuberculosis."
            )
            return text, [{"action": "set_explode", "target": None, "value": 0.65}]

        text = (
            "**Orientación Anatómica del Corazón Humano**\n\n"
            "El corazón actúa como una doble bomba electromecánica en serie: las cavidades derechas "
            "impulsan sangre venosa hacia el circuito pulmonar de baja presión, mientras el ventrículo "
            "izquierdo sostiene la perfusión sistémica y coronaria.\n\n"
            "Haz clic directamente sobre cualquier cavidad, arteria coronaria o válvula del modelo 3D "
            "para inspeccionar su hemodinámica, irrigación y correlación con las GPC Ecuador."
        )
        return text, []

    def stream_tutor_response(self, req: AnatomyTutorRequest) -> Generator[str, None, None]:
        gpc_context, citation = self._retrieve_gpc_context(req.question)
        system_instruction, prompt = self._build_tutor_prompts(req, gpc_context)

        start_payload: Dict[str, Any] = {"event": "start"}
        if citation:
            start_payload["guia"] = citation["guia"]
            start_payload["pagina"] = citation["pagina"]
        yield f"data: {json.dumps(start_payload, ensure_ascii=False)}\n\n"

        accumulated = ""
        pending_buffer = ""
        inside_directive = False

        try:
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
                marker_idx = pending_buffer.find("[[DIRECTIVES:")
                if marker_idx != -1:
                    visible_part = pending_buffer[:marker_idx]
                    if visible_part:
                        yield f"data: {json.dumps({'token': visible_part}, ensure_ascii=False)}\n\n"
                    inside_directive = True
                    pending_buffer = ""
                    continue

                if len(pending_buffer) > 14:
                    emit_part = pending_buffer[:-14]
                    pending_buffer = pending_buffer[-14:]
                    yield f"data: {json.dumps({'token': emit_part}, ensure_ascii=False)}\n\n"

            if pending_buffer and not inside_directive:
                yield f"data: {json.dumps({'token': pending_buffer}, ensure_ascii=False)}\n\n"

            _, directives = self._extract_directives(accumulated, organ_id=req.organ_id)
            if directives:
                yield f"data: {json.dumps({'event': 'directives', 'directives': directives}, ensure_ascii=False)}\n\n"

            done_payload: Dict[str, Any] = {"done": True}
            if citation:
                done_payload["cita_normativa"] = citation
            yield f"data: {json.dumps(done_payload, ensure_ascii=False)}\n\n"

        except (LLMException, Exception) as err:
            logger.warning(
                f"Fallback determinístico activado en tutoría anatómica ({req.organ_id}): {err}",
                extra={"action": "anatomy_tutor_fallback", "organ_id": req.organ_id},
            )
            fallback_text, fallback_directives = self._fallback_deterministic_answer(req)
            yield f"data: {json.dumps({'token': fallback_text}, ensure_ascii=False)}\n\n"
            if fallback_directives:
                yield f"data: {json.dumps({'event': 'directives', 'directives': fallback_directives}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'done': True}, ensure_ascii=False)}\n\n"

    def generate_quiz_question(
        self,
        organ_id: str,
        exclude_ids: List[str],
    ) -> Optional[AnatomyQuizQuestionDTO]:
        bank = QUIZ_BANK_BY_ORGAN.get(organ_id)
        if not bank:
            return None

        candidates = [q for q in bank if q["question_id"] not in exclude_ids]
        if not candidates:
            candidates = bank

        chosen = random.choice(candidates)
        return AnatomyQuizQuestionDTO(
            question_id=chosen["question_id"],
            organ_id=chosen["organ_id"],
            clinical_vignette=chosen["clinical_vignette"],
            prompt=chosen["prompt"],
            hint=chosen["hint"],
            difficulty=chosen["difficulty"],
            gpc_reference=chosen["gpc_reference"],
        )

    def evaluate_quiz(self, req: AnatomyQuizEvaluateRequest) -> Optional[AnatomyQuizEvaluateResponse]:
        question = QUIZ_BY_ID_ALL.get(req.question_id)
        if not question:
            return None

        organ_id = question["organ_id"]
        struct_map = STRUCTURES_BY_ORGAN[organ_id]
        expected_id = question["expected_structure_id"]
        expected_struct = struct_map[expected_id]
        selected_struct = struct_map.get(req.selected_structure_id)
        selected_name = selected_struct["name"] if selected_struct else req.selected_structure_id

        is_correct = req.selected_structure_id == expected_id
        base_score = 6.0 if is_correct else 1.5
        explanation = req.student_explanation.strip()

        explanation_score = 0.0
        feedback_text = ""

        if explanation:
            try:
                eval_prompt = (
                    f"Viñeta clínica: {question['clinical_vignette']}\n"
                    f"Estructura esperada: {expected_struct['name']} ({expected_struct['clinical_correlation']})\n"
                    f"Estructura seleccionada por el estudiante: {selected_name} ({'Correcta' if is_correct else 'Incorrecta'})\n"
                    f"Justificación escrita por el estudiante: {explanation}\n\n"
                    "Evalúa la justificación clínica del estudiante en una escala de 0.0 a 4.0 y redacta una "
                    "retroalimentación formativa sobria (máximo 3 líneas, sin emojis). "
                    'Responde estrictamente en JSON: {"explanation_score": 0.0, "feedback": "..."}'
                )
                result = llm_gateway.generate_content(
                    prompt=eval_prompt,
                    system_instruction="Eres un evaluador docente de anatomía clínica y fisiopatología.",
                    temperature=0.1,
                    response_mime_type="application/json",
                )
                parsed = result.json_dict()
                explanation_score = max(0.0, min(4.0, float(parsed.get("explanation_score", 2.0))))
                feedback_text = str(parsed.get("feedback", "")).strip()
            except Exception as err:
                logger.warning(f"Evaluación determinística de respaldo en quiz anatómico: {err}")
                explanation_score = 3.0 if (is_correct and len(explanation) >= 25) else 1.5

        if not feedback_text:
            if is_correct:
                feedback_text = (
                    f"Identificación anatómica correcta: {expected_struct['name']}. "
                    f"{expected_struct['clinical_correlation']}"
                )
            else:
                feedback_text = (
                    f"Seleccionaste {selected_name}, pero la estructura clave en este escenario es "
                    f"{expected_struct['name']}. {expected_struct['clinical_correlation']}"
                )

        final_score = round(min(10.0, base_score + explanation_score), 1)
        xp_awarded = 35 if is_correct else 10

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

        return AnatomyQuizEvaluateResponse(
            is_structure_correct=is_correct,
            score=final_score,
            expected_structure_id=expected_id,
            expected_structure_name=expected_struct["name"],
            selected_structure_name=selected_name,
            feedback=feedback_text,
            clinical_pearl=question["clinical_pearl"],
            gpc_citation=question["gpc_reference"],
            xp_awarded=xp_awarded,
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

        return AnatomyTelemetrySummaryResponse(
            total_events=len(rows),
            unique_sessions=len(sessions),
            by_organ=by_organ,
            by_event_type=by_event_type,
            quiz_accuracy_rate=accuracy,
            avg_dwell_ms=avg_dwell,
            explode_usage_events=explode_events,
            socratic_usage_events=socratic_events,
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
