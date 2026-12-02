import type { SavedDiagnostic } from "./diagnosticHistory";
import { coverage, formatMoney, formatUnits, riskQty, riskValue, exposedValue, summarize } from "./diagnosticMetrics";
const esc = (v: unknown) => String(v ?? "Non renseigné").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c] ?? c));
export function buildReport(item: SavedDiagnostic): string {
  const r = item.response, d = r.diagnostic, s = d ? summarize(d) : null;
  const kpis = d && s ? [
    ["Lots identifiés",d.lots.length,"Lots retournés"], ["Unités concernées",s.total,"Stock restant"],
    ["Unités à risque",formatUnits(s.qty.value),coverage(s.qty)], ["Valeur du stock exposé",formatMoney(s.exposure.value),coverage(s.exposure)],
    ["Chiffre d’affaires à risque",formatMoney(s.revenue.value),coverage(s.revenue)], ["Échéances du jour / dépassées",s.urgent,"Prioritaires"], ["Lots sans estimation d'invendus",s.unknownLots,"Données insuffisantes"]
  ] : [];
  function bars(rows: { label: string; value: number; text: string; color: string }[]) {
    const max = Math.max(1,...rows.map(x=>x.value));
    return rows.map(x=>`<div class="bar"><div>${esc(x.label)}<b>${esc(x.text)}</b></div><div class="track"><div style="width:${x.value/max*100}%;background:${x.color}"></div></div></div>`).join("");
  }
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>StockJuste — Rapport de diagnostic</title><style>
  *{box-sizing:border-box}body{font:14px/1.5 system-ui,sans-serif;color:#1e293b;background:white;margin:0;padding:36px;max-width:1120px;margin-inline:auto}h1{font-size:28px;margin:8px 0}h2{font-size:18px;margin:24px 0 10px}h3{font-size:15px}p{margin:6px 0}.brand{color:#ea580c;font-weight:800;letter-spacing:.04em}.meta,small{color:#64748b}.notice{border-left:3px solid #ea580c;padding:10px 14px;background:#fff7ed}.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.kpi{border:1px solid #e2e8f0;border-radius:8px;padding:12px;break-inside:avoid}.kpi strong{display:block;font-size:21px;margin:4px 0;overflow-wrap:anywhere}.bar{margin:10px 0;break-inside:avoid}.bar>div:first-child{display:flex;justify-content:space-between;gap:12px}.track{height:12px;background:#e2e8f0;border-radius:6px;margin-top:4px;overflow:hidden}.track>div{height:100%}table{border-collapse:collapse;width:100%;font-size:11px}td,th{text-align:left;padding:7px;border-bottom:1px solid #e2e8f0;overflow-wrap:anywhere}th{background:#f1f5f9}tr{break-inside:avoid}thead{display:table-header-group}.response{white-space:pre-wrap;overflow-wrap:anywhere}footer{border-top:1px solid #e2e8f0;margin-top:24px;padding-top:10px;color:#64748b;font-size:11px}@media(max-width:650px){body{padding:16px}.kpis{grid-template-columns:1fr 1fr}table{font-size:10px}}@media print{@page{size:A4;margin:13mm}body{padding:0;max-width:none;font-size:11px;-webkit-print-color-adjust:exact;print-color-adjust:exact}.kpi strong{font-size:17px}h1{font-size:23px}h2{break-after:avoid}table{font-size:9px}}
  </style></head><body><div class="brand">STOCKJUSTE COPILOTE</div><h1>Rapport de diagnostic anti-gaspillage</h1><p class="meta">Réponse reçue le ${esc(new Date(item.completedAt).toLocaleString("fr-FR"))} · Référence ${esc(r.id_requete)}</p><p class="meta">Échéances jusqu’à J+7 · ventes sur 30 jours complets · maximum 100 lots</p>
  <p class="notice">${d?.statut === "partiel" ? "Diagnostic partiel : seuls les lots retournés sont comptabilisés. " : !d ? "Résultats structurés indisponibles. " : ""}Les valeurs inconnues ne sont pas des zéros. Le chiffre d’affaires à risque est une estimation de valeur de vente, pas une perte nette ni constatée. Prix d’achat non disponible.</p>
  ${s && d ? `<h2>Indicateurs clés</h2><div class="kpis">${kpis.map(k=>`<div class="kpi"><small>${esc(k[0])}</small><strong>${esc(k[1])}</strong><small>${esc(k[2])}</small></div>`).join("")}</div>
  <h2>Répartition des lots par échéance</h2>${bars(s.bands.map(b=>({label:b.label,value:b.count,text:String(b.count),color:b.color})))}
  <h2>Exposition des quantités</h2>${bars([{label:"Invendus estimés (partie connue)",value:s.knownRiskUnits,text:formatUnits(s.qty.value),color:"#ea580c"},{label:"Autres unités (lots estimés)",value:s.otherUnits,text:s.qty.value===null?"Non estimé":formatUnits(s.otherUnits),color:"#94a3b8"},{label:"Unités sans estimation",value:s.unknownUnits,text:formatUnits(s.unknownUnits),color:"#64748b"}])}<p>Les autres unités ne sont pas une garantie de vente.</p>
  <h2>Produits les plus exposés financièrement</h2>${s.ranking.length ? bars(s.ranking.slice(0,6).map(p=>({label:`${p.label} (${coverage(p)})`,value:p.value??0,text:formatMoney(p.value),color:"#ea580c"}))) : "<p>Estimation indisponible.</p>"}
  <h2>Lots analysés</h2><table><thead><tr>${["Produit / lot","Échéance","Unités","Risque","Unités à risque","Stock exposé","CA à risque"].map(x=>`<th>${esc(x)}</th>`).join("")}</tr></thead><tbody>${d.lots.map(l=>`<tr>${[`${l.nom_produit??"Produit non renseigné"} / ${l.numero_lot??"—"}`,l.date_peremption,l.quantite_restante,l.niveau_risque??"Indéterminé",formatUnits(riskQty(l)),formatMoney(exposedValue(l)),formatMoney(riskValue(l))].map(v=>`<td>${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table>` : ""}
  <h2>Analyse et recommandations</h2><div class="response">${esc(r.reponse)}</div><h2>Références internes</h2>${r.references.length ? r.references.map(ref=>`<p>${esc(ref.source_id)} — ${esc(ref.titre)}${ref.references_externes.length?`<br><small>Références externes citées, non vérifiées : ${esc(ref.references_externes.map(x=>x.source_id).join(", "))}</small>`:""}</p>`).join("") : "<p>Aucune référence retournée.</p>"}
  <footer>Instantané historique, non actualisé automatiquement. Recommandations indicatives, sans certification sanitaire ni autorisation de vente ou de don. Aucune action automatique sur le stock.</footer></body></html>`;
}
export function downloadReport(item: SavedDiagnostic) {
  const url = URL.createObjectURL(new Blob([buildReport(item)],{type:"text/html;charset=utf-8"}));
  const a=document.createElement("a"); a.href=url; a.download=`StockJuste_Diagnostic_${item.completedAt.slice(0,10)}_${item.response.id_requete.slice(0,8).replace(/[^a-zA-Z0-9-]/g,"")}.html`;
  document.body.appendChild(a); a.click(); a.remove(); window.setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export function printReport(item: SavedDiagnostic): boolean {
  const win = window.open("", "_blank"); if(!win) return false;
  win.opener=null; win.document.open(); win.document.write(buildReport(item)); win.document.close();
  win.focus(); win.setTimeout(()=>win.print(),350); return true;
}
