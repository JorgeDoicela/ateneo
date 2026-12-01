import json
import logging
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Callable
from sqlalchemy.orm import Session

from core.unit_of_work import SqlAlchemyUnitOfWork
from modules.assessments.models import DiagnosticAssessmentModel, DiagnosticItemModel
from modules.assessments.repository import AssessmentRepository
from modules.assessments.schemas import (
    DiagnosticAssessmentDTO,
    DiagnosticItemDTO,
    SubmitAssessmentRequest,
    AssessmentSummaryReportDTO,
)
from modules.cases.dependencies import get_case_service
from rag.isomorphic_generator import IsomorphicCaseGenerator, CURATED_ISOMORPHIC_CASES
from modules.study_plans.service import StudyPlanService
from config import GEMINI_API_KEY

logger = logging.getLogger("ateneo.modules.assessments.service")


def _default_uow():
    return SqlAlchemyUnitOfWork()


# Mapeo nosológico canónico de casos clínicos a las 4 Áreas Troncales (CACES / MSP Ecuador)
TRONCAL_GINECO_OBSTETRICIA = "Ginecología y Obstetricia"
TRONCAL_PEDIATRIA_NEONATOLOGIA = "Pediatría y Neonatología"
TRONCAL_MEDICINA_INTERNA = "Medicina Interna y Crónicos"
TRONCAL_INFECTOLOGIA_SALUD_PUBLICA = "Infectología y Salud Pública"

TRONCALES_CANONICAS = [
    TRONCAL_GINECO_OBSTETRICIA,
    TRONCAL_PEDIATRIA_NEONATOLOGIA,
    TRONCAL_MEDICINA_INTERNA,
    TRONCAL_INFECTOLOGIA_SALUD_PUBLICA,
]

CASE_TRONCAL_MAP: Dict[str, str] = {
    "case_preeclampsia_01": TRONCAL_GINECO_OBSTETRICIA,
    "case_hemorragia_01": TRONCAL_GINECO_OBSTETRICIA,
    "case_aborto_01": TRONCAL_GINECO_OBSTETRICIA,
    "case_nac_01": TRONCAL_PEDIATRIA_NEONATOLOGIA,
    "case_sepsis_neonatal_01": TRONCAL_PEDIATRIA_NEONATOLOGIA,
    "case_ehirn_01": TRONCAL_PEDIATRIA_NEONATOLOGIA,
    "case_rn_distres_01": TRONCAL_PEDIATRIA_NEONATOLOGIA,
    "case_hta_01": TRONCAL_MEDICINA_INTERNA,
    "case_erc_01": TRONCAL_MEDICINA_INTERNA,
    "case_dm2_01": TRONCAL_MEDICINA_INTERNA,
    "case_artritis_01": TRONCAL_MEDICINA_INTERNA,
    "case_depresion_01": TRONCAL_MEDICINA_INTERNA,
    "case_dolor_lumbar_01": TRONCAL_MEDICINA_INTERNA,
    "case_anemia_embarazo_01": TRONCAL_GINECO_OBSTETRICIA,
    "case_rpm_01": TRONCAL_GINECO_OBSTETRICIA,
    "case_ivu_embarazo_01": TRONCAL_GINECO_OBSTETRICIA,
    "case_tb_01": TRONCAL_INFECTOLOGIA_SALUD_PUBLICA,
    "case_vih_01": TRONCAL_INFECTOLOGIA_SALUD_PUBLICA,
}


