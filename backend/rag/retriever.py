import sys
import re
import json
import unicodedata
from pathlib import Path
from typing import Dict, Any, Optional, List
import chromadb
from sentence_transformers import SentenceTransformer
import sentence_transformers.models
from rank_bm25 import BM25Okapi
from config import (
    CHROMA_PERSIST_PATH,
    EMBEDDING_MODEL_NAME,
    CHROMA_COLLECTION_NAME,
    BM25_INDEX_PATH,
    BASE_DIR
)
from rag.cache_manager import rag_cache_manager
from core.logger import get_logger

logger = get_logger("ateneo.rag.retriever")

_CORPUS_CHUNK_MAP: Optional[Dict[str, Dict[str, Any]]] = None

def get_corpus_chunk_map() -> Dict[str, Dict[str, Any]]:
    """Carga y cachea de forma segura el catálogo maestro chunks_corpus_v3.json (fallback a v2)."""
    global _CORPUS_CHUNK_MAP
    if _CORPUS_CHUNK_MAP is None:
        _CORPUS_CHUNK_MAP = {}
        corpus_v3_path = BASE_DIR / "data" / "extracted" / "chunks_corpus_v3.json"
        corpus_v2_path = BASE_DIR / "data" / "extracted" / "chunks_corpus_v2.json"
        corpus_path = corpus_v3_path if corpus_v3_path.exists() else corpus_v2_path
        if corpus_path.exists():
            try:
                with open(corpus_path, "r", encoding="utf-8") as jf:
                    corpus_list = json.load(jf)
                for c in corpus_list:
                    cid = c.get("chunk_id")
                    if cid:
                        _CORPUS_CHUNK_MAP[cid] = c
            except Exception as e:
                logger.warning(f"No se pudo cargar {corpus_path.name} para enriquecimiento: {e}")
    return _CORPUS_CHUNK_MAP

