import type {
  AnatomicalStructureInfo,
  PathologyPresetInfo,
} from '../types/anatomy';

export const LUNGS_LAYER_LABELS: Record<string, string> = {
  right_lung: 'Pulmón Derecho',
  left_lung: 'Pulmón Izquierdo',
  airways: 'Vía Aérea',
  vessels: 'Vasos Hiliares',
  mechanics: 'Diafragma',
  pleura: 'Pleura',
};

export const LUNGS_STRUCTURES_ATLAS: AnatomicalStructureInfo[] = [
  {
    id: 'Lung_Larynx',
    name: 'Laringe y Cartílago Tiroides',
    latinName: 'Larynx et cartilago thyroidea',
    layer: 'airways',
    summary:
      'Estructura cartilaginosa superior que protege el árbol traqueobronquial de la aspiración y aloja las cuerdas vocales.',
    hemodynamics: 'Regula la resistencia al flujo aéreo superior y genera presión espiratoria fisiológica.',
    bloodSupply: 'Arterias laríngeas superior e inferior; nervio laríngeo recurrente.',
    clinicalCorrelation:
      'Su edema produce estridor inspiratorio agudo; referencia anatómica para cricotiroidotomía.',
    suggestedQuestions: [
      '¿Qué diferencia semiológica existe entre estridor laríngeo y sibilancias bronquiales?',
      '¿Qué estructura anatómica se incide en una cricotiroidotomía de emergencia?',
    ],
  },
  {
    id: 'Lung_Trachea',
    name: 'Tráquea',
    latinName: 'Trachea',
    layer: 'airways',
    summary:
      'Conducto fibromuscular de 10-12 cm con 16-20 anillos cartilaginosos en C que mantienen permeable la vía aérea central.',
    hemodynamics: 'Conduce el flujo de aire humidificado hacia ambos bronquios principales.',
    bloodSupply: 'Ramas traqueales de la tiroidea inferior y arterias bronquiales.',
    clinicalCorrelation:
      'La desviación traqueal contralateral es signo crítico de neumotórax a tensión o derrame masivo.',
    radiology: {
      projection: 'Rx Tórax PA',
      region: 'Línea media mediastínica superior',
      silhouetteSign: 'Columna radiolúcida central sobre apófisis espinosas',
      typicalFinding: 'Desviada hacia el lado opuesto en neumotórax a tensión; hacia el mismo lado en atelectasia.',
    },
    suggestedQuestions: [
      '¿Hacia qué lado se desvía la tráquea en un neumotórax a tensión frente a una atelectasia masiva?',
      '¿Por qué los anillos traqueales tienen forma de C incompleta en su cara posterior?',
    ],
  },
  {
    id: 'Lung_Carina',
    name: 'Carina Traqueal',
    latinName: 'Carina tracheae',
    layer: 'airways',
    summary:
      'Bifurcación cartilaginosa a nivel T4-T5 (ángulo esternal de Louis) donde nacen los bronquios principales derecho e izquierdo.',
    hemodynamics: 'Zona de máxima sensibilidad del reflejo tusígeno (inervación vagal).',
    bloodSupply: 'Ramas bronquiales de la aorta torácica.',
    clinicalCorrelation:
      'Referencia radiológica en UCI: el extremo del tubo endotraqueal debe quedar 3-5 cm sobre la carina.',
    radiology: {
      projection: 'Rx Tórax PA',
      region: 'Nivel vertebral T4-T5 (ángulo subcarinal normal < 75°)',
      silhouetteSign: 'Ensanchamiento del ángulo carinal sugiere crecimiento de aurícula izquierda o adenopatías',
      typicalFinding: 'Marca límite de seguridad para intubación endotraqueal.',
    },
    suggestedQuestions: [
      '¿A qué distancia sobre la carina debe posicionarse la punta de un tubo endotraqueal?',
      '¿Qué patologías ensanchan el ángulo subcarinal en la radiografía de tórax?',
    ],
  },
  {
    id: 'Lung_Bronchus_Right',
    name: 'Bronquio Principal y Árbol Derecho',
    latinName: 'Bronchus principalis dexter',
    layer: 'airways',
    summary:
      'Más corto (2.5 cm), ancho y vertical (~25°) que el izquierdo; origina los bronquios lobares superior, medio e inferior.',
    hemodynamics: 'Menor resistencia de entrada y distribución hacia 10 segmentos broncopulmonares.',
    bloodSupply: 'Arteria bronquial derecha.',
    clinicalCorrelation:
      'Sitio más frecuente de broncoaspiración de cuerpos extraños e intubación selectiva accidental.',
    suggestedQuestions: [
      '¿Por qué los cuerpos extraños aspirados se alojan con mayor frecuencia en el bronquio principal derecho?',
      '¿Qué ocurre en el pulmón izquierdo si el tubo endotraqueal avanza al bronquio derecho?',
    ],
  },
  {
    id: 'Lung_Bronchus_Left',
    name: 'Bronquio Principal y Árbol Izquierdo',
    latinName: 'Bronchus principalis sinister',
    layer: 'airways',
    summary:
      'Más largo (~5 cm), estrecho y horizontal (~45°), discurre bajo el cayado aórtico hacia los lóbulos superior (y língula) e inferior.',
    hemodynamics: 'Músculo liso bronquial reactivo que regula el calibre de la vía aérea.',
    bloodSupply: 'Dos arterias bronquiales izquierdas directas de la aorta descendente.',
    clinicalCorrelation:
      'La broncoconstricción e inflamación mucosa en EPOC/asma generan sibilancias espiratorias y atrapamiento aéreo.',
    suggestedQuestions: [
      '¿Cómo explica la obstrucción bronquial la prolongación del tiempo espiratorio en EPOC?',
      '¿Qué diferencias anatómicas separan al bronquio izquierdo del derecho?',
    ],
  },
  {
    id: 'Lung_RUL',
    name: 'Lóbulo Superior Derecho (LSD)',
    latinName: 'Lobus superior pulmonis dextri',
    layer: 'right_lung',
    summary:
      'Abarca el ápice y tercio superior del pulmón derecho por encima de la fisura horizontal (segmentos apical, posterior y anterior).',
    hemodynamics: 'Zona I-II de West: mayor relación V/Q (> 1.0) y mayor presión parcial alveolar de O2.',
    bloodSupply: 'Ramas superiores de la arteria pulmonar derecha y arteria bronquial derecha.',
    clinicalCorrelation:
      'Localización clásica de reactivación de Tuberculosis Pulmonar post-primaria (GPC Tuberculosis Ecuador).',
    auscultationZone: 'Región infraclavicular y supraescapular derecha',
    radiology: {
      projection: 'Rx Tórax PA y Lateral',
      region: 'Campo pulmonar superior derecho (sobre fisura menor)',
      silhouetteSign: 'Borra el borde mediastínico paratraqueal derecho si hay consolidación medial',
      typicalFinding: 'Infiltrados cavitados apicales en Tuberculosis post-primaria (GPC TB Ecuador).',
    },
    suggestedQuestions: [
      '¿Por qué la tuberculosis post-primaria afecta preferentemente al lóbulo superior derecho?',
      '¿Qué fisura anatómica separa el lóbulo superior derecho del lóbulo medio?',
    ],
  },
  {
    id: 'Lung_RML',
    name: 'Lóbulo Medio Derecho (LMD)',
    latinName: 'Lobus medius pulmonis dextri',
    layer: 'right_lung',
    summary:
      'Entre la fisura horizontal (arriba) y oblicua (atrás); posee segmentos lateral y medial adyacentes a la aurícula derecha.',
    hemodynamics: 'Ventilación anteromedial susceptible a colapso por adenopatías hiliares.',
    bloodSupply: 'Rama lobar media de la arteria pulmonar derecha.',
    clinicalCorrelation:
      'Su consolidación en NAC borra el borde cardíaco derecho en la Rx PA (Signo de la Silueta positivo).',
    auscultationZone: 'Región mamaria anterior derecha (4.º-6.º espacio intercostal)',
    radiology: {
      projection: 'Rx Tórax PA y Lateral',
      region: 'Campo inferior anteromedial derecho',
      silhouetteSign: 'Signo de la silueta positivo: borra el contorno de la aurícula derecha',
      typicalFinding: 'Consolidación triangular en cuña proyectada sobre el corazón en proyección lateral.',
    },
    suggestedQuestions: [
      '¿Por qué una neumonía del lóbulo medio derecho borra el borde cardíaco derecho en la Rx PA?',
      '¿En qué cara del tórax se ausculta principalmente el lóbulo medio derecho?',
    ],
  },
  {
    id: 'Lung_RLL',
    name: 'Lóbulo Inferior Derecho (LID)',
    latinName: 'Lobus inferior pulmonis dextri',
    layer: 'right_lung',
    summary:
      'Lóbulo más voluminoso del pulmón derecho, por debajo de la fisura oblicua y apoyado sobre el hemidiafragma derecho.',
    hemodynamics: 'Zona III de West: máxima perfusión sanguínea y excursión ventilatoria en bipedestación.',
    bloodSupply: 'Arteria interlobar derecha y vena pulmonar inferior derecha.',
    clinicalCorrelation:
      'Asiento más común de neumonía por aspiración y NAC lobar basal (GPC NAC Ecuador).',
    auscultationZone: 'Base posterior derecha (región infraescapular)',
    radiology: {
      projection: 'Rx Tórax PA y Lateral',
      region: 'Base pulmonar posterior derecha',
      silhouetteSign: 'Borra el contorno del hemidiafragma derecho, preservando el borde cardíaco',
      typicalFinding: 'Consolidación basal con broncograma aéreo en NAC (GPC NAC Ecuador).',
    },
    suggestedQuestions: [
      '¿Cómo diferenciar en una Rx PA una neumonía del lóbulo medio frente a una del lóbulo inferior derecho?',
      '¿Por qué las neumonías por aspiración suelen localizarse en el lóbulo inferior derecho?',
    ],
  },
  {
    id: 'Lung_LUL',
    name: 'Lóbulo Superior Izquierdo y Língula (LSI)',
    latinName: 'Lobus superior pulmonis sinistri',
    layer: 'left_lung',
    summary:
      'Comprende el ápice izquierdo y la língula anteroinferior (equivalente al lóbulo medio derecho), contorneando la escotadura cardíaca.',
    hemodynamics: 'Alta relación V/Q apical; língula en contacto directo con el ventrículo izquierdo.',
    bloodSupply: 'Ramas superiores de la arteria pulmonar izquierda.',
    clinicalCorrelation:
      'Afectado en TB apicoposterior; la neumonía lingular borra el borde cardíaco izquierdo en Rx.',
    auscultationZone: 'Región infraclavicular izquierda y línea axilar anterior izquierda',
    radiology: {
      projection: 'Rx Tórax PA y Lateral',
      region: 'Campo superior y región paracardíaca anterior izquierda',
      silhouetteSign: 'Consolidación lingular borra el borde izquierdo del corazón (ventrículo izquierdo)',
      typicalFinding: 'Infiltrado apical en TB o consolidación paracardíaca izquierda en NAC.',
    },
    suggestedQuestions: [
      '¿Qué estructura del pulmón izquierdo es homóloga al lóbulo medio derecho?',
      '¿Qué borde radiológico borra una consolidación de la língula?',
    ],
  },
  {
    id: 'Lung_LLL',
    name: 'Lóbulo Inferior Izquierdo (LII)',
    latinName: 'Lobus inferior pulmonis sinistri',
    layer: 'left_lung',
    summary:
      'Situado detrás y debajo de la fisura oblicua izquierda, en posición retrocardíaca sobre el hemidiafragma izquierdo.',
    hemodynamics: 'Alta perfusión basal (Zona III de West); ventilación predominantemente posterior.',
    bloodSupply: 'Arteria pulmonar inferior izquierda y vena pulmonar inferior izquierda.',
    clinicalCorrelation:
      'Las consolidaciones retrocardíacas pueden pasar ocultas tras la silueta cardíaca en la Rx PA.',
    auscultationZone: 'Base posterior izquierda (región infraescapular)',
    radiology: {
      projection: 'Rx Tórax PA y Lateral',
      region: 'Región retrocardíaca y base posterior izquierda',
      silhouetteSign: 'Borra el hemidiafragma izquierdo pero respeta el borde cardíaco izquierdo',
      typicalFinding: 'Signo de la columna positivo en Rx lateral por densidad retrocardíaca.',
    },
    suggestedQuestions: [
      '¿Por qué la radiografía lateral es clave para detectar neumonías del lóbulo inferior izquierdo?',
      '¿Qué es el signo de la columna en la radiografía lateral de tórax?',
    ],
  },
  {
    id: 'Lung_PulmonaryVessels',
    name: 'Hilio y Vasos Pulmonares',
    latinName: 'Hilum pulmonis et vasa pulmonalia',
    layer: 'vessels',
    summary:
      'Pedículo vascular de la circulación menor: arterias pulmonares (sangre venosa) y venas pulmonares (sangre oxigenada hacia AI).',
    hemodynamics: 'Circuito de baja presión (PAM 12-16 mmHg) acoplado directamente al ventrículo derecho.',
    bloodSupply: 'Vasa vasorum desde ramas bronquiales.',
    clinicalCorrelation:
      'Puente hemodinámico cardiopulmonar: su obstrucción en TEP genera hipertensión pulmonar aguda y cor pulmonale.',
    radiology: {
      projection: 'Rx Tórax PA',
      region: 'Regiones parahiliares (hilio izquierdo 1-2 cm más alto que el derecho)',
      silhouetteSign: 'Prominencia hiliar bilateral orienta a hipertensión pulmonar o adenopatías',
      typicalFinding: 'Amputación vascular hiliar (signo de Westermark) en tromboembolia pulmonar.',
    },
    suggestedQuestions: [
      '¿Cómo se conecta el fallo de los vasos pulmonares con el ventrículo derecho del corazón?',
      '¿Por qué el hilio pulmonar izquierdo suele observarse más alto que el derecho en la radiografía?',
    ],
  },
  {
    id: 'Lung_Diaphragm',
    name: 'Diafragma Torácico',
    latinName: 'Diaphragma',
    layer: 'mechanics',
    summary:
      'Músculo inspiratorio principal en doble cúpula (derecha más elevada por el hígado) con centro tendinoso.',
    hemodynamics: 'Aporta 70-80% del volumen corriente al descender y generar presión intratorácica negativa.',
    bloodSupply: 'Arterias frénicas; inervación motora por nervios frénicos (C3-C5).',
    clinicalCorrelation:
      'En EPOC se aplana por hiperinsuflación perdiendo ventaja mecánica; lesiones sobre C3-C5 causan paro respiratorio.',
    radiology: {
      projection: 'Rx Tórax PA y Lateral',
      region: 'Límite toracoabdominal basal',
      silhouetteSign: 'Hemidiafragma derecho normalmente 1-2 cm superior al izquierdo',
      typicalFinding: 'Aplanamiento bilateral y ángulos costofrénicos obtusos en EPOC grave.',
    },
    suggestedQuestions: [
      '¿Qué raíces nerviosas cervicales inervan el diafragma y cuál es su importancia en trauma raquimedular?',
      '¿Por qué el hemidiafragma derecho es más elevado que el izquierdo en condiciones normales?',
    ],
  },
  {
    id: 'Lung_Pleura_Right',
    name: 'Pleura y Espacio Pleural Derecho',
    latinName: 'Pleura dextra et cavitas pleuralis',
    layer: 'pleura',
    summary:
      'Doble membrana serosa (visceral y parietal) que mantiene presión negativa (-5 cmH2O) acoplando el pulmón a la caja torácica.',
    hemodynamics: 'La presión negativa intrapleural evita el colapso elástico del parénquima pulmonar.',
    bloodSupply: 'Arterias intercostales (parietal, sensible al dolor) y bronquiales (visceral).',
    clinicalCorrelation:
      'En el neumotórax la entrada de aire iguala la presión a 0 cmH2O causando colapso pulmonar y abolición del murmullo vesicular.',
    radiology: {
      projection: 'Rx Tórax PA en inspiración',
      region: 'Periferia torácica y receso costofrénico derecho',
      silhouetteSign: 'Línea pleural visceral visible sin trama vascular periférica en neumotórax',
      typicalFinding: 'Hiperclaridad periférica sin vasos pulmonares o borramiento costofrénico en derrame.',
    },
    suggestedQuestions: [
      '¿Por qué la pleura parietal produce dolor torácico punzante (pleurítico) y la visceral no?',
      '¿Qué hallazgos semiológicos confirman un neumotórax derecho frente a un derrame pleural?',
    ],
  },
  {
    id: 'Lung_Pleura_Left',
    name: 'Pleura y Espacio Pleural Izquierdo',
    latinName: 'Pleura sinistra et cavitas pleuralis',
    layer: 'pleura',
    summary:
      'Saco seroso izquierdo cuyo seno costofrénico posterior es el punto más declive donde se acumulan derrames pleurales.',
    hemodynamics: 'Equilibrio de Starling y drenaje linfático parietal mantienen apenas 10-15 mL de líquido lubricante.',
    bloodSupply: 'Arterias intercostales y mamaria interna.',
    clinicalCorrelation:
      'El derrame pleural izquierdo produce matidez a la percusión, abolición de vibraciones vocales y curva de Damoiseau en Rx.',
    radiology: {
      projection: 'Rx Tórax PA y Lateral',
      region: 'Periferia y seno costofrénico izquierdo',
      silhouetteSign: 'Borramiento del ángulo costofrénico (requiere ~200 mL en PA, ~50 mL en lateral)',
      typicalFinding: 'Opacidad homogénea basal de concavidad superior (menisco de Damoiseau).',
    },
    suggestedQuestions: [
      '¿Cuántos mililitros de derrame pleural se necesitan para borrar el ángulo costofrénico en Rx PA frente a lateral?',
      '¿Cómo diferenciar trasudado de exudado pleural mediante los criterios de Light?',
    ],
  },
];

