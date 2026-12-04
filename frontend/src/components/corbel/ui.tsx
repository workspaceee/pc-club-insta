import { Children, ReactNode, cloneElement, isValidElement, useEffect, useState } from "react";
import { AnimatePresence, motion, animate, useMotionValue, useTransform } from "framer-motion";
import { Check, Loader2, TriangleAlert, X } from "lucide-react";

import { LOCALE, tx } from "@/lib/i18n";
export const EXPO: [number, number, number, number] = [0.16, 1, 0.3, 1];
export const BACK: [number, number, number, number] = [0.22, 1, 0.36, 1];

/* one entrance for every surface: short rise + fade, staggered by `delay` */
const RISE = { initial: { opacity: 0, y: 10 }, animate: { opacity: 1, y: 0 } };
const riseT = (delay = 0) => ({ duration: 0.42, ease: EXPO, delay });

export function Pane({ children, className = "", delay = 0, testId }: { children: ReactNode; className?: string; delay?: number; testId?: string }) {
  return (
    <motion.section data-testid={testId} className={`cb-pane p-4 ${className}`} {...RISE} transition={riseT(delay)}>
      {children}
    </motion.section>
  );
}

export function Tile({ tone = "sky", children, className = "", delay = 0, testId }: { tone?: "sky" | "mint" | "lemon" | "coral" | "ocean"; children: ReactNode; className?: string; delay?: number; testId?: string }) {
  return (
    <motion.div data-testid={testId} className={`${tone === "ocean" ? "cb-ocean" : `cb-tile cb-${tone}`} relative overflow-hidden p-4 ${className}`}
      {...RISE} transition={riseT(delay)}>
      {children}
    </motion.div>
  );
}

/* staggered lists: wrap a list in <Stagger> and each child in <StaggerItem>; delay is capped so long lists stay snappy */
export function Stagger({ children, className = "", as = "ul", testId }: { children: ReactNode; className?: string; as?: "ul" | "div" | "tbody"; testId?: string }) {
  const C: any = as;
  let i = 0;
  const kids = Children.map(children, (ch) => (isValidElement(ch) ? cloneElement(ch as any, { i: i++ }) : ch));
  return <C data-testid={testId} className={className}>{kids}</C>;
}
export function StaggerItem({ children, className = "", as = "li", testId, onClick, i = 0 }: { children: ReactNode; className?: string; as?: "li" | "div" | "tr"; testId?: string; onClick?: () => void; i?: number }) {
  const C: any = as === "li" ? motion.li : as === "tr" ? motion.tr : motion.div;
  return <C data-testid={testId} className={className} onClick={onClick} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.32, ease: EXPO, delay: 0.04 + Math.min(i, 12) * 0.03 }}>{children}</C>;
}

export function PaneHead({ title, hint, right, icon }: { title: ReactNode; hint?: ReactNode; right?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="mb-3 flex flex-wrap items-start justify-between gap-2.5">
      <div className="flex min-w-0 items-start gap-2.5">
        {icon && <span className="cb-ico" aria-hidden="true">{icon}</span>}
        <div className="min-w-0">
          <h2 className="text-[15px] font-bold leading-[1.3] tracking-[-0.015em]">{title}</h2>
          {hint && <p className="cb-muted mt-0.5 text-[12.5px] leading-snug">{hint}</p>}
        </div>
      </div>
      {right && <div className="flex flex-wrap items-center gap-2">{right}</div>}
    </div>
  );
}

/* long settings forms: a titled group with a description rail on wide screens */
export function FormSection({ icon, title, hint, children, delay = 0, testId, cols = 2 }: { icon?: ReactNode; title: string; hint?: ReactNode; children: ReactNode; delay?: number; testId?: string; cols?: 1 | 2 | 3 | 4 }) {
  const grid = cols === 1 ? "" : cols === 2 ? "sm:grid-cols-2" : cols === 3 ? "sm:grid-cols-2 xl:grid-cols-3" : "sm:grid-cols-2 xl:grid-cols-4";
  return (
    <Pane delay={delay} testId={testId} className="lg:grid lg:grid-cols-[230px_minmax(0,1fr)] lg:gap-6">
      <div className="mb-3 flex items-start gap-2.5 lg:mb-0">
        {icon && <span className="cb-ico" aria-hidden="true">{icon}</span>}
        <div className="min-w-0">
          <h2 className="text-[15px] font-bold leading-[1.3] tracking-[-0.015em]">{title}</h2>
          {hint && <p className="cb-muted mt-0.5 text-[12.5px] leading-snug">{hint}</p>}
        </div>
      </div>
      <div className={`grid min-w-0 gap-3 ${grid}`}>{children}</div>
    </Pane>
  );
}

