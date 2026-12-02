import { ReactNode, createContext, useContext, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { useLocation, useNavigate } from "react-router-dom";
import { MotionConfig, motion } from "framer-motion";
import { UserButton } from "@clerk/react";
import { AnimatePresence } from "framer-motion";
import { CalendarClock, FlaskConical, LayoutGrid, MessageSquare, MoreHorizontal, Moon, Plug, ScrollText, Settings, Sun } from "lucide-react";
import { ConfirmHost, EXPO, PillTabs, RiseTitle } from "@/components/corbel/ui";
import { AIHealthBanner } from "@/components/layout/AIHealthBanner";
import { useGet } from "@/lib/api";

import { LANG, setLang, tx } from "@/lib/i18n";
export type Palette = "mono" | "pastel" | "ocean" | "sage";
const ThemeCtx = createContext<{ theme: string; palette: Palette }>({ theme: "light", palette: "mono" });
export const useTheme = () => useContext(ThemeCtx);

type Tab = { id: string; label: string; path: string; icon: any; admin?: boolean; subs?: { id: string; label: string; path: string }[] };
export const TABS: Tab[] = [
  { id: "dashboard", label: tx("Обзор"), path: "/", icon: LayoutGrid },
  { id: "conversations", label: tx("Диалоги"), path: "/conversations", icon: MessageSquare },
  { id: "test-chat", label: tx("Тестовый чат"), path: "/test-chat", icon: FlaskConical },
  { id: "bookings", label: tx("Брони"), path: "/bookings", icon: CalendarClock },
  { id: "settings", label: tx("Настройки"), path: "/settings/business", icon: Settings, admin: true, subs: [
    { id: "business", label: tx("Бизнес"), path: "/settings/business" },
    { id: "ai", label: tx("AI-администратор"), path: "/settings/ai" },
    { id: "brain", label: tx("Мозг"), path: "/settings/brain" },
    { id: "knowledge", label: tx("База знаний"), path: "/settings/knowledge" },
    { id: "templates", label: tx("Ответы и сценарии"), path: "/settings/templates" },
    { id: "tariffs", label: tx("Тарифы и услуги"), path: "/settings/tariffs" },
    { id: "booking", label: tx("Бронирование"), path: "/settings/booking" },
    { id: "risk", label: tx("Риски и передача"), path: "/settings/risk" },
  ] },
  { id: "integrations", label: tx("Интеграции"), path: "/settings/instagram", icon: Plug, admin: true, subs: [
    { id: "instagram", label: "Instagram", path: "/settings/instagram" },
    { id: "telegram", label: "Telegram", path: "/settings/telegram" },
  ] },
  { id: "journal", label: tx("Журнал"), path: "/audit", icon: ScrollText, admin: true, subs: [
    { id: "audit", label: tx("События"), path: "/audit" },
    { id: "users", label: tx("Доступ к панели"), path: "/users" },
  ] },
];

function locate(pathname: string) {
  for (const t of TABS) {
    const sub = t.subs?.find((s) => pathname.startsWith(s.path));
    if (sub) return { tab: t, sub };
  }
  const tab = TABS.slice(1).find((t) => pathname.startsWith(t.path)) || TABS[0];
  return { tab, sub: null as any };
}

export function Logo({ className = "" }: { className?: string }) {
  return <svg viewBox="0 0 24 24" className={className} aria-hidden="true"><path d="M4.5 3.5h15v4.2h-4.6v4.4h-4.4v4.4H6.6v4h-2.1z" fill="currentColor" /></svg>;
}


export default function Shell({ children, role, title }: { children: ReactNode; role: string; title?: string }) {
  const nav = useNavigate();
  const { pathname } = useLocation();
  const [theme, setTheme] = useState(() => localStorage.getItem("cb-theme") || "light");
  const palette: Palette = "mono"; // only black & white, light and dark themes
  const rootRef = useRef<HTMLDivElement>(null);
  useEffect(() => { localStorage.setItem("cb-theme", theme); document.documentElement.classList.toggle("dark", theme === "dark"); }, [theme]);
  // Corbel theme switch: circular wipe from the toggle via the View Transitions API (falls back to an instant swap)
  const switchTheme = (btn: HTMLElement) => {
    const next = theme === "dark" ? "light" : "dark";
    const flip = () => flushSync(() => { if (rootRef.current) rootRef.current.dataset.theme = next; setTheme(next); });
    const doc = document as Document & { startViewTransition?: (cb: () => void) => { ready: Promise<void> } };
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!doc.startViewTransition || reduce) { flip(); return; }
    const r = btn.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    const end = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
    doc.startViewTransition(flip).ready.then(() => {
      document.documentElement.animate(
        { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${end}px at ${x}px ${y}px)`] },
        { duration: 620, easing: "cubic-bezier(.65,0,.35,1)", pseudoElement: "::view-transition-new(root)" },
      );
    }).catch(() => {});
  };
  const counts = useGet<any>(["conv-counts"], "/conversations?status=WAITING_HUMAN", { refetchInterval: 15000 });
  const waiting = counts.data?.counts?.WAITING_HUMAN || 0;
  const tabs = TABS.filter((t) => !t.admin || role === "admin");
  const [more, setMore] = useState(false);
  useEffect(() => setMore(false), [pathname]);
  const extra = tabs.filter((t) => t.id === "integrations" || t.id === "journal");
  const { tab, sub } = locate(pathname);
  const heading = title || sub?.label || tab.label;

  return (
    <ThemeCtx.Provider value={{ theme, palette }}>
      <MotionConfig reducedMotion="user">
      <div ref={rootRef} data-theme={theme} data-palette={palette} className="cb relative isolate min-h-[100dvh] w-full min-w-0 overflow-x-clip">
        <div className="cb-mesh pointer-events-none fixed inset-0 -z-10 overflow-hidden" aria-hidden="true"><i /><i /><i /></div>
        <div className="relative mx-auto flex w-full max-w-[100rem] flex-col">
          <div className="fixed inset-x-0 bottom-[max(12px,env(safe-area-inset-bottom))] z-40 flex justify-center lg:inset-x-auto lg:bottom-0 lg:left-5 lg:top-0 lg:items-center">
            <motion.nav aria-label={tx("Навигация")} className="relative flex gap-1 rounded-full bg-[var(--cb-dock)] p-1.5 text-[var(--cb-on-dock)] shadow-[0_20px_40px_-18px_rgba(10,20,30,.5)] lg:flex-col lg:p-2"
              initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.7, ease: EXPO, delay: 0.1 }}>
              {tabs.map((t) => (
                <button key={t.id} type="button" data-testid={`dock-${t.id}`} onClick={() => nav(t.path)} aria-current={tab.id === t.id ? "page" : undefined} aria-label={t.label} className={`cb-dock-btn ${t.id === "integrations" || t.id === "journal" ? "max-sm:!hidden" : ""}`}>
                  <t.icon size={18} aria-hidden="true" />
                  {t.id === "conversations" && waiting > 0 && <span className="absolute right-px top-0.5 h-[18px] min-w-[18px] rounded-full bg-[var(--cb-coral)] px-[5px] text-center text-[11px] font-bold leading-[18px] text-[#14202a]">{waiting}</span>}
                  <span className="cb-tipr">{t.label}</span>
                </button>
              ))}
              {extra.length > 0 && (
                <button type="button" data-testid="dock-more" className="cb-dock-btn sm:!hidden" aria-label={tx("Ещё")} aria-expanded={more}
                  data-on={extra.some((t) => t.id === tab.id) ? "true" : undefined} onClick={() => setMore(!more)}><MoreHorizontal size={18} /></button>
              )}
              <span className="mx-1 my-2.5 w-px bg-white/15 lg:mx-2.5 lg:my-1 lg:h-px lg:w-auto" aria-hidden="true" />
              <button type="button" data-testid="lang-toggle" className="cb-dock-btn text-[12px] font-bold tracking-[.04em]" aria-label={tx("Язык панели")}
                onClick={() => setLang(LANG === "en" ? "ru" : "en")}>
                {LANG === "en" ? "RU" : "EN"}<span className="cb-tipr">{LANG === "en" ? "Русский интерфейс" : "English interface"}</span>
              </button>
              <button type="button" data-testid="theme-toggle" className="cb-dock-btn" aria-label={tx("Тема")} onClick={(e) => switchTheme(e.currentTarget)}>
                {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}<span className="cb-tipr">{theme === "dark" ? tx("Светлая тема") : tx("Тёмная тема")}</span>
              </button>
            </motion.nav>
            <AnimatePresence>
              {more && (
                <div className="pointer-events-none absolute inset-x-0 bottom-[64px] z-50 flex justify-center sm:hidden">
                <motion.div className="cb-float pointer-events-auto w-[min(300px,calc(100vw-24px))] rounded-[20px] p-2" data-testid="dock-more-menu"
                  initial={{ opacity: 0, y: 8, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: 6, transition: { duration: 0.14 } }} transition={{ duration: 0.28, ease: EXPO }}>
                  {extra.map((t) => (
                    <div key={t.id} className="p-1">
                      <p className="cb-eyebrow flex items-center gap-1.5 px-2 pb-1 pt-1"><t.icon size={12} />{t.label}</p>
                      {t.subs!.map((s2) => (
                        <button key={s2.id} type="button" onClick={() => nav(s2.path)} data-testid={`more-${s2.id}`}
                          className={`flex w-full items-center rounded-[12px] px-2.5 py-2 text-left text-[13.5px] font-semibold ${pathname.startsWith(s2.path) ? "bg-[var(--cb-pill)] text-[var(--cb-on-pill)]" : "hover:bg-[var(--cb-well)]"}`}>{s2.label}</button>
                      ))}
                    </div>
                  ))}
                </motion.div>
                </div>
              )}
            </AnimatePresence>
          </div>

          <motion.header className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3.5 px-3 pb-2.5 pt-3 sm:px-6 lg:grid-cols-[auto_1fr_auto] lg:gap-5 lg:pb-3 lg:pl-[100px] lg:pr-7 lg:pt-4"
            initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: EXPO }}>
            <button type="button" onClick={() => nav("/")} data-testid="brand" className="inline-flex min-w-0 items-center gap-2.5 rounded-[14px] text-left">
              <span className="grid h-9 w-9 flex-none place-items-center rounded-[12px] bg-[var(--cb-pill)] text-[var(--cb-on-pill)]"><Logo className="h-5 w-5" /></span>
              <span className="grid min-w-0 leading-[1.2]"><b className="truncate text-[17px] font-bold tracking-[-0.02em] max-md:text-[15px]">{tx("AI-администратор")}</b><small className="cb-muted whitespace-nowrap text-xs max-xl:hidden">{tx("Компьютерный клуб · Instagram Direct")}</small></span>
            </button>
            <div className="relative order-last col-span-2 min-w-0 lg:order-none lg:col-span-1 lg:justify-self-center">
              <PillTabs layoutId="top-tabs" label={tx("Разделы")} value={tab.id} onSelect={(id) => nav(tabs.find((t) => t.id === id)!.path)}
                items={tabs.map((t) => ({ id: t.id, label: t.label, count: t.id === "conversations" ? waiting : 0 }))} />
            </div>
            <div className="flex items-center gap-2.5 justify-self-end">
              <span className="grid h-10 w-10 place-items-center rounded-full bg-[var(--cb-glass-2)] shadow-[inset_0_0_0_1px_var(--cb-rim)]" data-testid="user-menu"><UserButton /></span>
            </div>
          </motion.header>

          <main className="min-w-0 flex-1 px-3 pb-[112px] sm:px-6 lg:pb-8 lg:pl-[100px] lg:pr-7">
            <div className="mb-3 flex min-h-10 flex-wrap items-center gap-x-[clamp(16px,2vw,28px)] gap-y-2.5">
              <RiseTitle key={heading} text={heading} />
              {tab.subs && (
                <motion.div key={`sub-${tab.id}`} className="min-w-0 max-w-full" initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.5, ease: EXPO }}>
                  <PillTabs layoutId={`sub-${tab.id}`} variant="glass" label={tx("Подразделы")} value={sub?.id || null} onSelect={(id) => nav(tab.subs!.find((s) => s.id === id)!.path)} items={tab.subs.map((s) => ({ id: s.id, label: s.label }))} />
                </motion.div>
              )}
            </div>
            <AIHealthBanner admin={role === "admin"} />
            <motion.div key={`${tab.id}-${sub?.id || ""}`} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.36, ease: EXPO }} className="min-w-0" data-testid="page-root">
              {children}
            </motion.div>
          </main>
        </div>
        <ConfirmHost />
      </div>
      </MotionConfig>
    </ThemeCtx.Provider>
  );
}

export function AuthFrame({ children }: { children: ReactNode }) {
  const theme = localStorage.getItem("cb-theme") || "light";
  const palette = "mono";
  return (
    <div data-theme={theme} data-palette={palette} className="cb relative isolate grid min-h-[100dvh] lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
      <div className="cb-mesh pointer-events-none fixed inset-0 -z-10 overflow-hidden" aria-hidden="true"><i /><i /><i /></div>
      <div className="hidden p-6 lg:flex">
        <div className="cb-callout relative flex w-full flex-col justify-between overflow-hidden rounded-[28px] p-10">
          <span className="grid h-12 w-12 place-items-center rounded-[15px] bg-white/15"><Logo className="h-6 w-6" /></span>
          <div>
            <p className="mb-3 text-[12px] font-bold uppercase tracking-[.1em] opacity-70">{tx("Компьютерный клуб · Instagram Direct")}</p>
            <h1 className="max-w-[520px] text-[clamp(32px,3.4vw,52px)] font-semibold leading-[1.02] tracking-[-0.03em]">{tx("AI-администратор отвечает клиентам, бронирует места и зовёт вас, когда нужен человек.")}</h1>
          </div>
          <div className="flex flex-wrap gap-2 text-[12.5px] font-semibold">
            {[tx("Только подтверждённые данные"), tx("Защита от двойной брони"), tx("Передача менеджеру в Telegram")].map((s) => <span key={s} className="rounded-full bg-white/12 px-3 py-1.5">{s}</span>)}
          </div>
        </div>
      </div>
      <div className="relative flex items-center justify-center p-4">
        <button type="button" data-testid="auth-lang-toggle" onClick={() => setLang(LANG === "en" ? "ru" : "en")}
          className="cb-btn cb-btn-sm absolute right-4 top-4">{LANG === "en" ? "Русский" : "English"}</button>
        {children}
      </div>
    </div>
  );
}