export const LUNGS_STRUCTURE_MAP: Record<string, AnatomicalStructureInfo> =
  Object.fromEntries(LUNGS_STRUCTURES_ATLAS.map((item) => [item.id, item]));

export const LUNGS_PATHOLOGY_PRESETS: PathologyPresetInfo[] = [
  {
    id: 'normal',
    label: 'Ventilación Normal',
    shortLabel: 'Normal',
    defaultRate: 16,
    clinicalSummary: 'Ventilación bilateral simétrica, murmullo vesicular conservado y SpO2 98%.',
    affectedStructures: [],
    ventilatoryPattern: 'normal',
    spo2: 98,
    auscultationSound: 'vesicular',
  },
  {
    id: 'nac_lobar',
    label: 'NAC Lobar (GPC Ecuador)',
    shortLabel: 'NAC Lobar',
    defaultRate: 26,
    clinicalSummary:
      'Consolidación alveolar en lóbulo inferior y medio derecho con crepitantes finos, taquipnea y fiebre.',
    affectedStructures: ['Lung_RLL', 'Lung_RML'],
    ventilatoryPattern: 'restrictive',
    spo2: 91,
    auscultationSound: 'crackles',
  },
  {
    id: 'tb_apical',
    label: 'Tuberculosis Apical (GPC TB)',
    shortLabel: 'TB Apical',
    defaultRate: 22,
    clinicalSummary:
      'Lesión cavitada post-primaria en lóbulo superior derecho (alta tensión de O2) con tos crónica.',
    affectedStructures: ['Lung_RUL'],
    ventilatoryPattern: 'restrictive',
    spo2: 94,
    auscultationSound: 'crackles',
  },
  {
    id: 'epoc_obstructivo',
    label: 'EPOC Obstructivo',
    shortLabel: 'EPOC',
    defaultRate: 24,
    clinicalSummary:
      'Obstrucción bronquial con espiración prolongada, sibilancias, hiperinsuflación y aplanamiento diafragmático.',
    affectedStructures: ['Lung_Bronchus_Right', 'Lung_Bronchus_Left', 'Lung_Diaphragm'],
    ventilatoryPattern: 'obstructive',
    spo2: 89,
    auscultationSound: 'wheeze',
  },
  {
    id: 'neumotorax_der',
    label: 'Neumotórax Derecho',
    shortLabel: 'Neumotórax',
    defaultRate: 30,
    clinicalSummary:
      'Entrada de aire al espacio pleural derecho con colapso del pulmón derecho y abolición del murmullo vesicular.',
    affectedStructures: ['Lung_Pleura_Right', 'Lung_RUL', 'Lung_RML', 'Lung_RLL'],
    ventilatoryPattern: 'collapse',
    spo2: 86,
    auscultationSound: 'diminished',
  },
];

