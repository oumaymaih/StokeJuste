import type { DiagnosticPublic } from "../assistantApi";
import { coverage, formatMoney, formatUnits, number, summarize } from "../diagnosticMetrics";
export default function DiagnosticAnalytics({ report }: { report: DiagnosticPublic }) {
  const s = summarize(report);
  const kpis = [
    {label:"Lots identifiés", value:number.format(report.lots.length), note:"Périmètre analysé"},
    {label:"Unités concernées", value:number.format(s.total), note:"Stock restant des lots"},
    {label:"Unités à risque estimées", value:formatUnits(s.qty.value), note:coverage(s.qty)},
    {label:"Valeur du stock exposé", value:formatMoney(s.exposure.value), note:coverage(s.exposure)},
    {label:"Chiffre d’affaires à risque", value:formatMoney(s.revenue.value), note:coverage(s.revenue)},
    {label:"Échéances du jour / dépassées",value:number.format(s.urgent),note:"Vérification prioritaire"},
    {label:"Lots à risque indéterminé",value:number.format(s.unknownLots),note:"Estimation d’invendus indisponible"},
  ];
  const max = Math.max(1,...s.bands.map(b=>b.count));
  const top = s.ranking.slice(0,6);
  const maxMoney = Math.max(1,...top.map(p=>p.value ?? 0));
  const mix = [{label:"Invendus estimés (partie connue)",value:s.knownRiskUnits,display:formatUnits(s.qty.value),color:"#ea580c"},{label:"Autres unités (lots estimés)",value:s.otherUnits,display:s.qty.value===null?"Non estimé":formatUnits(s.otherUnits),color:"#94a3b8"},{label:"Unités sans estimation",value:s.unknownUnits,display:formatUnits(s.unknownUnits),color:"#cbd5e1"}];
  return <>
    <div className="sj-plus-kpis">{kpis.map((k,i)=><article key={k.label} className={i===4?"sj-plus-finance":""}><small>{k.label}</small><strong>{k.value}</strong><span>{k.note}</span></article>)}</div>
    <p className="sj-diag-note">Les sommes portent sur les valeurs connues des lots retournés. {s.partial ? "Diagnostic partiel. " : ""}Le chiffre d’affaires à risque n’est ni une perte constatée ni une perte nette (prix d’achat absent).</p>
    <div className="sj-plus-charts">
      <article className="sj-plus-chart"><h3>Répartition des lots par échéance</h3><p>Nombre de lots selon la priorité temporelle</p>
        {s.bands.map(b=><div className="sj-plus-bar-row" key={b.label}><span>{b.label}</span><div className="sj-plus-track"><div style={{width:`${b.count/max*100}%`,background:b.color}}/></div><b>{b.count}</b></div>)}
      </article>
      <article className="sj-plus-chart"><h3>Exposition des quantités</h3><p>Répartition des unités des lots examinés</p>
        {s.total>0 ? <div className="sj-plus-stacked" role="img" aria-label={mix.map(x=>`${x.label}: ${x.display}`).join(", ")}>{mix.map(x=><div key={x.label} style={{width:`${x.value/s.total*100}%`,background:x.color}}/>)}</div> : <p>Aucune unité retournée.</p>}
        {mix.map(x=><div className="sj-plus-legend" key={x.label}><i style={{background:x.color}}/><span>{x.label}</span><b>{x.display}</b></div>)}
        <small>Les autres unités ne sont pas une garantie de vente.</small>
      </article>
      <article className="sj-plus-chart sj-plus-wide"><h3>Produits les plus exposés financièrement</h3><p>Top 6 par chiffre d’affaires à risque estimé · sommes connues uniquement</p>
        {top.length ? top.map(p=><div className="sj-plus-money-row" key={p.id}><div><span>{p.label}</span><small>{coverage(p)}</small></div><div className="sj-plus-track"><div style={{width:`${(p.value??0)/maxMoney*100}%`,background:"#ea580c"}}/></div><b>{formatMoney(p.value)}</b></div>) : <p className="sj-diag-note">Aucune estimation monétaire disponible. Un manque de données n’est pas une absence de risque.</p>}
        {s.ranking.length>6 && <small>Six produits sur {s.ranking.length} disposant d’une estimation.</small>}
      </article>
    </div>
  </>;
}
