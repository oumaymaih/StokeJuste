import { getToken } from "../auth/authService";

// Même URL de base que le service d'authentification StockJuste.
const API_URL = (import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000/api").replace(/\/+$/, "");

export type AssistantMode = "conversation_libre" | "conseil_contextuel" | "diagnostic_intelligent";
export interface ContexteAlerte {
  type_alerte: "peremption" | "perime";
  id_produit: string;
  id_lot: string;
}

export function isUuid(value: unknown): value is string {
  return typeof value === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
}

export type AssistantRoute = "a_determiner" | "accueil" | "hors_perimetre" | "clarification" | "metier";
export type StrategyId = "STR-001" | "STR-002" | "STR-003" | "STR-004" | "STR-005" | "STR-006" | "STR-007" | "STR-008" | "STR-009" | "STR-010";

export interface StrategieProposee {
  strategie_id: StrategyId;
  titre: string;
  statut: "piste_conditionnelle" | "piste_de_precaution";
  applicabilite_verifiee: false;
  autorisation_vente_ou_don: false;
  donnees_a_verifier: string[];
}

export interface ReferenceDocumentaire {
  source_id: StrategyId;
  titre: string;
  statut: "fiche_interne_approuvee_mvp";
  references_externes: { source_id: string; statut: "citee_non_verifiee" }[];
}

export interface LotDiagnostic {
  id_produit: string;
  id_lot: string;
  nom_produit: string | null;
  numero_lot: string | null;
  quantite_restante: number;
  date_peremption: string;
  jours_restants: number | null;
  niveau_risque: string | null;
  quantite_a_risque: string | null;
  valeur_a_risque_mad: string | null;
  prix_vente: string | null;
  est_actif: boolean | null;
}
export interface DiagnosticPublic {
  statut: "disponible" | "partiel";
  horizon_jours: 7;
  periode_ventes_jours: 30;
  limite_lots: 100;
  lots: LotDiagnostic[];
}

export interface ChatResponse {
  diagnostic?: DiagnosticPublic | null;
  id_requete: string;
  mode: AssistantMode;
  route: AssistantRoute;
  statut: "ok" | "degrade" | "erreur";
  reponse: string;
  strategies_proposees: StrategieProposee[];
  references: ReferenceDocumentaire[];
  vigilance_a_verifier: boolean | null;
  suspendre_pistes_commerciales: boolean | null;
  securite_certifiee: false;
  autorisation_vente_ou_don: false;
}

export class AssistantApiError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "AssistantApiError";
    this.status = status;
  }
}

const routes = new Set<string>(["a_determiner", "accueil", "hors_perimetre", "clarification", "metier"]);
const statuses = new Set<string>(["ok", "degrade", "erreur"]);
function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
function isNullableBoolean(value: unknown): boolean {
  return value === null || typeof value === "boolean";
}
function isStrategyId(value: unknown): value is StrategyId {
  return typeof value === "string" && /^STR-00[1-9]$|^STR-010$/.test(value);
}
function isStrategy(value: unknown): value is StrategieProposee {
  return isObject(value) && isStrategyId(value.strategie_id) && typeof value.titre === "string"
    && (value.statut === "piste_conditionnelle" || value.statut === "piste_de_precaution")
    && value.applicabilite_verifiee === false && value.autorisation_vente_ou_don === false
    && Array.isArray(value.donnees_a_verifier) && value.donnees_a_verifier.every((v: unknown) => typeof v === "string");
}
function isReference(value: unknown): value is ReferenceDocumentaire {
  return isObject(value) && isStrategyId(value.source_id) && typeof value.titre === "string"
    && value.statut === "fiche_interne_approuvee_mvp" && Array.isArray(value.references_externes)
    && value.references_externes.every((ref: unknown) => isObject(ref) && typeof ref.source_id === "string" && ref.statut === "citee_non_verifiee");
}
function isDiagnostic(value: unknown): value is DiagnosticPublic {
  if (!isObject(value) || !["disponible", "partiel"].includes(String(value.statut))
    || value.horizon_jours !== 7 || value.periode_ventes_jours !== 30 || value.limite_lots !== 100
    || !Array.isArray(value.lots) || value.lots.length > 100) return false;
  const ids = new Set<string>();
  const nullableText = (v: unknown) => v === null || typeof v === "string";
  const amount = (v: unknown) => v === null || (typeof v === "string" && v.trim() !== "" && Number.isFinite(Number(v)) && Number(v) >= 0 && Number(v) <= 1e15);
  return value.lots.every((r: unknown) => {
    if (!isObject(r) || !isUuid(r.id_produit) || !isUuid(r.id_lot) || ids.has(r.id_lot)
      || typeof r.quantite_restante !== "number" || !Number.isSafeInteger(r.quantite_restante) || r.quantite_restante <= 0
      || typeof r.date_peremption !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(r.date_peremption)
      || !(r.jours_restants === null || (typeof r.jours_restants === "number" && Number.isInteger(r.jours_restants) && r.jours_restants <= 7))
      || !nullableText(r.nom_produit) || !nullableText(r.numero_lot) || !nullableText(r.niveau_risque)
      || !amount(r.quantite_a_risque) || !amount(r.valeur_a_risque_mad) || !amount(r.prix_vente)
      || !isNullableBoolean(r.est_actif)) return false;
    ids.add(r.id_lot);
    return true;
  });
}
export function isChatResponse(value: unknown, mode: AssistantMode): value is ChatResponse {
  if (!isObject(value) || typeof value.id_requete !== "string" || value.mode !== mode
    || typeof value.route !== "string" || !routes.has(value.route)
    || typeof value.statut !== "string" || !statuses.has(value.statut)
    || typeof value.reponse !== "string" || !value.reponse.trim()
    || !Array.isArray(value.strategies_proposees) || !value.strategies_proposees.every(isStrategy)
    || !Array.isArray(value.references) || !value.references.every(isReference)
    || !isNullableBoolean(value.vigilance_a_verifier) || !isNullableBoolean(value.suspendre_pistes_commerciales)
    || value.securite_certifiee !== false || value.autorisation_vente_ou_don !== false) return false;
  if (value.diagnostic != null && (mode !== "diagnostic_intelligent" || value.route !== "metier" || !isDiagnostic(value.diagnostic))) return false;
  const ids = value.strategies_proposees.map((s: StrategieProposee) => s.strategie_id);
  const refs = value.references.map((r: ReferenceDocumentaire) => r.source_id);
  if (new Set(ids).size !== ids.length || new Set(refs).size !== refs.length || ids.length !== refs.length || !ids.every(id => refs.includes(id))) return false;
  if ((value.route !== "metier" || value.statut === "erreur") && ids.length > 0) return false;
  if ((value.vigilance_a_verifier === true || value.suspendre_pistes_commerciales === true) && value.strategies_proposees.some((s: StrategieProposee) => s.statut !== "piste_de_precaution" || !["STR-009", "STR-010"].includes(s.strategie_id))) return false;
  return true;
}

