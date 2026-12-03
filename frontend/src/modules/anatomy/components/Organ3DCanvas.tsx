import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree, type ThreeEvent } from '@react-three/fiber';
import { OrbitControls, Environment, ContactShadows, useGLTF, Html } from '@react-three/drei';
import * as THREE from 'three';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import { useNavigate } from 'react-router-dom';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { ORGAN_REGISTRY } from '../data/organRegistry';
import type { OrganId } from '../types/anatomy';
import WebGLCanvasBoundary from '../../spatial/components/WebGLCanvasBoundary';

interface MeshMeta {
  mesh: THREE.Mesh;
  baseMaterial: THREE.MeshStandardMaterial;
  baseEmissive: THREE.Color;
  baseEmissiveIntensity: number;
  baseColor: THREE.Color;
  basePosition: THREE.Vector3;
  baseScale: THREE.Vector3;
  localCentroid: THREE.Vector3;
  explodeDir: THREE.Vector3;
}

interface LabelAnchor {
  id: string;
  name: string;
  origin: THREE.Vector3;
  dir: THREE.Vector3;
}

interface OrganModelSceneProps {
  organId: OrganId;
}

const RIGHT_LUNG_LOBES = new Set(['Lung_RUL', 'Lung_RML', 'Lung_RLL']);
const ALL_LUNG_LOBES = new Set(['Lung_RUL', 'Lung_RML', 'Lung_RLL', 'Lung_LUL', 'Lung_LLL']);

