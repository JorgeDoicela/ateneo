import type {
  AnatomicalStructureInfo,
  HeartLayerKey,
  PathologyPresetInfo,
} from '../types/anatomy';

export const ANATOMY_LAYER_LABELS: Record<HeartLayerKey, string> = {
  myocardium: 'Miocardio',
  chambers: 'Cavidades',
  vessels: 'Grandes Vasos',
  coronaries: 'Coronarias',
  valves: 'Válvulas',
  conduction: 'Conducción',
};

export const HEART_STRUCTURES_ATLAS: AnatomicalStructureInfo[] = [
  {
    id: 'Heart_LV',
    name: 'Ventrículo Izquierdo',
    latinName: 'Ventriculus sinister',
    layer: 'chambers',
    summary:
      'Cavidad de pared gruesa (10-15 mm) que forma el ápex cardíaco y bombea sangre oxigenada a la circulación sistémica.',
    hemodynamics: 'Presión sistólica 100-140 mmHg; fracción de eyección normal >= 55%.',
    bloodSupply: 'Arteria descendente anterior (cara anterior/ápex) y circunfleja (pared lateral).',
    clinicalCorrelation:
      'Presenta hipertrofia concéntrica en la hipertensión arterial crónica (GPC HTA Ecuador) y disfunción sistólica en el IAM anterior.',
    suggestedQuestions: [
      '¿Por qué la pared del ventrículo izquierdo es tres veces más gruesa que la del derecho?',
      '¿Qué cambios produce la hipertensión arterial crónica en el ventrículo izquierdo?',
    ],
  },
  {
    id: 'Heart_RV',
    name: 'Ventrículo Derecho',
    latinName: 'Ventriculus dexter',
    layer: 'chambers',
    summary:
      'Cavidad semilunar de pared delgada (3-5 mm) en la cara esternocostal que impulsa sangre venosa hacia la arteria pulmonar.',
    hemodynamics: 'Presión sistólica 15-30 mmHg; altamente dependiente de precarga.',
    bloodSupply: 'Ramas marginales agudas de la arteria coronaria derecha.',
    clinicalCorrelation:
      'En el infarto de ventrículo derecho (oclusión proximal de ACD) los nitratos están contraindicados por riesgo de colapso hemodinámico.',
    suggestedQuestions: [
      '¿Por qué los nitratos pueden empeorar un infarto del ventrículo derecho?',
      '¿Cómo responde el ventrículo derecho ante una tromboembolia pulmonar aguda?',
    ],
  },
  {
    id: 'Heart_LA',
    name: 'Aurícula Izquierda',
    latinName: 'Atrium sinistrum',
    layer: 'chambers',
    summary:
      'Cavidad posterior que recibe sangre oxigenada de las cuatro venas pulmonares y descarga al ventrículo izquierdo por la válvula mitral.',
    hemodynamics: 'Presión media 6-12 mmHg; su contracción aporta 20-30% del llenado ventricular.',
    bloodSupply: 'Ramas auriculares de la arteria circunfleja.',
    clinicalCorrelation:
      'La dilatación auricular favorece la fibrilación auricular y la formación de trombos en la orejuela izquierda.',
    suggestedQuestions: [
      '¿Por qué la fibrilación auricular predispone a embolia cerebral desde la aurícula izquierda?',
      '¿Qué importancia tiene la patada auricular en la insuficiencia cardíaca?',
    ],
  },
  {
    id: 'Heart_RA',
    name: 'Aurícula Derecha',
    latinName: 'Atrium dextrum',
    layer: 'chambers',
    summary:
      'Recibe el retorno venoso sistémico (venas cavas superior e inferior y seno coronario) y aloja al nodo sinoauricular.',
    hemodynamics: 'Presión venosa central (PVC) fisiológica de 2-8 mmHg.',
    bloodSupply: 'Rama del nodo sinusal y ramas auriculares de la arteria coronaria derecha.',
    clinicalCorrelation:
      'La ingurgitación yugular en el examen físico traduce aumento de la presión auricular derecha.',
    suggestedQuestions: [
      '¿Qué estructuras desembocan en la aurícula derecha?',
      '¿Cómo se refleja la presión de la aurícula derecha en el pulso venoso yugular?',
    ],
  },
  {
    id: 'Heart_Septum',
    name: 'Tabique Interventricular',
    latinName: 'Septum interventriculare',
    layer: 'chambers',
    summary:
      'Pared fibromuscular que separa ambos ventrículos (porción membranosa superior y muscular inferior) y aloja las ramas del haz de His.',
    hemodynamics: 'Aísla el circuito sistémico de alta presión del circuito pulmonar de baja presión.',
    bloodSupply: '2/3 anteriores por ramas septales de la ADA; 1/3 posterior por descendente posterior.',
    clinicalCorrelation:
      'La ruptura septal post-IAM genera un cortocircuito izquierda-derecha agudo con soplo holosistólico nuevo.',
    suggestedQuestions: [
      '¿Qué arterias irrigan el tabique interventricular?',
      '¿Cómo se presenta clínicamente una ruptura del tabique interventricular post-IAM?',
    ],
  },
  {
    id: 'Heart_Aorta',
    name: 'Arteria Aorta y Cayado Aórtico',
    latinName: 'Aorta ascendens et arcus aortae',
    layer: 'vessels',
    summary:
      'Gran arteria elástica que nace del ventrículo izquierdo, origina las arterias coronarias en los senos de Valsalva y los troncos supraaórticos.',
    hemodynamics: 'Su retroceso elástico diastólico (efecto Windkessel) mantiene la perfusión coronaria.',
    bloodSupply: 'Vasa vasorum adventiciales.',
    clinicalCorrelation:
      'La hipertensión arterial severa no controlada es el principal predisponente para disección aórtica aguda.',
    suggestedQuestions: [
      '¿En qué fase del ciclo cardíaco se perfunden principalmente las arterias coronarias desde la aorta?',
      '¿Qué signos clínicos diferencian una disección aórtica aguda de un IAM?',
    ],
  },
  {
    id: 'Heart_PulmonaryArtery',
    name: 'Tronco y Arteria Pulmonar',
    latinName: 'Truncus pulmonalis',
    layer: 'vessels',
    summary:
      'Emerge del ventrículo derecho y se bifurca en ramas derecha e izquierda transportando sangre venosa hacia el lecho capilar pulmonar.',
    hemodynamics: 'Presión media pulmonar normal 12-16 mmHg.',
    bloodSupply: 'Vasa vasorum desde ramas coronarias y bronquiales.',
    clinicalCorrelation:
      'Zona de impactación de émbolos en tromboembolia pulmonar masiva con sobrecarga aguda derecha.',
    suggestedQuestions: [
      '¿Por qué la arteria pulmonar transporta sangre desoxigenada a diferencia de las arterias sistémicas?',
      '¿Qué repercusión hemodinámica produce una hipertensión pulmonar severa?',
    ],
  },
  {
    id: 'Heart_VenaCavaSup',
    name: 'Vena Cava Superior',
    latinName: 'Vena cava superior',
    layer: 'vessels',
    summary:
      'Drena sangre venosa de cabeza, cuello, miembros superiores y pared torácica hacia el techo de la aurícula derecha.',
    hemodynamics: 'Sistema de baja presión influenciado por la presión intratorácica negativa.',
    bloodSupply: 'Vasa vasorum venosos.',
    clinicalCorrelation:
      'Referencia anatómica obligatoria para confirmar la punta de un catéter venoso central en la unión cavoatrial.',
    suggestedQuestions: [
      '¿Dónde debe ubicarse la punta de un catéter venoso central respecto a la vena cava superior?',
      '¿Qué signos caracteriza el síndrome de vena cava superior?',
    ],
  },
  {
    id: 'Heart_VenaCavaInf',
    name: 'Vena Cava Inferior',
    latinName: 'Vena cava inferior',
    layer: 'vessels',
    summary:
      'Retorna la sangre venosa del abdomen, pelvis y miembros inferiores hacia la cara posteroinferior de la aurícula derecha.',
    hemodynamics: 'Su diámetro y colapsabilidad inspiratoria estiman el estado de volemia.',
    bloodSupply: 'Vasa vasorum venosos.',
    clinicalCorrelation:
      'En gestantes avanzadas (preeclampsia/emergencia obstétrica), el decúbito supino comprime la VCI reduciendo el gasto cardíaco.',
    suggestedQuestions: [
      '¿Por qué se indica decúbito lateral izquierdo en gestantes con hipotensión o preeclampsia?',
      '¿Cómo se evalúa la volemia mediante el diámetro de la vena cava inferior?',
    ],
  },
  {
    id: 'Heart_Coronary_LAD',
    name: 'Arteria Descendente Anterior (ADA)',
    latinName: 'Ramus interventricularis anterior',
    layer: 'coronaries',
    summary:
      'Rama principal de la coronaria izquierda que desciende por el surco interventricular anterior emitiendo diagonales y septales.',
    hemodynamics: 'Irriga 45-55% del ventrículo izquierdo; flujo predominante en diástole.',
    bloodSupply: 'Origen en el tronco coronario izquierdo.',
    clinicalCorrelation:
      'Su oclusión proximal produce IAM anterior extenso con elevación del ST en V1-V4 y alto riesgo de choque cardiogénico.',
    suggestedQuestions: [
      '¿Qué derivaciones del ECG reflejan isquemia por oclusión de la arteria descendente anterior?',
      '¿Por qué la oclusión proximal de la ADA conlleva mayor mortalidad que otras ramas?',
    ],
  },
  {
    id: 'Heart_Coronary_LCx',
    name: 'Arteria Coronaria Circunfleja (ACx)',
    latinName: 'Ramus circumflexus',
    layer: 'coronaries',
    summary:
      'Rama izquierda que recorre el surco auriculoventricular izquierdo emitiendo obtusas marginales hacia la pared lateral del VI.',
    hemodynamics: 'Irriga la cara lateral del ventrículo izquierdo y la aurícula izquierda.',
    bloodSupply: 'Origen en el tronco coronario izquierdo.',
    clinicalCorrelation:
      'Su oclusión genera cambios electrocardiográficos en derivaciones laterales altas (I, aVL) y bajas (V5-V6).',
    suggestedQuestions: [
      '¿Qué territorio miocárdico irriga la arteria circunfleja?',
      '¿Qué derivaciones del ECG se alteran en un infarto lateral?',
    ],
  },
  {
    id: 'Heart_Coronary_RCA',
    name: 'Arteria Coronaria Derecha (ACD)',
    latinName: 'Arteria coronaria dextra',
    layer: 'coronaries',
    summary:
      'Recorre el surco auriculoventricular derecho y en el 85% de la población origina la arteria descendente posterior (dominancia derecha).',
    hemodynamics: 'Irriga ventrículo derecho, pared inferior del VI, nodo SA (60%) y nodo AV (85-90%).',
    bloodSupply: 'Seno de Valsalva derecho.',
    clinicalCorrelation:
      'Su oclusión ocasiona IAM inferior (II, III, aVF) frecuentemente asociado a bradicardia sinusal o bloqueo AV.',
    suggestedQuestions: [
      '¿Por qué un infarto inferior por oclusión de la ACD suele cursar con bloqueo AV?',
      '¿Qué significa dominancia coronaria derecha?',
    ],
  },
  {
    id: 'Heart_Valve_Mitral',
    name: 'Válvula Mitral (Bicúspide)',
    latinName: 'Valva atrioventricularis sinistra',
    layer: 'valves',
    summary:
      'Válvula auriculoventricular izquierda de dos valvas ancladas por cuerdas tendinosas a los músculos papilares anterolateral y posteromedial.',
    hemodynamics: 'Se cierra en sístole generando el componente M1 del primer ruido cardíaco (R1).',
    bloodSupply: 'Músculo papilar posteromedial irrigado por una única rama (vulnerable a isquemia).',
    clinicalCorrelation:
      'La insuficiencia mitral aguda post-IAM produce soplo holosistólico apical irradiado a axila y edema pulmonar súbito.',
    suggestedQuestions: [
      '¿En qué foco precordial se ausculta mejor la válvula mitral y hacia dónde irradia su soplo?',
      '¿Por qué el músculo papilar posteromedial es más susceptible a ruptura isquémica?',
    ],
  },
  {
    id: 'Heart_Valve_Aortic',
    name: 'Válvula Aórtica',
    latinName: 'Valva aortae',
    layer: 'valves',
    summary:
      'Válvula semilunar de tres valvas situada entre el tracto de salida del ventrículo izquierdo y la aorta ascendente.',
    hemodynamics: 'Su cierre al inicio de la diástole genera el componente A2 del segundo ruido cardíaco (R2).',
    bloodSupply: 'Valvas avasculares nutridas por difusión.',
    clinicalCorrelation:
      'La estenosis aórtica severa produce soplo sistólico eyectivo irradiado a carótidas y la tríada angina-síncope-disnea.',
    suggestedQuestions: [
      '¿Cuál es la tríada clínica clásica de la estenosis aórtica severa?',
      '¿Por qué el soplo de estenosis aórtica se irradia a las arterias carótidas?',
    ],
  },
  {
    id: 'Heart_Valve_Tricuspid',
    name: 'Válvula Tricúspide',
    latinName: 'Valva atrioventricularis dextra',
    layer: 'valves',
    summary:
      'Válvula auriculoventricular derecha formada por tres valvas (anterior, posterior y septal).',
    hemodynamics: 'Evita el reflujo sistólico desde el ventrículo derecho hacia la aurícula derecha.',
    bloodSupply: 'Aparato subvalvular irrigado por la coronaria derecha.',
    clinicalCorrelation:
      'Su soplo de insuficiencia aumenta con la inspiración profunda (signo de Rivero-Carvallo).',
    suggestedQuestions: [
      '¿Qué es el signo de Rivero-Carvallo y por qué ocurre en la insuficiencia tricuspídea?',
      '¿Qué causas frecuentes producen insuficiencia tricuspídea funcional?',
    ],
  },
  {
    id: 'Heart_Valve_Pulmonary',
    name: 'Válvula Pulmonar',
    latinName: 'Valva trunci pulmonalis',
    layer: 'valves',
    summary:
      'Válvula semilunar ubicada entre el infundíbulo ventricular derecho y el tronco de la arteria pulmonar.',
    hemodynamics: 'Su cierre produce el componente P2 de R2, con desdoblamiento fisiológico inspiratorio.',
    bloodSupply: 'Avascular por difusión.',
    clinicalCorrelation:
      'Se ausculta en el segundo espacio intercostal izquierdo paraesternal.',
    suggestedQuestions: [
      '¿Por qué ocurre el desdoblamiento fisiológico del segundo ruido durante la inspiración?',
      '¿Dónde se ubica el foco auscultatorio pulmonar?',
    ],
  },
  {
    id: 'Heart_Conduction_System',
    name: 'Sistema de Conducción Eléctrica',
    latinName: 'Systema conducens cordis',
    layer: 'conduction',
    summary:
      'Integra el Nodo Sinoauricular (60-100 lpm), tractos internodales, Nodo AV (retraso PR), Haz de His y fibras de Purkinje.',
    hemodynamics: 'Sincroniza la contracción auricular previa a la eyección ventricular.',
    bloodSupply: 'Predominantemente ramas de la arteria coronaria derecha.',
    clinicalCorrelation:
      'Correlaciona directamente con el ECG: onda P (aurículas), PR (nodo AV), QRS (His-Purkinje y ventrículos).',
    suggestedQuestions: [
      '¿Qué función fisiológica cumple el retraso de conducción en el nodo auriculoventricular?',
      '¿Cómo se correlaciona cada parte del sistema de conducción con las ondas del ECG?',
    ],
  },
];