type BtnProps = { children: ReactNode; onClick?: () => void; variant?: "ink" | "glass" | "ghost" | "danger"; size?: "sm" | "md"; disabled?: boolean; loading?: boolean; type?: "button" | "submit"; testId?: string; className?: string; title?: string };
export function Btn({ children, onClick, variant = "glass", size = "md", disabled, loading, type = "button", testId, className = "", title }: BtnProps) {
  return (
    <button type={type} title={title} aria-label={title} data-testid={testId} disabled={disabled || loading} onClick={onClick}
      className={`cb-btn ${variant === "ink" ? "cb-btn-ink" : variant === "ghost" ? "cb-btn-ghost" : variant === "danger" ? "cb-btn-danger" : ""} ${size === "sm" ? "cb-btn-sm" : ""} ${className}`}>
      {loading && <Loader2 size={15} className="animate-spin" aria-hidden="true" />}
      {children}
    </button>
  );
}

export function Switch({ on, onChange, label, testId }: { on: boolean; onChange: (v: boolean) => void; label: string; testId?: string }) {
  return (
    <button type="button" role="switch" aria-checked={on} aria-label={label} data-testid={testId} onClick={() => onChange(!on)}
      className={`relative inline-flex h-6 w-[42px] flex-none items-center rounded-full p-[3px] transition-colors duration-300 ${on ? "bg-[var(--cb-pill)]" : "bg-[var(--cb-line-2)]"}`}>
      <motion.span aria-hidden="true" className={`block h-[18px] w-[18px] rounded-full shadow-[0_1px_3px_rgba(0,0,0,.2)] ${on ? "bg-[var(--cb-on-pill)]" : "bg-white"}`}
        initial={false} animate={{ x: on ? 18 : 0 }} transition={{ duration: 0.35, ease: BACK }} />
    </button>
  );
}

export function Field({ label, children, hint, wide = false, full = false }: { label: string; children: ReactNode; hint?: ReactNode; wide?: boolean; full?: boolean }) {
  return (
    <label className={`grid min-w-0 content-start gap-1.5 ${wide ? "sm:col-span-2" : ""} ${full ? "col-span-full" : ""}`}>
      <span className="cb-label">{label}</span>
      {children}
      {hint && <span className="cb-faint text-[12px] leading-snug">{hint}</span>}
    </label>
  );
}

export function SwitchRow({ title, hint, on, onChange, testId }: { title: string; hint?: string; on: boolean; onChange: (v: boolean) => void; testId?: string }) {
  return (
    <div className="flex items-center justify-between gap-4 rounded-[14px] bg-[var(--cb-surface-2)] px-3.5 py-2.5 shadow-[inset_0_0_0_1px_var(--cb-line)]">
      <div className="min-w-0"><b className="text-[13px] font-semibold">{title}</b>{hint && <p className="cb-faint text-[12px] leading-snug">{hint}</p>}</div>
      <Switch on={on} onChange={onChange} label={title} testId={testId} />
    </div>
  );
}

export function Chip({ tone = "", children, dot = false, testId }: { tone?: "" | "up" | "down" | "warn" | "sea" | "ink"; children: ReactNode; dot?: boolean; testId?: string }) {
  return <span data-testid={testId} className={`cb-chip ${tone ? `is-${tone}` : ""}`}>{dot && <span className="cb-dot" />}{children}</span>;
}

export const CONV_STATUS: Record<string, { label: string; tone: "up" | "down" | "warn" | "sea" }> = {
  AUTO: { label: tx("AI отвечает"), tone: "up" },
  WAITING_HUMAN: { label: tx("Ждёт менеджера"), tone: "down" },
  HUMAN_ACTIVE: { label: tx("У менеджера"), tone: "warn" },
};
export const BOOKING_STATUS: Record<string, { label: string; tone: "" | "up" | "down" | "warn" | "sea" }> = {
  pending: { label: tx("Ждёт подтверждения"), tone: "warn" }, confirmed: { label: tx("Активна"), tone: "up" },
  cancelled: { label: tx("Отменена"), tone: "down" }, completed: { label: tx("Завершена"), tone: "sea" },
};
/** Status for display: a confirmed booking whose time is over shows as "Прошла" (club local time "YYYY-MM-DDTHH:MM"). */
export const bookingState = (b: any, nowLocal?: string) =>
  b.status === "confirmed" && nowLocal && b.end_local <= nowLocal ? { label: tx("Прошла"), tone: "sea" as const } : BOOKING_STATUS[b.status] || { label: b.status, tone: "" as const };

