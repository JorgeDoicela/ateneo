import { useEffect, useRef, useState, type RefObject } from 'react';

export interface UseSmartNavbarScrollOptions {
  /** Referencia al elemento <header> para impedir el ocultamiento si tiene foco o interacción activa */
  headerRef: RefObject<HTMLElement | null>;
  /** Fuerza visibilidad (p. ej. búsqueda móvil o modal abierto) */
  forceVisible?: boolean;
  /** Clave reactiva (p. ej. pathname) que restablece la cabecera a visible al navegar */
  resetKey?: string;
  /** Distancia desde el tope superior en la que el header siempre permanece visible (px) */
  topThreshold?: number;
  /** Desplazamiento descendente acumulado mínimo para ocultar el header (px) */
  hideDelta?: number;
  /** Desplazamiento ascendente acumulado mínimo para revelar el header (px) */
  showDelta?: number;
}

export interface UseSmartNavbarScrollResult {
  isVisible: boolean;
  isElevated: boolean;
}

/**
 * Hook reutilizable de cabecera inteligente (Smart Headroom Pattern):
 * - Oculta la barra al hacer scroll descendente fuera de la zona superior segura.
 * - La revela de inmediato al hacer scroll ascendente.
 * - Nunca se oculta si el usuario tiene el foco dentro del header (búsqueda/teclado/menús) o hover activo.
 * - Usa listeners passive + requestAnimationFrame para garantizar 60 FPS sin reflows.
 */
export function useSmartNavbarScroll({
  headerRef,
  forceVisible = false,
  resetKey,
  topThreshold = 64,
  hideDelta = 12,
  showDelta = 8,
}: UseSmartNavbarScrollOptions): UseSmartNavbarScrollResult {
  const [isVisible, setIsVisible] = useState<boolean>(true);
  const [isElevated, setIsElevated] = useState<boolean>(false);

  const lastScrollYRef = useRef<number>(0);
  const accumulatedDeltaRef = useRef<number>(0);
  const lastDirectionRef = useRef<'up' | 'down' | null>(null);
  const isHoveredRef = useRef<boolean>(false);
  const isScheduledRef = useRef<boolean>(false);
  const rafIdRef = useRef<number | null>(null);

  // Restablecer visibilidad al navegar a una nueva ruta o al activar forceVisible
  useEffect(() => {
    setIsVisible(true);
    accumulatedDeltaRef.current = 0;
    lastDirectionRef.current = null;
    if (typeof window !== 'undefined') {
      const y = Math.max(0, window.scrollY || 0);
      lastScrollYRef.current = y;
      setIsElevated(y > 8);
    }
  }, [resetKey, forceVisible]);

  // Detectar hover y foco dentro del header para no ocultarlo mientras el usuario interactúa
  useEffect(() => {
    const el = headerRef.current;
    if (!el) return;

    const handlePointerEnter = () => {
      isHoveredRef.current = true;
    };
    const handlePointerLeave = () => {
      isHoveredRef.current = false;
    };
    const handleFocusIn = () => {
      setIsVisible(true);
    };

    el.addEventListener('pointerenter', handlePointerEnter);
    el.addEventListener('pointerleave', handlePointerLeave);
    el.addEventListener('focusin', handleFocusIn);

    return () => {
      el.removeEventListener('pointerenter', handlePointerEnter);
      el.removeEventListener('pointerleave', handlePointerLeave);
      el.removeEventListener('focusin', handleFocusIn);
    };
  }, [headerRef]);

  useEffect(() => {
    if (typeof window === 'undefined') return;

    lastScrollYRef.current = Math.max(0, window.scrollY || 0);

    const evaluateScroll = () => {
      isScheduledRef.current = false;
      rafIdRef.current = null;
      const currentY = Math.max(0, window.scrollY || 0);
      const prevY = lastScrollYRef.current;
      const delta = currentY - prevY;
      lastScrollYRef.current = currentY;

      setIsElevated(currentY > 8);

      // Zona segura superior o bloqueo explícito de visibilidad
      const hasInternalFocus = Boolean(
        headerRef.current &&
          document.activeElement &&
          headerRef.current.contains(document.activeElement)
      );

      if (forceVisible || currentY <= topThreshold || hasInternalFocus || isHoveredRef.current) {
        accumulatedDeltaRef.current = 0;
        lastDirectionRef.current = null;
        setIsVisible(true);
        return;
      }

      if (delta === 0) return;

      const direction: 'up' | 'down' = delta > 0 ? 'down' : 'up';
      if (direction !== lastDirectionRef.current) {
        accumulatedDeltaRef.current = 0;
        lastDirectionRef.current = direction;
      }
      accumulatedDeltaRef.current += Math.abs(delta);

      if (direction === 'down' && accumulatedDeltaRef.current >= hideDelta) {
        setIsVisible(false);
        accumulatedDeltaRef.current = 0;
      } else if (direction === 'up' && accumulatedDeltaRef.current >= showDelta) {
        setIsVisible(true);
        accumulatedDeltaRef.current = 0;
      }
    };

    const handleScroll = () => {
      if (isScheduledRef.current) return;
      isScheduledRef.current = true;
      rafIdRef.current = window.requestAnimationFrame(evaluateScroll);
    };

    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', handleScroll);
      isScheduledRef.current = false;
      if (rafIdRef.current !== null) {
        window.cancelAnimationFrame(rafIdRef.current);
        rafIdRef.current = null;
      }
    };
  }, [headerRef, forceVisible, topThreshold, hideDelta, showDelta]);

  return { isVisible, isElevated };
}

export default useSmartNavbarScroll;
