import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, act } from '@testing-library/react';
import { useRef } from 'react';
import { useSmartNavbarScroll } from '../core/hooks/useSmartNavbarScroll';

function TestHeader({
  forceVisible = false,
  resetKey = '/cases',
}: {
  forceVisible?: boolean;
  resetKey?: string;
}) {
  const ref = useRef<HTMLElement | null>(null);
  const { isVisible, isElevated } = useSmartNavbarScroll({
    headerRef: ref,
    forceVisible,
    resetKey,
  });

  return (
    <header
      ref={ref}
      data-testid="smart-header"
      data-visible={String(isVisible)}
      data-elevated={String(isElevated)}
    >
      <input data-testid="search-input" />
    </header>
  );
}

function simulateScroll(y: number) {
  Object.defineProperty(window, 'scrollY', {
    writable: true,
    configurable: true,
    value: y,
  });
  window.dispatchEvent(new Event('scroll'));
}

describe('useSmartNavbarScroll', () => {
  beforeEach(() => {
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((cb) => {
      cb(performance.now());
      return 1;
    });
    vi.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => undefined);
    simulateScroll(0);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('permanece visible en la zona superior segura (<= 64px)', () => {
    render(<TestHeader />);
    const header = screen.getByTestId('smart-header');
    expect(header.dataset.visible).toBe('true');

    act(() => simulateScroll(40));
    expect(header.dataset.visible).toBe('true');
    expect(header.dataset.elevated).toBe('true');
  });

  it('se oculta al bajar superando topThreshold y reaparece al subir', () => {
    render(<TestHeader />);
    const header = screen.getByTestId('smart-header');

    act(() => simulateScroll(120));
    expect(header.dataset.visible).toBe('false');

    act(() => simulateScroll(95));
    expect(header.dataset.visible).toBe('true');
  });

  it('no se oculta si el foco está dentro del header o si forceVisible está activo', () => {
    const { rerender } = render(<TestHeader />);
    const header = screen.getByTestId('smart-header');
    const input = screen.getByTestId('search-input');

    input.focus();
    act(() => simulateScroll(180));
    expect(header.dataset.visible).toBe('true');

    input.blur();
    rerender(<TestHeader forceVisible />);
    act(() => simulateScroll(260));
    expect(header.dataset.visible).toBe('true');
  });

  it('se restablece a visible al cambiar de ruta (resetKey)', () => {
    const { rerender } = render(<TestHeader resetKey="/cases" />);
    const header = screen.getByTestId('smart-header');

    act(() => simulateScroll(150));
    expect(header.dataset.visible).toBe('false');

    rerender(<TestHeader resetKey="/anatomy/heart" />);
    expect(header.dataset.visible).toBe('true');
  });
});