// V1 : chaque question est traitée indépendamment. Pas de données commerce
// ni d'historique envoyés, et aucune nouvelle gestion du JWT.
type ChatInput = { mode: "conversation_libre" | "diagnostic_intelligent"; question: string } | { mode: "conseil_contextuel"; question: string; contexte_alerte: ContexteAlerte };

async function envoyer(input: ChatInput, signal?: AbortSignal): Promise<ChatResponse> {
  const question = input.question;
  const texte = question.trim();
  if (!texte || [...texte].length > 6000) throw new AssistantApiError(422, "Saisissez une question de 1 à 6 000 caractères.");
  const token = getToken();
  if (!token) throw new AssistantApiError(401, "Votre session a expiré. Reconnectez-vous.");
  let response: Response;
  try {
    response = await fetch(`${API_URL}/assistant/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ ...input, question: texte }),
      cache: "no-store",
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new AssistantApiError(0, "Impossible de contacter le serveur. Vérifiez votre connexion et le backend.");
  }
  if (!response.ok) {
    const messages: Record<number, string> = {
      401: "Votre session a expiré ou est invalide. Reconnectez-vous.",
      403: "Vous n'êtes pas autorisé à accéder à cet assistant.",
      422: "La question est invalide. Vérifiez son contenu.",
      429: "Trop de requêtes. Réessayez dans quelques instants.",
      503: "L'assistant est occupé ou temporairement indisponible. Réessayez dans quelques instants.",
    };
    throw new AssistantApiError(response.status, messages[response.status] ?? "Une erreur est survenue côté serveur.");
  }
  const data: unknown = await response.json().catch(() => null);
  if (!isChatResponse(data, input.mode)) throw new AssistantApiError(502, "La réponse du serveur est inattendue.");
  // Une réponse dégradée peut être une précaution valide : elle doit être affichée.
  return data;
}

export function envoyerQuestionLibre(question: string, signal?: AbortSignal): Promise<ChatResponse> {
  return envoyer({ mode: "conversation_libre", question }, signal);
}

export async function envoyerConseilContextuel(question: string, contexte: ContexteAlerte, signal?: AbortSignal): Promise<ChatResponse> {
  if (!isUuid(contexte.id_produit) || !isUuid(contexte.id_lot) || !["peremption", "perime"].includes(contexte.type_alerte)) {
    throw new AssistantApiError(422, "Contexte d’alerte invalide. Revenez aux alertes.");
  }
  return envoyer({ mode: "conseil_contextuel", question, contexte_alerte: {
    type_alerte: contexte.type_alerte, id_produit: contexte.id_produit, id_lot: contexte.id_lot,
  } }, signal);
}

export function lancerDiagnostic(signal?: AbortSignal): Promise<ChatResponse> {
  return envoyer({ mode: "diagnostic_intelligent", question: "Quels lots de mon commerce sont proches de leur échéance ? Faites un diagnostic des risques de gaspillage." }, signal);
}
