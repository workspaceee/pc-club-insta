import { LOCALE } from "@/lib/i18n";
import { useGet } from "@/lib/api";

export type MoneyCfg = { currency?: string; currency_code?: string; currency_position?: "before" | "after"; price_decimals?: number };

/** Formats an amount exactly like the backend (core/money.py) — one currency setting for the whole club. */
export function formatMoney(n: number | null | undefined, cfg?: MoneyCfg | null): string {
  if (n == null || Number.isNaN(Number(n))) return "—";
  const dec = (cfg?.price_decimals || 0) >= 2 ? 2 : 0;
  let num = Number(n).toLocaleString(LOCALE, { minimumFractionDigits: dec, maximumFractionDigits: dec }).replace(/\u00a0/g, " ");
  if (dec && /[,.]00$/.test(num)) num = num.slice(0, -3);
  const sym = (cfg?.currency || "").trim() || "₽";
  return cfg?.currency_position === "before" ? `${sym}${num}` : `${num} ${sym}`;
}

export function useMoney() {
  const biz = useGet<MoneyCfg>(["s-business"], "/settings/business");
  const cfg = biz.data || null;
  return { fmt: (n: number | null | undefined) => formatMoney(n, cfg), symbol: (cfg?.currency || "").trim() || "₽", cfg };
}
