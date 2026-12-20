import { useEffect, useRef } from "react";
import { api, type LiveEvent } from "../api";

/** Appelle `onEvent` à chaque événement temps réel (WebSocket ou mode démo). */
export function useLiveEvents(onEvent: (e: LiveEvent) => void) {
  const ref = useRef(onEvent);
  ref.current = onEvent;
  useEffect(() => api.subscribe((e) => ref.current(e)), []);
}
