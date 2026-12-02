import { ReactNode, createContext, useContext, useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { UserButton } from "@clerk/react";
import { BookOpen, CalendarClock, FlaskConical, LayoutGrid, MessageSquare, Moon, Palette, Plug, ScrollText, Settings, Sun } from "lucide-react";
import { EXPO, PillTabs, RiseTitle } from "@/components/corbel/ui";
import { useGet } from "@/lib/api";

export type Palette = "mono" | "pastel" | "ocean" | "sage";
const ThemeCtx = createContext<{ theme: string; palette: Palette }>({ theme: "light", palette: "mono" });
export const useTheme = () => useContext(ThemeCtx);

type Tab = { id: string; label: string; path: string; icon: any; admin?: boolean; subs?: { id: string; label: string; path: string }[] };
export const TABS: Tab[] = [
  { id: "dashboard", label: "Обзор", path: "/", icon: LayoutGrid },
  { id: "conversations", label: "Диалоги", path: "/conversations", icon: MessageSquare },
  { id: "test-chat", label: "Тестовый чат", path: "/test-chat", icon: FlaskConical },
  { id: "bookings", label: "Брони", path: "/bookings", icon: CalendarClock },
  { id: "settings", label: "Настройки", path: "/settings/business", icon: Settings, admin: true, subs: [
    { id: "business", label: "Бизнес", path: "/settings/business" },
    { id: "ai", label: "AI-администратор", path: "/settings/ai" },
    { id: "knowledge", label: "База знаний", path: "/settings/knowledge" },
    { id: "templates", label: "Ответы и сценарии", path: "/settings/templates" },
    { id: "tariffs", label: "Тарифы и услуги", path: "/settings/tariffs" },
    { id: "booking", label: "Бронирование", path: "/settings/booking" },
    { id: "risk", label: "Риски и передача", path: "/settings/risk" },
  ] },
  { id: "integrations", label: "Интеграции", path: "/settings/instagram", icon: Plug, admin: true, subs: [
    { id: "instagram", label: "Instagram", path: "/settings/instagram" },
    { id: "telegram", label: "Telegram", path: "/settings/telegram" },
  ] },
  { id: "journal", label: "Журнал", path: "/audit", icon: ScrollText, admin: true, subs: [
    { id: "audit", label: "События", path: "/audit" },
    { id: "users", label: "Доступ к панели", path: "/users" },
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

const PALETTES: { id: Palette; label: string; sw: string[] }[] = [
  { id: "mono", label: "Ч/Б", sw: ["#121212", "#ffffff", "#e2e2de", "#d2d2cd"] },
  { id: "pastel", label: "Пастель", sw: ["#a9d2f1", "#a7e1ca", "#f1e08f", "#f6b4a3"] },
  { id: "ocean", label: "Океан", sw: ["#9fcbef", "#9fdce0", "#cfe3f5", "#8fc6d6"] },
  { id: "sage", label: "Шалфей", sw: ["#bfe0c4", "#a9dcc6", "#ece2a8", "#e9c9a7"] },
];

export default function Shell({ children, role, title }: { children: ReactNode; role: string; title?: string }) {
  const nav = useNavigate();
  const { pathname } = useLocation();
  const [theme, setTheme] = useState(() => localStorage.getItem("cb-theme") || "light");
  const [palette, setPalette] = useState<Palette>(() => (localStorage.getItem("cb-palette") as Palette) || "mono");
  const [palOpen, setPalOpen] = useState(false);
  useEffect(() => { localStorage.setItem("cb-theme", theme); document.documentElement.classList.toggle("dark", theme === "dark"); }, [theme]);
  useEffect(() => { localStorage.setItem("cb-palette", palette); }, [palette]);
  const counts = useGet<any>(["conv-counts"], "/conversations?status=WAITING_HUMAN", { refetchInterval: 15000 });
  const waiting = counts.data?.counts?.WAITING_HUMAN || 0;
  const tabs = TABS.filter((t) => !t.admin || role === "admin");
  const { tab, sub } = locate(pathname);
  const heading = title || sub?.label || tab.label;

  return (
    <ThemeCtx.Provider value={{ theme, palette }}>
      <div data-theme={theme} data-palette={palette} className="cb relative isolate min-h-[100dvh] w-full min-w-0 overflow-x-clip">
        <div className="cb-mesh pointer-events-none fixed inset-0 -z-10 overflow-hidden" aria-hidden="true"><i /><i /><i /></div>
        <div className="relative mx-auto flex w-full max-w-[100rem] flex-col">
          <div className="fixed inset-x-0 bottom-[max(12px,env(safe-area-inset-bottom))] z-40 flex justify-center lg:inset-x-auto lg:bottom-0 lg:left-5 lg:top-0 lg:items-center">
            <motion.nav aria-label="Навигация" className="relative flex gap-1 rounded-full bg-[var(--cb-dock)] p-1.5 text-[var(--cb-on-dock)] shadow-[0_20px_40px_-18px_rgba(10,20,30,.5)] lg:flex-col lg:p-2"
              initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.7, ease: EXPO, delay: 0.1 }}>
              {tabs.map((t) => (
                <button key={t.id} type="button" data-testid={`dock-${t.id}`} onClick={() => nav(t.path)} aria-current={tab.id === t.id ? "page" : undefined} aria-label={t.label} className={`cb-dock-btn ${t.id === "integrations" || t.id === "journal" ? "max-sm:!hidden" : ""}`}>
                  <t.icon size={18} aria-hidden="true" />
                  {t.id === "conversations" && waiting > 0 && <span className="absolute right-px top-0.5 h-[18px] min-w-[18px] rounded-full bg-[var(--cb-coral)] px-[5px] text-center text-[11px] font-bold leading-[18px] text-[#14202a]">{waiting}</span>}
                  <span className="cb-tipr">{t.label}</span>
                </button>
              ))}
              <span className="mx-1 my-2.5 w-px bg-white/15 lg:mx-2.5 lg:my-1 lg:h-px lg:w-auto" aria-hidden="true" />
              <button type="button" data-testid="theme-toggle" className="cb-dock-btn" aria-label="Тема" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
                {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}<span className="cb-tipr">{theme === "dark" ? "Светлая тема" : "Тёмная тема"}</span>
              </button>
              <button type="button" data-testid="palette-toggle" className="cb-dock-btn max-sm:!hidden" aria-label="Палитра" aria-expanded={palOpen} onClick={() => setPalOpen((o) => !o)}>
                <Palette size={18} /><span className="cb-tipr">Палитра</span>
              </button>
              {palOpen && (
                <div className="cb-float absolute bottom-[calc(100%+10px)] left-1/2 grid w-[220px] -translate-x-1/2 gap-1 rounded-[20px] p-2 text-[var(--cb-text)] lg:bottom-auto lg:left-[calc(100%+14px)] lg:top-1/2 lg:translate-x-0 lg:-translate-y-1/2">
                  {PALETTES.map((p) => (
                    <button key={p.id} type="button" data-testid={`palette-${p.id}`} onClick={() => { setPalette(p.id); setPalOpen(false); }} className={`flex items-center justify-between rounded-[14px] px-3 py-2 text-[13px] font-semibold ${palette === p.id ? "bg-[var(--cb-well)]" : "hover:bg-[var(--cb-well)]"}`}>
                      {p.label}<span className="flex">{p.sw.map((c) => <i key={c} className="-ml-1 h-4 w-4 rounded-full shadow-[0_0_0_2px_var(--cb-float),inset_0_0_0_1px_rgba(0,0,0,.12)]" style={{ background: c }} />)}</span>
                    </button>
                  ))}
                </div>
              )}
            </motion.nav>
          </div>

          <motion.header className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3.5 px-4 pb-3 pt-4 sm:px-6 lg:grid-cols-[auto_1fr_auto] lg:gap-5 lg:pb-5 lg:pl-[104px] lg:pr-7 lg:pt-[22px]"
            initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: EXPO }}>
            <button type="button" onClick={() => nav("/")} data-testid="brand" className="inline-flex min-w-0 items-center gap-2.5 rounded-[14px] text-left">
              <span className="grid h-10 w-10 flex-none place-items-center rounded-[13px] bg-[var(--cb-pill)] text-[var(--cb-on-pill)]"><Logo className="h-5 w-5" /></span>
              <span className="grid min-w-0 leading-[1.2]"><b className="truncate text-[17px] font-bold tracking-[-0.02em] max-md:text-[15px]">AI-администратор</b><small className="cb-muted whitespace-nowrap text-xs max-xl:hidden">Компьютерный клуб · Instagram Direct</small></span>
            </button>
            <div className="relative order-last col-span-2 min-w-0 lg:order-none lg:col-span-1 lg:justify-self-center">
              <PillTabs layoutId="top-tabs" label="Разделы" value={tab.id} onSelect={(id) => nav(tabs.find((t) => t.id === id)!.path)}
                items={tabs.map((t) => ({ id: t.id, label: t.label, count: t.id === "conversations" ? waiting : 0 }))} />
            </div>
            <div className="flex items-center gap-2.5 justify-self-end">
              <span className="grid h-11 w-11 place-items-center rounded-full bg-[var(--cb-glass-2)] shadow-[inset_0_0_0_1px_var(--cb-rim)]" data-testid="user-menu"><UserButton /></span>
            </div>
          </motion.header>

          <main className="min-w-0 flex-1 px-4 pb-[120px] sm:px-6 lg:pb-10 lg:pl-[104px] lg:pr-7">
            <div className="mb-5 flex min-h-12 flex-wrap items-center gap-x-[clamp(20px,2.4vw,36px)] gap-y-3 max-md:mb-4">
              <RiseTitle key={heading} text={heading} />
              {tab.subs && (
                <motion.div key={`sub-${tab.id}`} className="min-w-0 max-w-full" initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.5, ease: EXPO }}>
                  <PillTabs layoutId={`sub-${tab.id}`} variant="glass" label="Подразделы" value={sub?.id || null} onSelect={(id) => nav(tab.subs!.find((s) => s.id === id)!.path)} items={tab.subs.map((s) => ({ id: s.id, label: s.label }))} />
                </motion.div>
              )}
            </div>
            {children}
          </main>
        </div>
      </div>
    </ThemeCtx.Provider>
  );
}

