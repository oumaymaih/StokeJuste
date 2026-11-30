import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import DashboardLayout from "../../components/DashboardLayout";
import { getUserName } from "../auth/authService";
import { useLang } from "../auth/i18n";
import { fetchDashboard, type AlertItem, type DashboardData, type ProductQty } from "./dashboardApi";
import KpiIcon from "./KpiIcon";
import "./dashboard.css";

const COLORS = ["#f97316", "#fbbf24", "#fdba74", "#fb7185", "#a78bfa", "#94a3b8"];

function fmt(n: number, locale: string) {
  return new Intl.NumberFormat(locale).format(Math.round(n * 100) / 100);
}

function short(s: string, n = 14) {
  return s.length > n ? s.slice(0, n - 1) + "…" : s;
}

function LineChart({ data, locale }: { data: DashboardData["evolution"]; locale: string }) {
  const W = 560, H = 210, L = 44, R = 12, T = 12, B = 28;
  const max = Math.max(...data.map((d) => d.stock), 1);
  const step = Math.pow(10, Math.floor(Math.log10(max)));
  const top = Math.ceil(max / step) * step;
  const x = (i: number) => L + (i * (W - L - R)) / Math.max(data.length - 1, 1);
  const y = (v: number) => T + (H - T - B) * (1 - v / top);
  const pts = data.map((d, i) => `${x(i)},${y(d.stock)}`);
  const area = `M${x(0)},${y(0)} L${pts.join(" L")} L${x(data.length - 1)},${y(0)} Z`;

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart-svg">
      <defs>
        <linearGradient id="g" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor="#f97316" stopOpacity=".28" />
          <stop offset="1" stopColor="#f97316" stopOpacity="0" />
        </linearGradient>
      </defs>
      {[0, 0.25, 0.5, 0.75, 1].map((r) => (
        <g key={r}>
          <line x1={L} x2={W - R} y1={y(top * r)} y2={y(top * r)} stroke="#f1e4d8" />
          <text x={L - 8} y={y(top * r) + 4} textAnchor="end" fontSize="11" fill="#64748b">
            {fmt(top * r, locale)}
          </text>
        </g>
      ))}
      <path d={area} fill="url(#g)" />
      <polyline points={pts.join(" ")} fill="none" stroke="#f97316" strokeWidth="2.5" />
      {data.map((d, i) => (
        <g key={d.mois}>
          <circle cx={x(i)} cy={y(d.stock)} r="4" fill="#f97316" />
          <text x={x(i)} y={H - 8} textAnchor="middle" fontSize="11" fill="#64748b">
            {new Date(d.mois + "-01").toLocaleDateString(locale, { month: "short" })}
          </text>
        </g>
      ))}
    </svg>
  );
}

