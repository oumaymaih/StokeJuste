const KEY = "stockjuste_alert_days";

export function getAlertDays(): number {
  try {
    const n = Number(localStorage.getItem(KEY));
    return n >= 1 && n <= 90 ? Math.round(n) : 7;
  } catch {
    return 7;
  }
}

export function setAlertDays(n: number) {
  try {
    localStorage.setItem(KEY, String(n));
  } catch {
    /* ignore */
  }
}