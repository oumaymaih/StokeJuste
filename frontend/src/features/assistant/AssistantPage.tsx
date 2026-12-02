import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { ArrowUp, Bot, CalendarClock, Lightbulb, MessageCircle, Package, Plus, RefreshCw, ScanSearch, Sparkles, UserRound } from "lucide-react";
import { envoyerQuestionLibre, envoyerConseilContextuel, AssistantApiError, isUuid, type ContexteAlerte, type ChatResponse } from "./assistantApi";
import AssistantResponse from "./components/AssistantResponse";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ContextCard, readAlertSnapshot } from "./components/ContextualAlertLink";
import "./AssistantPage.css";
import "./AssistantContext.css";
import DiagnosticPage from "./components/DiagnosticPage";
import "./AssistantDiagnostic.css";
import AssistantNavigation from "./components/AssistantNavigation";
import "./AssistantNavigation.css";

type Message = { id: number; role: "user"; text: string } | { id: number; role: "assistant"; response: ChatResponse };
const suggestions = [
  { icon: CalendarClock, title: "Échéances proches", question: "Comment éviter le gaspillage des produits proches de leur date de péremption ?" },
  { icon: Package, title: "Gestion des stocks", question: "Comment limiter les pertes liées au surstock ?" },
  { icon: Lightbulb, title: "Stratégies anti-gaspillage", question: "Comment mettre en place une remise progressive ?" },
  { icon: RefreshCw, title: "Rotation FEFO", question: "Comment fonctionne la rotation FEFO ?" },
];

// Contenu autonome : le layout partagé sera ajouté au niveau approprié lors de l'intégration.
export default function AssistantPage() {
  return <AssistantNavigation><AssistantContent /></AssistantNavigation>;
}

function AssistantContent() {
  const location = useLocation();
  const params = new URLSearchParams(location.search);
  const mode = params.get("mode");
  const type = params.get("type_alerte");
  const product = params.get("id_produit");
  const lot = params.get("id_lot");
  const context = useMemo<ContexteAlerte | null>(() => mode === "conseil_contextuel" && (type === "peremption" || type === "perime") && isUuid(product) && isUuid(lot)
    ? { type_alerte: type, id_produit: product, id_lot: lot } : null, [mode, type, product, lot]);
  if (mode === "diagnostic_intelligent") return <DiagnosticPage key={location.key} />;
  if (mode === null) return <Conversation key="libre" context={null} />;
  if (!context) {
    return <section className="sj-ai-page"><div className="sj-ai-error" role="alert">Contexte d’alerte invalide ou incomplet. Utilisez le bouton de retour pour sélectionner un lot valide.</div></section>;
  }
  return <Conversation key={`${type}:${product}:${lot}:${location.key}`} context={context} snapshot={readAlertSnapshot(location.state, context)} />;
}