const OrganModelScene: React.FC<OrganModelSceneProps> = ({ organId }) => {
  const organ = ORGAN_REGISTRY[organId];
  const { scene } = useGLTF(organ.modelUrl);
  const clonedScene = useMemo(() => scene.clone(true), [scene]);
  const { gl } = useThree();

  const rootGroupRef = useRef<THREE.Group | null>(null);
  const controlsRef = useRef<OrbitControlsImpl | null>(null);
  const meshMapRef = useRef<Map<string, MeshMeta>>(new Map());
  const guideLinesGroupRef = useRef<THREE.Group | null>(null);
  const guideLineRefs = useRef<
    Map<string, { line: THREE.Line; positions: Float32Array; mat: THREE.LineBasicMaterial }>
  >(new Map());

  const cyclePhaseRef = useRef<number>(0);
  const smoothExplodeRef = useRef<number>(0);
  const desiredTargetRef = useRef<THREE.Vector3>(new THREE.Vector3(0, 0, 0));
  const isAutoFocusingRef = useRef<boolean>(false);
  const [labelAnchors, setLabelAnchors] = useState<LabelAnchor[]>([]);

  const clipPlane = useMemo(() => new THREE.Plane(new THREE.Vector3(0, 0, -1), 0.14), []);

  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const hoveredStructureId = useAnatomyStore((s) => s.hoveredStructureId);
  const setSelectedStructure = useAnatomyStore((s) => s.setSelectedStructure);
  const setHoveredStructure = useAnatomyStore((s) => s.setHoveredStructure);
  const bpm = useAnatomyStore((s) => s.bpm);
  const respiratoryRate = useAnatomyStore((s) => s.respiratoryRate);
  const isPlaying = useAnatomyStore((s) => s.isPlaying);
  const cutawayActive = useAnatomyStore((s) => s.cutawayActive);
  const xrayMode = useAnatomyStore((s) => s.xrayMode);
  const explodeAmount = useAnatomyStore((s) => s.explodeAmount);
  const isolateSelected = useAnatomyStore((s) => s.isolateSelected);
  const showExplodeLabels = useAnatomyStore((s) => s.showExplodeLabels);
  const interactionMode = useAnatomyStore((s) => s.interactionMode);
  const pathologyMode = useAnatomyStore((s) => s.pathologyMode);
  const visibleLayers = useAnatomyStore((s) => s.visibleLayers);
  const cameraResetTrigger = useAnatomyStore((s) => s.cameraResetTrigger);

  useEffect(() => {
    gl.localClippingEnabled = true;
  }, [gl]);

  // Inicializar mapa de sub-mallas, posiciones base inmutables y líneas guía 3D
  useEffect(() => {
    const map = new Map<string, MeshMeta>();
    const anchors: LabelAnchor[] = [];
    const linesMap = new Map<
      string,
      { line: THREE.Line; positions: Float32Array; mat: THREE.LineBasicMaterial }
    >();

    clonedScene.traverse((child) => {
      if (!(child instanceof THREE.Mesh)) return;
      child.castShadow = !child.name.includes('Pleura');
      child.receiveShadow = !child.name.includes('Pleura');

      if (child.material instanceof THREE.MeshStandardMaterial) {
        const mat = child.material.clone();
        mat.side = THREE.DoubleSide;
        child.material = mat;

        child.geometry.computeBoundingBox();
        const centroid = new THREE.Vector3();
        child.geometry.boundingBox?.getCenter(centroid);

        const rawVec = organ.explodeVectors[child.name] ?? [0, 0, 0];
        const explodeDir = new THREE.Vector3(rawVec[0], rawVec[1], rawVec[2]);

        map.set(child.name, {
          mesh: child,
          baseMaterial: mat,
          baseEmissive: mat.emissive.clone(),
          baseEmissiveIntensity: mat.emissiveIntensity,
          baseColor: mat.color.clone(),
          basePosition: child.position.clone(),
          baseScale: child.scale.clone(),
          localCentroid: centroid.clone(),
          explodeDir,
        });

        if (explodeDir.lengthSq() > 0.01) {
          const positions = new Float32Array(6);
          const geom = new THREE.BufferGeometry();
          geom.setAttribute('position', new THREE.BufferAttribute(positions, 3));
          const lineMat = new THREE.LineBasicMaterial({
            color: '#64748b',
            transparent: true,
            opacity: 0,
            depthWrite: false,
          });
          const line = new THREE.Line(geom, lineMat);
          line.visible = false;
          linesMap.set(child.name, { line, positions, mat: lineMat });
        }

        const info = organ.structureMap[child.name];
        if (info && explodeDir.lengthSq() > 0.04) {
          anchors.push({
            id: child.name,
            name: info.name,
            origin: child.position.clone().add(centroid),
            dir: explodeDir.clone(),
          });
        }
      }
    });

    meshMapRef.current = map;
    guideLineRefs.current = linesMap;
    setLabelAnchors(anchors);
    smoothExplodeRef.current = 0;

    const group = guideLinesGroupRef.current;
    if (group) {
      group.clear();
      linesMap.forEach(({ line }) => group.add(line));
    }

    return () => {
      map.forEach(({ baseMaterial }) => {
        baseMaterial.dispose();
      });
      linesMap.forEach(({ line, mat }) => {
        line.geometry.dispose();
        mat.dispose();
      });
    };
  }, [clonedScene, organ]);

  useEffect(() => {
    if (cameraResetTrigger > 0 && controlsRef.current) {
      isAutoFocusingRef.current = false;
      desiredTargetRef.current.set(0, 0, 0);
      controlsRef.current.reset();
    }
  }, [cameraResetTrigger]);

  // Activar enfoque automático puntual cuando se selecciona/aísla una pieza; el usuario puede panear libremente después
  useEffect(() => {
    if (selectedStructureId && (isolateSelected || explodeAmount > 0.15)) {
      const selMeta = meshMapRef.current.get(selectedStructureId);
      if (selMeta) {
        desiredTargetRef.current.set(
          selMeta.mesh.position.x + selMeta.localCentroid.x,
          selMeta.mesh.position.y + selMeta.localCentroid.y,
          selMeta.mesh.position.z + selMeta.localCentroid.z
        );
        isAutoFocusingRef.current = true;
      }
    }
  }, [selectedStructureId, isolateSelected, explodeAmount]);

  // Sincronizar capas, modo rayos X, aislamiento, corte transversal y coloración patológica
  useEffect(() => {
    const activePathology = organ.pathologies.find((p) => p.id === pathologyMode);
    const affected = new Set(activePathology?.affectedStructures ?? []);
    const cutawaySet = new Set(organ.cutawayMeshes);
    const xraySet = new Set(organ.xrayMeshes);

    meshMapRef.current.forEach((meta, name) => {
      const layer = organ.meshToLayer[name] ?? organ.layerOrder[0];
      const isLayerVisible = visibleLayers[layer] ?? true;
      meta.mesh.visible = isLayerVisible;

      const isSelected = selectedStructureId === name;
      const isHovered = hoveredStructureId === name;
      const isAffectedByPathology = affected.has(name);
      const isGhostedByIsolate =
        isolateSelected && selectedStructureId !== null && !isSelected;
      const isPleura = name.startsWith('Lung_Pleura_');

      const mat = meta.baseMaterial;
      mat.clippingPlanes = cutawayActive && cutawaySet.has(name) ? [clipPlane] : [];

      const isXrayTranslucent = xrayMode && xraySet.has(name);

      if (isGhostedByIsolate) {
        mat.transparent = true;
        mat.opacity = 0.08;
        mat.depthWrite = false;
      } else if (isPleura) {
        mat.transparent = true;
        mat.opacity = pathologyMode === 'neumotorax_der' && name === 'Lung_Pleura_Right' ? 0.34 : 0.20;
        mat.depthWrite = false;
      } else if (isXrayTranslucent) {
        mat.transparent = true;
        mat.opacity = 0.24;
        mat.depthWrite = false;
      } else {
        mat.transparent = false;
        mat.opacity = 1.0;
        mat.depthWrite = true;
      }

      // Coloración fisiopatológica realista
      mat.color.copy(meta.baseColor);
      if (pathologyMode === 'iam_anterior' && name === 'Heart_LV') {
        mat.color.lerp(new THREE.Color('#475569'), 0.42);
      } else if (pathologyMode === 'valvulopatia_aortica' && name === 'Heart_Valve_Aortic') {
        mat.color.set('#d6d3d1');
      } else if (pathologyMode === 'nac_lobar' && (name === 'Lung_RLL' || name === 'Lung_RML')) {
        mat.color.lerp(new THREE.Color('#7c2d12'), 0.48);
      } else if (pathologyMode === 'tb_apical' && name === 'Lung_RUL') {
        mat.color.lerp(new THREE.Color('#b45309'), 0.46);
      } else if (pathologyMode === 'neumotorax_der' && name === 'Lung_Pleura_Right') {
        mat.color.set('#38bdf8');
      }

      if (isSelected) {
        mat.emissive.set('#06b6d4');
        mat.emissiveIntensity = 0.65;
      } else if (isHovered && !isGhostedByIsolate) {
        mat.emissive.set('#38bdf8');
        mat.emissiveIntensity = 0.35;
      } else if (isAffectedByPathology && pathologyMode !== 'normal' && !isGhostedByIsolate) {
        mat.emissive.set('#f59e0b');
        mat.emissiveIntensity = isPleura ? 0.30 : 0.42;
      } else {
        mat.emissive.copy(meta.baseEmissive);
        mat.emissiveIntensity = meta.baseEmissiveIntensity;
      }
      mat.needsUpdate = true;
    });
  }, [
    organ,
    selectedStructureId,
    hoveredStructureId,
    cutawayActive,
    xrayMode,
    isolateSelected,
    pathologyMode,
    visibleLayers,
    clipPlane,
  ]);

  // Bucle 60 FPS: despiece, líneas guía, cámara focal y biomecánica específica del órgano
  useFrame((_, delta) => {
    if (!rootGroupRef.current) return;
    const dt = Math.min(0.05, delta);

    smoothExplodeRef.current = THREE.MathUtils.lerp(
      smoothExplodeRef.current,
      explodeAmount,
      Math.min(1, dt * 8.5)
    );
    const k = smoothExplodeRef.current;

    const rate = organId === 'lungs' ? respiratoryRate : bpm;
    if (isPlaying) {
      cyclePhaseRef.current = (cyclePhaseRef.current + dt * (rate / 60)) % 1;
    }
    const p = cyclePhaseRef.current;
    const motionDamping = 1.0 - k * 0.65;

    // Fase inspiratoria suave para pulmones [0..1]
    const inspRatio = pathologyMode === 'epoc_obstructivo' ? 0.30 : 0.40;
    let breathDepth = 0;
    if (p < inspRatio) {
      breathDepth = Math.sin((p / inspRatio) * (Math.PI / 2));
    } else {
      const uExp = Math.min(1, (p - inspRatio) / (1 - inspRatio));
      breathDepth =
        pathologyMode === 'epoc_obstructivo'
          ? Math.pow(1 - uExp, 2.2)
          : Math.cos(uExp * (Math.PI / 2));
    }

    meshMapRef.current.forEach((meta, name) => {
      let extraY = 0;
      let sx = meta.baseScale.x;
      let sy = meta.baseScale.y;
      let sz = meta.baseScale.z;

      // Biomecánica ventilatoria por sub-malla en Sistema Respiratorio
      if (organId === 'lungs') {
        if (ALL_LUNG_LOBES.has(name)) {
          const isCollapsedRight =
            pathologyMode === 'neumotorax_der' && RIGHT_LUNG_LOBES.has(name);
          if (isCollapsedRight) {
            sx *= 0.62;
            sy *= 0.72;
            sz *= 0.68;
          } else {
            const hyperinflate = pathologyMode === 'epoc_obstructivo' ? 1.06 : 1.0;
            const restrictFactor =
              pathologyMode === 'nac_lobar' && (name === 'Lung_RLL' || name === 'Lung_RML')
                ? 0.45
                : 1.0;
            const exp = breathDepth * 0.045 * motionDamping * restrictFactor;
            sx *= (1 + exp) * hyperinflate;
            sy *= (1 + exp * 0.85) * hyperinflate;
            sz *= (1 + exp * 1.1) * hyperinflate;
          }
        } else if (name === 'Lung_Diaphragm') {
          // El diafragma desciende en inspiración y se aplana en EPOC
          const flatten = pathologyMode === 'epoc_obstructivo' ? 0.58 : 1.0;
          sy *= flatten;
          extraY = -breathDepth * 0.095 * motionDamping * (pathologyMode === 'epoc_obstructivo' ? 0.45 : 1.0);
        }
      }

      meta.mesh.position.set(
        meta.basePosition.x + meta.explodeDir.x * k,
        meta.basePosition.y + meta.explodeDir.y * k + extraY,
        meta.basePosition.z + meta.explodeDir.z * k
      );
      meta.mesh.scale.set(sx, sy, sz);

      const guide = guideLineRefs.current.get(name);
      if (guide) {
        const showGuide =
          k > 0.05 && meta.mesh.visible && (!isolateSelected || selectedStructureId === name);
        guide.line.visible = showGuide;
        if (showGuide) {
          const ox = meta.basePosition.x + meta.localCentroid.x;
          const oy = meta.basePosition.y + meta.localCentroid.y;
          const oz = meta.basePosition.z + meta.localCentroid.z;

          guide.positions[0] = ox;
          guide.positions[1] = oy;
          guide.positions[2] = oz;
          guide.positions[3] = ox + meta.explodeDir.x * k;
          guide.positions[4] = oy + meta.explodeDir.y * k + extraY;
          guide.positions[5] = oz + meta.explodeDir.z * k;
          guide.line.geometry.attributes.position.needsUpdate = true;

          const isFocused = selectedStructureId === name || hoveredStructureId === name;
          guide.mat.color.set(isFocused ? '#06b6d4' : '#64748b');
          guide.mat.opacity = isFocused ? Math.min(0.9, k * 1.1) : Math.min(0.35, k * 0.45);
        }
      }
    });

    // Cámara focal no intrusiva: solo interpola cuando se solicita enfoque y respeta el paneo libre del usuario
    if (controlsRef.current) {
      if (isAutoFocusingRef.current) {
        controlsRef.current.target.lerp(desiredTargetRef.current, Math.min(1, dt * 6.5));
        if (controlsRef.current.target.distanceTo(desiredTargetRef.current) < 0.015) {
          controlsRef.current.target.copy(desiredTargetRef.current);
          isAutoFocusingRef.current = false;
        }
      }
      // Confinamiento suave del paneo para que el órgano nunca se pierda fuera de vista
      controlsRef.current.target.x = THREE.MathUtils.clamp(controlsRef.current.target.x, -2.2, 2.2);
      controlsRef.current.target.y = THREE.MathUtils.clamp(controlsRef.current.target.y, -2.2, 2.2);
      controlsRef.current.target.z = THREE.MathUtils.clamp(controlsRef.current.target.z, -2.2, 2.2);
      controlsRef.current.update();
    }

    // Biomecánica global cardíaca (solo cuando organId === 'heart')
    if (organId === 'heart') {
      let ventricularSystole = 0;
      if (p >= 0.28 && p <= 0.52) {
        ventricularSystole = Math.sin(((p - 0.28) / 0.24) * Math.PI);
      }
      let atrialSystole = 0;
      if (p >= 0.10 && p <= 0.24) {
        atrialSystole = Math.sin(((p - 0.10) / 0.14) * Math.PI);
      }

      const hviBoost = pathologyMode === 'hvi' ? 1.07 : 1.0;
      const globalScale =
        (1.0 + (-ventricularSystole * 0.042 + atrialSystole * 0.012) * motionDamping) * hviBoost;
      rootGroupRef.current.scale.set(
        globalScale,
        1.0 + ventricularSystole * 0.018 * motionDamping,
        globalScale
      );

      const condMeta = meshMapRef.current.get('Heart_Conduction_System');
      if (condMeta && condMeta.mesh.visible) {
        const pulse = p >= 0.10 && p <= 0.42 ? 1.0 : 0.2;
        condMeta.baseMaterial.emissiveIntensity = 1.2 + pulse * 2.4;
      }
    } else {
      rootGroupRef.current.scale.set(1, 1, 1);
    }
  });

  const resolveSelectableId = (meshName: string): string => {
    if (meshName === 'Heart_Myocardium') return 'Heart_LV';
    if (organ.structureMap[meshName]) return meshName;
    return organ.structures[0]?.id ?? meshName;
  };

  const handlePointerClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    const targetName = e.object?.name;
    if (!targetName) return;
    setSelectedStructure(resolveSelectableId(targetName));
  };

  const handlePointerOver = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    const targetName = e.object?.name;
    if (!targetName) return;
    document.body.style.cursor = 'pointer';
    setHoveredStructure(resolveSelectableId(targetName));
  };

  const handlePointerOut = () => {
    document.body.style.cursor = 'auto';
    setHoveredStructure(null);
  };

  return (
    <>
      <ambientLight intensity={0.58} color="#f8fafc" />
      <hemisphereLight args={['#e0f2fe', '#94a3b8', 0.65]} />
      <directionalLight
        position={[3.5, 4.2, 4.0]}
        intensity={1.9}
        color="#fffaf5"
        castShadow
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
      />
      <directionalLight position={[-3.2, 1.5, -3.5]} intensity={0.95} color="#bae6fd" />
      <Environment preset="studio" environmentIntensity={0.65} />

      <group
        ref={rootGroupRef}
        onClick={handlePointerClick}
        onPointerOver={handlePointerOver}
        onPointerOut={handlePointerOut}
      >
        <primitive object={clonedScene} />
        <group ref={guideLinesGroupRef} />

        {showExplodeLabels &&
          explodeAmount >= 0.25 &&
          labelAnchors.map((anchor) => {
            const layer = organ.meshToLayer[anchor.id] ?? organ.layerOrder[0];
            if (!visibleLayers[layer]) return null;
            if (isolateSelected && selectedStructureId !== anchor.id) return null;
            const isSel = selectedStructureId === anchor.id;
            const pos: [number, number, number] = [
              anchor.origin.x + anchor.dir.x * explodeAmount,
              anchor.origin.y + anchor.dir.y * explodeAmount,
              anchor.origin.z + anchor.dir.z * explodeAmount,
            ];
            return (
              <Html key={anchor.id} position={pos} center distanceFactor={6.8}>
                <button
                  type="button"
                  onClick={(ev) => {
                    ev.stopPropagation();
                    setSelectedStructure(anchor.id);
                  }}
                  className={`px-2 py-0.5 rounded-full text-[10px] font-medium whitespace-nowrap border shadow-sm transition-all cursor-pointer ${
                    isSel
                      ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-white/60 scale-105'
                      : 'bg-white/90 hover:bg-white text-slate-800 border-slate-200/90'
                  }`}
                >
                  {anchor.name}
                </button>
              </Html>
            );
          })}
      </group>

      <ContactShadows
        position={[0, -1.55, 0]}
        opacity={0.28}
        scale={7.0}
        blur={2.4}
        far={3.8}
        frames={1}
        resolution={256}
        color="#0f172a"
      />

      <OrbitControls
        ref={controlsRef}
        makeDefault
        target={[0, -0.22, 0]}
        enableDamping
        dampingFactor={0.07}
        enablePan
        screenSpacePanning
        panSpeed={0.95}
        minDistance={1.25}
        maxDistance={9.0}
        onStart={() => {
          isAutoFocusingRef.current = false;
        }}
        mouseButtons={{
          LEFT: interactionMode === 'pan' ? THREE.MOUSE.PAN : THREE.MOUSE.ROTATE,
          MIDDLE: THREE.MOUSE.DOLLY,
          RIGHT: THREE.MOUSE.PAN,
        }}
        touches={{
          ONE: interactionMode === 'pan' ? THREE.TOUCH.PAN : THREE.TOUCH.ROTATE,
          TWO: THREE.TOUCH.DOLLY_PAN,
        }}
      />
    </>
  );
};

