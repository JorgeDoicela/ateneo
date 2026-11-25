import React, { useRef, useMemo, useEffect } from 'react';
import { useFrame } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import * as THREE from 'three';

interface DoctorCharacterProps {
  positionRef: React.RefObject<THREE.Vector3>;
  yawRef: React.RefObject<number>;
  currentSpeedRef: React.RefObject<number>;
  isSprintingRef: React.RefObject<boolean>;
  cameraMode?: 'first-person' | 'third-person';
  visible?: boolean;
}

export const DoctorCharacter: React.FC<DoctorCharacterProps> = ({
  positionRef,
  yawRef,
  currentSpeedRef,
  isSprintingRef,
  cameraMode = 'third-person',
  visible = true
}) => {
  const groupRef = useRef<THREE.Group>(null);
  const gltf = useGLTF('/models/doctor_character.glb');
  const clone = useMemo(() => gltf.scene.clone(true), [gltf.scene]);

  const walkTimerRef = useRef<number>(0);
  const idleTimerRef = useRef<number>(0);

  // Referencias directas a los pivotes cinemáticos anatómicos en la jerarquía del modelo
  const pivotsRef = useRef<{
    armL?: THREE.Object3D;
    armR?: THREE.Object3D;
    forearmL?: THREE.Object3D;
    forearmR?: THREE.Object3D;
    legL?: THREE.Object3D;
    legR?: THREE.Object3D;
    shinL?: THREE.Object3D;
    shinR?: THREE.Object3D;
    hips?: THREE.Object3D;
    head?: THREE.Object3D;
  }>({});

  useEffect(() => {
    pivotsRef.current = {
      armL: clone.getObjectByName('Doctor_Arm_L_Pivot'),
      armR: clone.getObjectByName('Doctor_Arm_R_Pivot'),
      forearmL: clone.getObjectByName('Doctor_Forearm_L_Pivot'),
      forearmR: clone.getObjectByName('Doctor_Forearm_R_Pivot'),
      legL: clone.getObjectByName('Doctor_Leg_L_Pivot'),
      legR: clone.getObjectByName('Doctor_Leg_R_Pivot'),
      shinL: clone.getObjectByName('Doctor_Shin_L_Pivot'),
      shinR: clone.getObjectByName('Doctor_Shin_R_Pivot'),
      hips: clone.getObjectByName('Doctor_Hips_Pivot'),
      head: clone.getObjectByName('Doctor_Head_Pivot')
    };

    clone.traverse((child) => {
      if ((child as THREE.Mesh).isMesh) {
        child.castShadow = true;
        child.receiveShadow = true;
      }
    });
  }, [clone]);

  useFrame((_, delta) => {
    if (!groupRef.current || !visible) return;

    const pos = positionRef.current;
    const yaw = yawRef.current ?? 0;
    const speed = currentSpeedRef.current ?? 0;
    const isSprinting = isSprintingRef.current ?? false;

    if (pos) {
      groupRef.current.position.set(pos.x, 0, pos.z);
      groupRef.current.rotation.y = yaw;
    }

    const { armL, armR, forearmL, forearmR, legL, legR, shinL, shinR, hips, head } = pivotsRef.current;

    // En Primera Persona (True First Person):
    // Se oculta el pivote cefálico para evitar intersección con el plano cercano de la cámara,
    // preservando visible la bata médica, estetoscopio, manos y extremidades inferiores.
    if (head) {
      head.visible = cameraMode !== 'first-person';
    }

    const isMoving = speed > 0.08;
    const maxSpeed = isSprinting ? 5.8 : 3.2;
    const speedFactor = Math.min(1.0, speed / maxSpeed);

    if (isMoving) {
      const cadence = isSprinting ? 13.4 : 8.6;
      walkTimerRef.current += delta * cadence;

      const phaseR = walkTimerRef.current;
      const phaseL = walkTimerRef.current + Math.PI;

      const legAmplitude = isSprinting ? 0.64 : 0.42;
      const kneeAmplitude = isSprinting ? 0.88 : 0.52;
      const armAmplitude = isSprinting ? 0.54 : 0.32;
      const elbowAmplitude = isSprinting ? 0.48 : 0.22;
      const baseElbowBend = isSprinting ? 0.42 * speedFactor + 0.10 : 0.12;

      // Muslos: rotación positiva en X lleva el muslo hacia adelante (-Z local)
      if (legL) legL.rotation.x = Math.sin(phaseL) * legAmplitude * speedFactor;
      if (legR) legR.rotation.x = Math.sin(phaseR) * legAmplitude * speedFactor;

      // Rodillas: flexión anatómica estrictamente hacia atrás (rotation.x <= 0) durante fase de balanceo
      if (shinL) {
        const swingL = Math.max(0, Math.cos(phaseL - 0.22));
        shinL.rotation.x = -(swingL * kneeAmplitude + 0.05) * speedFactor;
      }
      if (shinR) {
        const swingR = Math.max(0, Math.cos(phaseR - 0.22));
        shinR.rotation.x = -(swingR * kneeAmplitude + 0.05) * speedFactor;
      }

      // Hombros: balanceo cruzado opuesto a las piernas
      if (armL) armL.rotation.x = Math.sin(phaseR) * armAmplitude * speedFactor;
      if (armR) armR.rotation.x = Math.sin(phaseL) * armAmplitude * speedFactor;

      // Codos: flexión natural siempre hacia adelante (rotation.x >= 0)
      if (forearmL) {
        forearmL.rotation.x = baseElbowBend + Math.max(0, Math.sin(phaseR)) * elbowAmplitude * speedFactor;
      }
      if (forearmR) {
        forearmR.rotation.x = baseElbowBend + Math.max(0, Math.sin(phaseL)) * elbowAmplitude * speedFactor;
      }

      if (hips) {
        // Oscilación vertical doble por ciclo de marcha + ligera rotación pélvica e inclinación en carrera
        hips.position.y = 0.90 + Math.abs(Math.cos(phaseR)) * 0.020 * speedFactor;
        hips.rotation.y = Math.sin(phaseL) * 0.038 * speedFactor;
        hips.rotation.x = isSprinting ? -0.055 * speedFactor : -0.015 * speedFactor;
      }
    } else {
      // Reposo clínico: retorno suave con postura relajada natural en codos y respiración sutil
      idleTimerRef.current += delta * 1.5;
      const resetFactor = Math.min(1.0, 9.0 * delta);
      const idleBreath = Math.sin(idleTimerRef.current);

      if (legL) legL.rotation.x = THREE.MathUtils.lerp(legL.rotation.x, 0, resetFactor);
      if (legR) legR.rotation.x = THREE.MathUtils.lerp(legR.rotation.x, 0, resetFactor);
      if (shinL) shinL.rotation.x = THREE.MathUtils.lerp(shinL.rotation.x, -0.02, resetFactor);
      if (shinR) shinR.rotation.x = THREE.MathUtils.lerp(shinR.rotation.x, -0.02, resetFactor);
      if (armL) armL.rotation.x = THREE.MathUtils.lerp(armL.rotation.x, 0.02, resetFactor);
      if (armR) armR.rotation.x = THREE.MathUtils.lerp(armR.rotation.x, 0.02, resetFactor);
      if (forearmL) forearmL.rotation.x = THREE.MathUtils.lerp(forearmL.rotation.x, 0.11 + idleBreath * 0.01, resetFactor);
      if (forearmR) forearmR.rotation.x = THREE.MathUtils.lerp(forearmR.rotation.x, 0.11 + idleBreath * 0.01, resetFactor);

      if (hips) {
        const breathY = 0.90 + idleBreath * 0.0035;
        hips.position.y = THREE.MathUtils.lerp(hips.position.y, breathY, resetFactor);
        hips.rotation.y = THREE.MathUtils.lerp(hips.rotation.y, 0, resetFactor);
        hips.rotation.x = THREE.MathUtils.lerp(hips.rotation.x, 0, resetFactor);
      }
    }
  });

  return (
    <group ref={groupRef} visible={visible}>
      <primitive object={clone} />
    </group>
  );
};

useGLTF.preload('/models/doctor_character.glb');

export default DoctorCharacter;