export function PillTabs<T extends string>({ items, value, onSelect, variant = "ink", label, layoutId }: { items: { id: T; label: string; count?: number }[]; value: T | null; onSelect: (v: T) => void; variant?: "ink" | "glass"; label: string; layoutId: string }) {
  const ink = variant === "ink";
  return (
    <nav aria-label={label} className={`cb-noscroll min-w-0 max-w-full overflow-x-auto rounded-full bg-[var(--cb-glass)] shadow-[inset_0_0_0_1px_var(--cb-rim)] ${ink ? "" : "backdrop-blur-md"}`}>
      <div className="relative flex w-max gap-0.5 p-1">
        {items.map((it) => {
          const on = it.id === value;
          return (
            <button key={it.id} type="button" data-testid={`tab-${it.id}`} aria-current={on ? "page" : undefined} onClick={() => onSelect(it.id)}
              className={`relative inline-flex items-center gap-1.5 whitespace-nowrap rounded-full font-semibold transition-colors ${ink ? "px-3.5 py-2" : "px-3 py-1.5"} text-[13px] ${on ? (ink ? "text-[var(--cb-on-pill)]" : "") : ink ? "hover:bg-[var(--cb-well)]" : "cb-muted hover:text-[var(--cb-text)]"}`}>
              {on && <motion.span layoutId={layoutId} className={`absolute inset-0 rounded-full ${ink ? "bg-[var(--cb-pill)]" : "bg-[var(--cb-glass-3)] shadow-[0_1px_2px_rgba(0,0,0,.06)] [.cb[data-theme=dark]_&]:bg-white/15"}`} transition={{ duration: 0.45, ease: EXPO }} />}
              <span className="relative z-[1]">{it.label}</span>
              {it.count ? <span className={`relative z-[1] min-w-5 rounded-full px-1.5 text-center text-[11px] font-bold leading-4 ${on && ink ? "bg-white/20" : "cb-well"}`}>{it.count}</span> : null}
            </button>
          );
        })}
      </div>
    </nav>
  );
}

export function RiseTitle({ text }: { text: string }) {
  let n = 0;
  return (
    <h1 aria-label={text} className="text-[22px] font-semibold leading-[1.08] tracking-[-0.025em] lg:text-[clamp(22px,1.7vw,28px)]">
      {text.split(" ").map((w, wi) => (
        <span key={`${text}-${wi}`} aria-hidden="true">
          <span className="inline-block overflow-hidden pb-[.08em] -mb-[.08em] align-top">
            {[...w].map((c, ci) => {
              const d = n++ * 0.018;
              return <motion.span key={ci} className="inline-block" initial={{ y: "105%" }} animate={{ y: 0 }} transition={{ duration: 0.6, ease: EXPO, delay: d }}>{c}</motion.span>;
            })}
          </span>{" "}
        </span>
      ))}
    </h1>
  );
}

export function Count({ value, format = (n: number) => Math.round(n).toLocaleString(LOCALE), className = "" }: { value: number; format?: (n: number) => string; className?: string }) {
  const mv = useMotionValue(0);
  const text = useTransform(mv, (v) => format(v));
  const [s, setS] = useState(format(0));
  useEffect(() => text.on("change", setS), [text]);
  useEffect(() => { const c = animate(mv, value || 0, { duration: 1.1, ease: EXPO }); return () => c.stop(); }, [value, mv]);
  return <span className={className}>{s}</span>;
}

/* small figure for summary strips */
export function Stat({ label, value, sub, icon, testId }: { label: string; value: ReactNode; sub?: ReactNode; icon?: ReactNode; testId?: string }) {
  return (
    <div className="cb-stat" data-testid={testId}>
      <span className="cb-faint flex items-center gap-1.5 text-[11.5px] font-bold uppercase tracking-[.06em]">{icon}{label}</span>
      <b className="text-[22px] font-semibold leading-none tracking-[-0.03em]">{value}</b>
      {sub && <span className="cb-muted text-[12px]">{sub}</span>}
    </div>
  );
}