interface Organ3DCanvasProps {
  organId?: OrganId;
}

export const Organ3DCanvas: React.FC<Organ3DCanvasProps> = ({ organId }) => {
  const navigate = useNavigate();
  const storeOrganId = useAnatomyStore((s) => s.activeOrganId);
  const interactionMode = useAnatomyStore((s) => s.interactionMode);
  const hoveredStructureId = useAnatomyStore((s) => s.hoveredStructureId);
  const showExplodeLabels = useAnatomyStore((s) => s.showExplodeLabels);
  const resolvedOrgan = organId ?? storeOrganId;
  const hoveredInfo = hoveredStructureId
    ? ORGAN_REGISTRY[resolvedOrgan].structureMap[hoveredStructureId]
    : null;

  return (
    <div className="relative w-full h-full">
      {hoveredInfo && !showExplodeLabels && (
        <div className="pointer-events-none absolute top-3 left-1/2 -translate-x-1/2 z-20">
          <div className="bg-white/90 backdrop-blur-xl text-slate-900 px-3.5 py-1.5 rounded-full text-xs font-semibold shadow-md shadow-indigo-500/10 whitespace-nowrap border border-slate-200/80">
            <span>{hoveredInfo.name}</span>
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 ml-1.5 text-[11px] italic font-medium">
              {hoveredInfo.latinName}
            </span>
          </div>
        </div>
      )}

      <WebGLCanvasBoundary onBackToCatalog={() => navigate('/cases')}>
        <Canvas
          shadows="percentage"
          dpr={[1, 1.5]}
          gl={{
            alpha: true,
            antialias: true,
            powerPreference: 'high-performance',
            localClippingEnabled: true,
            toneMapping: THREE.ACESFilmicToneMapping,
            toneMappingExposure: 1.05,
          }}
          onCreated={({ gl }) => {
            gl.setClearColor(0x000000, 0);
            gl.domElement.addEventListener('webglcontextlost', (e) => {
              e.preventDefault();
            });
          }}
          camera={{ position: [0.25, -0.05, 4.35], fov: 42, near: 0.05, far: 50 }}
          className={`w-full h-full ${interactionMode === 'pan' ? 'cursor-grab active:cursor-grabbing' : 'cursor-default'}`}
        >
          <OrganModelScene key={resolvedOrgan} organId={resolvedOrgan} />
        </Canvas>
      </WebGLCanvasBoundary>
    </div>
  );
};

export default Organ3DCanvas;
