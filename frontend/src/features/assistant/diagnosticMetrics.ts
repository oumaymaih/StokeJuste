import type { DiagnosticPublic, LotDiagnostic } from "./assistantApi";
export const number = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });
export const currency = new Intl.NumberFormat("fr-MA", { style: "currency", currency: "MAD", maximumFractionDigits: 2 });
export const formatMoney = (v: number | null) => v === null ? "Non estimé" : currency.format(v);
export const formatUnits = (v: number | null) => v === null ? "Non estimé" : number.format(v);
function positive(v: string | null): number | null {
  if (v === null || v.trim() === "") return null;
  const n = Number(v); return Number.isFinite(n) && n >= 0 ? n : null;
}
export function riskQty(lot: LotDiagnostic): number | null {
  if (lot.niveau_risque?.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase().includes("INDETERM")) return null;
  const q = positive(lot.quantite_a_risque);
  return q !== null && q <= lot.quantite_restante ? q : null;
}
export function exposedValue(lot: LotDiagnostic): number | null {
  const p = positive(lot.prix_vente); return p === null ? null : p * lot.quantite_restante;
}
export function riskValue(lot: LotDiagnostic): number | null {
  const q = riskQty(lot); if (q === null) return null;
  // Le zéro est défendable lorsque la quantité estimée est réellement nulle.
  if (q === 0) return 0;
  const p = positive(lot.prix_vente);
  return positive(lot.valeur_a_risque_mad) ?? (p === null ? null : q * p);
}
function sumKnown(lots: LotDiagnostic[], fn: (lot: LotDiagnostic) => number | null) {
  let sum = 0, known = 0;
  for (const lot of lots) { const x = fn(lot); if (x !== null) { sum += x; known++; } }
  return { value: known || !lots.length ? sum : null, known, total: lots.length };
}
export function coverage(s: { known: number; total: number }) { return `${s.known}/${s.total} lots renseignés`; }
export function summarize(report: DiagnosticPublic) {
  const lots = report.lots;
  const total = lots.reduce((a, l) => a + l.quantite_restante, 0);
  const bands = [
    { label: "Jour J / dépassé", color: "#dc2626", count: 0, units: 0 },
    { label: "J+1 à J+3", color: "#ea580c", count: 0, units: 0 },
    { label: "J+4 à J+7", color: "#eab308", count: 0, units: 0 },
    { label: "À vérifier", color: "#94a3b8", count: 0, units: 0 },
  ];
  const products = new Map<string, { id: string; label: string; lots: LotDiagnostic[] }>();
  for (const l of lots) {
    const b = bands[l.jours_restants === null ? 3 : l.jours_restants <= 0 ? 0 : l.jours_restants <= 3 ? 1 : 2];
    b.count++; b.units += l.quantite_restante;
    const p = products.get(l.id_produit) ?? { id: l.id_produit, label: l.nom_produit ?? "Produit non renseigné", lots: [] };
    p.lots.push(l); products.set(l.id_produit, p);
  }
  const qty = sumKnown(lots, riskQty), exposure = sumKnown(lots, exposedValue), revenue = sumKnown(lots, riskValue);
  if (report.statut === "partiel" && !lots.length) { qty.value = null; exposure.value = null; revenue.value = null; }
  const unknownUnits = lots.filter(l => riskQty(l) === null).reduce((a,l) => a+l.quantite_restante,0);
  const knownRiskUnits = qty.value ?? 0;
  const otherUnits = Math.max(0, total - unknownUnits - knownRiskUnits);
  const ranking = [...products.values()].map(p => ({id:p.id,label:p.label,...sumKnown(p.lots,riskValue)}))
    .filter(p => p.value !== null).sort((a,b)=>(b.value ?? 0)-(a.value ?? 0));
  return { total, bands, qty, exposure, revenue, unknownUnits, knownRiskUnits, otherUnits, ranking,
    unknownLots: lots.length - qty.known, urgent: bands[0].count, partial: report.statut === "partiel" };
}