export function Sheet({ open, onClose, title, children, testId, width = 460, footer, subtitle }: { open: boolean; onClose: () => void; title: string; children: ReactNode; testId?: string; width?: number; footer?: ReactNode; subtitle?: ReactNode }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    if (open) window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [open, onClose]);
  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50">
          <motion.div className="absolute inset-0 bg-[rgba(10,10,10,.3)] backdrop-blur-[2px]" onClick={onClose} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }} />
          <motion.aside role="dialog" aria-label={title} data-testid={testId}
            className="cb-float absolute bottom-3 right-3 top-3 flex flex-col overflow-hidden rounded-[22px] max-sm:left-3"
            style={{ width: `min(${width}px, calc(100vw - 24px))` }}
            initial={{ x: 36, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={{ x: 28, opacity: 0, transition: { duration: 0.18 } }} transition={{ duration: 0.42, ease: EXPO }}>
            <div className="flex flex-none items-center justify-between gap-3 border-b border-[var(--cb-line)] px-4 py-3">
              <div className="min-w-0"><b className="block truncate text-[15.5px] font-bold">{title}</b>{subtitle && <div className="cb-faint truncate text-[12px]">{subtitle}</div>}</div>
              <button type="button" data-testid="sheet-close" onClick={onClose} className="cb-btn cb-btn-ghost !h-9 !w-9 flex-none !p-0" aria-label={tx("Закрыть")}><X size={17} /></button>
            </div>
            <div className="cb-scroll grid min-h-0 flex-1 content-start gap-3 overflow-y-auto p-4">{children}</div>
            {footer && <div className="flex flex-none flex-wrap items-center justify-end gap-2 border-t border-[var(--cb-line)] px-4 py-3">{footer}</div>}
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}

/* sheet sub-group */
export function Group({ title, children, right }: { title: string; children: ReactNode; right?: ReactNode }) {
  return (
    <div className="grid gap-3 rounded-[16px] bg-[var(--cb-surface-2)] p-3 shadow-[inset_0_0_0_1px_var(--cb-line)]">
      <div className="flex items-center justify-between gap-2"><span className="cb-eyebrow">{title}</span>{right}</div>
      {children}
    </div>
  );
}

/* ── confirm dialog (imperative): await confirmDialog({...}) ─────────── */
type ConfirmOpts = { title: string; text?: string; ok?: string; cancel?: string; danger?: boolean };
let pushConfirm: ((o: ConfirmOpts & { resolve: (v: boolean) => void }) => void) | null = null;
export function confirmDialog(o: ConfirmOpts): Promise<boolean> {
  return new Promise((resolve) => (pushConfirm ? pushConfirm({ ...o, resolve }) : resolve(window.confirm(o.title))));
}
export function ConfirmHost() {
  const [cur, setCur] = useState<(ConfirmOpts & { resolve: (v: boolean) => void }) | null>(null);
  useEffect(() => { pushConfirm = setCur; return () => { pushConfirm = null; }; }, []);
  const done = (v: boolean) => { cur?.resolve(v); setCur(null); };
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") done(false); };
    if (cur) window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  });
  return (
    <AnimatePresence>
      {cur && (
        <div className="fixed inset-0 z-[60] grid place-items-center p-4">
          <motion.div className="absolute inset-0 bg-[rgba(10,10,10,.34)] backdrop-blur-[2px]" onClick={() => done(false)} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.16 }} />
          <motion.div role="alertdialog" aria-label={cur.title} data-testid="confirm-dialog" className="cb-float relative w-full max-w-[400px] rounded-[22px] p-5"
            initial={{ opacity: 0, scale: 0.96, y: 8 }} animate={{ opacity: 1, scale: 1, y: 0 }} exit={{ opacity: 0, scale: 0.97, transition: { duration: 0.14 } }} transition={{ duration: 0.3, ease: EXPO }}>
            <div className="mb-4 flex items-start gap-3">
              <span className={`cb-ico ${cur.danger ? "!bg-[var(--cb-down-soft)] !text-[var(--cb-down)]" : ""}`}><TriangleAlert size={16} /></span>
              <div className="min-w-0"><b className="block text-[15.5px]">{cur.title}</b>{cur.text && <p className="cb-muted mt-1 text-[13px] leading-snug">{cur.text}</p>}</div>
            </div>
            <div className="flex justify-end gap-2">
              <Btn size="sm" variant="ghost" onClick={() => done(false)} testId="confirm-cancel">{cur.cancel || tx("Отмена")}</Btn>
              <Btn size="sm" variant={cur.danger ? "danger" : "ink"} onClick={() => done(true)} testId="confirm-ok">{cur.ok || tx("Подтвердить")}</Btn>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}

