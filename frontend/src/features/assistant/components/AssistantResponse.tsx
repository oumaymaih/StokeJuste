import { Fragment } from "react";
import { AlertTriangle, BookOpen, Lightbulb } from "lucide-react";
import type { ChatResponse } from "../assistantApi";

// Le backend produit du Markdown simple. React échappe le texte : aucun HTML injecté.
function FormattedText({ text }: { text: string }) {
  return <div className="sj-ai-answer-text">{text.split("\n").map((line, index) => (
    <div key={index} className={line.trim() ? "" : "sj-ai-line-space"}>
      {line.split(/(\*\*[^*]+\*\*)/g).map((part, i) => part.startsWith("**") && part.endsWith("**")
        ? <strong key={i}>{part.slice(2, -2)}</strong>
        : <Fragment key={i}>{part}</Fragment>)}
    </div>
  ))}</div>;
}

export default function AssistantResponse({ response }: { response: ChatResponse }) {
  const vigilance = response.vigilance_a_verifier === true;
  const suspend = response.suspendre_pistes_commerciales === true;
  return (
    <div className="sj-ai-response">
      {(vigilance || suspend) && <div className="sj-ai-notice" role="alert">
        <AlertTriangle size={20} aria-hidden="true" />
        <div><strong>{vigilance ? "Vigilance sanitaire" : "Précaution requise"}</strong>
          <p>{suspend ? "Suspendez les pistes de vente ou de don des lots concernés jusqu’à vérification." : "Vérifiez l’état, l’échéance et la conservation des lots concernés."}</p></div>
      </div>}
      {response.statut === "degrade" && <p className="sj-ai-status">Réponse avec réserves — consultez les précautions et les informations à vérifier.</p>}
      {response.statut === "erreur" && <p className="sj-ai-status" role="alert">L’analyse n’a pas pu aboutir.</p>}
      <FormattedText text={response.reponse} />
      {response.strategies_proposees.length > 0 && <section className="sj-ai-strategies">
        <h3><Lightbulb size={17} aria-hidden="true" /> Pistes proposées</h3>
        {response.strategies_proposees.map(strategy => <article key={strategy.strategie_id} className="sj-ai-strategy">
          <span className="sj-ai-strategy-label">{strategy.statut === "piste_de_precaution" ? "Précaution" : "Piste conditionnelle"}</span>
          <h4>{strategy.titre}</h4>
          {strategy.donnees_a_verifier.length > 0 && <details><summary>Informations à vérifier</summary><ul>
            {strategy.donnees_a_verifier.map((item, i) => <li key={i}>{item}</li>)}
          </ul></details>}
          <small>Applicabilité non vérifiée. Aucune autorisation de vente ou de don.</small>
        </article>)}
      </section>}
      {response.references.length > 0 && <details className="sj-ai-references">
        <summary><BookOpen size={17} aria-hidden="true" /> Sources documentaires ({response.references.length})</summary>
        {response.references.map(ref => <div className="sj-ai-reference" key={ref.source_id}>
          <strong>{ref.titre}</strong><small>Fiche interne du prototype · {ref.source_id}</small>
          {ref.references_externes.length > 0 && <p>Références externes citées, non vérifiées : {ref.references_externes.map(r => r.source_id).join(", ")}.</p>}
        </div>)}
      </details>}
    </div>
  );
}