function Conversation({ context, snapshot }: { context: ContexteAlerte | null; snapshot?: ReturnType<typeof readAlertSnapshot> }) {
  const navigate = useNavigate();
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ text: string; status: number; question: string } | null>(null);
  const active = useRef<AbortController | null>(null);
  const nextId = useRef(0);
  const bottom = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; active.current?.abort(); active.current = null; };
  }, []);
  useEffect(() => {
    if (messages.length || busy || error) bottom.current?.scrollIntoView({ block: "end", behavior: "auto" });
  }, [messages, busy, error]);

  const send = useCallback(async (question: string, retry = false) => {
    const text = question.trim();
    if (active.current || !text || [...text].length > 6000) return;
    const controller = new AbortController();
    active.current = controller;
    setBusy(true); setError(null);
    if (!retry) {
      const id = ++nextId.current;
      setMessages(previous => [...previous, { id, role: "user", text }]);
      setDraft("");
    }
    try {
      const response = context
        ? await envoyerConseilContextuel(text, context, controller.signal)
        : await envoyerQuestionLibre(text, controller.signal);
      if (!mounted.current || active.current !== controller || controller.signal.aborted) return;
      const id = ++nextId.current;
      setMessages(previous => [...previous, { id, role: "assistant", response }]);
    } catch (err) {
      if (!mounted.current || active.current !== controller || controller.signal.aborted) return;
      setError({ text: err instanceof AssistantApiError ? err.message : "Une erreur inattendue est survenue.", status: err instanceof AssistantApiError ? err.status : 0, question: text });
    } finally {
      if (active.current === controller) {
        active.current = null;
        if (mounted.current) setBusy(false);
      }
    }
  }, [context]);

  // Le délai zéro évite une double requête pendant le montage de React StrictMode.
  // Le contexte reste constant durant toute cette conversation.
  useEffect(() => {
    if (!context) return;
    const timer = window.setTimeout(() => {
      void send(context.type_alerte === "perime"
        ? "Ce lot est signalé périmé. Quelles précautions prendre pour le retirer ?"
        : "Comment éviter le gaspillage de ce lot proche de sa date de péremption ?");
    }, 0);
    return () => window.clearTimeout(timer);
  }, [context, send]);

  function reset() {
    // Ne pas relancer de requête avant que le serveur ait terminé son traitement.
    if (active.current) return;
    if (context) { navigate("/assistant"); return; }
    setMessages([]); setDraft(""); setError(null); input.current?.focus();
  }
  function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); void send(draft); }
  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault(); void send(draft);
    }
  }

  return <section className="sj-ai-page" lang="fr" dir="ltr">
    <header className="sj-ai-header">
      <div><div className="sj-ai-eyebrow"><Sparkles size={15} aria-hidden="true" /> ASSISTANT INTELLIGENT</div>
        <h1>StockJuste Copilote</h1><p>Votre partenaire pour un commerce sans gaspillage.</p></div>
      <div className="sj-ai-header-actions">
        <Link className="sj-ai-new sj-ai-diagnostic-link" to="/assistant?mode=diagnostic_intelligent" onClick={event => { if (busy) event.preventDefault(); }} aria-disabled={busy}><ScanSearch size={18} aria-hidden="true" /> Diagnostic intelligent</Link>
    
        <button type="button" className="sj-ai-new" onClick={reset} disabled={busy}><Plus size={19} aria-hidden="true" /> {context ? "Conversation libre" : "Nouvelle conversation"}</button>
      </div>
    </header>
    <div className="sj-ai-panel">
      <div className="sj-ai-mode">{context ? <Lightbulb size={18} aria-hidden="true" /> : <MessageCircle size={18} aria-hidden="true" />}{context ? "Conseil anti-gaspillage contextualisé" : "Conversation libre"}</div>
      {context && <ContextCard context={context} snapshot={snapshot} />}
      <div className="sj-ai-chat" aria-busy={busy}>
        {!context && messages.length === 0 && <div className="sj-ai-welcome">
          <div className="sj-ai-hero-icon"><Bot size={35} aria-hidden="true" /></div>
          <h2>Comment puis-je vous aider ?</h2>
          <p>Posez vos questions sur vos produits, vos stocks, vos ventes et les pratiques anti-gaspillage.</p>
          <div className="sj-ai-suggestions">{suggestions.map(({ icon: Icon, title, question }) => <button key={title} type="button" disabled={busy} onClick={() => { setDraft(question); input.current?.focus(); }}>
            <Icon size={22} aria-hidden="true" /><strong>{title}</strong><span>{question}</span>
          </button>)}</div>
          <p className="sj-ai-example">Pour consulter un produit précis, essayez : « Stock de » suivi de son code produit.</p>
        </div>}
        <div role="log" aria-label="Messages de la conversation" aria-live="polite" className="sj-ai-messages">
          {messages.map(message => <article key={message.id} className={`sj-ai-message sj-ai-${message.role}`}>
            <div className="sj-ai-avatar">{message.role === "user" ? <UserRound size={19} aria-hidden="true" /> : <Bot size={22} aria-hidden="true" />}</div>
            <div className="sj-ai-message-body"><div className="sj-ai-name">{message.role === "user" ? "Vous" : "StockJuste Copilote"}</div>
              {message.role === "user" ? <div className="sj-ai-user-text" dir="auto">{message.text}</div> : <AssistantResponse response={message.response} />}
            </div>
          </article>)}
        </div>
        {busy && <div className="sj-ai-loading" role="status"><span className="sj-ai-spinner" /> Analyse en cours…</div>}
        {error && <div className="sj-ai-error" role="alert"><p>{error.text}</p>
          {error.status === 401 ? <a href="/connexion">Se reconnecter</a> : <button type="button" disabled={busy} onClick={() => void send(error.question, true)}>Réessayer</button>}
        </div>}
        <div ref={bottom} />
      </div>
      <div className="sj-ai-composer-area">
        <form className="sj-ai-composer" onSubmit={submit}>
          <textarea ref={input} aria-label="Votre question" placeholder={context ? "Poser une question sur ce lot…" : "Posez votre question…"} rows={2} maxLength={6000} value={draft} onChange={event => setDraft(event.target.value)} onKeyDown={onKeyDown} dir="auto" />
          <button className="sj-ai-send" type="submit" disabled={busy || !draft.trim()} aria-label="Envoyer la question"><ArrowUp size={22} aria-hidden="true" /></button>
        </form>
        <div className="sj-ai-composer-meta"><span>{context ? "Même lot à chaque question ; les échanges précédents ne sont pas exploités." : "Chaque question est traitée indépendamment. Échanges non enregistrés par cette interface."}</span><span>{draft.length}/6000</span></div>
        <p className="sj-ai-disclaimer">Les recommandations sont indicatives et ne constituent pas une certification sanitaire.</p>
      </div>
    </div>
  </section>;
}