def enrich_chunk_metadata(cid: str, raw_meta: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Enriquece los metadatos de un fragmento con el catálogo maestro de la GPC.
    Garantiza que la paginación impresa, el número de página de PDF y la sección
    siempre estén poblados con máxima exactitud forense.
    """
    meta = dict(raw_meta) if raw_meta else {}
    corpus_map = get_corpus_chunk_map()
    master = corpus_map.get(cid)
    if master:
        pag_pdf = master.get("pagina_pdf")
        pag_imp = master.get("pagina_impresa_real")
        if pag_pdf and not meta.get("pagina_pdf"):
            meta["pagina_pdf"] = pag_pdf
        if pag_imp and not meta.get("pagina_impresa_real"):
            meta["pagina_impresa_real"] = pag_imp
        if not meta.get("pagina") or meta.get("pagina") == 1:
            meta["pagina"] = pag_imp or pag_pdf or 1
        sec = master.get("seccion")
        if sec and (not meta.get("seccion") or meta.get("seccion") in ("General", "None", "")):
            meta["seccion"] = sec
        guia_tit = master.get("guia_titulo") or master.get("gpc_titulo")
        if guia_tit and (not meta.get("guia_fuente") or meta.get("guia_fuente") in ("MSP Ecuador", "None", "")):
            meta["guia_fuente"] = guia_tit
        for k in ("cie10", "cie11", "eje_clinico"):
            if master.get(k) and not meta.get(k):
                meta[k] = master[k]
        if master.get("anio") and not meta.get("ano_publicacion"):
            meta["ano_publicacion"] = master["anio"]
    meta["pagina"] = _extract_page_number(meta)
    return meta

def _extract_page_number(meta: Dict[str, Any]) -> int:
    """Extrae de forma defensiva el numero de pagina real con prioridad en la página impresa/PDF."""
    for key in ("pagina_impresa_real", "pagina_pdf", "pagina"):
        val = meta.get(key)
        if val is not None:
            val_str = str(val).strip()
            if val_str.isdigit():
                parsed = int(val_str)
                if parsed > 0:
                    return parsed
    return 1

PARATEXT_DISMISS_PATTERNS = [
    r"abreviaturas[,\s]+signos\s+y\s+s[ií]mbolos",
    r"tabla\s+de\s+contenido",
    r"^[0-9.\s]*[ií]ndice",
    r"comit[eé]\s+editorial",
    r"equipo\s+de\s+redacci[oó]n",
    r"equipo\s+de\s+validaci[oó]n",
    r"autores\s+y\s+colaboradores",
    r"derechos\s+de\s+autor",
]

def is_paratext_or_index_chunk(texto: str, seccion: str) -> bool:
    """
    Identifica si un fragmento corresponde a índices, abreviaturas o créditos paratextuales.
    Evita recuperar tablas de contenido o listas de abreviaturas como evidencia clínica.
    """
    sec = (seccion or "").lower().strip()
    txt_start = (texto or "").strip()[:200].lower()
    
    for pat in PARATEXT_DISMISS_PATTERNS:
        if re.search(pat, sec, re.IGNORECASE):
            return True
        if re.search(pat, txt_start, re.IGNORECASE):
            return True

    # Detectar listas de números de página típicas de tablas de contenido
    # ej. "14. Referencias 55 16. Anexos 63 Tablas Tabla 1... 19 Tabla 2..."
    tablas_referencias = re.findall(r"(?:tabla\s+\d+|referencias|anexos)\b.*?(\d{1,3})", txt_start)
    if len(tablas_referencias) >= 3 and ("índice" in txt_start or "tablas" in txt_start or "anexos" in txt_start):
        return True

    # Detectar glosarios/listas de abreviaturas sin encabezado explícito (ej. "TAF Tenofovir... TARV Terapia... UAI Unidad...")
    full_txt = (texto or "").strip()
    acronym_defs = re.findall(r"(?:^|\n)\s*[A-ZÁÉÍÓÚ]{2,8}\s+[A-ZÁÉÍÓÚa-zñáéíóú]{3,}", full_txt)
    if len(acronym_defs) >= 5 and len(full_txt) < 1800 and not re.search(r"\b(recomienda|dosis|mg|tratamiento|diagn[oó]stico|criterios)\b", full_txt, re.IGNORECASE):
        return True

    # Detectar fragmentos puramente bibliográficos o de citas de adaptación sin contenido clínico
    if re.match(r"^(adaptado\s+de|fuente|tomado\s+de|referencias\s+bibliogr[aá]ficas)[:\s]", txt_start, re.IGNORECASE):
        if len(full_txt) < 450 and not re.search(r"\b(recomienda|dosis|mg/kg|tratamiento|protocolo)\b", full_txt, re.IGNORECASE):
            return True

    return False

def _sanitize_model_metadata_if_needed(model_path_str: str) -> None:
    """
    Normaliza de forma idempotente los metadatos del modelo fine-tuned si proviene de
    exportaciones de Colab con esquemas no estándar de sentence-transformers.
    Garantiza que cualquier descompresión cruda arranque de inmediato sin intervención manual.
    """
    model_dir = Path(model_path_str)
    if not model_dir.is_dir():
        return

    # 1. Normalizar modules.json
    modules_file = model_dir / "modules.json"
    if modules_file.exists():
        try:
            with open(modules_file, "r", encoding="utf-8") as f:
                content = f.read()
            if "sentence_transformers.base" in content or "sentence_transformers.sentence_transformer" in content:
                data = json.loads(content)
                for item in data:
                    t = item.get("type", "")
                    if "Transformer" in t:
                        item["type"] = "sentence_transformers.models.Transformer"
                    elif "Pooling" in t:
                        item["type"] = "sentence_transformers.models.Pooling"
                    elif "Normalize" in t:
                        item["type"] = "sentence_transformers.models.Normalize"
                with open(modules_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
        except Exception as e:
            logger.warning(f"No se pudo normalizar modules.json: {e}")

    # 2. Normalizar sentence_bert_config.json
    sbert_config = model_dir / "sentence_bert_config.json"
    if sbert_config.exists():
        try:
            with open(sbert_config, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "transformer_task" in data or "modality_config" in data:
                clean_data = {
                    "max_seq_length": data.get("max_seq_length", 8192),
                    "do_lower_case": data.get("do_lower_case", False)
                }
                with open(sbert_config, "w", encoding="utf-8") as f:
                    json.dump(clean_data, f, indent=2)
        except Exception as e:
            logger.warning(f"No se pudo normalizar sentence_bert_config.json: {e}")

    # 3. Normalizar 1_Pooling/config.json
    pooling_config = model_dir / "1_Pooling" / "config.json"
    if pooling_config.exists():
        try:
            with open(pooling_config, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "embedding_dimension" in data and "word_embedding_dimension" not in data:
                data["word_embedding_dimension"] = data.pop("embedding_dimension")
                with open(pooling_config, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
        except Exception as e:
            logger.warning(f"No se pudo normalizar 1_Pooling/config.json: {e}")


def _ensure_chroma_sqlite_integrity(persist_path: str) -> None:
    """
    Verifica y repara preventivamente la integridad del índice FTS5 en ChromaDB SQLite.
    """
    sqlite_file = Path(persist_path) / "chroma.sqlite3"
    if sqlite_file.exists():
        try:
            import sqlite3
            conn = sqlite3.connect(str(sqlite_file))
            cur = conn.cursor()
            cur.execute("PRAGMA integrity_check;")
            res = cur.fetchone()
            if res and "malformed" in str(res[0]):
                logger.info("Detectado índice FTS5 desincronizado en ChromaDB; reconstruyendo índice...")
                cur.execute("INSERT INTO embedding_fulltext_search(embedding_fulltext_search) VALUES('rebuild');")
                conn.commit()
            conn.close()
        except Exception as e:
            logger.warning(f"Verificación preventiva de ChromaDB SQLite omitida: {e}")


_MODEL_CACHE = {}
_CHROMA_CLIENT = None
_BM25_INDEX = None
_BM25_CORPUS_METAS = None

def get_embedding_model(model_name: str = EMBEDDING_MODEL_NAME) -> SentenceTransformer:
    global _MODEL_CACHE
    if model_name not in _MODEL_CACHE:
        import torch
        import os
        # Limitar hilos PyTorch a 4 para balancear inferencia y responsividad del servidor web
        cpu_cores = min(os.cpu_count() or 4, 4)
        torch.set_num_threads(cpu_cores)
        logger.info(f"Cargando modelo de embeddings ({model_name}) con {cpu_cores} hilos PyTorch...", extra={"action": "load_embedding_model_start", "model_name": model_name})
        _sanitize_model_metadata_if_needed(model_name)
        _MODEL_CACHE[model_name] = SentenceTransformer(model_name)
        logger.info(f"Modelo de embeddings '{model_name}' listo.", extra={"action": "load_embedding_model_done", "model_name": model_name})
    return _MODEL_CACHE[model_name]


def get_chroma_client(persist_path: str = CHROMA_PERSIST_PATH) -> chromadb.PersistentClient:
    global _CHROMA_CLIENT
    if _CHROMA_CLIENT is None:
        _ensure_chroma_sqlite_integrity(persist_path)
        import os
        os.makedirs(persist_path, exist_ok=True)
        _CHROMA_CLIENT = chromadb.PersistentClient(
            path=persist_path,
            settings=chromadb.config.Settings(
                anonymized_telemetry=False,
                chroma_product_telemetry_impl="rag.chroma_telemetry.NoOpProductTelemetry"
            )
        )
    return _CHROMA_CLIENT

def tokenize_medical_text(text: str) -> List[str]:
    """Tokeniza texto médico para búsqueda léxica BM25 en minúsculas."""
    return re.findall(r'\b[a-záéíóúüñ0-9\-]+\b', text.lower())

def get_bm25_index():
    """Inicializa y cachea el índice BM25 desde archivo serializado o documentos en ChromaDB."""
    global _BM25_INDEX, _BM25_CORPUS_METAS
    if _BM25_INDEX is None:
        import os
        # Prioridad 1: Cargar índice BM25 v2 serializado y metadatos de chunks_corpus_v2
        if os.path.exists(BM25_INDEX_PATH):
            try:
                import pickle
                with open(BM25_INDEX_PATH, "rb") as f:
                    bm25_data = pickle.load(f)
                _BM25_INDEX = bm25_data["bm25"]
                chunk_ids = bm25_data["chunk_ids"]

                corpus_v3_path = BASE_DIR / "data" / "extracted" / "chunks_corpus_v3.json"
                corpus_v2_path = BASE_DIR / "data" / "extracted" / "chunks_corpus_v2.json"
                corpus_path = corpus_v3_path if corpus_v3_path.exists() else corpus_v2_path
                if corpus_path.exists():
                    import json
                    with open(corpus_path, "r", encoding="utf-8") as jf:
                        corpus_list = json.load(jf)
                    chunk_map = {c["chunk_id"]: c for c in corpus_list}
                    _BM25_CORPUS_METAS = []
                    for cid in chunk_ids:
                        c = chunk_map.get(cid, {})
                        _BM25_CORPUS_METAS.append({
                            "chunk_id": cid,
                            "texto": c.get("texto", ""),
                            "metadata": {
                                "guia_fuente": c.get("guia_titulo") or c.get("guia_archivo", ""),
                                "gpc_titulo": c.get("guia_titulo", ""),
                                "gpc_id": c.get("guia_archivo", ""),
                                "cie10": c.get("cie10", ""),
                                "cie11": c.get("cie11", ""),
                                "eje_clinico": c.get("eje_clinico", ""),
                                "seccion": c.get("seccion", "General"),
                                "pagina": c.get("pagina_pdf") or c.get("pagina_impresa_real", 1),
                                "ano_publicacion": c.get("anio", 2026),
                            }
                        })
                    logger.info(f"Índice Sparse BM25 v2 cargado desde archivo con {len(_BM25_CORPUS_METAS)} fragmentos.", extra={"action": "bm25_v2_loaded", "fragment_count": len(_BM25_CORPUS_METAS)})
                    return _BM25_INDEX, _BM25_CORPUS_METAS
            except Exception as e:
                logger.warning(f"Error cargando BM25 precalculado ({e}), recurriendo a ChromaDB...")

        # Prioridad 2: Construir dinámicamente desde ChromaDB
        client = get_chroma_client()
        try:
            collection = client.get_collection(CHROMA_COLLECTION_NAME)
            data = collection.get(include=["documents", "metadatas"])
            docs = data.get("documents", [])
            metas = data.get("metadatas", [])
            ids = data.get("ids", [])

            if docs:
                tokenized_corpus = [tokenize_medical_text(d) for d in docs]
                _BM25_INDEX = BM25Okapi(tokenized_corpus)
                _BM25_CORPUS_METAS = []
                for i in range(len(ids)):
                    m = metas[i] if metas else {}
                    if "guia_fuente" not in m:
                        m["guia_fuente"] = m.get("gpc_titulo") or m.get("gpc_id", "MSP Ecuador")
                    _BM25_CORPUS_METAS.append({
                        "chunk_id": ids[i],
                        "texto": docs[i],
                        "metadata": m
                    })
                logger.info(f"Índice Sparse BM25 construido con {len(docs)} fragmentos.", extra={"action": "bm25_index_built", "fragment_count": len(docs)})
        except Exception as e:
            logger.warning(f"BM25 Index no disponible temporalmente: {e}", extra={"action": "bm25_index_unavailable"})

    return _BM25_INDEX, _BM25_CORPUS_METAS

def _normalize_guide_name(text: str) -> str:
    if not text:
        return ""
    nfd = unicodedata.normalize("NFD", str(text).lower())
    ascii_clean = nfd.encode("ascii", "ignore").decode("ascii")
    clean = ascii_clean.replace(".pdf", "")
    return re.sub(r'[^a-z0-9]', '', clean)

CANONICAL_GPC_ALIASES: Dict[str, Optional[str]] = {
    # Preeclampsia / Eclampsia / Trastornos Hipertensivos del Embarazo
    "preeclampsia": "MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf",
    "eclampsia": "MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf",
    "trastornos_hipertensivos": "MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf",
    "trastornos_hipertensivos_embarazo": "MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf",
    "trastornoshipertensivosdelembarazo": "MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf",
    "msptrastornoshipertensivosdelembarazoconportada3": "MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf",
    
    # Hemorragia Postparto / Posparto / Código Rojo
    "hemorragia_posparto": "Guía-de-hemorragia-postparto.pdf",
    "hemorragia_postparto": "Guía-de-hemorragia-postparto.pdf",
    "codigo_rojo": "Guía-de-hemorragia-postparto.pdf",
    "atonia_uterina": "Guía-de-hemorragia-postparto.pdf",
    "guiadehemorragiapostparto": "Guía-de-hemorragia-postparto.pdf",
    
    # Neumonía Adquirida en la Comunidad (NAC)
    "neumonia": "GPC_neumonía-adquirida_2017.pdf",
    "nac": "GPC_neumonía-adquirida_2017.pdf",
    "nac_neumonia": "GPC_neumonía-adquirida_2017.pdf",
    "gpcneumoniaadquirida2017": "GPC_neumonía-adquirida_2017.pdf",
    
    # Hipertensión Arterial Primaria (HTA)
    "hta": "gpc_hta192019.pdf",
    "hipertension": "gpc_hta192019.pdf",
    "gpc_hta192019": "gpc_hta192019.pdf",
    "gpchta192019": "gpc_hta192019.pdf",
    
    # Sepsis Neonatal
    "sepsis_neonatal": "GPC-Sepsis-neonatal.pdf",
    "gpc_sepsis_neonatal": "GPC-Sepsis-neonatal.pdf",
    "gpc-sepsis-neonatal": "GPC-Sepsis-neonatal.pdf",
    "gpcsepsisneonatal": "GPC-Sepsis-neonatal.pdf",
    
    # Aborto Espontáneo e Incompleto
    "aborto": "gpc_guia_aborto_espontaneo_incompleto_19_feb_2014.pdf",
    "aborto_incompleto": "gpc_guia_aborto_espontaneo_incompleto_19_feb_2014.pdf",
    "aborto_espontaneo": "gpc_guia_aborto_espontaneo_incompleto_19_feb_2014.pdf",
    "gpc_guia_aborto_espontaneo_incompleto_19_feb_2014": "gpc_guia_aborto_espontaneo_incompleto_19_feb_2014.pdf",
    "gpcguiaabortoespontaneoincompleto19feb2014": "gpc_guia_aborto_espontaneo_incompleto_19_feb_2014.pdf",
    
    # Tuberculosis
    "tuberculosis": "GP_Tuberculosis-1.pdf",
    "tb": "GP_Tuberculosis-1.pdf",
    "gp_tuberculosis-1": "GP_Tuberculosis-1.pdf",
    "gp_tuberculosis_1": "GP_Tuberculosis-1.pdf",
    "gptuberculosis1": "GP_Tuberculosis-1.pdf",
    
    # VIH / TARV
    "vih": "gpc_VIH_acuerdo_ministerial05-07-2019.pdf",
    "tarv": "gpc_VIH_acuerdo_ministerial05-07-2019.pdf",
    "gpc_vih_acuerdo_ministerial05-07-2019": "gpc_VIH_acuerdo_ministerial05-07-2019.pdf",
    "gpc_vih_acuerdo_ministerial05_07_2019": "gpc_VIH_acuerdo_ministerial05-07-2019.pdf",
    "gpcvihacuerdoministerial05072019": "gpc_VIH_acuerdo_ministerial05-07-2019.pdf",
    
    # Enfermedad Renal Crónica (ERC)
    "erc": "guia_prevencion_diagnostico_tratamiento_enfermedad_renal_cronica_2018.pdf",
    "enfermedad_renal_cronica": "guia_prevencion_diagnostico_tratamiento_enfermedad_renal_cronica_2018.pdf",
    "guia_prevencion_diagnostico_tratamiento_enfermedad_renal_cronica_2018": "guia_prevencion_diagnostico_tratamiento_enfermedad_renal_cronica_2018.pdf",
    "guiaprevenciondiagnosticotratamientoenfermedadrenalcronica2018": "guia_prevencion_diagnostico_tratamiento_enfermedad_renal_cronica_2018.pdf",
    
    # Encefalopatía Hipóxico-Isquémica / Sangrado Neonatal
    "ehirn": "gpc_ehirn2019.pdf",
    "gpc_ehirn2019": "gpc_ehirn2019.pdf",
    "asfixia_perinatal": "gpc_ehirn2019.pdf",
    "gpcehirn2019": "gpc_ehirn2019.pdf",
    
    # Recién Nacido con Dificultad para Respirar (SDR)
    "sdr_neonatal": "GPC-RECIEN-NACIDO-CON-DIFICULTAD-PARA-RESPIRAR.pdf",
    "dificultad_respiratoria_rn": "GPC-RECIEN-NACIDO-CON-DIFICULTAD-PARA-RESPIRAR.pdf",
    "gpcreciennacidocondificultadpararespirar": "GPC-RECIEN-NACIDO-CON-DIFICULTAD-PARA-RESPIRAR.pdf",

    # Anemia en el Embarazo
    "anemia_embarazo": "Diagnostico_y_tratamiento_de_la_anemia_en_el_embarazo.pdf",
    "anemia": "Diagnostico_y_tratamiento_de_la_anemia_en_el_embarazo.pdf",

    # Ruptura Prematura de Membranas (RPM)
    "rpm": "GPC_ruptura_prematura_de_membranas_2015.pdf",
    "ruptura_prematura_membranas": "GPC_ruptura_prematura_de_membranas_2015.pdf",

    # Episodio Depresivo en Adultos
    "depresion": "gpc_episodio_depresivo_adultos.pdf",
    "episodio_depresivo": "gpc_episodio_depresivo_adultos.pdf",

    # Artritis Reumatoide
    "artritis_reumatoide": "GPC_Artitis_Reumatoide.pdf",
    "artritis": "GPC_Artitis_Reumatoide.pdf",

    # Dolor Lumbar
    "dolor_lumbar": "GUÍA-DOLOR-LUMBAR_16012017.pdf",
    "lumbalgia": "GUÍA-DOLOR-LUMBAR_16012017.pdf",

    # Diabetes Mellitus Tipo 2 (MSP Ecuador 2017)
    "dm2": "GPC_Diabetes_Mellitus_Tipo_2_2017.pdf",
    "diabetes_tipo_2": "GPC_Diabetes_Mellitus_Tipo_2_2017.pdf",
    "diabetes_mellitus_tipo_2": "GPC_Diabetes_Mellitus_Tipo_2_2017.pdf",

    # Diabetes en el Embarazo (MSP Ecuador 2014)
    "diabetes_embarazo": "GPC_Diabetes_en_el_embarazo_2014.pdf",
    "diabetes_gestacional": "GPC_Diabetes_en_el_embarazo_2014.pdf",

    # Infección de Vías Urinarias en el Embarazo (MSP Ecuador)
    "ivu_embarazo": "GPC_Infeccion_vias_urinarias_embarazo_MSP.pdf",
    "infeccion_vias_urinarias": "GPC_Infeccion_vias_urinarias_embarazo_MSP.pdf",
}

def resolve_canonical_guia(collection, guia_filtro: Optional[str]) -> Optional[str]:
    if not guia_filtro:
        return None
    target_clean = _normalize_guide_name(guia_filtro)
    if not target_clean:
        return None

    # 1. Búsqueda directa en catálogo de alias canónicos clínicos
    if target_clean in CANONICAL_GPC_ALIASES:
        return CANONICAL_GPC_ALIASES[target_clean]

    for alias_key, alias_val in CANONICAL_GPC_ALIASES.items():
        if _normalize_guide_name(alias_key) == target_clean:
            return alias_val

    # 2. Intentar coincidencia difusa con nombres disponibles en el corpus
    try:
        _, corpus = get_bm25_index()
        available_guias = []
        for item in (corpus or []):
            m = item.get("metadata", {})
            for key in ("gpc_id", "gpc_titulo", "guia_fuente"):
                val = m.get(key)
                if val and str(val) not in available_guias:
                    available_guias.append(str(val))
    except Exception:
        available_guias = []

    # Priorizar identificadores de archivo (.pdf)
    for g in available_guias:
        if g.endswith(".pdf"):
            g_clean = _normalize_guide_name(g)
            if target_clean == g_clean or target_clean in g_clean or g_clean in target_clean:
                return g

    # Coincidencia con títulos o fuentes
    for g in available_guias:
        g_clean = _normalize_guide_name(g)
        if target_clean == g_clean or target_clean in g_clean or g_clean in target_clean:
            return g

    return None

def retrieve_top_k_chunks(
    query: str, 
    guia_filtro: Optional[str] = None, 
    top_k: int = 5,
    retrieval_mode: str = "hybrid",
    custom_dense_model: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Recuperador Híbrido y Modular para Estudios de Ablación:
    - mode='hybrid': Dense + BM25 con Reciprocal Rank Fusion (RRF)
    - mode='dense_only': Solo Búsqueda Densa
    - mode='sparse_only': Solo Búsqueda BM25
    """
    # 0. Validación de entrada fail-fast
    if not query or not query.strip():
        return []

    # Búsqueda en capa de Caché LRU Semántica / Léxica (incluyendo modelo denso para evitar colisiones)
    cache_mode = f"{retrieval_mode}:{custom_dense_model or 'default'}"
    cached_result = rag_cache_manager.get(
        guia_filtro=guia_filtro,
        query=query,
        top_k=top_k,
        retrieval_mode=cache_mode
    )
    if cached_result is not None:
        return cached_result

    client = get_chroma_client()
    collection = None
    has_dense_collection = False

    try:
        collection = client.get_or_create_collection(CHROMA_COLLECTION_NAME)
        if collection.count() > 0:
            has_dense_collection = True
        else:
            logger.warning(
                f"Colección ChromaDB {CHROMA_COLLECTION_NAME} sin vectores; activando fallback léxico BM25 v2.",
                extra={"action": "chroma_fallback_bm25"}
            )
    except Exception as e:
        logger.warning(
            f"No se pudo consultar ChromaDB ({e}); activando fallback léxico BM25 v2.",
            extra={"action": "chroma_fallback_bm25_error"}
        )

    effective_mode = retrieval_mode
    if not has_dense_collection and effective_mode in ["hybrid", "dense_only"]:
        effective_mode = "sparse_only"

    # Resolver nombre canónico exacto para la base de datos (siempre, incluso en fallback BM25)
    canonical_guia = resolve_canonical_guia(collection, guia_filtro)
    if guia_filtro and not canonical_guia:
        logger.warning(
            f"La guía solicitada '{guia_filtro}' no existe en el catálogo canónico ni en el corpus.",
            extra={"action": "guia_not_found", "guia_filtro": guia_filtro}
        )
        return []

    fetch_k = max(top_k * 3, 10)
    dense_ranked_ids = []
    chunk_data_map = {}

    # 1. Búsqueda Densa (si no es sparse_only y existe colección densa)
    if effective_mode in ["hybrid", "dense_only"] and has_dense_collection and collection:
        model_target = custom_dense_model or EMBEDDING_MODEL_NAME
        model = get_embedding_model(model_target)
        # Ventana clínica de 512 caracteres para retener tanto el cuadro como conducta/fármacos sin saturar CPU
        dense_query = query.strip()
        if len(dense_query) > 512:
            dense_query = dense_query[:512]
        query_embedding = model.encode([dense_query]).tolist()
        where_filter = None
        if canonical_guia:
            if CHROMA_COLLECTION_NAME in ("gpc_msp_v2", "gpc_msp_v3", "gpc_msp_v4"):
                if canonical_guia.endswith(".pdf"):
                    where_filter = {"gpc_id": canonical_guia}
                else:
                    where_filter = {"gpc_titulo": canonical_guia}
            else:
                where_filter = {"guia_fuente": canonical_guia}

        dense_results = collection.query(
            query_embeddings=query_embedding,
            n_results=fetch_k,
            where=where_filter
        )

        if dense_results and dense_results.get("ids") and dense_results["ids"][0]:
            for i in range(len(dense_results["ids"][0])):
                cid = dense_results["ids"][0][i]
                dense_ranked_ids.append(cid)
                enriched_meta = enrich_chunk_metadata(cid, dense_results["metadatas"][0][i])
                chunk_data_map[cid] = {
                    "chunk_id": cid,
                    "texto": dense_results["documents"][0][i],
                    "metadata": enriched_meta,
                    "distancia": dense_results["distances"][0][i] if "distances" in dense_results and dense_results["distances"] else 0.0
                }

    # 2. Búsqueda Léxica Dispersa BM25 (si no es dense_only)
    bm25_ranked_ids = []
    if effective_mode in ["hybrid", "sparse_only"]:
        bm25_idx, bm25_corpus = get_bm25_index()
        if bm25_idx and bm25_corpus:
            tokenized_query = tokenize_medical_text(query)
            scores = bm25_idx.get_scores(tokenized_query)
            scored_indices = sorted(range(len(scores)), key=lambda idx: scores[idx], reverse=True)
            
            clean_canonical = _normalize_guide_name(canonical_guia) if canonical_guia else None
            for idx in scored_indices:
                if len(bm25_ranked_ids) >= fetch_k:
                    break
                if scores[idx] <= 0.0:
                    break
                item = bm25_corpus[idx]
                cid = item["chunk_id"]
                meta = item["metadata"]
                
                if clean_canonical:
                    meta_gpc_id = str(meta.get("gpc_id") or "")
                    meta_guia_fuente = str(meta.get("guia_fuente") or "")
                    meta_gpc_titulo = str(meta.get("gpc_titulo") or "")

                    matched = False
                    if canonical_guia.endswith(".pdf") and meta_gpc_id:
                        if _normalize_guide_name(meta_gpc_id) == clean_canonical:
                            matched = True
                    
                    if not matched:
                        for cand in (meta_gpc_id, meta_gpc_titulo, meta_guia_fuente):
                            if cand:
                                c_clean = _normalize_guide_name(cand)
                                if c_clean and (clean_canonical in c_clean or c_clean in clean_canonical):
                                    matched = True
                                    break

                    if not matched:
                        continue
                    
                bm25_ranked_ids.append(cid)
                if cid not in chunk_data_map:
                    enriched_meta = enrich_chunk_metadata(cid, meta)
                    chunk_data_map[cid] = {
                        "chunk_id": cid,
                        "texto": item["texto"],
                        "metadata": enriched_meta,
                        "distancia": 0.5
                    }

    # 3. Cálculo de Puntuaciones y Fusión
    rrf_scores = {}
    k_rrf = 60.0

    if effective_mode == "hybrid":
        for rank, cid in enumerate(dense_ranked_ids, start=1):
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (1.0 / (k_rrf + rank))
        for rank, cid in enumerate(bm25_ranked_ids, start=1):
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (1.0 / (k_rrf + rank))
        sorted_cids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)
    elif effective_mode == "dense_only":
        sorted_cids = dense_ranked_ids
        for rank, cid in enumerate(dense_ranked_ids, start=1):
            rrf_scores[cid] = 1.0 / (k_rrf + rank)
    else: # sparse_only
        sorted_cids = bm25_ranked_ids
        for rank, cid in enumerate(bm25_ranked_ids, start=1):
            rrf_scores[cid] = 1.0 / (k_rrf + rank)

    retrieved = []
    clinical_cids = []
    paratext_cids = []

    for cid in sorted_cids:
        item = chunk_data_map.get(cid)
        if not item:
            continue
        txt = item.get("texto", "")
        sec = item.get("metadata", {}).get("seccion", "")
        if is_paratext_or_index_chunk(txt, sec):
            paratext_cids.append(cid)
        else:
            clinical_cids.append(cid)

    # Priorizar fragmentos clínicos sustantivos; solo recurrir a paratexto si no hay otro disponible
    final_cids = (clinical_cids + paratext_cids)[:top_k]

    for cid in final_cids:
        if cid in chunk_data_map:
            item = chunk_data_map[cid]
            meta = item["metadata"]
            guia_nombre = meta.get("guia_fuente") or meta.get("gpc_titulo") or meta.get("gpc_id") or (guia_filtro or "MSP Ecuador")
            retrieved.append({
                "chunk_id": cid,
                "texto": item["texto"],
                "seccion": meta.get("seccion", "General"),
                "pagina": _extract_page_number(meta),
                "pagina_pdf": meta.get("pagina_pdf"),
                "pagina_impresa_real": meta.get("pagina_impresa_real"),
                "guia_fuente": guia_nombre,
                "gpc_id": meta.get("gpc_id"),
                "ano_publicacion": meta.get("ano_publicacion", meta.get("anio", 2019)),
                "cie10": meta.get("cie10") or meta.get("cie10_codigo", ""),
                "cie11": meta.get("cie11", ""),
                "eje_clinico": meta.get("eje_clinico", ""),
                "distancia": item["distancia"],
                "rrf_score": round(rrf_scores.get(cid, 1.0), 5)
            })

    # Guardar en caché LRU RAG para acelerar consultas subsecuentes
    if retrieved:
        rag_cache_manager.set(
            guia_filtro=guia_filtro,
            query=query,
            top_k=top_k,
            retrieval_mode=cache_mode,
            data=retrieved
        )

    return retrieved

def retrieve_relevant_chunk(query: str, guia_filtro: Optional[str] = None, top_k: int = 1) -> Dict[str, Any]:
    """
    Recupera el fragmento óptimo mediante Búsqueda Híbrida RAG (BGE-M3 + BM25 + RRF).
    Retorna el fragmento con mayor puntuación RRF o un diccionario vacío si no hay coincidencias.
    """
    chunks = retrieve_top_k_chunks(query=query, guia_filtro=guia_filtro, top_k=top_k, retrieval_mode="hybrid")
    return chunks[0] if chunks else {}
