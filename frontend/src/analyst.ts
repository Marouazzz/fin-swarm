import { useSyncExternalStore } from "react";

const KEY = "finswarm.analyst";
const EVENT = "finswarm-analyst";

export function saveAnalyst(name: string) {
  localStorage.setItem(KEY, name.trim());
  window.dispatchEvent(new Event(EVENT));
}

const subscribe = (notify: () => void) => {
  window.addEventListener(EVENT, notify);
  return () => window.removeEventListener(EVENT, notify);
};

/** Nom déclaré par l'analyste sur cet ordinateur. Ce n'est pas une connexion : il n'y a pas de mot de passe. */
export const useAnalyst = () => useSyncExternalStore(subscribe, () => localStorage.getItem(KEY) ?? "");
