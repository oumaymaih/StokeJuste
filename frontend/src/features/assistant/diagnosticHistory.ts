import { getToken } from "../auth/authService";
import { isChatResponse, isUuid, type ChatResponse } from "./assistantApi";
export interface SavedDiagnostic { completedAt: string; response: ChatResponse }
const LIMIT = 20;
// Le JWT n'est jamais enregistré dans l'historique. Le décodage sert uniquement
// à isoler les clés locales, pas à autoriser un accès au serveur.
export function historyScope(): string | null {
  try {
    const token = getToken(); if (!token) return null;
    const payload = token.split(".")[1]; if (!payload) return null;
    const b64 = payload.replace(/-/g,"+").replace(/_/g,"/");
    const claims = JSON.parse(atob(b64.padEnd(Math.ceil(b64.length/4)*4,"=")));
    if (!isUuid(claims.sub) || !isUuid(claims.id_commerce) || typeof claims.exp !== "number" || claims.exp <= Date.now()/1000) return null;
    const api = (import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000/api").replace(/\/+$/, "");
    return `stockjuste:diagnostic:v1:${encodeURIComponent(api)}:${claims.sub.toLowerCase()}:${claims.id_commerce.toLowerCase()}`;
  } catch { return null; }
}
export function readHistory(scope: string | null): SavedDiagnostic[] {
  if (!scope) return [];
  try {
    const rows: unknown = JSON.parse(localStorage.getItem(scope) ?? "[]");
    if (!Array.isArray(rows)) return [];
    return rows.filter((r: unknown): r is SavedDiagnostic => {
      if (!r || typeof r !== "object") return false;
      const item = r as Partial<SavedDiagnostic>;
      return typeof item.completedAt === "string" && Number.isFinite(Date.parse(item.completedAt)) &&
        isChatResponse(item.response, "diagnostic_intelligent") && item.response.statut !== "erreur";
    }).sort((a,b)=>Date.parse(b.completedAt)-Date.parse(a.completedAt)).slice(0,LIMIT);
  } catch { return []; }
}
export function saveHistory(scope: string | null, rows: SavedDiagnostic[]): boolean {
  if (!scope || scope !== historyScope()) return false;
  try { if (rows.length) localStorage.setItem(scope,JSON.stringify(rows.slice(0,LIMIT))); else localStorage.removeItem(scope); return true; }
  catch { return false; }
}
export function addDiagnostic(scope: string | null, row: SavedDiagnostic): { rows: SavedDiagnostic[]; saved: boolean } {
  const rows = [row,...readHistory(scope).filter(r=>r.response.id_requete!==row.response.id_requete)].slice(0,LIMIT);
  return { rows, saved: saveHistory(scope,rows) };
}