def select_stratified_pre_test_cases(
    all_cases: List[Any],
    specialty_scope: str,
    user_id: str,
    num_cases: int = 4
) -> List[Any]:
    """
    Selecciona los reactivos del Pre-Test mediante muestreo estratificado balanceado:
    1. Si el scope es Multidisciplinar / CACES: selecciona exactamente 1 caso representativo
       por cada una de las 4 áreas troncales de la carrera de medicina en Ecuador.
       Garantiza validez de contenido psicométrica, paridad diagnóstica (25% por troncal)
       y erradica el sesgo de sobredimensionar una sola especialidad.
    2. Si el scope es monotemático (ej. solo Pediatría): filtra rigurosamente los casos
       pertenecientes a dicha especialidad troncal.
    """
    scope_lower = (specialty_scope or "").strip().lower()
    is_multidisciplinar = (
        not specialty_scope or
        "multidisciplinar" in scope_lower or
        "caces" in scope_lower or
        "general" in scope_lower or
        "troncal" in scope_lower
    )

    if is_multidisciplinar:
        # Agrupar casos por troncal
        cases_by_troncal: Dict[str, List[Any]] = {t: [] for t in TRONCALES_CANONICAS}
        for c in all_cases:
            t = CASE_TRONCAL_MAP.get(c.id)
            if t and t in cases_by_troncal:
                cases_by_troncal[t].append(c)

        selected: List[Any] = []
        hash_seed = sum(ord(ch) for ch in user_id) if user_id else 0

        # Seleccionar 1 caso representativo de cada una de las 4 troncales
        for troncal in TRONCALES_CANONICAS:
            bucket = cases_by_troncal.get(troncal, [])
            if bucket:
                idx = (hash_seed + len(selected)) % len(bucket)
                selected.append(bucket[idx])

        if num_cases and num_cases > 0 and num_cases < len(selected):
            return selected[:num_cases]
        return selected

    # Ámbito monotemático específico
    matched_cases = [
        c for c in all_cases
        if CASE_TRONCAL_MAP.get(c.id, "").lower() == scope_lower or
           scope_lower in CASE_TRONCAL_MAP.get(c.id, "").lower()
    ]
    if matched_cases:
        return matched_cases[:num_cases]

    return all_cases[:num_cases]


