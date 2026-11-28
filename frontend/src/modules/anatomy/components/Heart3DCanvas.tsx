import React from 'react';
import Organ3DCanvas from './Organ3DCanvas';

/**
 * Alias de compatibilidad hacia Organ3DCanvas parametrizado en 'heart'.
 */
export const Heart3DCanvas: React.FC = () => <Organ3DCanvas organId="heart" />;

export default Heart3DCanvas;
