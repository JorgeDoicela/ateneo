import React, { Suspense, useEffect, useRef, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { Environment, Lightformer, ContactShadows, Sky } from '@react-three/drei';
import * as THREE from 'three';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  Maximize2,
  Minimize2,
  User,
  Eye
} from 'lucide-react';
import { useSpatialStore } from '../store/useSpatialStore';
import { useCases } from '../../cases/hooks/useCases';
import HospitalWardScene from '../components/HospitalWardScene';
import CharacterController from '../components/CharacterController';
import BedInteractionBadge from '../components/BedInteractionBadge';
import ClinicalBedsideTablet from '../components/ClinicalBedsideTablet';
import MobileTouchControls from '../components/MobileTouchControls';
import LandscapeOrientationNotice from '../components/LandscapeOrientationNotice';
import WelcomeAerialSign from '../components/WelcomeAerialSign';
import AnatomyStationBadge from '../components/AnatomyStationBadge';
import WebGLCanvasBoundary from '../components/WebGLCanvasBoundary';

export const Hospital3DPage: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { cases } = useCases();
  const cameFromAnatomy = Boolean(
    (location.state as { fromAnatomy?: boolean } | null)?.fromAnatomy
  );

  const containerRef = useRef<HTMLDivElement>(null);
  const anatomyTimerRef = useRef<number | null>(null);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);
  const [isEnteringAnatomy, setIsEnteringAnatomy] = useState<boolean>(false);
  const [isExitingAnatomy, setIsExitingAnatomy] = useState<boolean>(cameFromAnatomy);
  const [isTouchDevice, setIsTouchDevice] = useState<boolean>(() => {
    if (typeof window === 'undefined') return false;
    return 'ontouchstart' in window || navigator.maxTouchPoints > 0;
  });
  const [isPortrait, setIsPortrait] = useState<boolean>(() => {
    if (typeof window === 'undefined') return false;
    return window.innerHeight > window.innerWidth;
  });

  const beds = useSpatialStore((s) => s.beds);
  const playerPosition = useSpatialStore((s) => s.playerPosition);
  const syncCasesWithBeds = useSpatialStore((s) => s.syncCasesWithBeds);
  const hoveredBedId = useSpatialStore((s) => s.hoveredBedId);
  const hoveredStationId = useSpatialStore((s) => s.hoveredStationId);
  const openBedInspection = useSpatialStore((s) => s.openBedInspection);
  const cameraMode = useSpatialStore((s) => s.cameraMode);
  const toggleCameraMode = useSpatialStore((s) => s.toggleCameraMode);
  const isInsideOrAtThreshold = playerPosition[0] >= -13.5;

  const handleOpenAnatomyLab = () => {
    if (isEnteringAnatomy) return;
    setIsEnteringAnatomy(true);
    anatomyTimerRef.current = window.setTimeout(() => {
      navigate('/anatomy/heart?from=hospital-3d');
    }, 680);
  };

  useEffect(() => {
    return () => {
      if (anatomyTimerRef.current !== null) {
        window.clearTimeout(anatomyTimerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (cases && cases.length > 0) {
      syncCasesWithBeds(cases);
    }
  }, [cases, syncCasesWithBeds]);

  // Detección reactiva de orientación en pantalla y capacidades táctiles
  useEffect(() => {
    const checkOrientation = () => {
      const hasTouch = 'ontouchstart' in window || navigator.maxTouchPoints > 0;
      const portrait = window.innerHeight > window.innerWidth;
      setIsTouchDevice(hasTouch);
      setIsPortrait(portrait);
    };

    checkOrientation();
    window.addEventListener('resize', checkOrientation);
    window.addEventListener('orientationchange', checkOrientation);

    return () => {
      window.removeEventListener('resize', checkOrientation);
      window.removeEventListener('orientationchange', checkOrientation);
    };
  }, []);

  // Manejo reactivo del modo pantalla completa nativo
  useEffect(() => {
    const handleFullscreenChange = () => {
      setIsFullscreen(!!document.fullscreenElement);
    };

    document.addEventListener('fullscreenchange', handleFullscreenChange);
    return () => {
      document.removeEventListener('fullscreenchange', handleFullscreenChange);
    };
  }, []);

  const toggleFullscreen = async () => {
    if (!containerRef.current) return;

    try {
      if (!document.fullscreenElement) {
        await containerRef.current.requestFullscreen();
        const orientation = screen.orientation as ScreenOrientation & {
          lock?: (orientation: string) => Promise<void>;
        };
        if (orientation && typeof orientation.lock === 'function') {
          try {
            await orientation.lock('landscape');
          } catch {
            // Silencioso si el navegador móvil no permite bloqueo de orientación por software
          }
        }
      } else if (document.exitFullscreen) {
        await document.exitFullscreen();
      }
    } catch (err) {
      console.error('Error al conmutar pantalla completa:', err);
    }
  };

  const hoveredBed = beds.find((b) => b.id === hoveredBedId);
  const solvedCount = beds.filter((b) => b.isSolved).length;
  const currentZoneLabel = isInsideOrAtThreshold ? 'Pabellón de Urgencias' : 'Explanada Exterior';

  return (
    <div
      ref={containerRef}
      className={`w-full overflow-hidden select-none transition-all duration-300 ${
        isFullscreen ? 'h-screen w-screen fixed inset-0 z-50 bg-[#f0f4f9]' : 'relative h-full w-full bg-[#f0f4f9]'
      }`}
    >
      {/* 1. Canvas WebGL/WebGPU Tridimensional con Iluminación PBR y ACES Filmic Tone Mapping */}
      <WebGLCanvasBoundary onBackToCatalog={() => navigate('/cases')}>
        <Canvas
        shadows="percentage"
        dpr={[1, 1.5]}
        gl={{
          antialias: true,
          powerPreference: 'high-performance',
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.04,
        }}
        camera={{ position: [-33.5, 1.62, 0], fov: 64, near: 0.05, far: 160 }}
        className="w-full h-full cursor-crosshair"
      >
        <color attach="background" args={['#8cc8f2']} />
        <fog attach="fog" args={['#d8ebf8', 48, 125]} />
        <Sky sunPosition={[-48, 34, -18]} turbidity={0.22} rayleigh={0.82} />

        {/* Iluminación Global Solar Balanceada y Sombras Arquitectónicas Nítidas */}
        <ambientLight intensity={0.48} color="#f8fafc" />
        <hemisphereLight args={['#e0f2fe', '#94a3b8', 0.55]} />
        <directionalLight
          position={[-30, 28, -14]}
          intensity={1.85}
          color="#fffaf0"
          castShadow
          shadow-mapSize-width={2048}
          shadow-mapSize-height={2048}
          shadow-bias={-0.0004}
          shadow-normalBias={0.03}
          shadow-camera-near={0.5}
          shadow-camera-far={90}
          shadow-camera-left={-38}
          shadow-camera-right={20}
          shadow-camera-top={26}
          shadow-camera-bottom={-26}
        />

        {/* Mapa de Entorno Procedural Local (0 ms, sin descarga HDR remota que bloquee el Canvas) */}
        <Environment resolution={256} frames={1} environmentIntensity={0.65}>
          <Lightformer form="rect" intensity={2.2} color="#f8fafc" position={[0, 12, 0]} rotation={[Math.PI / 2, 0, 0]} scale={[30, 30, 1]} />
          <Lightformer form="rect" intensity={1.4} color="#e0f2fe" position={[-20, 8, 12]} rotation={[0, Math.PI / 2, 0]} scale={[24, 10, 1]} />
          <Lightformer form="rect" intensity={1.1} color="#dbeafe" position={[20, 8, -10]} rotation={[0, -Math.PI / 2, 0]} scale={[24, 10, 1]} />
        </Environment>

        {/* Sombras de Contacto Suaves horneadas una sola vez (frames=1 evita re-render GPU por frame) */}
        <ContactShadows
          position={[-10, 0.01, 0]}
          opacity={0.38}
          scale={56}
          blur={1.8}
          far={4.0}
          frames={1}
          resolution={256}
          color="#0f172a"
        />

        {/* Escenario PBR de la Sala de Urgencias y Choque */}
        <Suspense fallback={null}>
          <HospitalWardScene />
        </Suspense>

        {/* Letrero Aéreo Flotante de Bienvenida en la Explanada Exterior */}
        <WelcomeAerialSign />

        {/* Controlador Cinemático en Primera/Tercera Persona */}
        <CharacterController
          onOpenAnatomyLab={handleOpenAnatomyLab}
          isEnteringAnatomy={isEnteringAnatomy}
          isExitingAnatomy={isExitingAnatomy}
          onExitAnatomyComplete={() => setIsExitingAnatomy(false)}
        />

        {/* Rótulo Diegético de la Estación de Anatomía 3D */}
        {isInsideOrAtThreshold && !isEnteringAnatomy && (
          <AnatomyStationBadge
            position={[-10.4, 0, 4.8]}
            isHovered={hoveredStationId === 'anatomy_lab'}
            onClick={handleOpenAnatomyLab}
          />
        )}

        {/* Rótulos Diegéticos HTML Flotantes sobre las Camas (visibles al cruzar el umbral interior) */}
        {isInsideOrAtThreshold &&
          beds.map((bed) => (
            <BedInteractionBadge
              key={bed.id}
              bed={bed}
              isHovered={hoveredBedId === bed.id}
              onClick={() => openBedInspection(bed.id)}
            />
          ))}
        </Canvas>
      </WebGLCanvasBoundary>

      {/* 2. HUD Superior: Navegación, Triaje y Pantalla Completa (Liquid Glassmorphism Ateneo+) */}
      <div className="absolute top-4 left-4 right-4 flex items-center justify-between pointer-events-none z-10">
        {/* Lado Izquierdo: Volver al Catálogo */}
        <div className="flex items-center space-x-3 pointer-events-auto">
          <button
            onClick={() => navigate('/cases')}
            className="px-3.5 py-2 bg-white/90 hover:bg-white text-slate-800 rounded-full border border-slate-200/80 shadow-xs backdrop-blur-md transition-all flex items-center space-x-2 text-xs font-semibold hover:border-blue-300 cursor-pointer"
            title="Volver al Catálogo 2D"
          >
            <ArrowLeft className="w-4 h-4 text-[#0b57d0]" />
            <span className="hidden sm:inline">Catálogo</span>
          </button>
        </div>

        {/* Centro Superior: Cápsula Institucional con Zona Activa y Progreso Clínico */}
        <div className="hidden md:flex items-center space-x-2.5 px-4 py-2 bg-white/90 text-slate-800 rounded-full border border-slate-200/80 shadow-xs backdrop-blur-md pointer-events-auto select-none">
          <span className="w-2 h-2 rounded-full bg-cyan-500 animate-pulse shrink-0" />
          <span className="text-xs font-bold text-slate-900 tracking-tight">
            Ateneo+ 3D
          </span>
          <span className="text-slate-300">•</span>
          <span className="text-[11px] text-slate-600 font-medium">
            {currentZoneLabel}
          </span>
          <span className="text-slate-300">•</span>
          <span className="text-[11px] font-semibold text-[#0b57d0]">
            {solvedCount}/{beds.length} Evaluados
          </span>
        </div>

        {/* Lado Derecho: Conmutador de Perspectiva y Pantalla Completa */}
        <div className="flex items-center space-x-2.5 pointer-events-auto">
          {/* Conmutador de Perspectiva 3ª Persona / 1ª Persona */}
          <button
            onClick={toggleCameraMode}
            className="px-3.5 py-2 bg-white/90 hover:bg-white text-slate-800 rounded-full border border-slate-200/80 shadow-xs backdrop-blur-md transition-all flex items-center space-x-2 text-xs font-semibold hover:border-blue-300 cursor-pointer"
            title={cameraMode === 'third-person' ? 'Cambiar a 1ª Persona' : 'Cambiar a 3ª Persona (Avatar Médico)'}
            aria-label="Conmutar perspectiva de cámara"
          >
            {cameraMode === 'third-person' ? (
              <>
                <User className="w-4 h-4 text-[#0b57d0]" />
                <span className="hidden sm:inline">3ª Persona</span>
              </>
            ) : (
              <>
                <Eye className="w-4 h-4 text-[#0b57d0]" />
                <span className="hidden sm:inline">1ª Persona</span>
              </>
            )}
          </button>

          <button
            onClick={toggleFullscreen}
            className="p-2.5 bg-white/90 hover:bg-white text-slate-800 rounded-full border border-slate-200/80 shadow-xs backdrop-blur-md transition-all flex items-center justify-center hover:border-blue-300"
            title={isFullscreen ? 'Salir de Pantalla Completa (Esc)' : 'Ver en Pantalla Completa'}
            aria-label={isFullscreen ? 'Salir de Pantalla Completa' : 'Ver en Pantalla Completa'}
          >
            {isFullscreen ? (
              <Minimize2 className="w-4 h-4 text-[#0b57d0]" />
            ) : (
              <Maximize2 className="w-4 h-4 text-[#0b57d0]" />
            )}
          </button>
        </div>
      </div>

      {/* 3. Indicador de Interacción Central en Escritorio (Prompt contextual Ateneo+) */}
      {!isTouchDevice && hoveredStationId === 'anatomy_lab' && (
        <div className="absolute bottom-16 left-1/2 -translate-x-1/2 pointer-events-none animate-fadeIn z-10">
          <div className="bg-white/95 backdrop-blur-xl text-slate-900 px-5 py-2.5 rounded-full border border-blue-300/80 shadow-xl flex items-center space-x-2.5 text-xs sm:text-sm">
            <span className="w-2.5 h-2.5 rounded-full bg-cyan-500 animate-ping" />
            <span>
              <strong className="font-bold text-slate-900">Estación de Anatomía 3D:</strong>{' '}
              <span className="text-slate-600 font-medium">Corazón y Sistema Respiratorio</span>
            </span>
            <span className="text-slate-300">•</span>
            <span>
              Presiona{' '}
              <kbd className="bg-slate-100 px-1.5 py-0.5 rounded text-[11px] font-mono border border-slate-300 text-slate-800 font-semibold shadow-2xs">
                E
              </kbd>{' '}
              o{' '}
              <button
                type="button"
                onClick={handleOpenAnatomyLab}
                className="pointer-events-auto text-[#0b57d0] underline font-semibold hover:text-blue-700 cursor-pointer"
              >
                estudiar
              </button>
            </span>
          </div>
        </div>
      )}

      {!isTouchDevice && hoveredStationId !== 'anatomy_lab' && hoveredBed && (
        <div className="absolute bottom-16 left-1/2 -translate-x-1/2 pointer-events-none animate-fadeIn z-10">
          <div className="bg-white/95 backdrop-blur-xl text-slate-900 px-5 py-2.5 rounded-full border border-blue-300/80 shadow-xl flex items-center space-x-2.5 text-xs sm:text-sm">
            <span className="w-2.5 h-2.5 rounded-full bg-cyan-500 animate-ping" />
            <span>
              <strong className="font-bold text-slate-900">Cama {hoveredBed.bedNumber}:</strong>{' '}
              <span className="text-slate-600 font-medium">{hoveredBed.label}</span>
            </span>
            <span className="text-slate-300">•</span>
            <span>
              Presiona{' '}
              <kbd className="bg-slate-100 px-1.5 py-0.5 rounded text-[11px] font-mono border border-slate-300 text-slate-800 font-semibold shadow-2xs">
                E
              </kbd>{' '}
              o{' '}
              <button
                onClick={() => openBedInspection(hoveredBed.id)}
                className="pointer-events-auto text-[#0b57d0] underline font-semibold hover:text-blue-700"
              >
                examinar
              </button>
            </span>
          </div>
        </div>
      )}

      {/* 4. Controles Táctiles y Joystick Virtual para Dispositivos Móviles (en Modo Horizontal) */}
      {isTouchDevice && !isPortrait && <MobileTouchControls />}

      {/* 5. Bloqueo y Exigencia Institucional de Modo Horizontal en Dispositivos Móviles */}
      {isTouchDevice && isPortrait && (
        <LandscapeOrientationNotice onRequestFullscreen={toggleFullscreen} />
      )}

      {/* 6. Tableta Clínica Diegética Superpuesta */}
      <ClinicalBedsideTablet />

      {/* 7. Velo Luminoso Final al Atravesar la Vitrina de Anatomía 3D (respeta el dolly-in 3D inicial) */}
      {isEnteringAnatomy && (
        <div
          className="fixed inset-0 z-50 pointer-events-none bg-[#f0f4f9] animate-dive-flash"
          aria-hidden="true"
        />
      )}

      {/* 8. Revelado Suave Inverso al Salir de la Vitrina (empalma con el dolly-out 3D) */}
      {isExitingAnatomy && (
        <div
          className="fixed inset-0 z-50 pointer-events-none bg-[#f0f4f9] animate-dive-reveal"
          aria-hidden="true"
        />
      )}
    </div>
  );
};

export default Hospital3DPage;
