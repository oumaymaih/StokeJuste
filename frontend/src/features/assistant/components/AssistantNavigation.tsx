import { useEffect, useRef, useState, type ReactNode } from "react";
import { ArrowLeft, Maximize2, Minimize2 } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { isUuid } from "../assistantApi";

export default function AssistantNavigation({ children }: { children: ReactNode }) {
  const location = useLocation();
  const root = useRef<HTMLDivElement>(null);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const [expanded, setExpanded] = useState(false);
  const [native, setNative] = useState(false);
  const pending = useRef(false);
  const mode = new URLSearchParams(location.search).get("mode");
  const state = location.state as { assistantOrigin?: unknown; diagnosticId?: unknown } | null;
  const fromDiagnostic = mode === "conseil_contextuel" && state?.assistantOrigin === "diagnostic";
  const diagnosticId = state?.diagnosticId;
  const back = fromDiagnostic
    ? { to: `/assistant?mode=diagnostic_intelligent${typeof diagnosticId === "string" && isUuid(diagnosticId) ? `&diagnostic_id=${encodeURIComponent(diagnosticId)}` : ""}`, label: "Retour au diagnostic" }
    : mode === "conseil_contextuel" || (mode !== null && mode !== "diagnostic_intelligent")
      ? { to: "/alertes?vue=mon-commerce", label: "Retour à mes alertes" }
      : mode === "diagnostic_intelligent"
        ? { to: "/assistant", label: "Retour à la conversation" }
        : { to: "/tableau-de-bord", label: "Retour au tableau de bord" };

  useEffect(() => {
    const el = root.current;
    function sync() {
      const owns = document.fullscreenElement === el;
      setNative(owns);
      if (!owns) { setExpanded(false); toggleRef.current?.focus(); }
    }
    document.addEventListener("fullscreenchange", sync);
    return () => {
      document.removeEventListener("fullscreenchange", sync);
      if (document.fullscreenElement === el) void document.exitFullscreen().catch(() => {});
    };
  }, []);

  async function exit() {
    setExpanded(false);
    if (document.fullscreenElement === root.current) {
      try { await document.exitFullscreen(); } catch { /* Le navigateur garde son raccourci de sortie. */ }
    }
    toggleRef.current?.focus();
  }
  async function toggle() {
    if (pending.current) return;
    if (expanded || native) { await exit(); return; }
    const el = root.current;
    if (!el) return;
    pending.current = true;
    setExpanded(true);
    try {
      if (typeof el.requestFullscreen === "function" && document.fullscreenEnabled) await el.requestFullscreen();
    } catch { /* Repli : plein écran dans la fenêtre, sans barre latérale. */ }
    finally { pending.current = false; }
  }
  const full = expanded || native;
  useEffect(() => {
    if (!full) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    // Rendre inaccessibles les éléments du dashboard situés hors du Copilote.
    const altered: HTMLElement[] = [];
    for (let el = root.current as HTMLElement | null; el?.parentElement && el !== document.body; el = el.parentElement) {
      for (const sibling of Array.from(el.parentElement.children)) {
        if (sibling !== el && sibling instanceof HTMLElement && !sibling.inert) { sibling.inert = true; altered.push(sibling); }
      }
    }
    function escape(event: globalThis.KeyboardEvent) {
      if (event.key === "Escape" && !document.fullscreenElement) { setExpanded(false); toggleRef.current?.focus(); }
    }
    window.addEventListener("keydown", escape);
    return () => { document.body.style.overflow = previous; altered.forEach(el => { el.inert = false; }); window.removeEventListener("keydown", escape); };
  }, [full]);

  return <div ref={root} className={`sj-nav-shell${full ? " sj-nav-full" : ""}`}>
    <div className="sj-nav-bar" lang="fr" dir="ltr">
      <Link className="sj-nav-button" to={back.to} onClick={() => { if (!back.to.startsWith("/assistant")) void exit(); }}><ArrowLeft size={18} aria-hidden="true" />{back.label}</Link>
      <button ref={toggleRef} type="button" className="sj-nav-button sj-nav-toggle" aria-label={full ? "Quitter le plein écran" : "Afficher en plein écran"} title={full ? "Quitter le plein écran (Échap)" : "Plein écran"} aria-pressed={full} onClick={() => void toggle()}>{full ? <Minimize2 size={20} aria-hidden="true" /> : <Maximize2 size={20} aria-hidden="true" />}<span>{full ? "Quitter le plein écran" : "Plein écran"}</span></button>
    </div>
    {children}
  </div>;
}