/* Histogramme vertical : quantité par produit */
function ColumnChart({ data, locale }: { data: ProductQty[]; locale: string }) {
  const W = 760, H = 270, L = 48, R = 12, T = 16, B = 70;
  const max = Math.max(...data.map((d) => d.quantite), 1);
  const step = Math.pow(10, Math.floor(Math.log10(max)));
  const top = Math.ceil(max / step) * step;
  const slot = (W - L - R) / data.length;
  const bw = Math.min(46, slot * 0.6);
  const y = (v: number) => T + (H - T - B) * (1 - v / top);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart-svg">
      {[0, 0.25, 0.5, 0.75, 1].map((r) => (
        <g key={r}>
          <line x1={L} x2={W - R} y1={y(top * r)} y2={y(top * r)} stroke="#f1e4d8" />
          <text x={L - 8} y={y(top * r) + 4} textAnchor="end" fontSize="11" fill="#64748b">
            {fmt(top * r, locale)}
          </text>
        </g>
      ))}
      {data.map((d, i) => {
        const cx = L + slot * i + slot / 2;
        return (
          <g key={d.produit + i}>
            <rect x={cx - bw / 2} y={y(d.quantite)} width={bw} height={y(0) - y(d.quantite)}
              rx="5" fill="#f97316" />
            <text x={cx} y={y(d.quantite) - 6} textAnchor="middle" fontSize="11" fontWeight="600" fill="#1e2a44">
              {fmt(d.quantite, locale)}
            </text>
            <text transform={`translate(${cx} ${H - B + 14}) rotate(-30)`} textAnchor="end"
              fontSize="11" fill="#475569">
              {short(d.produit, 16)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

/* Histogramme horizontal : ventes par produit */
function HBars({ data, color, locale }: { data: ProductQty[]; color: string; locale: string }) {
  const max = Math.max(...data.map((d) => d.quantite), 1);
  return (
    <div className="hbars">
      {data.map((d, i) => (
        <div key={d.produit + i} className="hbar-row">
          <span className="hbar-name" title={d.produit}>{d.produit}</span>
          <div className="hbar-track">
            <div className="hbar-fill"
              style={{ width: `${Math.max((d.quantite / max) * 100, d.quantite > 0 ? 3 : 0)}%`, background: color }} />
          </div>
          <b className="hbar-val">{fmt(d.quantite, locale)}</b>
        </div>
      ))}
    </div>
  );
}

function Donut({ data }: { data: DashboardData["repartition"] }) {
  const total = data.reduce((s, d) => s + d.quantite, 0) || 1;
  const C = 2 * Math.PI * 40;
  let offset = 0;
  return (
    <svg viewBox="0 0 120 120" className="donut">
      <g transform="rotate(-90 60 60)">
        {data.map((d, i) => {
          const len = (d.quantite / total) * C;
          const el = (
            <circle key={d.categorie} cx="60" cy="60" r="40" fill="none" stroke={COLORS[i % COLORS.length]}
              strokeWidth="16" strokeDasharray={`${len} ${C - len}`} strokeDashoffset={-offset} />
          );
          offset += len;
          return el;
        })}
      </g>
      <text x="60" y="66" textAnchor="middle" fontSize="18" fontWeight="700" fill="#1e2a44">
        {data.length ? `${Math.round((data[0].quantite / total) * 100)}%` : "–"}
      </text>
    </svg>
  );
}

export default function DashboardPage() {
  const { lang, t } = useLang();
  const locale = lang === "ar" ? "ar-MA" : "fr-FR";
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    fetchDashboard().then(setData).catch(() => setError(true));
  }, []);

  const rep = (key: string, n: number) => t(key).replace("{n}", String(n));

  const alertText = (a: AlertItem) => {
    if (a.type === "stock_faible")
      return { title: `${t("lowStock")} ${a.produit}`, sub: `${t("qtyLeft")} ${fmt(a.quantite, locale)}`, cls: "red" };
    if (a.type === "perime")
      return { title: `${t("expiredAlert")} : ${a.produit}`, sub: rep("expiredSince", Math.abs(a.jours ?? 0)), cls: "red" };
    return {
      title: `${t("nearExpiry")} : ${a.produit}`,
      sub: a.jours === 0 ? t("expiresToday") : rep("expiresIn", a.jours ?? 0),
      cls: "amber",
    };
  };

  const cards = data?.cards;
  return (
    <DashboardLayout alertCount={cards?.alertes ?? 0}>
      <div className="dash-head">
        <div>
          <h1>{t("hello")} {getUserName()} 👋</h1>
          <p>{t("overview")}</p>
        </div>
        <span className="dash-date">
          {new Date().toLocaleDateString(locale, { day: "numeric", month: "long", year: "numeric" })}
        </span>
      </div>

      {error && <p className="dash-error">{t("errLoad")}</p>}
      {!data && !error && <p className="dash-muted">{t("loading")}</p>}

      {data && cards && (
        <>
          <div className="dash-cards">
            <div className="kpi"><KpiIcon name="box" /><b>{fmt(cards.produits, locale)}</b><small>{t("cardProducts")}</small></div>
            <div className="kpi"><KpiIcon name="cart" /><b>{fmt(cards.stock_total, locale)}</b><small>{t("cardStock")} ({t("units")})</small></div>
            <div className="kpi"><KpiIcon name="alert" /><b>{fmt(cards.alertes, locale)}</b><small>{t("cardAlerts")}</small></div>
            <div className="kpi"><KpiIcon name="calendar" glow /><b>{fmt(cards.perimes, locale)}</b><small>{t("cardExpired")}</small></div>
          </div>

          <div className="dash-grid">
            <section className="panel">
              <div className="panel-head"><h3>{t("stockEvolution")}</h3><span className="chip">{t("last6")}</span></div>
              <LineChart data={data.evolution} locale={locale} />
            </section>

            <section className="panel">
              <div className="panel-head"><h3>{t("recentAlerts")}</h3><Link to="/alertes">{t("seeAll")}</Link></div>
              {data.alertes_recentes.length === 0 && <p className="dash-muted">{t("noAlerts")}</p>}
              {data.alertes_recentes.map((a, i) => {
                const x = alertText(a);
                return (
                  <div key={i} className="alert-row">
                    <span className={`alert-dot ${x.cls}`}>{x.cls === "red" ? "!" : "⏱"}</span>
                    <div><b>{x.title}</b><small>{x.sub}</small></div>
                  </div>
                );
              })}
            </section>

            <section className="panel span2">
              <div className="panel-head"><h3>{t("qtyPerProduct")}</h3></div>
              {data.quantite_produits.length === 0 ? (
                <p className="dash-muted">{t("noData")}</p>
              ) : (
                <ColumnChart data={data.quantite_produits} locale={locale} />
              )}
            </section>

            <section className="panel">
              <div className="panel-head"><h3>{t("topSold")}</h3><span className="chip">{t("soldUnits")}</span></div>
              {data.plus_vendus.length === 0 ? (
                <p className="dash-muted">{t("noData")}</p>
              ) : (
                <HBars data={data.plus_vendus} color="#f97316" locale={locale} />
              )}
            </section>

            <section className="panel">
              <div className="panel-head"><h3>{t("leastSold")}</h3><span className="chip">{t("soldUnits")}</span></div>
              {data.moins_vendus.length === 0 ? (
                <p className="dash-muted">{t("noData")}</p>
              ) : (
                <HBars data={data.moins_vendus} color="#94a3b8" locale={locale} />
              )}
            </section>

            <section className="panel">
              <div className="panel-head"><h3>{t("nearExpiryTitle")}</h3><Link to="/peremption">{t("seeAll")}</Link></div>
              {data.proches_peremption.length === 0 ? (
                <p className="dash-muted">{t("noData")}</p>
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr><th>{t("colProduct")}</th><th>{t("colQty")}</th><th>{t("colDate")}</th><th>{t("colStatus")}</th></tr>
                    </thead>
                    <tbody>
                      {data.proches_peremption.map((l, i) => (
                        <tr key={i}>
                          <td>{l.produit}</td>
                          <td>{fmt(l.quantite, locale)}</td>
                          <td>{new Date(l.date_peremption).toLocaleDateString(locale)}</td>
                          <td>
                            <span className={`badge ${l.jours < 0 ? "red" : "amber"}`}>
                              {l.jours < 0 ? t("expiredBadge") : l.jours === 0 ? t("today") : rep("inDays", l.jours)}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="panel">
              <div className="panel-head"><h3>{t("stockSplit")}</h3></div>
              {data.repartition.length === 0 ? (
                <p className="dash-muted">{t("noData")}</p>
              ) : (
                <div className="donut-wrap">
                  <Donut data={data.repartition} />
                  <ul className="legend">
                    {data.repartition.map((d, i) => {
                      const total = data.repartition.reduce((s, x) => s + x.quantite, 0) || 1;
                      return (
                        <li key={d.categorie}>
                          <i style={{ background: COLORS[i % COLORS.length] }} />
                          {d.categorie} <b>{Math.round((d.quantite / total) * 100)}%</b>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}
            </section>
          </div>
        </>
      )}
    </DashboardLayout>
  );
}