export const HEART_STRUCTURE_MAP: Record<string, AnatomicalStructureInfo> =
  Object.fromEntries(HEART_STRUCTURES_ATLAS.map((item) => [item.id, item]));

export const PATHOLOGY_PRESETS: PathologyPresetInfo[] = [
  {
    id: 'normal',
    label: 'Fisiológico Normal',
    shortLabel: 'Normal',
    defaultRate: 72,
    clinicalSummary: 'Ritmo sinusal regular con perfusión coronaria íntegra y válvulas competentes.',
    affectedStructures: [],
    stElevation: false,
  },
  {
    id: 'iam_anterior',
    label: 'IAM Anterior (ADA)',
    shortLabel: 'IAM Anterior',
    defaultRate: 108,
    clinicalSummary:
      'Oclusión proximal de la arteria descendente anterior con isquemia miocárdica anterior y supradesnivel del ST.',
    affectedStructures: ['Heart_Coronary_LAD', 'Heart_LV'],
    stElevation: true,
  },
  {
    id: 'hvi',
    label: 'Cardiopatía Hipertensiva (HVI)',
    shortLabel: 'HVI (HTA)',
    defaultRate: 84,
    clinicalSummary:
      'Sobrecarga crónica de presión sistémica con hipertrofia concéntrica del ventrículo izquierdo.',
    affectedStructures: ['Heart_LV', 'Heart_Aorta'],
    stElevation: false,
  },
  {
    id: 'valvulopatia_aortica',
    label: 'Estenosis Valvular Aórtica',
    shortLabel: 'Estenosis Ao',
    defaultRate: 88,
    clinicalSummary:
      'Calcificación y rigidez de la válvula aórtica con aumento del gradiente transvalvular sistólico.',
    affectedStructures: ['Heart_Valve_Aortic', 'Heart_LV'],
    stElevation: false,
  },
];