export const LUNGS_MESH_TO_LAYER: Record<string, string> = {
  Lung_RUL: 'right_lung',
  Lung_RML: 'right_lung',
  Lung_RLL: 'right_lung',
  Lung_LUL: 'left_lung',
  Lung_LLL: 'left_lung',
  Lung_Larynx: 'airways',
  Lung_Trachea: 'airways',
  Lung_Carina: 'airways',
  Lung_Bronchus_Right: 'airways',
  Lung_Bronchus_Left: 'airways',
  Lung_PulmonaryVessels: 'vessels',
  Lung_Diaphragm: 'mechanics',
  Lung_Pleura_Right: 'pleura',
  Lung_Pleura_Left: 'pleura',
};

export const LUNGS_EXPLODE_VECTORS: Record<string, [number, number, number]> = {
  Lung_Larynx: [0.0, 0.96, 0.06],
  Lung_Trachea: [0.0, 0.56, -0.02],
  Lung_Carina: [0.0, 0.20, -0.06],
  Lung_Bronchus_Right: [-0.52, 0.10, -0.14],
  Lung_Bronchus_Left: [0.52, 0.10, -0.14],
  Lung_RUL: [-0.82, 0.52, 0.12],
  Lung_RML: [-0.98, -0.04, 0.42],
  Lung_RLL: [-0.84, -0.46, -0.16],
  Lung_LUL: [0.86, 0.44, 0.18],
  Lung_LLL: [0.86, -0.46, -0.16],
  Lung_PulmonaryVessels: [0.0, -0.06, 0.46],
  Lung_Diaphragm: [0.0, -0.94, 0.05],
  Lung_Pleura_Right: [-1.30, 0.06, 0.18],
  Lung_Pleura_Left: [1.30, 0.06, 0.18],
};
