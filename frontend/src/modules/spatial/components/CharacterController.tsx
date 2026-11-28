import React, { useRef, useEffect } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { useSpatialStore } from '../store/useSpatialStore';
import DoctorCharacter from './DoctorCharacter';

interface CollisionBox {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

// Cajas de colisión AABB para mobiliario clínico, camas articuladas, central de enfermería y ambulancia
const HOSPITAL_OBSTACLES: CollisionBox[] = [
  // Camas clínicas (6 cubículos de pacientes: cama + velador + mesa puente + portasueros)
  { minX: -8.1, maxX: -5.9, minZ: 3.8, maxZ: 7.8 },   // Box de Choque 2
  { minX: -8.1, maxX: -5.9, minZ: -7.8, maxZ: -3.8 },  // Box de Choque 1
  { minX: -1.1, maxX: 1.1, minZ: 3.8, maxZ: 7.8 },    // Cama 4
  { minX: -1.1, maxX: 1.1, minZ: -7.8, maxZ: -3.8 },   // Cama 3
  { minX: 5.9, maxX: 8.1, minZ: 3.8, maxZ: 7.8 },     // Cama 6 (Pediatría)
  { minX: 5.9, maxX: 8.1, minZ: -7.8, maxZ: -3.8 },    // Cama 5

  // Central de enfermería y triaje
  { minX: 9.0, maxX: 10.6, minZ: -1.9, maxZ: 1.9 },

  // Estación de Anatomía Humana 3D (zona Oeste-Sur despejada al ingresar al pabellón)
  { minX: -11.3, maxX: -9.5, minZ: 4.0, maxZ: 5.6 },

  // Ambulancia SVA exterior estacionada en la bahía
  { minX: -23.4, maxX: -20.2, minZ: 4.6, maxZ: 10.8 },

  // Bancos de espera exteriores en la plaza de llegada
  { minX: -32.6, maxX: -30.4, minZ: -3.9, maxZ: -2.9 },
  { minX: -32.6, maxX: -30.4, minZ: 2.9, maxZ: 3.9 },
];

interface CharacterControllerProps {
  onOpenAnatomyLab?: () => void;
}

const ANATOMY_STATION_POS: [number, number, number] = [-10.4, 0, 4.8];

export const CharacterController: React.FC<CharacterControllerProps> = ({
  onOpenAnatomyLab,
}) => {
  const { camera, gl } = useThree();

  const setPlayerTransform = useSpatialStore((s) => s.setPlayerTransform);
  const cameraMode = useSpatialStore((s) => s.cameraMode);
  const beds = useSpatialStore((s) => s.beds);
  const hoveredBedId = useSpatialStore((s) => s.hoveredBedId);
  const setHoveredBed = useSpatialStore((s) => s.setHoveredBed);
  const hoveredStationId = useSpatialStore((s) => s.hoveredStationId);
  const setHoveredStation = useSpatialStore((s) => s.setHoveredStation);
  const openBedInspection = useSpatialStore((s) => s.openBedInspection);
  const isTabletOpen = useSpatialStore((s) => s.isTabletOpen);

  // Restaura la última posición/rotación persistida en Zustand (p. ej. al volver de Anatomía 3D)
  const initialPos = useSpatialStore.getState().playerPosition;
  const initialRot = useSpatialStore.getState().playerRotation;
  const positionRef = useRef<THREE.Vector3>(
    new THREE.Vector3(initialPos[0], initialPos[1], initialPos[2])
  );
  const yawRef = useRef<number>(initialRot);
  const pitchRef = useRef<number>(0.07);

  // Dinámica física realista: velocidad con inercia, cadencia y bamboleo biomecánico (head bobbing)
  const velocityRef = useRef<THREE.Vector3>(new THREE.Vector3(0, 0, 0));
  const currentSpeedRef = useRef<number>(0);
  const isSprintingRef = useRef<boolean>(false);
  const bobTimerRef = useRef<number>(0);
  const idleTimerRef = useRef<number>(0);
  const currentBobYRef = useRef<number>(0);
  const currentBobSwayRef = useRef<number>(0);
  const currentBobRollRef = useRef<number>(0);

  const keysRef = useRef<{ [key: string]: boolean }>({});
  const isMouseDownRef = useRef<boolean>(false);
  const previousMousePositionRef = useRef<{ x: number; y: number }>({ x: 0, y: 0 });

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      keysRef.current[e.code] = true;
      if ((e.code === 'KeyE' || e.code === 'Enter') && !isTabletOpen) {
        if (hoveredStationId === 'anatomy_lab' && onOpenAnatomyLab) {
          onOpenAnatomyLab();
        } else if (hoveredBedId) {
          openBedInspection(hoveredBedId);
        }
      }
    };

