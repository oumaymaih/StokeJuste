import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import DashboardLayout from "../../components/DashboardLayout";
import { useLang } from "../auth/i18n";
import { fetchAlerts, type AlertRow, type AlertsResponse } from "./alertesApi";
import ContextualAlertLink from "../assistant/components/ContextualAlertLink";
import "./alertes.css";
import "../assistant/AlertAdvice.css";

type Filter = "all" | "perime" | "peremption" | "stock_faible";

function lireFiltre(value: string | null): Filter {
  return value === "perime" || value === "peremption" || value === "stock_faible" ? value : "all";
}

function fmt(n: number, locale: string) {
  return new Intl.NumberFormat(locale).format(Math.round(n * 100) / 100);
}

export default function AlertsPage() {
  const { lang, t, tErr } = useLang();
  const locale = lang === "ar" ? "ar-MA" : "fr-FR";
  const [params] = useSearchParams();
  const [monCommerce, setMonCommerce] = useState(params.get("vue") === "mon-commerce");
  const requestId = useRef(0);
  const [data, setData] = useState<AlertsResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<Filter>(() => lireFiltre(params.get("filtre")));
  const [q, setQ] = useState(params.get("q") ?? "");

  useEffect(() => {
    setQ(params.get("q") ?? "");
    setFilter(lireFiltre(params.get("filtre")));
  }, [params]);

  const load = useCallback(() => {
    const id = ++requestId.current;
    setLoading(true);
    setError("");
    fetchAlerts(monCommerce)
      .then((result) => { if (id === requestId.current) setData(result); })
      .catch((e) => { if (id === requestId.current) setError(tErr(e instanceof Error ? e.message : t("errLoad"))); })
      .finally(() => { if (id === requestId.current) setLoading(false); });
  }, [t, tErr, monCommerce]);

  useEffect(() => {
    load();
    return () => { requestId.current += 1; };
  }, [monCommerce]); // eslint-disable-line react-hooks/exhaustive-deps

  function changerVue() {
    requestId.current += 1;
    setData(null);
    setError("");
    setLoading(true);
    setMonCommerce(value => !value);
  }

  const rep = (key: string, n: number) => t(key).replace("{n}", String(n));

  const rows = useMemo(() => {
    if (!data) return [];
    const needle = q.trim().toLowerCase();
    return data.items.filter(
      (a) =>
        (filter === "all" || a.type === filter) &&
        (!needle ||
          a.produit.toLowerCase().includes(needle) ||
          (a.lot ?? "").toLowerCase().includes(needle))
    );
  }, [data, filter, q]);

  const describe = (a: AlertRow) => {
    if (a.type === "stock_faible")
      return { label: t("typeLow"), cls: "red", ico: "!", sub: t("lowStockSub") };
    if (a.type === "perime")
      return { label: t("expiredBadge"), cls: "red", ico: "!", sub: rep("expiredSince", Math.abs(a.jours ?? 0)) };
    return {
      label: t("typeNear"),
      cls: a.urgent ? "red" : "amber",
      ico: "⏱",
      sub: a.jours === 0 ? t("expiresToday") : rep("expiresIn", a.jours ?? 0),
    };
  };

  const c = data?.counts;
  const tabs: { key: Filter; label: string; n: number }[] = [
    { key: "all", label: t("filterAll"), n: c?.total ?? 0 },
    { key: "perime", label: t("filterExpired"), n: c?.perime ?? 0 },
    { key: "peremption", label: t("filterNear"), n: c?.peremption ?? 0 },
    { key: "stock_faible", label: t("filterLow"), n: c?.stock_faible ?? 0 },
  ];

  return (
    <DashboardLayout alertCount={c?.total ?? 0}>
      <div className="al-head">
        <div>
          <h1>{t("alertsTitle")}</h1>
          <p>{t("alertsSub")}</p>
        </div>
        <button className="al-refresh" onClick={load} disabled={loading}>
          ↻ {t("refresh")}
        </button>
      </div>

      <div className="al-ai-scope">
        <div><strong>{monCommerce ? (lang === "ar" ? "تنبيهات متجري" : "Mes alertes") : (lang === "ar" ? "العرض المعتاد" : "Vue habituelle")}</strong>
          <p>{monCommerce ? (lang === "ar" ? "النصيحة متاحة للدفعات المنتهية أو التي تنتهي خلال 7 أيام." : "Conseil disponible pour les lots périmés ou à échéance dans les 7 jours.") : (lang === "ar" ? "اعرض تنبيهات متجرك لاستخدام المساعد." : "Ouvrez les alertes de votre commerce pour bénéficier du conseil personnalisé.")}</p></div>
        <button type="button" className="al-ai-scope-button" onClick={changerVue}>{monCommerce ? (lang === "ar" ? "العودة إلى العرض المعتاد" : "Vue habituelle") : (lang === "ar" ? "تنبيهات متجري" : "Mes alertes pour le Copilote")}</button>
      </div>
      <div className="al-tools">
        <div className="al-tabs">
          {tabs.map((x) => (
            <button key={x.key} className={filter === x.key ? "on" : ""} onClick={() => setFilter(x.key)}>
              {x.label} <em>{x.n}</em>
            </button>
          ))}
        </div>
        <input className="al-search" placeholder={t("searchAlert")} value={q}
          onChange={(e) => setQ(e.target.value)} />
      </div>

      {error && <p className="dash-error">{error}</p>}
      {loading && !data && <p className="dash-muted">{t("loading")}</p>}

      {data && (
        <section className="panel">
          {rows.length === 0 ? (
            <p className="dash-muted">{data.counts.total === 0 ? t("noAlerts") : t("noAlertsFilter")}</p>
          ) : (
            rows.map((a, i) => {
              const d = describe(a);
              return (
                <div key={i} className="al-row">
                  <span className={`alert-dot ${d.cls}`}>{d.ico}</span>

                  <div className="al-main">
                    <b>{a.produit}</b>
                    <small>
                      {d.sub}
                      {a.categorie ? ` · ${a.categorie}` : ""}
                      {a.lot ? ` · ${t("lotLabel")} ${a.lot}` : ""}
                    </small>
                  </div>

                  <div className="al-qty">
                    <span>{t("colQty")}</span>
                    <b>{fmt(a.quantite, locale)}</b>
                    {a.type === "stock_faible" && a.seuil !== undefined && (
                      <small>{t("thresholdLabel")} : {fmt(a.seuil, locale)}</small>
                    )}
                    {a.date_peremption && (
                      <small>{new Date(a.date_peremption).toLocaleDateString(locale)}</small>
                    )}
                  </div>

                  <span className={`badge ${d.cls}`}>{d.label}</span>
                  {monCommerce && <ContextualAlertLink alert={a} lang={lang} />}
                </div>
              );
            })
          )}
        </section>
      )}
    </DashboardLayout>
  );
}