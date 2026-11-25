import React, { useMemo, useRef, useEffect } from 'react';
import { useGLTF } from '@react-three/drei';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

/**
 * Escenario de Alta Fidelidad del Pabellón Hospitalario
 * Carga hospital_ward.glb con sombras PBR reales, iluminación clínica balanceada
 * y animaciones diegéticas en tiempo real (balizas estroboscópicas SVA y alarmas UCI).
 */
export const HospitalWardScene: React.FC = () => {
  const { scene } = useGLTF('/models/hospital_ward.glb');
  const clonedScene = useMemo(() => scene.clone(true), [scene]);

  const sirenRedMatRef = useRef<THREE.MeshStandardMaterial | null>(null);
  const sirenBlueMatRef = useRef<THREE.MeshStandardMaterial | null>(null);
  const redLightRef = useRef<THREE.PointLight | null>(null);
  const blueLightRef = useRef<THREE.PointLight | null>(null);
  const shockAlarmMatsRef = useRef<THREE.MeshStandardMaterial[]>([]);

  useEffect(() => {
    if (!clonedScene || typeof clonedScene.traverse !== 'function') return;
    const alarmMats: THREE.MeshStandardMaterial[] = [];

    clonedScene.traverse((child) => {
      if (!(child instanceof THREE.Mesh)) return;

      const name = child.name || '';
      const isGlass =
        name.includes('Glass') ||
        name.includes('Window') ||
        name.includes('Windshield') ||
        name.includes('O2Mask') ||
        name.includes('Rotameter') ||
        name.includes('Canister') ||
        name.includes('WaterCup');

      const isEmissiveOnly =
        name.includes('Troffer_LED') ||
        name.includes('Downlight') ||
        name.includes('ScreenPlane') ||
        name.includes('3DText');

      // Habilitar proyección y recepción de sombras físicas en toda la arquitectura y mobiliario
      child.castShadow = !isGlass && !isEmissiveOnly && !name.includes('Floor') && !name.includes('Asphalt') && !name.includes('Lawn') && !name.includes('Ceiling');
      child.receiveShadow = !isEmissiveOnly;

      // Clonar materiales de balizas y alarmas para animación independiente sin mutar materiales compartidos
      if (name === 'Amb_SirenRed' && child.material instanceof THREE.MeshStandardMaterial) {
        const mat = child.material.clone();
        child.material = mat;
        sirenRedMatRef.current = mat;
      } else if (name === 'Amb_SirenBlue' && child.material instanceof THREE.MeshStandardMaterial) {
        const mat = child.material.clone();
        child.material = mat;
        sirenBlueMatRef.current = mat;
      } else if ((name === 'Bed_01_AlarmLamp' || name === 'Bed_02_AlarmLamp') && child.material instanceof THREE.MeshStandardMaterial) {
        const mat = child.material.clone();
        child.material = mat;
        alarmMats.push(mat);
      }
    });

    shockAlarmMatsRef.current = alarmMats;
  }, [clonedScene]);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();

    // Patrón estroboscópico de doble destello realista para Ambulancia SVA (ciclo 0.9s)
    const cycle = t % 0.9;
    const redFlash =
      (cycle >= 0.0 && cycle < 0.09) || (cycle >= 0.16 && cycle < 0.25) ? 1.0 : 0.15;
    const blueFlash =
      (cycle >= 0.45 && cycle < 0.54) || (cycle >= 0.61 && cycle < 0.70) ? 1.0 : 0.15;

    if (sirenRedMatRef.current) {
      sirenRedMatRef.current.emissiveIntensity = 0.6 + redFlash * 5.2;
    }
    if (sirenBlueMatRef.current) {
      sirenBlueMatRef.current.emissiveIntensity = 0.6 + blueFlash * 5.2;
    }
    if (redLightRef.current) {
      redLightRef.current.intensity = redFlash * 6.0;
    }
    if (blueLightRef.current) {
      blueLightRef.current.intensity = blueFlash * 6.0;
    }

    // Pulso rítmico clínico en las balizas de Código Rojo (Boxes de Choque 1 y 2)
    const alarmPulse = 1.4 + (Math.sin(t * 4.5) * 0.5 + 0.5) * 2.8;
    for (const mat of shockAlarmMatsRef.current) {
      mat.emissiveIntensity = alarmPulse;
    }
  });

  return (
    <group name="hospital_ward_root">
      <primitive object={clonedScene} />

      {/* Luces puntuales estériles calibradas sobre bahías clínicas y corredor (sin quemar blancos) */}
      {[-7, 0, 7].map((x) =>
        [-5, 0, 5].map((z) => (
          <pointLight
            key={`light_${x}_${z}`}
            position={[x, 3.45, z]}
            intensity={4.2}
            distance={13}
            decay={2.0}
            color="#f8fafc"
          />
        ))
      )}

      {/* Iluminación focalizada de lámparas cialíticas en Boxes de Choque 1 y 2 */}
      <pointLight position={[-7, 2.75, -5.2]} intensity={3.2} distance={6.5} decay={2.0} color="#ffffff" />
      <pointLight position={[-7, 2.75, 5.2]} intensity={3.2} distance={6.5} decay={2.0} color="#ffffff" />

      {/* Iluminación bajo la marquesina exterior de Urgencias y umbral de puertas abiertas */}
      <pointLight position={[-15.5, 3.25, 0]} intensity={7.0} distance={14} decay={1.8} color="#f8fafc" />
      <pointLight position={[-12.0, 2.55, 0]} intensity={5.5} distance={10} decay={1.8} color="#e0f2fe" />

      {/* Iluminación sobre central de enfermería al fondo Este */}
      <pointLight position={[9.5, 3.25, 0]} intensity={5.5} distance={10} decay={1.9} color="#f0f9ff" />

      {/* Luces estroboscópicas dinámicas de la Ambulancia SVA (X=-21.8, Y=2.85, Z=5.55 en espacio Three.js) */}
      <pointLight ref={redLightRef} position={[-22.2, 2.95, 5.55]} intensity={0} distance={9} decay={2.0} color="#ef4444" />
      <pointLight ref={blueLightRef} position={[-21.4, 2.95, 5.55]} intensity={0} distance={9} decay={2.0} color="#06b6d4" />
    </group>
  );
};

useGLTF.preload('/models/hospital_ward.glb');

export default HospitalWardScene;
