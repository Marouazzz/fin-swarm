export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Appelle le backend FastAPI (via le proxy de Vite) et renvoie le JSON. */
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let detail: unknown;
    try {
      detail = (await res.json()).detail;
    } catch {
      // Le proxy de Vite répond 500 sans JSON quand le backend est éteint.
      throw new ApiError(res.status, "Le backend ne répond pas. Vérifiez qu'il est démarré.");
    }
    throw new ApiError(res.status, typeof detail === "string" ? detail : "Une valeur saisie n'est pas valide.");
  }
  return (await res.json()) as T;
}
