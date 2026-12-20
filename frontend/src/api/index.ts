import { createHttpClient, type ApiClient } from "./client";
import { createMockClient } from "./mock";

/** Mode démo par défaut, tant que le backend n'est pas prêt. */
export const USE_MOCK = (import.meta.env.VITE_USE_MOCK ?? "true") !== "false";

const mock = USE_MOCK ? createMockClient() : null;

export const api: ApiClient = mock ?? createHttpClient();

/** Disponible uniquement en mode démo. */
export const resetDemo: (() => Promise<void>) | null = mock ? mock.resetDemo : null;

export * from "./types";