export function Empty({ icon, title, hint, action }: { icon?: ReactNode; title: string; hint?: string; action?: ReactNode }) {
  return (
    <motion.div className="grid place-items-center gap-2 px-6 py-8 text-center" initial={{ opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.35, ease: EXPO }}>
      {icon && <span className="cb-well grid h-11 w-11 place-items-center rounded-full text-[var(--cb-primary)]">{icon}</span>}
      <b className="text-[14.5px]">{title}</b>
      {hint && <p className="cb-muted max-w-sm text-[13px]">{hint}</p>}
      {action}
    </motion.div>
  );
}

export function Loading({ label = tx("Загрузка…"), rows = 0 }: { label?: string; rows?: number }) {
  if (rows) return <div className="grid gap-2 py-1" aria-label={label}>{Array.from({ length: rows }, (_, i) => <span key={i} className="cb-skel h-10" style={{ animationDelay: `${i * 0.08}s` }} />)}</div>;
  return <div className="cb-muted flex items-center gap-2 p-6 text-[13px]"><Loader2 size={16} className="animate-spin" />{label}</div>;
}

export function SaveBar({ dirty, saving, onSave, onReset, savedAt }: { dirty: boolean; saving: boolean; onSave: () => void; onReset: () => void; savedAt?: number | null }) {
  return (
    <div className="sticky bottom-[84px] z-30 mt-1 flex justify-end lg:bottom-4">
      <motion.div className={`cb-float flex items-center gap-2 rounded-full p-1.5 pl-4 transition-shadow ${dirty ? "ring-1 ring-[var(--cb-text)]/20" : ""}`} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, ease: EXPO, delay: 0.15 }}>
        <span className="cb-muted text-[12.5px] font-semibold" data-testid="save-status">
          {saving ? tx("Сохраняем…") : dirty ? <span className="inline-flex items-center gap-1.5"><span className="h-1.5 w-1.5 rounded-full bg-[var(--cb-warn)]" />{tx("Есть несохранённые изменения")}</span> : savedAt ? <span className="inline-flex items-center gap-1 text-[var(--cb-up)]"><Check size={14} />{tx("Сохранено")}</span> : tx("Все изменения сохранены")}
        </span>
        <Btn size="sm" variant="ghost" onClick={onReset} disabled={!dirty || saving} testId="reset-btn">{tx("Отменить")}</Btn>
        <Btn size="sm" variant="ink" onClick={onSave} disabled={!dirty} loading={saving} testId="save-btn">{tx("Сохранить")}</Btn>
      </motion.div>
    </div>
  );
}

export function SecretField({ label, view, value, onChange, placeholder, testId, hint }: { label: string; view?: { set: boolean; masked: string }; value: string; onChange: (v: string) => void; placeholder?: string; testId?: string; hint?: ReactNode }) {
  return (
    <Field label={label} hint={hint ?? (view?.set ? tx("Сохранён: {0}. Оставьте поле пустым, чтобы не менять.", [view.masked]) : tx("Не задан. Хранится в зашифрованном виде и не показывается повторно."))}>
      <input type="password" autoComplete="new-password" className="cb-input" data-testid={testId} value={value} placeholder={view?.set ? view.masked : placeholder} onChange={(e) => onChange(e.target.value)} />
    </Field>
  );
}

/* 24-hour time picker (HH:MM), independent of the browser's AM/PM locale. */
const TIME_STEPS = Array.from({ length: 96 }, (_, i) => `${String(Math.floor(i / 4)).padStart(2, "0")}:${String((i % 4) * 15).padStart(2, "0")}`);
export function TimeField({ value, onChange, testId, disabled, className = "", ariaLabel, extra = [] }: { value: string; onChange: (v: string) => void; testId?: string; disabled?: boolean; className?: string; ariaLabel?: string; extra?: string[] }) {
  const opts = Array.from(new Set([...TIME_STEPS, ...extra, ...(value ? [value] : [])])).sort();
  return (
    <select className={`cb-input cb-select tabular-nums ${className}`} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)} data-testid={testId} aria-label={ariaLabel}>
      {opts.map((t) => <option key={t} value={t}>{t}</option>)}
    </select>
  );
}