    const handleKeyUp = (e: KeyboardEvent) => {
      keysRef.current[e.code] = false;
    };

    const handleMouseDown = (e: MouseEvent) => {
      if (e.button === 0) {
        isMouseDownRef.current = true;
        previousMousePositionRef.current = { x: e.clientX, y: e.clientY };
      }
    };

    const handleMouseUp = () => {
      isMouseDownRef.current = false;
    };

    const handleMouseMove = (e: MouseEvent) => {
      if (!isMouseDownRef.current || isTabletOpen) return;

      const deltaX = e.clientX - previousMousePositionRef.current.x;
      const deltaY = e.clientY - previousMousePositionRef.current.y;

      const sensitivity = 0.003;
      yawRef.current -= deltaX * sensitivity;
      pitchRef.current = Math.max(
        -Math.PI / 2.3,
        Math.min(Math.PI / 3, pitchRef.current - deltaY * sensitivity)
      );

      previousMousePositionRef.current = { x: e.clientX, y: e.clientY };
    };

    const handleTouchStart = (e: TouchEvent) => {
      if (e.touches.length === 1 && !isTabletOpen) {
        const touch = e.touches[0];
        // Si el toque no está en la esquina inferior izquierda (zona reservada al joystick)
        const isJoystickArea = touch.clientX < 180 && touch.clientY > window.innerHeight - 180;
        if (!isJoystickArea) {
          isMouseDownRef.current = true;
          previousMousePositionRef.current = { x: touch.clientX, y: touch.clientY };
        }
      }
    };

    const handleTouchMove = (e: TouchEvent) => {
      if (!isMouseDownRef.current || isTabletOpen || e.touches.length === 0) return;
      const touch = e.touches[0];
      const deltaX = touch.clientX - previousMousePositionRef.current.x;
      const deltaY = touch.clientY - previousMousePositionRef.current.y;

      const sensitivity = 0.0035;
      yawRef.current -= deltaX * sensitivity;
      pitchRef.current = Math.max(
        -Math.PI / 2.3,
        Math.min(Math.PI / 3, pitchRef.current - deltaY * sensitivity)
      );

      previousMousePositionRef.current = { x: touch.clientX, y: touch.clientY };
    };

