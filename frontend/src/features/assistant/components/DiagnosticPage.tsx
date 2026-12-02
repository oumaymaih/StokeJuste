import { useEffect, useRef, useState } from "react";
import { AlertTriangle, CalendarClock, Package, RefreshCw, ScanSearch, Sparkles, Download, Printer, History, Trash2 } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { AssistantApiError, lancerDiagnostic, type ChatResponse, type LotDiagnostic } from "../assistantApi";
import ContextualAlertLink from "./ContextualAlertLink";
import AssistantResponse from "./AssistantResponse";
import "../AlertAdvice.css";
import "../AssistantDiagnosticPlus.css";
import DiagnosticAnalytics from "./DiagnosticAnalytics";
import { exposedValue, formatMoney, formatUnits, riskQty, riskValue, summarize } from "../diagnosticMetrics";
import { addDiagnostic, historyScope, readHistory, saveHistory, type SavedDiagnostic } from "../diagnosticHistory";
import { downloadReport, printReport } from "../diagnosticExport";

const number = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });
function expiry(lot: LotDiagnostic) {
  const days = lot.jours_restants;
  return days === null ? "Échéance à vérifier" : days < 0 ? `Dépassée de ${-days} j` : days === 0 ? "Aujourd’hui" : `Dans ${days} j`;
}
function RiskLot({ lot, historical, diagnosticId }: { lot: LotDiagnostic; historical: boolean; diagnosticId: string }) {
  const days = lot.jours_restants;
  const danger = days !== null && days <= 0;
  const label = lot.nom_produit ?? "Produit à identifier";
  return <article className="sj-diag-lot">
    <div className="sj-diag-lot-head"><div className="sj-diag-lot-icon"><Package size={22} aria-hidden="true" /></div>
      <div className="sj-diag-lot-title"><h3>{label}</h3><p>Lot {lot.numero_lot ?? "non renseigné"}</p></div>
      <span className={`sj-diag-expiry ${danger ? "sj-diag-danger" : ""}`}>{expiry(lot)}</span></div>
    <div className="sj-diag-lot-facts">
      <div><small>Quantité restante</small><b>{number.format(lot.quantite_restante)} unités</b></div>
      <div><small>Échéance enregistrée</small><b>{lot.date_peremption.split("-").reverse().join("/")}</b></div>
      <div><small>Risque estimé</small><b>{lot.niveau_risque ?? "Indéterminé"}</b></div>
      <div><small>Quantité à risque estimée</small><b>{formatUnits(riskQty(lot))}</b></div>
      <div><small>Valeur du stock exposé</small><b>{formatMoney(exposedValue(lot))}</b></div>
      <div><small>Chiffre d’affaires à risque</small><b>{formatMoney(riskValue(lot))}</b></div>
    </div>
    <div className="sj-diag-lot-footer"><span>{lot.est_actif === false ? "Produit archivé : vérification nécessaire." : danger ? "Vérifier avant toute action commerciale." : "Estimation indicative, pas une perte constatée."}</span>
      {!historical && days !== null && lot.est_actif !== false && <ContextualAlertLink diagnosticId={diagnosticId} lang="fr" alert={{ type: days < 0 ? "perime" : "peremption", id_produit: lot.id_produit, id_lot: lot.id_lot, produit: label, lot: lot.numero_lot, quantite: lot.quantite_restante, date_peremption: lot.date_peremption, jours: days }} />}</div>
  </article>;
}