export const MESH_TO_LAYER: Record<string, HeartLayerKey> = {
  Heart_Myocardium: 'myocardium',
  Heart_LV: 'chambers',
  Heart_RV: 'chambers',
  Heart_LA: 'chambers',
  Heart_RA: 'chambers',
  Heart_Septum: 'chambers',
  Heart_Aorta: 'vessels',
  Heart_PulmonaryArtery: 'vessels',
  Heart_VenaCavaSup: 'vessels',
  Heart_VenaCavaInf: 'vessels',
  Heart_Coronary_LAD: 'coronaries',
  Heart_Coronary_LCx: 'coronaries',
  Heart_Coronary_RCA: 'coronaries',
  Heart_Valve_Mitral: 'valves',
  Heart_Valve_Aortic: 'valves',
  Heart_Valve_Tricuspid: 'valves',
  Heart_Valve_Pulmonary: 'valves',
  Heart_Conduction_System: 'conduction',
};

/**
 * Vectores anatómicos calibrados de despiece (Espacio Three.js Y-Up) para vista explosionada
 * sin colisiones ni solapamientos entre cavidades, vasos, coronarias, válvulas y conducción.
 */
export const EXPLODE_VECTORS: Record<string, [number, number, number]> = {
  // Grandes vasos (desplazamiento craneal / superior)
  Heart_Aorta: [0.12, 0.92, -0.10],
  Heart_PulmonaryArtery: [-0.22, 0.78, 0.34],
  Heart_VenaCavaSup: [-0.62, 0.76, -0.12],
  Heart_VenaCavaInf: [-0.58, -0.78, -0.22],

  // Aurículas (craneolateral)
  Heart_RA: [-0.88, 0.34, 0.08],
  Heart_LA: [0.76, 0.40, -0.44],

  // Cubierta miocárdica y cavidades ventriculares
  Heart_Myocardium: [0.0, -0.16, 1.08],
  Heart_RV: [-0.60, -0.46, 0.44],
  Heart_LV: [0.66, -0.48, 0.26],
  Heart_Septum: [0.0, -0.24, -0.04],

  // Árbol arterial coronario (despegado del epicardio para estudio vascular íntegro)
  Heart_Coronary_LAD: [0.34, -0.12, 1.38],
  Heart_Coronary_LCx: [1.16, 0.06, -0.18],
  Heart_Coronary_RCA: [-0.98, -0.18, 0.64],

  // Plano valvular central expuesto
  Heart_Valve_Aortic: [0.10, 0.26, 0.06],
  Heart_Valve_Pulmonary: [-0.16, 0.32, 0.24],
  Heart_Valve_Mitral: [0.34, 0.06, -0.18],
  Heart_Valve_Tricuspid: [-0.34, -0.04, 0.16],

  // Sistema de conducción eléctrica (eje bioeléctrico dorsal-central)
  Heart_Conduction_System: [0.0, 0.04, -0.56],
};