class AssessmentService:
    """
    Servicio de Dominio para la Gestión de Evaluaciones Diagnósticas (Pre-Test / Post-Test).
    Orquesta el inicio de baterías, la calificación asistida por RAG/Heurística,
    el cálculo psicométrico de Ganancia de Hake (g) y el enganche transaccional con
    los Planes de Estudio Prescriptivos.
    """
    def __init__(
        self,
        repository: Optional[AssessmentRepository] = None,
        session: Optional[Session] = None,
        uow_factory: Optional[Callable[[], Any]] = None
    ):
        self.repository = repository
        self.session = session
        self.uow_factory = uow_factory or _default_uow

    @classmethod
    def calculate_hake_gain(cls, pre_score: float, post_score: float, max_score: float = 10.0) -> Dict[str, Any]:
        """
        Calcula la Ganancia Normalizada de Hake (g):
        g = (Post - Pre) / (Max - Pre)
        
        Manejo de Casos de Borde:
        - Si Pre >= Max: g = 1.0 si Post >= Pre, sino (Post - Pre) / Pre
        - Si Post < Pre (regresión): g = (Post - Pre) / Pre acotado en [-1.0, 0.0]
        - Caso estándar: g acotado en [0.0, 1.0]
        """
        pre = float(pre_score)
        post = float(post_score)
        max_s = float(max_score)

        if max_s <= 0:
            max_s = 10.0

        if pre >= max_s:
            if post >= pre:
                g = 1.0
            else:
                g = max(-1.0, round((post - pre) / (pre or 1.0), 3))
        elif post < pre:
            g = max(-1.0, round((post - pre) / (pre or 1.0), 3))
        else:
            denom = max_s - pre
            g = round((post - pre) / denom, 3) if denom > 0 else 1.0
            g = min(1.0, max(0.0, g))

        if g >= 0.70:
            category = "Ganancia Alta (g >= 0.70)"
        elif g >= 0.30:
            category = "Ganancia Media (0.30 <= g < 0.70)"
        elif g >= 0.0:
            category = "Ganancia Baja (g < 0.30)"
        else:
            category = "Regresión Diagnóstica (g < 0.0)"

        return {
            "hake_gain_g": g,
            "category": category,
            "pre_score": pre,
            "post_score": post,
            "max_score": max_s
        }

    def start_pre_test(
        self,
        user_id: str,
        specialty_scope: str = "Batería Troncal CACES (Multidisciplinar)",
        num_cases: int = 4
    ) -> DiagnosticAssessmentModel:
        """
        Inicia una sesión de Pre-Test seleccionando casos basales mediante muestreo estratificado balanceado.
        Garantiza que una prueba general evalúe las 4 troncales (Gineco-Obstetricia, Pediatría, Medicina Interna, Infectología).
        """
        uow = self.uow_factory()
        with uow:
            case_service = get_case_service()
            all_cases = case_service.list_cases()
            if not all_cases:
                raise ValueError("No existen casos clínicos disponibles para iniciar el Pre-Test.")

            selected_cases = select_stratified_pre_test_cases(
                all_cases=all_cases,
                specialty_scope=specialty_scope,
                user_id=user_id,
                num_cases=num_cases
            )

            assessment = DiagnosticAssessmentModel(
                user_id=user_id,
                assessment_type="pre_test",
                specialty_scope=specialty_scope,
                score_total=0.0,
                score_max=10.0,
                status="in_progress",
                started_at=datetime.now(timezone.utc)
            )
            created_assessment = uow.assessments.create_assessment(assessment)

            for case in selected_cases:
                troncal = CASE_TRONCAL_MAP.get(case.id, "Troncal Clínica")
                prompt_text = (
                    f"### {case.titulo}\n\n"
                    f"> **Área Troncal:** {troncal} • **Guía Oficial:** {case.guia_asociada}\n\n"
                    f"{case.enunciado}\n\n"
                    f"**Pregunta Formativa:**\n\n{case.pregunta}"
                )
                item = DiagnosticItemModel(
                    assessment_id=created_assessment.id,
                    case_id=case.id,
                    prompt_text=prompt_text,
                    student_answer="",
                    score_obtained=0.0,
                    omisiones_json="[]",
                    competencias_json=json.dumps(case.competencias_activadas or ["diagnostico_final", "plan_terapeutico_msp"])
                )
                uow.assessments.add_item(item)

            uow.commit()

            res = uow.assessments.get_assessment_by_id(created_assessment.id)
            if res:
                _ = res.items
            return res

    def start_post_test(self, pre_test_id: str, user_id: str) -> DiagnosticAssessmentModel:
        """
        Inicia una sesión de Post-Test isomórfica a partir de un Pre-Test completado.
        Sintetiza variantes paralelas equivalentes para medir ganancia formativa pura.
        """
        uow = self.uow_factory()
        with uow:
            pre_test = uow.assessments.get_assessment_by_id(pre_test_id)
            if not pre_test:
                raise ValueError(f"Evaluación Pre-Test '{pre_test_id}' no encontrada.")
            if pre_test.user_id != user_id:
                raise PermissionError("Acceso no autorizado a la evaluación Pre-Test especificada.")
            if pre_test.status != "completed":
                raise ValueError("El Pre-Test debe estar completado antes de iniciar el Post-Test.")

            items = uow.assessments.get_assessment_items(pre_test_id)
            if not items:
                raise ValueError("El Pre-Test no cuenta con reactivos evaluados.")

            # Generar batería de casos isomórficos paralelos optimizada para respuesta instantánea (< 10ms)
            isomorphic_battery = IsomorphicCaseGenerator.generate_post_test_battery(
                assessment_items=items,
                force_curated_only=True
            )

            post_test = DiagnosticAssessmentModel(
                user_id=user_id,
                assessment_type="post_test",
                related_assessment_id=pre_test_id,
                specialty_scope=pre_test.specialty_scope,
                score_total=0.0,
                score_max=10.0,
                status="in_progress",
                started_at=datetime.now(timezone.utc)
            )
            created_post_test = uow.assessments.create_assessment(post_test)

            for iso_case in isomorphic_battery:
                troncal = CASE_TRONCAL_MAP.get(iso_case.base_case_id, "Troncal Clínica")
                guia = iso_case.guia_asociada or "Guía de Práctica Clínica MSP Ecuador"
                prompt_text = (
                    f"### {iso_case.titulo} (Variante Isomórfica Post-Test)\n\n"
                    f"> **Área Troncal:** {troncal} • **Guía Oficial:** {guia}\n\n"
                    f"{iso_case.enunciado}\n\n"
                    f"**Pregunta Formativa:**\n\n{iso_case.pregunta}"
                )
                item = DiagnosticItemModel(
                    assessment_id=created_post_test.id,
                    case_id=iso_case.id,
                    prompt_text=prompt_text,
                    student_answer="",
                    score_obtained=0.0,
                    omisiones_json="[]",
                    competencias_json=json.dumps(iso_case.competencias_evaluadas)
                )
                uow.assessments.add_item(item)

            uow.commit()

            res = uow.assessments.get_assessment_by_id(created_post_test.id)
            if res:
                _ = res.items
            return res

    def submit_assessment(
        self,
        assessment_id: str,
        user_id: str,
        request: SubmitAssessmentRequest
    ) -> AssessmentSummaryReportDTO:
        """
        Califica y finaliza una evaluación diagnóstica (Pre-Test o Post-Test).
        - Si es Pre-Test: Sintetiza automáticamente el Plan de Estudio Prescriptivo.
        - Si es Post-Test: Calcula la Ganancia de Hake (g) contrastando con el Pre-Test.
        """
        uow = self.uow_factory()
        with uow:
            assessment = uow.assessments.get_assessment_by_id(assessment_id)
            if not assessment:
                raise ValueError(f"Evaluación diagnóstica '{assessment_id}' no encontrada.")
            if assessment.user_id != user_id:
                raise PermissionError("Acceso no autorizado a la evaluación diagnóstica.")
            if assessment.status == "completed":
                raise ValueError("Esta evaluación diagnóstica ya ha sido completada previamente.")

            items = uow.assessments.get_assessment_items(assessment_id)
            items_by_id = {it.id: it for it in items}

            total_score = 0.0
            total_omisiones_count = 0
            affected_competencies = set()
            processed_item_ids = set()

            for ans in request.answers:
                if ans.item_id in processed_item_ids:
                    continue
                item = items_by_id.get(ans.item_id)
                if not item:
                    continue
                processed_item_ids.add(ans.item_id)

                item.student_answer = ans.student_answer.strip()

                # Calificación diagnóstica aislada por patología
                eval_res = self._evaluate_item_answer(item)
                item.score_obtained = eval_res["score"]
                item.omisiones_json = json.dumps(eval_res["omisiones"], ensure_ascii=False)
                item.competencias_json = json.dumps(eval_res["competencias"], ensure_ascii=False)

                total_score += eval_res["score"]
                total_omisiones_count += len(eval_res["omisiones"])
                for c in eval_res["competencias"]:
                    affected_competencies.add(c if isinstance(c, str) else c.get("competencia", str(c)))

            # Normalizar calificación promedio siempre sobre el total de reactivos de la evaluación
            n_items = len(items) or 1
            avg_score = round(total_score / n_items, 2)
            assessment.score_total = avg_score
            assessment.status = "completed"
            assessment.completed_at = datetime.now(timezone.utc)

            hake_data = None
            # Si es Post-Test vinculado con Pre-Test, calcular Hake Gain
            if assessment.assessment_type == "post_test" and assessment.related_assessment_id:
                pre_test = uow.assessments.get_assessment_by_id(assessment.related_assessment_id)
                if pre_test and pre_test.score_total is not None:
                    hake_data = self.calculate_hake_gain(
                        pre_score=pre_test.score_total,
                        post_score=avg_score,
                        max_score=assessment.score_max or 10.0
                    )
                    assessment.hake_gain_g = hake_data["hake_gain_g"]

            uow.commit()

            # Si es Pre-Test o Post-Test, generar automáticamente el Plan de Estudio correspondiente
            if assessment.assessment_type in ["pre_test", "post_test"]:
                try:
                    study_service = StudyPlanService(uow_factory=self.uow_factory)
                    study_service.generate_plan_from_assessment(assessment_id, user_id)
                except Exception as ex:
                    logger.warning(f"No se pudo autogenerar plan de estudio para evaluación '{assessment_id}': {ex}")

            return AssessmentSummaryReportDTO(
                assessment_id=assessment.id,
                user_id=assessment.user_id,
                assessment_type=assessment.assessment_type,
                score_total=assessment.score_total,
                score_max=assessment.score_max or 10.0,
                hake_gain_g=assessment.hake_gain_g,
                hake_category=hake_data.get("category") if hake_data else None,
                total_omisiones_detectadas=total_omisiones_count,
                competencias_afectadas=list(affected_competencies),
                completed_at=assessment.completed_at or datetime.now(timezone.utc)
            )

    def get_assessment_details(self, assessment_id: str, user_id: str) -> Optional[DiagnosticAssessmentModel]:
        """Consulta una evaluación diagnóstica con sus ítems."""
        uow = self.uow_factory()
        with uow:
            assessment = uow.assessments.get_assessment_by_id(assessment_id)
            if not assessment:
                return None
            if assessment.user_id != user_id:
                return None
            _ = assessment.items
            return assessment

    def get_user_history(self, user_id: str) -> List[DiagnosticAssessmentModel]:
        """Consulta el historial de evaluaciones diagnósticas del estudiante."""
        uow = self.uow_factory()
        with uow:
            assessments = uow.assessments.get_user_assessments(user_id)
            for a in assessments:
                _ = a.items
            return assessments

    def _evaluate_item_answer(self, item: DiagnosticItemModel) -> Dict[str, Any]:
        """
        Califica de forma defensiva y reproducible la respuesta del estudiante.
        Si la respuesta está vacía o es muy deficiente, asigna omisiones normativas.
        Si incluye criterios de la GPC, otorga puntaje formativo.
        """
        ans = (item.student_answer or "").strip().lower()
        if not ans:
            return {
                "score": 0.0,
                "omisiones": ["Omisión total de respuesta clínica y conducta terapéutica normada"],
                "competencias": ["plan_terapeutico_msp", "diagnostico_final"]
            }

        score = 4.0
        omisiones: List[str] = []
        competencias: List[str] = []

        # Rúbrica aislada por patología/caso: evita que keywords de otras patologías regalen puntos
        case_key = (item.case_id or "").lower()
        p_lower = (item.prompt_text or "").lower()

        def _match_case(token: str, prompt_terms: List[str]) -> bool:
            return token in case_key or any(t in p_lower for t in prompt_terms)

        rubrics = [
            (
                _match_case("preeclampsia", ["preeclampsia", "eclampsia", "trastorno hipertensivo"]),
                [("sulfato de magnesio", 2.5), ("zuspan", 1.5), ("nifedipino", 1.0), ("hidralazina", 1.0), ("labetalol", 1.0), ("preeclampsia", 1.0)],
                lambda a: ("Omisión de neuroprotección con Sulfato de Magnesio bajo esquema Zuspan según GPC Ecuador", "plan_terapeutico_msp") if "sulfato" not in a else None,
            ),
            (
                _match_case("hemorragia", ["hemorragia posparto", "atonía uterina", "codigo rojo", "código rojo"]),
                [("codigo rojo", 2.0), ("código rojo", 2.0), ("oxitocina", 1.5), ("misoprostol", 1.0), ("masaje uterino", 1.5), ("atonia", 1.0), ("atonía", 1.0), ("bakri", 1.0)],
                lambda a: ("Demora en activación inmediata del protocolo de Código Rojo Obstétrico", "plan_terapeutico_msp") if ("codigo rojo" not in a and "código rojo" not in a) else None,
            ),
            (
                _match_case("aborto", ["aborto incompleto", "aborto espontáneo", "ameu"]),
                [("ameu", 2.0), ("misoprostol", 1.5), ("anti-d", 1.5), ("inmunoglobulina", 1.5), ("aborto incompleto", 1.0)],
                lambda a: ("Omisión de profilaxis con Inmunoglobulina Anti-D en paciente Rh negativo", "plan_terapeutico_msp") if ("anti-d" not in a and "inmunoglobulina" not in a and "negativo" in p_lower) else None,
            ),
            (
                _match_case("sepsis_neonatal", ["sepsis neonatal", "sepsis bacteriana"]),
                [("ampicilina", 2.0), ("gentamicina", 2.0), ("hemocultivo", 1.5), ("sepsis", 1.0)],
                lambda a: ("Omisión del esquema antimicrobiano sinérgico empírico (Ampicilina + Gentamicina)", "plan_terapeutico_msp") if ("ampicilina" not in a and "gentamicina" not in a) else None,
            ),
            (
                _match_case("ehirn", ["encefalopatía hipóxico", "ehirn", "asfixia perinatal", "sarnat"]),
                [("hipotermia", 3.0), ("33.5", 1.0), ("72 horas", 1.0), ("6 horas", 1.0), ("sarnat", 1.0), ("fenobarbital", 1.0)],
                lambda a: ("Omisión de indicación oportuna de Hipotermia Terapéutica dentro de la ventana de 6 horas", "plan_terapeutico_msp") if "hipotermia" not in a else None,
            ),
            (
                _match_case("nac", ["neumonía adquirida", "neumonia adquirida", "neumonía"]),
                [("ampicilina", 2.0), ("amoxicilina", 1.5), ("ceftriaxona", 1.5), ("curb", 1.5), ("oxigeno", 1.0), ("oxígeno", 1.0), ("neumon", 1.0)],
                lambda a: ("Omisión de antibioticoterapia empírica normada para NAC según GPC Ecuador", "plan_terapeutico_msp") if not any(k in a for k in ("ampicilina", "amoxicilina", "ceftriaxona", "penicilina")) else None,
            ),
            (
                _match_case("tb", ["tuberculosis", "baciloscop", "sintomático respiratorio"]),
                [("2hrze", 2.0), ("hrze", 2.0), ("rhze", 2.0), ("4hr", 1.5), ("baciloscop", 1.0), ("genexpert", 1.0), ("isoniazida", 1.0)],
                lambda a: ("Omisión de prescripción normada de Fase Inicial en Dosis Fija Combinada (2HRZE/4HR)", "plan_terapeutico_msp") if not any(k in a for k in ("hrze", "rhze", "isoniazida")) else None,
            ),
            (
                _match_case("vih", ["vih", "tarv", "antirretroviral"]),
                [("tld", 2.5), ("tenofovir", 1.5), ("dolutegravir", 1.5), ("lamivudina", 1.0), ("cotrimoxazol", 1.5)],
                lambda a: ("Omisión de inicio normado de esquema TARV de primera línea (TLD)", "plan_terapeutico_msp") if not any(k in a for k in ("tld", "tenofovir", "dolutegravir", "cotrimoxazol")) else None,
            ),
            (
                _match_case("hta", ["hipertensión arterial", "hipertension arterial"]),
                [("ieca", 1.5), ("ara-ii", 1.5), ("ara ii", 1.5), ("enalapril", 1.5), ("losartan", 1.5), ("losartán", 1.5), ("amlodipino", 1.5), ("calcioantagonista", 1.5), ("tiazida", 1.0), ("140/90", 1.5)],
                lambda a: ("Omisión de terapia antihipertensiva combinada de primera línea y meta < 140/90 mmHg según GPC HTA", "plan_terapeutico_msp") if not any(k in a for k in ("ieca", "ara", "enalapril", "losartan", "losartán", "amlodipino", "calcioantagonista", "tiazida")) else None,
            ),
            (
                _match_case("erc", ["enfermedad renal crónica", "enfermedad renal cronica", "tfge"]),
                [("g3b", 2.0), ("a2", 1.5), ("ieca", 1.5), ("ara", 1.5), ("nefrolog", 1.5), ("albuminuria", 1.0), ("130/80", 1.0)],
                lambda a: ("Omisión de estadificación KDIGO (TFGe/albuminuria) y nefroprotección con IECA/ARA-II", "plan_terapeutico_msp") if not any(k in a for k in ("ieca", "ara", "g3b", "nefrolog")) else None,
            ),
            (
                _match_case("anemia", ["anemia en el embarazo", "anemia ferropénica", "anemia ferropenica"]),
                [("hierro", 2.0), ("sulfato ferroso", 2.0), ("ferritina", 1.5), ("acido folico", 1.0), ("ácido fólico", 1.0), ("hemoglobina", 1.0)],
                lambda a: ("Omisión de reposición con hierro elemental oral normado en embarazo", "plan_terapeutico_msp") if not any(k in a for k in ("hierro", "ferroso", "ferritina")) else None,
            ),
            (
                _match_case("rpm", ["ruptura prematura de membranas"]),
                [("betametasona", 2.0), ("corticoide", 1.5), ("ampicilina", 1.5), ("eritromicina", 1.5), ("corioamnionitis", 1.5)],
                lambda a: ("Omisión de maduración pulmonar fetal y profilaxis antibiótica de latencia en RPM pretérmino", "plan_terapeutico_msp") if not any(k in a for k in ("betametasona", "corticoide", "ampicilina", "eritromicina")) else None,
            ),
            (
                _match_case("depresion", ["episodio depresivo", "depresión", "riesgo suicida"]),
                [("isrs", 2.0), ("fluoxetina", 2.0), ("sertralina", 2.0), ("psicoterapia", 1.5), ("suicida", 1.5), ("phq", 1.0)],
                lambda a: ("Omisión de tamizaje de riesgo suicida y selección de ISRS de primera línea según GPC Depresión", "plan_terapeutico_msp") if not any(k in a for k in ("isrs", "fluoxetina", "sertralina", "suicid")) else None,
            ),
            (
                _match_case("artritis", ["artritis reumatoide", "fame", "metotrexato"]),
                [("metotrexato", 2.5), ("fame", 1.5), ("acido folico", 1.0), ("ácido fólico", 1.0), ("anti-ccp", 1.5), ("factor reumatoide", 1.0)],
                lambda a: ("Omisión de inicio precoz de FAME de primera línea (Metotrexato + ácido fólico)", "plan_terapeutico_msp") if not any(k in a for k in ("metotrexato", "fame")) else None,
            ),
            (
                _match_case("dolor_lumbar", ["dolor lumbar", "lumbalgia", "banderas rojas"]),
                [("banderas rojas", 2.0), ("cola de caballo", 2.0), ("cauda equina", 2.0), ("resonancia", 1.5), ("aine", 1.0), ("paracetamol", 1.0)],
                lambda a: ("Omisión de evaluación de signos de alarma (banderas rojas / síndrome de cola de caballo)", "diagnostico_final") if not any(k in a for k in ("bandera", "cola de caballo", "cauda", "alarma")) else None,
            ),
            (
                _match_case("rn_distres", ["dificultad para respirar", "distrés respiratorio", "surfactante", "cpap"]),
                [("cpap", 2.5), ("surfactante", 2.5), ("silverman", 1.5), ("oxigenoterapia", 1.0), ("membrana hialina", 1.0)],
                lambda a: ("Omisión de soporte con CPAP nasal precoz y valoración de surfactante exógeno", "plan_terapeutico_msp") if not any(k in a for k in ("cpap", "surfactante")) else None,
            ),
            (
                _match_case("dm2", ["diabetes mellitus tipo 2", "metformina", "hba1c"]),
                [("metformina", 2.5), ("hba1c", 1.5), ("estilo de vida", 1.0), ("fondo de ojo", 1.0), ("microalbuminuria", 1.0), ("estatina", 1.0)],
                lambda a: ("Omisión de inicio de Metformina de primera línea y metas de HbA1c según GPC DM2", "plan_terapeutico_msp") if "metformina" not in a else None,
            ),
            (
                _match_case("ivu_embarazo", ["vías urinarias", "vias urinarias", "cistitis", "bacteriuria"]),
                [("nitrofurantoina", 2.0), ("nitrofurantoína", 2.0), ("fosfomicina", 2.0), ("cefalexina", 1.5), ("urocultivo", 2.0)],
                lambda a: ("Omisión de antibioticoterapia segura en gestación (Nitrofurantoína/Fosfomicina) y urocultivo de control", "plan_terapeutico_msp") if not any(k in a for k in ("nitrofuranto", "fosfomicina", "cefalexina", "urocultivo")) else None,
            ),
        ]

        matched_any_rubric = False
        for is_match, kw_list, omission_check in rubrics:
            if not is_match:
                continue
            matched_any_rubric = True
            matched_pts = 0.0
            for kw, pts in kw_list:
                if kw in ans:
                    matched_pts += pts
            score += min(6.0, matched_pts)
            om = omission_check(ans)
            if om:
                omisiones.append(om[0])
                competencias.append(om[1])

        if not matched_any_rubric:
            if len(ans) >= 40:
                score = 6.0
            else:
                omisiones.append("Argumentación clínica insuficiente frente a los criterios de la GPC Ecuador")
                competencias.append("diagnostico_final")

        final_score = min(10.0, max(0.0, round(score, 1)))
        return {
            "score": final_score,
            "omisiones": omisiones,
            "competencias": competencias or ["plan_terapeutico_msp"]
        }
