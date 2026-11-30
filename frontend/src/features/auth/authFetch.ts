import { getToken, logout } from "./authService";

const BASE_URL: string = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
const API_URL = BASE_URL.replace(/\/api\/?$/, "").replace(/\/$/, "") + "/api";

export async function apiFetch<T>(
  path: string,
  options: { method?: string; body?: unknown } = {}
): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: options.method ?? "GET",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${getToken() ?? ""}`,
      },
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new Error("Le serveur ne répond pas. Vérifiez que le backend est lancé.");
  }

  if (res.status === 401) {
    logout();
    window.location.href = "/connexion";
    throw new Error("Session expirée");
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = data?.detail;
    if (typeof detail === "string") throw new Error(detail);
    if (Array.isArray(detail)) throw new Error("Certaines informations sont invalides.");
    throw new Error("Une erreur est survenue.");
  }
  return data as T;
}