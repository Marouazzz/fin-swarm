import { useEffect } from "react";

/** Appelle `reload` toutes les `ms` millisecondes tant que `active` est vrai. */
export function usePolling(reload: () => Promise<void>, ms: number, active = true) {
  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => void reload(), ms);
    return () => window.clearInterval(timer);
  }, [reload, ms, active]);
}