    const handleTouchEnd = () => {
      isMouseDownRef.current = false;
    };

    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('keyup', handleKeyUp);
    gl.domElement.addEventListener('mousedown', handleMouseDown);
    window.addEventListener('mouseup', handleMouseUp);
    window.addEventListener('mousemove', handleMouseMove);
    gl.domElement.addEventListener('touchstart', handleTouchStart, { passive: true });
    window.addEventListener('touchmove', handleTouchMove, { passive: true });
    window.addEventListener('touchend', handleTouchEnd);
    window.addEventListener('touchcancel', handleTouchEnd);

    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('keyup', handleKeyUp);
      gl.domElement.removeEventListener('mousedown', handleMouseDown);
      window.removeEventListener('mouseup', handleMouseUp);
      window.removeEventListener('mousemove', handleMouseMove);
      gl.domElement.removeEventListener('touchstart', handleTouchStart);
      window.removeEventListener('touchmove', handleTouchMove);
      window.removeEventListener('touchend', handleTouchEnd);
      window.removeEventListener('touchcancel', handleTouchEnd);
    };
  }, [hoveredBedId, hoveredStationId, isTabletOpen, openBedInspection, onOpenAnatomyLab, gl]);

  useFrame((_, delta) => {
    if (isTabletOpen) return;

    // Consumir deltas táctiles acumulados desde la zona de rotación táctil
    const touchLook = useSpatialStore.getState().consumeTouchLookDelta();
    if (touchLook.dx !== 0 || touchLook.dy !== 0) {
      const touchSensitivity = 0.0035;
      yawRef.current -= touchLook.dx * touchSensitivity;
      pitchRef.current = Math.max(
        -Math.PI / 2.3,
        Math.min(Math.PI / 3, pitchRef.current - touchLook.dy * touchSensitivity)
      );
    }

    const touchInput = useSpatialStore.getState().touchInput;
    const isSprinting =
      keysRef.current['ShiftLeft'] ||
      keysRef.current['ShiftRight'] ||
      touchInput.isSprinting;

    // Vectores direccionales relativos al ángulo de mirada horizontal
    const forward = new THREE.Vector3(-Math.sin(yawRef.current), 0, -Math.cos(yawRef.current));
    const right = new THREE.Vector3(Math.cos(yawRef.current), 0, -Math.sin(yawRef.current));

    const inputDir = new THREE.Vector3(0, 0, 0);

    if (keysRef.current['KeyW'] || keysRef.current['ArrowUp']) inputDir.add(forward);
    if (keysRef.current['KeyS'] || keysRef.current['ArrowDown']) inputDir.sub(forward);
    if (keysRef.current['KeyA'] || keysRef.current['ArrowLeft']) inputDir.sub(right);
    if (keysRef.current['KeyD'] || keysRef.current['ArrowRight']) inputDir.add(right);

    // Entrada análoga desde el joystick virtual táctil
    if (Math.abs(touchInput.moveX) > 0.04 || Math.abs(touchInput.moveY) > 0.04) {
      inputDir.addScaledVector(forward, touchInput.moveY);
      inputDir.addScaledVector(right, touchInput.moveX);
    }

    const hasInput = inputDir.lengthSq() > 0.001;
    if (hasInput && inputDir.lengthSq() > 1.0) {
      inputDir.normalize();
    }

    // 1. Inercia biomecánica y aceleración suave
    const targetSpeed = hasInput ? (isSprinting ? 5.8 : 3.2) : 0.0;
    const targetVelocity = inputDir.clone().multiplyScalar(targetSpeed);

    // Tasa de aceleración (arranque rápido y frenado suave orgánico)
    const accelRate = hasInput ? 13.0 : 9.5;
    velocityRef.current.lerp(targetVelocity, Math.min(1.0, accelRate * delta));

    const currentSpeed = velocityRef.current.length();
    currentSpeedRef.current = currentSpeed;
    isSprintingRef.current = isSprinting;

    // 2. Desplazamiento y resolución de colisiones físicas
    if (currentSpeed > 0.005) {
      const prevX = positionRef.current.x;
      const prevZ = positionRef.current.z;

      positionRef.current.x += velocityRef.current.x * delta;
      positionRef.current.z += velocityRef.current.z * delta;

      // 2A. Confinamiento perimetral del campus hospitalario
      if (positionRef.current.x < -35.0) {
        positionRef.current.x = -35.0;
        velocityRef.current.x = 0;
      } else if (positionRef.current.x > 11.2) {
        positionRef.current.x = 11.2;
        velocityRef.current.x = 0;
      }

      // 2B. Colisión física con el Muro de Fachada Oeste (X = -12.0) y Portal de Puertas Abiertas (Z en [-1.55, 1.55])
      const inDoorwayZ = Math.abs(positionRef.current.z) <= 1.55;
      if (!inDoorwayZ) {
        if (prevX <= -12.45 && positionRef.current.x > -12.45) {
          positionRef.current.x = -12.45;
          velocityRef.current.x = 0;
        } else if (prevX >= -11.55 && positionRef.current.x < -11.55) {
          positionRef.current.x = -11.55;
          velocityRef.current.x = 0;
        }
      }

      // 2C. Límites laterales Z según zona
      if (positionRef.current.x > -12.45 && positionRef.current.x < -11.55) {
        positionRef.current.z = Math.max(-1.55, Math.min(1.55, positionRef.current.z));
      } else if (positionRef.current.x >= -11.55) {
        if (positionRef.current.z < -7.8 || positionRef.current.z > 7.8) {
          positionRef.current.z = Math.max(-7.8, Math.min(7.8, positionRef.current.z));
          velocityRef.current.z = 0;
        }
      } else {
        if (positionRef.current.z < -16.0 || positionRef.current.z > 16.0) {
          positionRef.current.z = Math.max(-16.0, Math.min(16.0, positionRef.current.z));
          velocityRef.current.z = 0;
        }
      }

      // 2D. Resolución AABB para mobiliario clínico, camas y central de enfermería con deslizamiento
      for (const box of HOSPITAL_OBSTACLES) {
        if (
          positionRef.current.x >= box.minX &&
          positionRef.current.x <= box.maxX &&
          positionRef.current.z >= box.minZ &&
          positionRef.current.z <= box.maxZ
        ) {
          const overlapLeft = positionRef.current.x - box.minX;
          const overlapRight = box.maxX - positionRef.current.x;
          const overlapBottom = positionRef.current.z - box.minZ;
          const overlapTop = box.maxZ - positionRef.current.z;

          const minOverlapX = Math.min(overlapLeft, overlapRight);
          const minOverlapZ = Math.min(overlapBottom, overlapTop);

          if (minOverlapX < minOverlapZ) {
            positionRef.current.x = prevX;
            velocityRef.current.x = 0;
          } else {
            positionRef.current.z = prevZ;
            velocityRef.current.z = 0;
          }
        }
      }
    }

    // 3. Bamboleo natural del paso (Head Bobbing) y respiración
    const isRunning = isSprinting && currentSpeed > 3.4;
    const speedRatio = Math.min(1.0, currentSpeed / 5.8);

    let targetBobY = 0;
    let targetBobSway = 0;
    let targetBobRoll = 0;

    if (currentSpeed > 0.12) {
      // Cadencia: ~1.4 pasos/s caminando (8.8 rad/s), ~2.2 pasos/s corriendo (13.8 rad/s)
      const stepCadence = isRunning ? 13.8 : 8.8;
      bobTimerRef.current += stepCadence * delta;

      const ampY = isRunning ? 0.038 : 0.020;
      const ampSway = isRunning ? 0.016 : 0.009;
      const ampRoll = isRunning ? 0.012 : 0.006;

      // Oscilación vertical en cada pisada
      targetBobY = Math.sin(bobTimerRef.current) * ampY * speedRatio;
      // Balanceo lateral biomecánico (un ciclo por cada dos pasos)
      targetBobSway = Math.cos(bobTimerRef.current * 0.5) * ampSway * speedRatio;
      targetBobRoll = Math.cos(bobTimerRef.current * 0.5) * ampRoll * speedRatio;
    } else {
      // Respiración sutil en reposo
      idleTimerRef.current += delta * 1.5;
      targetBobY = Math.sin(idleTimerRef.current) * 0.0025;
    }

    // Suavizado dinámico de transiciones
    currentBobYRef.current = THREE.MathUtils.lerp(currentBobYRef.current, targetBobY, Math.min(1.0, 14.0 * delta));
    currentBobSwayRef.current = THREE.MathUtils.lerp(currentBobSwayRef.current, targetBobSway, Math.min(1.0, 12.0 * delta));
    currentBobRollRef.current = THREE.MathUtils.lerp(currentBobRollRef.current, targetBobRoll, Math.min(1.0, 12.0 * delta));

    // 4. Posicionamiento dinámico de la cámara según el modo activo (3ª Persona / 1ª Persona)
    if (cameraMode === 'third-person') {
      // Punto de enfoque en la espalda superior / nuca del médico (Z = 1.44m)
      const lookTarget = new THREE.Vector3(
        positionRef.current.x,
        1.44,
        positionRef.current.z
      );
      const camDistance = 2.45;
      const cosP = Math.cos(pitchRef.current);
      const sinP = Math.sin(pitchRef.current);

      // Posición orbital detrás del médico en dirección opuesta al vector de mirada
      const camPos = new THREE.Vector3(
        lookTarget.x + Math.sin(yawRef.current) * cosP * camDistance,
        Math.max(0.35, lookTarget.y - sinP * camDistance + 0.22),
        lookTarget.z + Math.cos(yawRef.current) * cosP * camDistance
      );

      camera.position.copy(camPos);
      camera.lookAt(lookTarget);
    } else {
      // Modo Primera Persona inmersiva con cinemática biomecánica y cuerpo propio visible (True First Person)
      const eyePosition = positionRef.current.clone();
      // Ojos anatómicos ubicados 8 cm adelante del eje corporal
      eyePosition.addScaledVector(forward, 0.08);
      eyePosition.y = 1.62 + currentBobYRef.current;
      eyePosition.addScaledVector(right, currentBobSwayRef.current);

      camera.position.copy(eyePosition);
      camera.rotation.set(0, 0, 0);
      camera.rotation.order = 'YXZ';
      camera.rotation.y = yawRef.current;
      camera.rotation.x = pitchRef.current;
      camera.rotation.z = currentBobRollRef.current;
    }

    // Sincronizar posición con el store
    setPlayerTransform(
      [positionRef.current.x, positionRef.current.y, positionRef.current.z],
      yawRef.current
    );

    // Detección de proximidad a las camas (radio de 2.8 m)
    let closestBedId: string | null = null;
    let minDistance = 2.8;

    for (const bed of beds) {
      const dist = Math.hypot(
        positionRef.current.x - bed.position[0],
        positionRef.current.z - bed.position[2]
      );
      if (dist < minDistance) {
        minDistance = dist;
        closestBedId = bed.id;
      }
    }

    if (closestBedId !== hoveredBedId) {
      setHoveredBed(closestBedId);
    }

    // Detección de proximidad a la Estación de Anatomía 3D (radio de 2.8 m)
    const anatomyDist = Math.hypot(
      positionRef.current.x - ANATOMY_STATION_POS[0],
      positionRef.current.z - ANATOMY_STATION_POS[2]
    );
    const nextStation = anatomyDist < 2.8 ? 'anatomy_lab' : null;
    if (nextStation !== hoveredStationId) {
      setHoveredStation(nextStation);
    }
  });

  return (
    <DoctorCharacter
      positionRef={positionRef}
      yawRef={yawRef}
      currentSpeedRef={currentSpeedRef}
      isSprintingRef={isSprintingRef}
      cameraMode={cameraMode}
      visible={true}
    />
  );
};

export default CharacterController;
