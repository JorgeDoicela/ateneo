import React from 'react';
import { Html } from '@react-three/drei';
import { HeartPulse } from 'lucide-react';

interface AnatomyStationBadgeProps {
  position: [number, number, number];
  isHovered: boolean;
  onClick: () => void;
}

export const AnatomyStationBadge: React.FC<AnatomyStationBadgeProps> = ({
  position,
  isHovered,
  onClick,
}) => {
  return (
    <Html
      position={[position[0], 2.38, position[2]]}
      center
      distanceFactor={10}
      zIndexRange={[10, 0]}
    >
      <button
        type="button"
        onClick={onClick}
        className={`flex items-center gap-2 px-3.5 py-1.5 rounded-full border backdrop-blur-md transition-all cursor-pointer whitespace-nowrap shadow-md ${
          isHovered
            ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-white/60 scale-105'
            : 'bg-white/92 text-slate-900 border-blue-200/80 hover:border-blue-400'
        }`}
      >
        <HeartPulse
          className={`w-4 h-4 shrink-0 ${isHovered ? 'text-white' : 'text-[#0b57d0]'}`}
        />
        <span className="text-xs font-semibold tracking-tight">
          Anatomía 3D — Corazón y Pulmones
        </span>
      </button>
    </Html>
  );
};

export default AnatomyStationBadge;
