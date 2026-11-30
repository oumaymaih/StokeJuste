import type { ReactElement } from "react";

const PATHS: Record<string, ReactElement> = {
  box: (
    <>
      <path d="M12 2.8 20 7.2v9.6l-8 4.4-8-4.4V7.2z" fill="currentColor" fillOpacity=".15" />
      <path d="M4 7.2l8 4.4 8-4.4M12 11.6v9.6" />
    </>
  ),
  cart: (
    <>
      <path d="M2.5 3.5h2.7l2.3 11.2a1.2 1.2 0 0 0 1.2 1h8.7a1.2 1.2 0 0 0 1.2-.9L20.5 8H6" fill="currentColor" fillOpacity=".15" />
      <circle cx="9.5" cy="19.5" r="1.4" fill="currentColor" />
      <circle cx="17" cy="19.5" r="1.4" fill="currentColor" />
    </>
  ),
  alert: (
    <>
      <path d="M12 3.2 21.8 20H2.2z" fill="currentColor" fillOpacity=".15" />
      <path d="M12 9.5v5" />
      <circle cx="12" cy="17.3" r=".7" fill="currentColor" />
    </>
  ),
  calendar: (
    <>
      <rect x="3.5" y="5" width="17" height="15.5" rx="2.5" fill="currentColor" fillOpacity=".15" />
      <path d="M3.5 10h17M8 3v4M16 3v4M12 12.8v3" />
      <circle cx="12" cy="18" r=".6" fill="currentColor" />
    </>
  ),
};

export default function KpiIcon({ name, glow = false }: { name: keyof typeof PATHS; glow?: boolean }) {
  return (
    <span className={`kpi-ico ${glow ? "glow" : ""}`}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
        strokeLinecap="round" strokeLinejoin="round">
        {PATHS[name]}
      </svg>
    </span>
  );
}