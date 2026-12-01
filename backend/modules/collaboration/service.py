import random
import string
import datetime
import json
from typing import Dict, List, Any, Optional
from modules.collaboration.models import AteneoRoomModel
from modules.collaboration.repository import RoomRepository
from modules.cases.service import CaseService
from core.logger import get_logger

logger = get_logger("ateneo.collaboration")



class CollaborationService:
    """
    Servicio de Dominio para Salas de Ateneo Sincrónico y Colaboración en Tiempo Real.
    Gestiona el ciclo de vida de salas, participantes, estados pedagógicos y consenso formativo.
    """
    def __init__(self, repository: RoomRepository, case_service: CaseService):
        self.repository = repository
        self.case_service = case_service
        self._memory_cache: Dict[str, Dict[str, Any]] = {}

    def calculate_room_analytics(self, room: Dict[str, Any]) -> Dict[str, Any]:
        """Calcula la analítica de consenso e inteligencia colectiva de la sala."""
        participantes = list((room.get("participantes") or {}).values())
        respondidos = [p for p in participantes if p.get("respondido") and p.get("resultado_evaluacion")]

        if not respondidos:
            return {
                "promedio_sala": 0.0,
                "score_promedio": 0.0,
                "total_respondidos": 0,
                "total_conectados": len(participantes),
                "porcentaje_participacion": 0,
                "nivel_consenso": "Sin entregas aún",
                "top_brechas_sala": [],
                "diagnostico_mayoritario": "Pendiente de dictamen"
            }

        scores = [p["resultado_evaluacion"].get("score", 0) for p in respondidos]
        promedio = round(sum(scores) / len(scores), 1)

        deficiencias_map: Dict[str, int] = {}
        for p in respondidos:
            eval_res = p["resultado_evaluacion"]
            for comp in eval_res.get("competencias_deficientes", []):
                desc = comp.get("descripcion", "") if isinstance(comp, dict) else str(comp)
                if desc:
                    deficiencias_map[desc] = deficiencias_map.get(desc, 0) + 1
            for om in eval_res.get("omisiones", []):
                if om and len(om) > 10:
                    deficiencias_map[om] = deficiencias_map.get(om, 0) + 1

        top_brechas = [
            {"brecha": k, "estudiantes_afectados": v, "porcentaje": round((v / len(respondidos)) * 100)}
            for k, v in sorted(deficiencias_map.items(), key=lambda x: x[1], reverse=True)[:4]
        ]

        nivel_consenso = (
            "Alto Consenso Alineado a la GPC" if promedio >= 8.0
            else ("Consenso Medio en Evaluación" if promedio >= 6.5
                  else "Brecha Colectiva Crítica Detectada")
        )

        porcentaje_participacion = round((len(respondidos) / len(participantes)) * 100) if participantes else 0

        return {
            "promedio_sala": promedio,
            "score_promedio": promedio,
            "total_respondidos": len(respondidos),
            "total_conectados": len(participantes),
            "porcentaje_participacion": porcentaje_participacion,
            "nivel_consenso": nivel_consenso,
            "top_brechas_sala": top_brechas,
            "diagnostico_mayoritario": nivel_consenso
        }

    def _save_to_storage(self, room_data: Dict[str, Any]) -> None:
        code = room_data["room_code"]
        self._memory_cache[code] = room_data

        now = datetime.datetime.utcnow().isoformat()
        record = AteneoRoomModel(
            room_code=code,
            case_id=room_data["case_id"],
            docente_id=room_data["docente_id"],
            docente_nombre=room_data["docente_nombre"],
            estado=room_data["estado"],
            tenant_id=room_data.get("tenant_id", "tenant_default") or "tenant_default",
            data_json=json.dumps(room_data, ensure_ascii=False),
            updated_at=now
        )
        self.repository.save(record)

    def generate_room_code(self) -> str:
        while True:
            code = "ATENEO-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
            if code not in self._memory_cache and not self.repository.get(code):
                return code

    def create_room(
        self,
        case_id: str,
        docente_id: str,
        docente_nombre: str,
        custom_code: Optional[str] = None,
        tenant_id: str = "tenant_default",
        modo_resolucion: str = "individual"
    ) -> Dict[str, Any]:
        caso = self.case_service.get_case(case_id)
        if not caso:
            all_cases = self.case_service.list_cases()
            caso = all_cases[0] if all_cases else None

        if not caso:
            raise ValueError("No hay casos clínicos disponibles en el catálogo.")

        room_code = custom_code.upper() if custom_code else self.generate_room_code()
        now = datetime.datetime.utcnow().isoformat()
        clean_modo = modo_resolucion if modo_resolucion in ["individual", "grupal"] else "individual"

        room_data = {
            "room_code": room_code,
            "case_id": caso.id,
            "tenant_id": tenant_id or "tenant_default",

            "case_title": caso.titulo,
            "case_enunciado": caso.enunciado,
            "case_pregunta": caso.pregunta,
            "guia_asociada": caso.guia_asociada,
            "imagen_url": caso.imagen_url,
            "docente_id": docente_id,
            "docente_nombre": docente_nombre,
            "estado": "espera",
            "modo_resolucion": clean_modo,
            "creado_en": now,
            "participantes": {},
            "borrador_grupal": {
                "texto": "",
                "ultimo_editor_id": None,
                "ultimo_editor_nombre": None,
                "actualizado_en": now
            },
            "resultado_evaluacion_grupal": None,
            "dictamen_grupal_emitido": False
        }

        self._save_to_storage(room_data)
        return room_data

    def get_room(self, room_code: str) -> Optional[Dict[str, Any]]:
        code = room_code.upper().strip()
        room = self._memory_cache.get(code)
        if not room and not code.startswith("ATENEO-"):
            alt_code = f"ATENEO-{code}"
            room = self._memory_cache.get(alt_code)
            if room:
                code = alt_code

        if not room:
            db_record = self.repository.get(code)
            if not db_record and not code.startswith("ATENEO-"):
                db_record = self.repository.get(f"ATENEO-{code}")
                if db_record:
                    code = f"ATENEO-{code}"
            if db_record:
                try:
                    room = json.loads(db_record.data_json)
                    self._memory_cache[code] = room
                except Exception as e:
                    logger.error(f"Error al deserializar sala {code}: {e}", extra={"action": "room_deserialization_error", "room_code": code})

        if room:
            if "modo_resolucion" not in room:
                room["modo_resolucion"] = "individual"
            if "borrador_grupal" not in room:
                room["borrador_grupal"] = {
                    "texto": "",
                    "ultimo_editor_id": None,
                    "ultimo_editor_nombre": None,
                    "actualizado_en": datetime.datetime.utcnow().isoformat()
                }
            if "resultado_evaluacion_grupal" not in room:
                room["resultado_evaluacion_grupal"] = None
            if "dictamen_grupal_emitido" not in room:
                room["dictamen_grupal_emitido"] = False
            room["analitica_consenso"] = self.calculate_room_analytics(room)

        return room

    def join_room(
        self,
        room_code: str,
        user_id: str,
        user_email: str,
        user_nombre: str,
        user_rol: str
    ) -> Dict[str, Any]:
        code = room_code.upper().strip()
        room = self.get_room(code)

        if not room:
            room = self.create_room(
                case_id="case_ehirn_01",
                docente_id="usr_docente_001",
                docente_nombre="Dr. Carlos Andrade (Docente)",
                custom_code=code
            )

        clean_email = (user_email or f"{user_id}@ateneo.edu.ec").strip()
        user_key = clean_email.lower()
        if user_key not in room["participantes"]:
            room["participantes"][user_key] = {
                "id": user_id,
                "email": clean_email,
                "nombre": user_nombre or "Estudiante",
                "rol": user_rol or "alumno",
                "respuesta": None,
                "resultado_evaluacion": None,
                "respondido": False,
                "unido_en": datetime.datetime.utcnow().isoformat()
            }
            room["analitica_consenso"] = self.calculate_room_analytics(room)
            self._save_to_storage(room)
        else:
            changed = False
            if user_nombre and room["participantes"][user_key].get("nombre") != user_nombre:
                room["participantes"][user_key]["nombre"] = user_nombre
                changed = True
            if user_id and room["participantes"][user_key].get("id") != user_id:
                room["participantes"][user_key]["id"] = user_id
                changed = True
            if changed:
                self._save_to_storage(room)

        return room

    STATE_ALIASES = {
        "resolviendo": "resolucion",
        "consenso": "discusion",
        "cerrada": "finalizado",
        "finalizada": "finalizado",
    }

    def change_room_status(self, room_code: str, nuevo_estado: str, docente_id: str) -> Dict[str, Any]:
        code = room_code.upper().strip()
        room = self.get_room(code)
        if not room:
            raise ValueError(f"La sala '{code}' no existe.")

        raw_state = (nuevo_estado or "").lower().strip()
        normalized_state = self.STATE_ALIASES.get(raw_state, raw_state)

        estados_validos = ["espera", "resolucion", "discusion", "finalizado"]
        if normalized_state not in estados_validos:
            raise ValueError(f"Estado '{nuevo_estado}' no válido. Opciones: {estados_validos}")

        room["estado"] = normalized_state
        self._save_to_storage(room)
        return room

    def get_rooms_by_docente(self, docente_id: str, tenant_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retorna todas las salas moderadas por un docente con analítica enriquecida."""
        records = self.repository.get_by_docente(docente_id, tenant_id)
        rooms: List[Dict[str, Any]] = []
        for rec in records:
            try:
                data = json.loads(rec.data_json)
                data["analitica_consenso"] = self.calculate_room_analytics(data)
                rooms.append(data)
            except Exception as e:
                logger.error(f"Error al deserializar sala {rec.room_code}: {e}")
        return rooms

    def delete_room(self, room_code: str, docente_id: str) -> bool:
        """Elimina una sala de base de datos y de la caché en memoria."""
        code = room_code.upper().strip()
        self._memory_cache.pop(code, None)
        return self.repository.delete(code)

    def submit_student_answer(
        self,
        room_code: str,
        user_email: str,
        respuesta_estudiante: str,
        eval_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        code = room_code.upper().strip()
        room = self.get_room(code)
        if not room:
            raise ValueError(f"La sala '{code}' no existe.")

        user_key = user_email.lower()
        if user_key not in room["participantes"]:
            room["participantes"][user_key] = {
                "id": "usr_alumno_001",
                "email": user_email,
                "nombre": "Estudiante Alumno",
                "rol": "alumno",
                "respuesta": None,
                "resultado_evaluacion": None,
                "respondido": False,
                "unido_en": datetime.datetime.utcnow().isoformat()
            }

        p = room["participantes"][user_key]
        p["respuesta"] = respuesta_estudiante
        p["resultado_evaluacion"] = eval_result
        p["respondido"] = True
        p["respondido_en"] = datetime.datetime.utcnow().isoformat()

        room["analitica_consenso"] = self.calculate_room_analytics(room)
        self._save_to_storage(room)
        return room

    def change_resolution_mode(self, room_code: str, nuevo_modo: str, docente_id: str) -> Dict[str, Any]:
        """Modifica el modo de resolución de la sala: 'individual' o 'grupal'."""
        code = room_code.upper().strip()
        room = self.get_room(code)
        if not room:
            raise ValueError(f"La sala '{code}' no existe.")

        clean_modo = (nuevo_modo or "").lower().strip()
        if clean_modo not in ["individual", "grupal"]:
            raise ValueError(f"Modo de resolución '{nuevo_modo}' no válido. Opciones: ['individual', 'grupal']")

        room["modo_resolucion"] = clean_modo
        self._save_to_storage(room)
        return room

    def update_collaborative_text(self, room_code: str, texto: str, user_id: str, user_nombre: str) -> Dict[str, Any]:
        """Actualiza el borrador sincrónico compartido en modo grupal."""
        code = room_code.upper().strip()
        room = self.get_room(code)
        if not room:
            raise ValueError(f"La sala '{code}' no existe.")

        now = datetime.datetime.utcnow().isoformat()
        room["borrador_grupal"] = {
            "texto": texto,
            "ultimo_editor_id": user_id,
            "ultimo_editor_nombre": user_nombre,
            "actualizado_en": now
        }
        self._save_to_storage(room)
        return room

    def submit_group_answer(
        self,
        room_code: str,
        texto_grupal: str,
        eval_result: Dict[str, Any],
        submitted_by_nombre: str
    ) -> Dict[str, Any]:
        """Registra el dictamen de consenso colectivo en modo grupal evaluado por RAG."""
        code = room_code.upper().strip()
        room = self.get_room(code)
        if not room:
            raise ValueError(f"La sala '{code}' no existe.")

        now = datetime.datetime.utcnow().isoformat()
        room["borrador_grupal"]["texto"] = texto_grupal
        room["borrador_grupal"]["ultimo_editor_nombre"] = submitted_by_nombre
        room["borrador_grupal"]["actualizado_en"] = now
        room["resultado_evaluacion_grupal"] = eval_result
        room["dictamen_grupal_emitido"] = True
        room["dictamen_grupal_emitido_en"] = now
        room["dictamen_grupal_por"] = submitted_by_nombre

        self._save_to_storage(room)
        return room

    def seed_demo_rooms_if_needed(self) -> None:
        if self.repository.count() > 0:
            return

        now = datetime.datetime.utcnow().isoformat()
        room1 = {
            "room_code": "ATENEO-8492",
            "case_id": "case_ehirn_01",
            "case_title": "Recién Nacido a Término con Encefalopatía Hipóxico-Isquémica (EHI-RN)",
            "case_enunciado": "Recién nacido a término (39 semanas) tras parto complicado por distocia de hombros y asfixia perinatal (Apgar 2 al minuto y 5 a los 5 minutos, pH de cordón 6.95, exceso de base -16 mmol/L). A las 2 horas de vida presenta letargia, hipotonía moderada y reflejo de Moro incompleto.",
            "case_pregunta": "Clasifique el estadio de encefalopatía según la escala de Sarnat y prescriba la terapia neuroprotectora normada según la GPC de EHI-RN (Ecuador).",
            "guia_asociada": "gpc_ehirn2019.pdf",
            "imagen_url": None,
            "docente_id": "usr_docente_001",
            "docente_nombre": "Dr. Carlos Andrade (Docente de Medicina)",
            "estado": "discusion",
            "creado_en": now,
            "participantes": {
                "alumno@ateneo.edu.ec": {
                    "id": "usr_alumno_001",
                    "email": "alumno@ateneo.edu.ec",
                    "nombre": "Estudiante María José Silva",
                    "rol": "alumno",
                    "respuesta": "Diagnóstico de Encefalopatía Hipóxico-Isquémica Neonatal moderada (Sarnat Estadio II) con criterios gasométricos y clínicos de inclusión. Indico inicio inmediato de hipotermia terapéutica corporal total a 33.5°C durante 72 horas dentro de las primeras 6 horas de vida y monitorización neurológica continua.",
                    "respondido": True,
                    "respondido_en": now,
                    "resultado_evaluacion": {
                        "score": 8.5,
                        "score_max": 10,
                        "aciertos": [
                            "Clasificación precisa de EHI-RN Estadio II (Moderada) según Sarnat.",
                            "Indicación oportuna de hipotermia terapéutica a 33.5°C por 72 horas antes de las 6 horas de vida."
                        ],
                        "omisiones": ["Faltó especificar la velocidad de recalentamiento progresivo (0.5°C/hora)."],
                        "competencias_deficientes": [
                            {"eje": "seguimiento", "descripcion": "Protocolo de recalentamiento controlado tras las 72 horas de hipotermia."}
                        ],
                        "cita_normativa": {
                            "guia": "GPC: Encefalopatía Hipóxico-Isquémica del Recién Nacido (Ecuador)",
                            "seccion": "Tratamiento neuroprotector",
                            "pagina": 34,
                            "texto_relevante": "Iniciar hipotermia terapéutica antes de las 6 horas de vida manteniendo temperatura central entre 33.5°C y 34.5°C durante 72 horas."
                        },
                        "retroalimentacion_general": "Excelente razonamiento diagnóstico y terapéutico alineado a la GPC de EHI-RN."
                    }
                }
            }
        }
        room1["analitica_consenso"] = self.calculate_room_analytics(room1)
        self._save_to_storage(room1)
        logger.info("Salas de demostración sembradas exitosamente con SQLAlchemy.", extra={"action": "demo_rooms_seeded"})