export default function DiagnosticPage() {
  return <DiagnosticSession key={historyScope() ?? "no-scope"} />;
}
function DiagnosticSession() {
  const location = useLocation();
  const [scope] = useState(historyScope);
  const [restored] = useState(() => {
    const id = new URLSearchParams(location.search).get("diagnostic_id");
    return id ? readHistory(scope).find(row => row.response.id_requete === id) : undefined;
  });
  const [history, setHistory] = useState(() => readHistory(scope));
  const [historical, setHistorical] = useState(Boolean(restored));
  const [historyNotice, setHistoryNotice] = useState(() => new URLSearchParams(location.search).has("diagnostic_id") && !restored ? "Diagnostic précédent indisponible dans cet historique local. Lancez une nouvelle analyse." : "");
  const [response, setResponse] = useState<ChatResponse | null>(restored?.response ?? null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<AssistantApiError | null>(null);
  const [filter, setFilter] = useState<"all" | "urgent" | "future" | "unknown">("all");
  const [completed, setCompleted] = useState<Date | null>(restored ? new Date(restored.completedAt) : null);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => { active.current?.abort(); active.current = null; }, []);
  async function run() {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setBusy(true); setError(null); setResponse(null); setFilter("all"); setCompleted(null); setHistorical(false); setHistoryNotice("");
    try {
      const r = await lancerDiagnostic(controller.signal);
      if (active.current !== controller || controller.signal.aborted) return;
      if (scope !== historyScope()) { setError(new AssistantApiError(401, "Session modifiée ou expirée. Reconnectez-vous.")); return; }
      const timestamp = new Date(); setResponse(r); setCompleted(timestamp);
      if (r.statut !== "erreur") {
        const saved = addDiagnostic(scope, { completedAt: timestamp.toISOString(), response: r });
        setHistory(saved.rows);
        setHistoryNotice(saved.saved ? "Diagnostic enregistré dans l’historique local." : "Historique non enregistré : stockage local indisponible.");
      }
    } catch (e) {
      if (active.current !== controller || controller.signal.aborted) return;
      setError(e instanceof AssistantApiError ? e : new AssistantApiError(0, "Le diagnostic a échoué. Réessayez."));
    } finally {
      if (active.current === controller) { active.current = null; setBusy(false); }
    }
  }
  const report = response?.diagnostic;
  const lots = report?.lots ?? [];
  const item = response && completed ? {response, completedAt:completed.toISOString()} : null;
  function view(saved: SavedDiagnostic) {
    if (busy || !scope || scope !== historyScope()) return;
    setResponse(saved.response); setCompleted(new Date(saved.completedAt)); setHistorical(true); setFilter("all"); setError(null); setHistoryNotice("");
  }
  function remove(id?: string) {
    if (busy || !scope || scope !== historyScope()) return;
    if (!window.confirm(id ? "Supprimer ce diagnostic de l’historique local ?" : "Effacer tout votre historique local ?")) return;
    const next = id ? readHistory(scope).filter(r=>r.response.id_requete!==id) : [];
    if (saveHistory(scope,next)) { setHistory(next); setHistoryNotice("Historique mis à jour."); }
    else setHistoryNotice("Impossible de modifier l’historique local.");
  }
  const visible = lots.filter(l => filter === "all" || (filter === "urgent" && l.jours_restants !== null && l.jours_restants <= 0) || (filter === "future" && l.jours_restants !== null && l.jours_restants > 0) || (filter === "unknown" && l.jours_restants === null));
  return <section className="sj-ai-page sj-diag" lang="fr" dir="ltr">
    <header className="sj-ai-header"><div><div className="sj-ai-eyebrow"><Sparkles size={15} aria-hidden="true" /> ASSISTANT INTELLIGENT</div><h1>StockJuste Copilote</h1><p>Votre partenaire pour un commerce sans gaspillage.</p></div>
      </header>
    <div className="sj-diag-panel">
      <div className="sj-ai-mode"><ScanSearch size={19} aria-hidden="true" /> Diagnostic intelligent</div>
      <div className="sj-diag-content">
        <div className="sj-diag-hero"><div className="sj-diag-hero-icon"><ScanSearch size={30} aria-hidden="true" /></div><div><h2>Anticipez les pertes de votre commerce</h2><p>Repérez les lots proches de leur échéance et consultez les estimations d’invendus disponibles.</p></div>
          <button type="button" className="sj-diag-primary" disabled={busy} onClick={() => void run()}>{busy ? <span className="sj-ai-spinner" /> : response ? <RefreshCw size={18} aria-hidden="true" /> : <Sparkles size={18} aria-hidden="true" />}{busy ? "Analyse en cours…" : response ? "Relancer le diagnostic" : "Lancer un diagnostic"}</button></div>
        <div className="sj-diag-scope"><CalendarClock size={17} aria-hidden="true" /><span>Lots périmés ou échéance dans les 7 jours · ventes sur 30 jours complets · maximum 100 lots</span></div>
        <details className="sj-plus-history" ><summary><History size={18} aria-hidden="true"/> Historique des diagnostics <span>{history.length}</span></summary>
          <p>Les 20 derniers diagnostics sont conservés sur ce navigateur pour ce compte et ce commerce. Les résultats sont des instantanés datés, non actualisés. Sur un appareil partagé, effacez l’historique avant de partir.</p>
          {history.length ? <><div className="sj-plus-history-list">{history.map(saved=>{const d=saved.response.diagnostic; const metrics=d?summarize(d):null;return <article key={saved.response.id_requete}>
            <div><b>{new Date(saved.completedAt).toLocaleString("fr-FR")}</b><small>{d?`${d.lots.length} lot(s) · ${formatMoney(metrics?.revenue.value??null)} CA à risque${d.statut==="partiel"?" · partiel":""}`:"Résultats structurés indisponibles"}</small></div>
            <button type="button" disabled={busy} onClick={()=>view(saved)}>Consulter</button><button type="button" disabled={busy} className="sj-plus-delete" aria-label="Supprimer ce diagnostic" onClick={()=>remove(saved.response.id_requete)}><Trash2 size={16}/></button>
          </article>})}</div><button type="button" className="sj-plus-delete" disabled={busy} onClick={()=>remove()}>Effacer l’historique</button></> : <p>Aucun diagnostic enregistré.</p>}
        </details>
        {historyNotice && <p className="sj-diag-note" role="status">{historyNotice}</p>}
        {busy && <p className="sj-ai-loading" role="status">Lecture des données et analyse des risques en cours…</p>}
        {error && <div className="sj-ai-error" role="alert"><p>{error.message}</p>{error.status === 401 ? <Link to="/connexion">Se reconnecter</Link> : <button type="button" onClick={() => void run()}>Réessayer</button>}</div>}
        {!busy && !response && !error && <div className="sj-diag-empty"><ScanSearch size={28} aria-hidden="true" /><h3>Prêt à analyser votre commerce</h3><p>Lancez le diagnostic pour découvrir les situations à examiner. Aucune action sur votre stock ne sera exécutée.</p></div>}
        {response && <div className="sj-diag-results" aria-live="polite">
          <div className="sj-diag-results-heading"><h2>Résultats du diagnostic</h2>{completed && <small>Réponse reçue le {completed.toLocaleString("fr-FR")}</small>}</div>
          {historical && <div className="sj-ai-notice"><History size={18}/><div>Diagnostic historique : les quantités, échéances relatives et estimations correspondent à la date de l’analyse. Relancez un diagnostic pour demander conseil sur les lots actuels.</div></div>}
          {item && <div className="sj-plus-export"><button type="button" onClick={()=>downloadReport(item)}><Download size={17}/> Télécharger le rapport (HTML)</button><button type="button" onClick={()=>{ if(!printReport(item)) setHistoryNotice("Autorisez les fenêtres contextuelles pour imprimer le rapport, ou téléchargez le fichier HTML."); }}><Printer size={17}/> Imprimer / Enregistrer en PDF</button></div>}
          {!report && <div className="sj-ai-notice" role="alert"><AlertTriangle size={20} aria-hidden="true" /><div>Les résultats structurés ne sont pas disponibles. Consultez la réponse de l’assistant ci-dessous. Cela ne signifie pas qu’il n’y a aucun risque.</div></div>}
          {report && <>
            {report.statut === "partiel" && <div className="sj-ai-notice" role="status"><AlertTriangle size={20} aria-hidden="true" /><div>Résultats partiels : certaines lignes ou informations n’ont pas pu être affichées. Les totaux portent uniquement sur les lots affichables.</div></div>}
            <DiagnosticAnalytics report={report} />
            {lots.length === 0 ? <div className="sj-diag-empty"><h3>Aucun lot retourné dans ce périmètre</h3><p>Ce résultat n’exclut pas d’autres causes de gaspillage ou des données manquantes.</p></div> : <>
              <div className="sj-diag-results-heading"><h3>Lots à examiner</h3><label className="sj-diag-filter">Filtrer <select value={filter} onChange={e => setFilter(e.target.value as typeof filter)}><option value="all">Tous les lots</option><option value="urgent">Aujourd’hui et dépassés</option><option value="future">Échéances à venir</option><option value="unknown">Échéance à vérifier</option></select></label></div>
              {visible.length === 0 && <p className="sj-diag-note">Aucun lot correspondant à ce filtre.</p>}
              <div className="sj-diag-lots">{visible.map(lot => <RiskLot key={lot.id_lot} lot={lot} historical={historical} diagnosticId={response.id_requete} />)}</div>
            </>}
          </>}
          <details className="sj-diag-analysis" open={!report}><summary>Analyse et recommandations du Copilote</summary><AssistantResponse response={response} /></details>
        </div>}
        <p className="sj-ai-disclaimer">Les estimations dépendent des données disponibles. Elles ne constituent ni une certification sanitaire ni une autorisation de vente ou de don.</p>
      </div>
    </div>
  </section>;
}