export function AuthFrame({ children }: { children: ReactNode }) {
  const theme = localStorage.getItem("cb-theme") || "light";
  const palette = localStorage.getItem("cb-palette") || "mono";
  return (
    <div data-theme={theme} data-palette={palette} className="cb relative isolate grid min-h-[100dvh] lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
      <div className="cb-mesh pointer-events-none fixed inset-0 -z-10 overflow-hidden" aria-hidden="true"><i /><i /><i /></div>
      <div className="hidden p-6 lg:flex">
        <div className="cb-callout relative flex w-full flex-col justify-between overflow-hidden rounded-[28px] p-10">
          <span className="grid h-12 w-12 place-items-center rounded-[15px] bg-white/15"><Logo className="h-6 w-6" /></span>
          <div>
            <p className="mb-3 text-[12px] font-bold uppercase tracking-[.1em] opacity-70">Компьютерный клуб · Instagram Direct</p>
            <h1 className="max-w-[520px] text-[clamp(32px,3.4vw,52px)] font-semibold leading-[1.02] tracking-[-0.03em]">AI-администратор отвечает клиентам, бронирует места и зовёт вас, когда нужен человек.</h1>
          </div>
          <div className="flex flex-wrap gap-2 text-[12.5px] font-semibold">
            {["Только подтверждённые данные", "Защита от двойной брони", "Передача менеджеру в Telegram"].map((s) => <span key={s} className="rounded-full bg-white/12 px-3 py-1.5">{s}</span>)}
          </div>
        </div>
      </div>
      <div className="flex items-center justify-center p-4">{children}</div>
    </div>
  );
}
