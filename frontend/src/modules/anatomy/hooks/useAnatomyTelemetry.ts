import { useCallback, useEffect, useRef } from 'react';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { sendAnatomyTelemetryBatch } from '../api/anatomyApi';
import type { AnatomyTelemetryEventPayload } from '../types/anatomy';

function createSessionId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `anat_${crypto.randomUUID().slice(0, 16)}`;
  }
  return `anat_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

/**
 * Hook de Telemetría Espacial para Investigación en IA y Educación Médica.
 * Captura tiempos de permanencia (dwell_ms) por estructura, uso de despiece, aislamiento,
 * corte transversal, consultas al tutor socrático y resultados del Quiz 3D en lotes no bloqueantes.
 */
export function useAnatomyTelemetry() {
  const sessionIdRef = useRef<string>(createSessionId());
  const queueRef = useRef<AnatomyTelemetryEventPayload[]>([]);
  const lastStructureRef = useRef<{ id: string | null; enteredAt: number }>({
    id: null,
    enteredAt: Date.now(),
  });

  const activeOrganId = useAnatomyStore((s) => s.activeOrganId);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const explodeAmount = useAnatomyStore((s) => s.explodeAmount);
  const cutawayActive = useAnatomyStore((s) => s.cutawayActive);
  const isolateSelected = useAnatomyStore((s) => s.isolateSelected);
  const pathologyMode = useAnatomyStore((s) => s.pathologyMode);

  const flush = useCallback(() => {
    if (queueRef.current.length === 0) return;
    const batch = queueRef.current.splice(0, queueRef.current.length);
    void sendAnatomyTelemetryBatch(batch);
  }, []);

  const recordEvent = useCallback(
    (
      eventType: AnatomyTelemetryEventPayload['event_type'],
      extra?: Partial<
        Pick<
          AnatomyTelemetryEventPayload,
          'structure_id' | 'dwell_ms' | 'is_correct' | 'score' | 'metadata'
        >
      >
    ) => {
      const state = useAnatomyStore.getState();
      queueRef.current.push({
        session_id: sessionIdRef.current,
        organ_id: state.activeOrganId,
        event_type: eventType,
        structure_id: extra?.structure_id ?? state.selectedStructureId,
        explode_amount: Number(state.explodeAmount.toFixed(2)),
        cutaway_active: state.cutawayActive,
        isolate_active: state.isolateSelected,
        pathology_mode: state.pathologyMode,
        socratic_mode: state.socraticMode,
        dwell_ms: extra?.dwell_ms ?? null,
        is_correct: extra?.is_correct ?? null,
        score: extra?.score ?? null,
        metadata: extra?.metadata,
      });

      if (queueRef.current.length >= 6) {
        flush();
      }
    },
    [flush]
  );

  // Registro de inicio de sesión y flush periódico/al desmontar
  useEffect(() => {
    recordEvent('session_start');
    const timer = window.setInterval(flush, 15000);
    return () => {
      window.clearInterval(timer);
      const prev = lastStructureRef.current;
      if (prev.id) {
        const dwell = Date.now() - prev.enteredAt;
        if (dwell >= 400) {
          recordEvent('structure_dwell', { structure_id: prev.id, dwell_ms: dwell });
        }
      }
      flush();
    };
  }, [flush, recordEvent]);

  // Medir tiempo de inspección (dwell_ms) cada vez que cambia la estructura seleccionada
  useEffect(() => {
    const now = Date.now();
    const prev = lastStructureRef.current;
    if (prev.id && prev.id !== selectedStructureId) {
      const dwell = now - prev.enteredAt;
      if (dwell >= 400) {
        recordEvent('structure_dwell', { structure_id: prev.id, dwell_ms: dwell });
      }
    }
    if (selectedStructureId && selectedStructureId !== prev.id) {
      recordEvent('structure_select', { structure_id: selectedStructureId });
    }
    lastStructureRef.current = { id: selectedStructureId, enteredAt: now };
  }, [selectedStructureId, recordEvent]);

  // Registrar cambios en herramientas cognitivas espaciales
  useEffect(() => {
    if (explodeAmount > 0) {
      recordEvent('explode_change');
    }
  }, [explodeAmount, recordEvent]);

  useEffect(() => {
    if (isolateSelected) {
      recordEvent('isolate_toggle');
    }
  }, [isolateSelected, recordEvent]);

  useEffect(() => {
    if (cutawayActive) {
      recordEvent('cutaway_toggle');
    }
  }, [cutawayActive, recordEvent]);

  useEffect(() => {
    if (pathologyMode !== 'normal') {
      recordEvent('pathology_change');
    }
  }, [pathologyMode, recordEvent]);

  const prevOrganIdRef = useRef<string>(activeOrganId);

  useEffect(() => {
    if (prevOrganIdRef.current !== activeOrganId) {
      prevOrganIdRef.current = activeOrganId;
      recordEvent('organ_switch', { metadata: { organ_id: activeOrganId } });
    }
  }, [activeOrganId, recordEvent]);

  return { recordEvent, flush };
}
