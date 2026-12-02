import { CalendarClock, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { isUuid, type ContexteAlerte } from "../assistantApi";

interface AlertInput {
  type: string;
  produit: string;
  lot?: string | null;
  quantite: number;
  date_peremption?: string;
  jours?: number;
  id_produit?: string;
  id_lot?: string;
}
interface AlertSnapshot extends ContexteAlerte {
  produit: string;
  lot: string | null;
  quantite: number;
  date_peremption: string;
  jours: number;
}
function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
export function readAlertSnapshot(state: unknown, context: ContexteAlerte): AlertSnapshot | undefined {
  if (!record(state) || !record(state.assistantAlert)) return;
  const s = state.assistantAlert;
  if (s.type_alerte !== context.type_alerte || s.id_produit !== context.id_produit || s.id_lot !== context.id_lot
    || typeof s.produit !== "string" || !(s.lot === null || typeof s.lot === "string")
    || typeof s.quantite !== "number" || !Number.isFinite(s.quantite) || s.quantite < 0
    || typeof s.date_peremption !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(s.date_peremption)
    || typeof s.jours !== "number" || !Number.isInteger(s.jours)) return;
  return { ...context, produit: s.produit, lot: s.lot, quantite: s.quantite, date_peremption: s.date_peremption, jours: s.jours };
}

// Aucun rapprochement par nom de produit ni numéro de lot. Les identifiants
// proviennent exclusivement de la vue d'alertes autorisée côté serveur.
export default function ContextualAlertLink({ alert, lang, diagnosticId }: { alert: AlertInput; lang: string; diagnosticId?: string }) {
  if ((alert.type !== "peremption" && alert.type !== "perime") || !isUuid(alert.id_produit) || !isUuid(alert.id_lot)
      || typeof alert.jours !== "number" || !Number.isInteger(alert.jours) || alert.jours > 7
      || (alert.type === "perime" ? alert.jours >= 0 : alert.jours < 0)) return null;
  const context: ContexteAlerte = { type_alerte: alert.type, id_produit: alert.id_produit, id_lot: alert.id_lot };
  const params = new URLSearchParams({ mode: "conseil_contextuel", ...context });
  return <Link className="al-ai-advice" to={{ pathname: "/assistant", search: `?${params}` }} state={{ assistantOrigin: diagnosticId ? "diagnostic" : "alertes", diagnosticId, assistantAlert: {
    ...context, produit: alert.produit, lot: alert.lot ?? null, quantite: alert.quantite,
    date_peremption: alert.date_peremption, jours: alert.jours,
  } }}><Sparkles size={16} aria-hidden="true" />{lang === "ar" ? "اطلب نصيحة" : "Demander conseil"}</Link>;
}

export function ContextCard({ context, snapshot }: { context: ContexteAlerte; snapshot?: AlertSnapshot }) {
  const format = new Intl.NumberFormat("fr-FR");
  const status = snapshot ? snapshot.jours < 0 ? `Échéance dépassée de ${Math.abs(snapshot.jours)} j` : snapshot.jours === 0 ? "Échéance aujourd’hui" : `Échéance dans ${snapshot.jours} j` : context.type_alerte === "perime" ? "Lot signalé périmé" : "Échéance proche";
  return <aside className="sj-ai-context" aria-label="Contexte de l’alerte">
    <div className="sj-ai-context-top"><div className="sj-ai-context-icon"><CalendarClock size={22} aria-hidden="true" /></div><div className="sj-ai-context-name"><span>ALERTE SÉLECTIONNÉE</span><strong>{snapshot?.produit ?? "Lot sélectionné"}{snapshot?.lot ? ` — ${snapshot.lot}` : ""}</strong></div><span className={`sj-ai-context-status ${context.type_alerte === "perime" || snapshot?.jours === 0 ? "sj-ai-context-danger" : ""}`}>{status}</span></div>
    {snapshot && <div className="sj-ai-context-values"><div><small>Quantité signalée</small><b>{format.format(snapshot.quantite)} unités</b></div><div><small>Date signalée</small><b>{snapshot.date_peremption.split("-").reverse().join("/")}</b></div></div>}
    <p>{snapshot ? "Informations issues de l’alerte au moment du clic. " : ""}Le serveur revérifie le lot, le stock et l’échéance à chaque analyse. Aucune action automatique.</p>
  </aside>;
}
