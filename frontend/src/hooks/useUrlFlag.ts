import { useEffect, useRef } from 'react';
import { useSearchParams } from 'react-router';

const ON = 'open';

// Keeps whether a panel is open in the address, so any link or button on any screen can open it.
export function useUrlFlag(name: string) {
  const [params, setParams] = useSearchParams();
  // A request can call turnOn when it ends, after the address has changed.
  const latest = useRef(params);
  useEffect(() => {
    latest.current = params;
  }, [params]);

  function turnOn() {
    const next = new URLSearchParams(latest.current);
    next.set(name, ON);
    // A new history entry, so the Back button closes the panel.
    setParams(next, { replace: latest.current.get(name) === ON });
  }

  function turnOff(state?: object) {
    const next = new URLSearchParams(latest.current);
    next.delete(name);
    setParams(next, { replace: true, state });
  }

  return { isOn: params.get(name) === ON, turnOn, turnOff };
}

export function makeFlagUrl(path: string, name: string): string {
  return `${path}?${name}=${ON}`;
}
