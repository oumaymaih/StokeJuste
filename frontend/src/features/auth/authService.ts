const BASE_URL: string = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
const API_URL = BASE_URL.replace(/\/+$/, "").replace(/\/api$/, "") + "/api";

const TOKEN_KEY = "stockjuste_token";
const NAME_KEY = "stockjuste_nom";

export type RegisterPayload = {
  nom_complet: string;
  email: string;
  telephone: string;
  mot_de_passe: string;
  nom_commercial: string;
  type_commerce: string;
  adresse: string;
  ville: string;
};

async function request<T>(path: string, body: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("Le serveur ne répond pas. Vérifiez que le backend est lancé.");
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

export async function login(email: string, motDePasse: string, remember: boolean) {
  const data = await request<{ access_token: string; nom_complet: string }>(
    "/auth/login",
    { email, mot_de_passe: motDePasse }
  );
  const store = remember ? localStorage : sessionStorage;
  store.setItem(TOKEN_KEY, data.access_token);
  store.setItem(NAME_KEY, data.nom_complet);
}

export function register(payload: RegisterPayload) {
  return request<{ id_commercant: string; id_commerce: string }>("/auth/register", payload);
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY) ?? sessionStorage.getItem(TOKEN_KEY);
}

export function getUserName(): string {
  return localStorage.getItem(NAME_KEY) ?? sessionStorage.getItem(NAME_KEY) ?? "";
}

export function isAuthenticated(): boolean {
  return getToken() !== null;
}

export function logout() {
  [localStorage, sessionStorage].forEach((s) => {
    s.removeItem(TOKEN_KEY);
    s.removeItem(NAME_KEY);
  });
}
export function forgotPassword(email: string) {
  return request<{ message: string }>("/auth/forgot-password", { email });
}

export function resetPassword(token: string, motDePasse: string) {
  return request<{ message: string }>("/auth/reset-password", {
    token,
    mot_de_passe: motDePasse,
  });
}
export function setUserName(name: string) {
  if (localStorage.getItem(TOKEN_KEY)) localStorage.setItem(NAME_KEY, name);
  else sessionStorage.setItem(NAME_KEY, name);
}