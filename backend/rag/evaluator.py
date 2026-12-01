import json
import re
import time
from typing import Dict, Any, Optional, List, Tuple
from google import genai
from google.genai import types
from config import GEMINI_API_KEY, GEMINI_MODEL
from core.config import settings
from services.llm_gateway import llm_gateway, AllModelsExhaustedException, FatalLLMException
from models.schemas import EvaluationResult, ClinicalCaseSchema, CitaNormativa, PhaseEvaluationResult
from rag.prompt_builder import SYSTEM_INSTRUCTION, build_prompt, build_phase_prompt
from rag.security_guard import security_guard
from core.errors import InferenceUnavailableException
from core.logger import get_logger

logger = get_logger("ateneo.rag.evaluator")


def call_gemini_llm(
    prompt: str,
    imagenes_list: Optional[List[Tuple[bytes, str]]] = None,
    # Backward compat: si se pasa imagen singular, se convierte a lista
    imagen_bytes: Optional[bytes] = None,
    imagen_mime: str = "image/jpeg",
    return_telemetry: bool = False
):
    """
    Llama a la API de Google Gemini a través del ResilientLLMGateway oficial.
    Soporta Circuit Breaker automático, fallback entre modelos configurados sin latencia fantasma,
    Fusión Multimodal Simultánea (ECG, Rx, Labs) y telemetría de latencia exacta.
    Lanza InferenceUnavailableException (HTTP 503 RFC 7807) ante indisponibilidad real de IA.
    """
    partes_imagenes: List[Tuple[bytes, str]] = []
    if imagenes_list:
        partes_imagenes = imagenes_list
    elif imagen_bytes:
        partes_imagenes = [(imagen_bytes, imagen_mime)]

    if settings.llm_provider == "gemini" and (not GEMINI_API_KEY or not settings.gemini_api_key):
        logger.error("GEMINI_API_KEY no configurada. Inferencia de IA clínica no disponible.", extra={"action": "gemini_api_key_missing"})
        raise InferenceUnavailableException("GEMINI_API_KEY no configurada en el servidor clínico.")

    t0 = time.perf_counter()
    try:
        result = llm_gateway.generate(
            prompt=prompt,
            imagenes_list=partes_imagenes if partes_imagenes else None,
            system_instruction=SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            temperature=0.2
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        model_used = getattr(result, "model_used", settings.gemini_primary_model)
        if return_telemetry:
            return result.text, latency_ms, model_used
        return result.text
    except AllModelsExhaustedException as exc:
        logger.error(f"Inferencia no disponible: {exc}", extra={"action": "llm_all_models_exhausted"})
        raise InferenceUnavailableException(f"Todos los modelos de IA clínica están temporalmente agotados o en enfriamiento por cuota: {exc}")
    except FatalLLMException as fatal:
        logger.error(f"Falla crítica de autenticación en LLM: {fatal}", extra={"action": "llm_fatal_auth"})
        raise InferenceUnavailableException(f"Error de autenticación o cuota con el proveedor de IA: {fatal}")


def _repair_truncated_json(text: str) -> str:
    """
    Intenta reparar un JSON truncado cerrando strings, arrays y objetos abiertos.
    Útil cuando max_output_tokens corta la respuesta de Gemini a mitad del texto.
    """
    # Cerrar string abierto si el texto termina dentro de uno
    if text.count('"') % 2 != 0:
        text += '"'
    # Cerrar arrays y objetos abiertos (conteo de apertura vs cierre)
    open_brackets = text.count('[') - text.count(']')
    open_braces = text.count('{') - text.count('}')
    # Cerrar primero los arrays más internos, luego los objetos
    text += ']' * max(0, open_brackets)
    text += '}' * max(0, open_braces)
    return text


def _normalize_cita_normativa(data: dict) -> dict:
    """Normaliza el campo cita_normativa a la estructura esperada por Pydantic."""
    if "cita_normativa" not in data:
        return data
    cn = data["cita_normativa"]
    if isinstance(cn, str):
        data["cita_normativa"] = {
            "guia": "GPC MSP Ecuador",
            "seccion": "Sección Oficial",
            "pagina": 1,
            "texto_relevante": cn
        }
    elif isinstance(cn, dict):
        if "texto_relevante" not in cn or not cn["texto_relevante"]:
            cn["texto_relevante"] = cn.get("texto") or cn.get("cita") or cn.get("fragmento") or "Norma MSP Ecuador"
    return data

def _format_normative_guide_title(raw_title: Optional[str]) -> str:
    """Normaliza y formatea limpiamente el título oficial de la GPC para la cita médica."""
    if not raw_title:
        return "Guía de Práctica Clínica MSP Ecuador"
    title = str(raw_title).strip()
    if title.lower().endswith(".pdf"):
        title = title[:-4].replace("_", " ").replace("-", " ")
    # Limpiar prefijos de nomenclatura de archivo o catálogo repetitivos (GPC, Guía de, GP, MSP)
    prefix_pattern = r"^(gpc[:\s-]*|gu[ií]a\s+de\s+pr[aá]ctica\s+cl[ií]nica[:\s-]*|gu[ií]a\s+de[:\s-]*|gu[ií]a[:\s-]*|gp[:\s-]*|msp[:\s-]*)+"
    title_clean = re.sub(prefix_pattern, "", title, flags=re.IGNORECASE).strip()
    title_clean = re.sub(r"(\s*msp\s*ecuador|\s*msp)$", "", title_clean, flags=re.IGNORECASE).strip()
    if title_clean:
        title_clean = title_clean[0].upper() + title_clean[1:]
    return f"GPC: {title_clean} (MSP Ecuador)"

def _anchor_cita_to_chunk(cita: CitaNormativa, chunk: Optional[Dict[str, Any]]) -> CitaNormativa:
    """
    Ancla fáctica y estrictamente la cita normativa al fragmento RAG oficial de ChromaDB v2.
    Garantiza que la guía, la sección, la página real y el texto relevante provengan
    directamente del cuerpo oficial del Ministerio de Salud Pública, erradicando alucinaciones del LLM.
    """
    if not chunk or not cita:
        return cita

    if chunk.get("guia_fuente"):
        cita.guia = _format_normative_guide_title(chunk["guia_fuente"])
    if chunk.get("seccion"):
        cita.seccion = str(chunk["seccion"]).strip()
    if chunk.get("pagina"):
        try:
            p = int(chunk["pagina"])
            if p >= 1:
                cita.pagina = p
        except (ValueError, TypeError):
            pass

    chunk_texto = str(chunk.get("texto", "")).strip()
    if chunk_texto:
        raw_texto = str(cita.texto_relevante or "").strip()
        generic_placeholders = [
            "norma msp ecuador",
            "se debe iniciar reposicion intravenosa inmediata segun la guia del msp.",
            "se recomienda la hospitalizacion inmediata y reposicion continua de liquidos segun la norma.",
            "sección oficial",
            "general",
            ""
        ]
        # Si el texto es genérico, muy corto o no se encuentra en el fragmento normativo,
        # derivar el extracto textual fidedigno del chunk RAG oficial
        norm_raw_texto = re.sub(r"\s+", " ", raw_texto).lower()
        norm_chunk_texto = re.sub(r"\s+", " ", re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", " ", chunk_texto)).lower()
        if norm_raw_texto in generic_placeholders or len(norm_raw_texto) < 15 or norm_raw_texto not in norm_chunk_texto:
            # Limpiar caracteres de control, saltos de página del PDF (\x0c, \x00-\x1f) y tabulaciones sueltas
            clean_chunk = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", " ", chunk_texto)
            clean_chunk = re.sub(r"[ \t]+", " ", clean_chunk)
            clean_chunk = re.sub(r"\n{3,}", "\n\n", clean_chunk).strip()

            # Preservar el párrafo clínico íntegro hasta 1000 caracteres
            if len(clean_chunk) <= 1000:
                extracto = clean_chunk
            else:
                # Cortar en el límite de una oración completa (punto y espacio o salto de línea)
                window = clean_chunk[:1000]
                last_period = max(window.rfind(". "), window.rfind(".\n"), window.rfind(".\t"))
                if last_period > 400:
                    extracto = window[:last_period + 1].strip()
                else:
                    # Si no hay punto cercano, cortar en el último espacio sin mutilar palabras
                    last_space = window.rfind(" ")
                    extracto = (window[:last_space].strip() if last_space > 400 else window.strip()) + "..."
            cita.texto_relevante = extracto
        elif cita.texto_relevante:
            # Sanear también el texto devuelto por el LLM si tuviera caracteres de control
            cita.texto_relevante = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", " ", str(cita.texto_relevante)).strip()

    return cita

def _normalize_competencias_deficientes(data: dict) -> dict:
    """Normaliza defensivamente competencias_deficientes si el LLM devuelve formatos irregulares."""
    if "competencias_deficientes" not in data:
        return data
    raw_list = data["competencias_deficientes"]
    if not isinstance(raw_list, list):
        data["competencias_deficientes"] = []
        return data

    normalized = []
    for item in raw_list:
        if isinstance(item, str):
            normalized.append({
                "eje": "tratamiento",
                "descripcion": item
            })
        elif isinstance(item, dict):
            eje_val = item.get("eje") or item.get("categoria") or item.get("tipo") or item.get("eje_clinico") or "tratamiento"
            desc_val = item.get("descripcion") or item.get("detalle") or item.get("brecha") or item.get("texto") or "Brecha detectada frente a la GPC"
            normalized.append({
                "eje": str(eje_val),
                "descripcion": str(desc_val)
            })
    data["competencias_deficientes"] = normalized
    return data

def _unwrap_root_envelope(data: Any) -> Any:
    """Desenvuelve el objeto raíz si Gemini lo encapsula en 'evaluacion', 'resultado', etc."""
    if isinstance(data, dict):
        for candidate_key in ["evaluacion", "evaluation", "resultado", "result", "dictamen"]:
            if candidate_key in data and isinstance(data[candidate_key], dict):
                data = data[candidate_key]
                break
        if "retroalimentacion_fase" in data and "retroalimentacion_general" not in data:
            data["retroalimentacion_general"] = data["retroalimentacion_fase"]
    return data

def parse_and_validate_llm_json(raw_text: str) -> EvaluationResult:
    """
    Limpia defensivamente y valida mediante Pydantic el JSON devuelto por Gemini.
    Si el JSON está truncado, intenta repararlo antes de fallar.
    """
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", cleaned)
        cleaned = re.sub(r"\n?```$", "", cleaned)
    cleaned = cleaned.strip()

    # Intento 1: parseo directo
    try:
        data = json.loads(cleaned)
        data = _unwrap_root_envelope(data)
        data = _normalize_cita_normativa(data)
        data = _normalize_competencias_deficientes(data)
        return EvaluationResult(**data)
    except json.JSONDecodeError as e:
        logger.warning(
            "JSON invalido, intentando reparacion por truncamiento",
            extra={"action": "json_parse_retry", "error": str(e)}
        )

    # Intento 2: reparar truncamiento y reintentar
    try:
        repaired = _repair_truncated_json(cleaned)
        data = json.loads(repaired)
        data = _unwrap_root_envelope(data)
        data = _normalize_cita_normativa(data)
        data = _normalize_competencias_deficientes(data)
        logger.info("JSON reparado exitosamente tras truncamiento", extra={"action": "json_repaired"})
        return EvaluationResult(**data)
    except Exception as e:
        raise ValueError(f"Fallo al parsear o validar la respuesta de Gemini a JSON: {e}. Raw: {raw_text[:200]}")

def evaluate_clinical_reasoning(
    caso: ClinicalCaseSchema,
    respuesta_estudiante: str,
    chunk: Dict[str, Any],
    imagenes_list: Optional[List[Tuple[bytes, str]]] = None,
    # Backward compat: parámetros singulares
    imagen_bytes: Optional[bytes] = None,
    imagen_mime: str = "image/jpeg",
    audio_bytes: Optional[Tuple[bytes, str]] = None
) -> EvaluationResult:
    """
    Ejecuta el flujo completo de evaluación: prompt -> Gemini -> validación Pydantic.
    Soporta Fusión Multimodal Simultánea con múltiples estudios clínicos y notas de voz.
    Contempla 1 reintento automático en caso de error de formato.
    """
    # Normalizar a lista unificada (prioridad: lista > singular > ninguna)
    if imagenes_list is None and imagen_bytes:
        imagenes_list = [(imagen_bytes, imagen_mime)]

    tiene_imagen = bool(imagenes_list)
    n_imagenes = len(imagenes_list) if imagenes_list else 0
    mime_types = [m for _, m in imagenes_list] if imagenes_list else []

    tiene_audio = bool(audio_bytes)
    audio_mime = audio_bytes[1] if audio_bytes else None

    # Preparar partes multimodales combinando estudios clínicos y nota de voz
    multimodal_parts: List[Tuple[bytes, str]] = list(imagenes_list or [])
    if audio_bytes:
        multimodal_parts.append(audio_bytes)

    # 1. Blindaje clínico contra prompt injection y sanitización de entrada
    scan = security_guard.inspect_input(respuesta_estudiante)
    if not scan.is_safe:
        logger.warning(
            "Intento de Prompt Injection neutralizado, penalizando con 0.0",
            extra={
                "action": "security_injection_blocked",
                "attack_type": scan.attack_type,
                "detected_pattern": scan.detected_pattern
            }
        )
        return security_guard.build_security_violation_evaluation(
            attack_type=scan.attack_type,
            detected_pattern=scan.detected_pattern
        )

    prompt = build_prompt(
        caso, scan.sanitized_text, chunk,
        tiene_imagen=tiene_imagen,
        n_imagenes=n_imagenes,
        mime_types=mime_types,
        tiene_audio=tiene_audio,
        audio_mime=audio_mime
    )

    t_start = time.perf_counter()
    latency_ms = 0.0
    model_used = "gemini-3.8-flash"
    raw_text = ""
    try:
        raw_res = call_gemini_llm(prompt, imagenes_list=multimodal_parts if multimodal_parts else None, return_telemetry=True)
        if isinstance(raw_res, tuple):
            raw_text, latency_ms, model_used = raw_res
        else:
            raw_text = raw_res
            latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        resultado = parse_and_validate_llm_json(raw_text)
    except ValueError:
        retry_prompt = prompt + "\n\nNOTA: Asegúrate estrictamente de devolver ÚNICAMENTE el objeto JSON sin bloques de código."
        raw_res_retry = call_gemini_llm(retry_prompt, imagenes_list=multimodal_parts if multimodal_parts else None, return_telemetry=True)
        if isinstance(raw_res_retry, tuple):
            raw_text_retry, latency_ms, model_used = raw_res_retry
            raw_text = raw_text_retry
        else:
            raw_text = raw_res_retry
            latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        resultado = parse_and_validate_llm_json(raw_text)

    # Inyección de Telemetría de Inferencia IA
    resultado.llm_latency_ms = latency_ms
    resultado.llm_model_used = model_used
    resultado.paraclinical_studies_count = n_imagenes
    resultado.rag_tokens_used = max(1, (len(prompt) + len(str(raw_text))) // 4)

    # Enriquecer y anclar fáctamente la cita normativa con la metadata y texto del fragmento RAG
    if chunk and resultado.cita_normativa:
        resultado.cita_normativa = _anchor_cita_to_chunk(resultado.cita_normativa, chunk)


    # Calcular y adjuntar Faithfulness Score (Anti-Alucinación Normativa)
    try:
        from evaluation.faithfulness_scorer import calculate_faithfulness_score
        chunk_text = chunk.get("texto", "") if chunk else ""
        fs_data = calculate_faithfulness_score(
            aciertos=resultado.aciertos,
            omisiones=resultado.omisiones,
            chunk_normativo_texto=chunk_text
        )
        resultado.faithfulness_score = fs_data["faithfulness_score"]
        resultado.total_claims       = fs_data["total_claims"]
        resultado.grounded_claims    = fs_data["grounded_claims"]
        resultado.grounding_level    = fs_data["grounding_level"]
        logger.info(
            "Faithfulness Score calculado",
            extra={
                "action": "faithfulness_calculated",
                "faithfulness_score": fs_data["faithfulness_score"],
                "grounding_level": fs_data["grounding_level"]
            }
        )
    except Exception as fs_err:
        logger.error(
            "Error al calcular faithfulness score",
            extra={"action": "faithfulness_error", "error": str(fs_err)}
        )

    return resultado

def evaluate_phase_reasoning(
    caso: ClinicalCaseSchema,
    fase_numero: int,
    respuesta_estudiante: str,
    chunk: Dict[str, Any],
    historial_previo: str = "",
    imagenes_list: Optional[List[Tuple[bytes, str]]] = None,
    audio_bytes: Optional[Tuple[bytes, str]] = None
) -> PhaseEvaluationResult:
    """
    Evalúa la respuesta de una fase clínica específica y devuelve un PhaseEvaluationResult estructurado.
    Soporta Fusión Multimodal Simultánea con múltiples estudios clínicos y notas de voz.
    """
    tiene_imagen = bool(imagenes_list)
    n_imagenes = len(imagenes_list) if imagenes_list else 0
    mime_types = [m for _, m in imagenes_list] if imagenes_list else []

    tiene_audio = bool(audio_bytes)
    audio_mime = audio_bytes[1] if audio_bytes else None

    # Preparar partes multimodales combinando estudios clínicos y nota de voz
    multimodal_parts: List[Tuple[bytes, str]] = list(imagenes_list or [])
    if audio_bytes:
        multimodal_parts.append(audio_bytes)

    # 1. Blindaje clínico contra prompt injection y sanitización de entrada en fases
    scan = security_guard.inspect_input(respuesta_estudiante)
    if not scan.is_safe:
        logger.warning(
            "Intento de Prompt Injection en fase clinica neutralizado",
            extra={
                "action": "security_injection_blocked",
                "fase_numero": fase_numero,
                "attack_type": scan.attack_type,
                "detected_pattern": scan.detected_pattern
            }
        )
        return security_guard.build_security_violation_phase_evaluation(
            fase_numero=fase_numero,
            attack_type=scan.attack_type,
            detected_pattern=scan.detected_pattern
        )

    prompt = build_phase_prompt(
        caso=caso,
        fase_numero=fase_numero,
        respuesta_estudiante=scan.sanitized_text,
        chunk=chunk,
        historial_previo=historial_previo,
        tiene_imagen=tiene_imagen,
        n_imagenes=n_imagenes,
        mime_types=mime_types,
        tiene_audio=tiene_audio,
        audio_mime=audio_mime
    )

    t_start = time.perf_counter()
    latency_ms = 0.0
    model_used = settings.gemini_primary_model
    raw_text = ""
    try:
        raw_res = call_gemini_llm(prompt, imagenes_list=multimodal_parts if multimodal_parts else None, return_telemetry=True)
        if isinstance(raw_res, tuple):
            raw_text, latency_ms, model_used = raw_res
        else:
            raw_text = raw_res
            latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        eval_base = parse_and_validate_llm_json(raw_text)
    except ValueError:
        # Fallback defensivo si ocurre error de parseo JSON en la fase
        retry_prompt = prompt + "\n\nIMPORTANTE: Devuelve exclusivamente un objeto JSON sin caracteres Markdown."
        raw_res_retry = call_gemini_llm(retry_prompt, imagenes_list=multimodal_parts if multimodal_parts else None, return_telemetry=True)
        if isinstance(raw_res_retry, tuple):
            raw_text, latency_ms, model_used = raw_res_retry
        else:
            raw_text = raw_res_retry
            latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        eval_base = parse_and_validate_llm_json(raw_text)

    # Construir y anclar PhaseEvaluationResult con el fragmento RAG
    cita = _anchor_cita_to_chunk(eval_base.cita_normativa, chunk)

    # Datos adicionales de la siguiente fase si existe
    datos_sig = None
    if caso.fases:
        for f in caso.fases:
            if f.fase_numero == fase_numero + 1:
                datos_sig = {
                    "fase_numero": f.fase_numero,
                    "titulo": f.titulo,
                    "descripcion": f.descripcion,
                    "datos_revelados": f.datos_revelados,
                    "estudios_adjuntos": f.estudios_adjuntos,
                    "pregunta_evaluativa": f.pregunta_evaluativa
                }
                break

    return PhaseEvaluationResult(
        fase_numero=fase_numero,
        score_fase=eval_base.score,
        aciertos=eval_base.aciertos,
        omisiones=eval_base.omisiones,
        competencias_deficientes=eval_base.competencias_deficientes,
        cita_normativa=cita,
        retroalimentacion_fase=eval_base.retroalimentacion_general,
        desbloquea_siguiente=eval_base.score >= 4.0 or fase_numero >= 3, # Desbloquea si no es reprobación total o si es la última
        datos_fase_siguiente=datos_sig,
        transcripcion_audio=getattr(eval_base, "transcripcion_audio", None),
        llm_latency_ms=latency_ms,
        llm_model_used=model_used,
        rag_tokens_used=max(1, (len(prompt) + len(str(raw_text))) // 4),
        paraclinical_studies_count=n_imagenes
    )


