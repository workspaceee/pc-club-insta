import { ReactNode, useEffect, useState } from "react";
import { AnimatePresence, motion, animate, useMotionValue, useTransform } from "framer-motion";
import { Check, Loader2, X } from "lucide-react";

export const EXPO: [number, number, number, number] = [0.16, 1, 0.3, 1];
export const BACK: [number, number, number, number] = [0.22, 1, 0.36, 1];

export function Pane({ children, className = "", delay = 0, testId }: { children: ReactNode; className?: string; delay?: number; testId?: string }) {
  return (
    <motion.section data-testid={testId} className={`cb-pane p-4 ${className}`} initial={{ opacity: 0, y: 14, scale: 0.985 }}
      animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ duration: 0.7, ease: EXPO, delay }}>
      {children}
    </motion.section>
  );
}

export function Tile({ tone = "sky", children, className = "", delay = 0, testId }: { tone?: "sky" | "mint" | "lemon" | "coral" | "ocean"; children: ReactNode; className?: string; delay?: number; testId?: string }) {
  return (
    <motion.div data-testid={testId} className={`${tone === "ocean" ? "cb-ocean" : `cb-tile cb-${tone}`} relative overflow-hidden p-4 ${className}`}
      initial={{ opacity: 0, y: 14, scale: 0.985 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ duration: 0.7, ease: EXPO, delay }}>
      {children}
    </motion.div>
  );
}

export function PaneHead({ title, hint, right }: { title: ReactNode; hint?: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-3 flex flex-wrap items-start justify-between gap-2.5">
      <div className="min-w-0">
        <h2 className="text-[15.5px] font-bold tracking-[-0.015em]">{title}</h2>
        {hint && <p className="cb-muted mt-0.5 text-[12.5px] leading-snug">{hint}</p>}
      </div>
      {right && <div className="flex flex-wrap items-center gap-2">{right}</div>}
    </div>
  );
}

type BtnProps = { children: ReactNode; onClick?: () => void; variant?: "ink" | "glass" | "ghost"; size?: "sm" | "md"; disabled?: boolean; loading?: boolean; type?: "button" | "submit"; testId?: string; className?: string; title?: string };
export function Btn({ children, onClick, variant = "glass", size = "md", disabled, loading, type = "button", testId, className = "", title }: BtnProps) {
  return (
    <button type={type} title={title} data-testid={testId} disabled={disabled || loading} onClick={onClick}
      className={`cb-btn ${variant === "ink" ? "cb-btn-ink" : variant === "ghost" ? "cb-btn-ghost" : ""} ${size === "sm" ? "cb-btn-sm" : ""} ${className}`}>
      {loading && <Loader2 size={15} className="animate-spin" aria-hidden="true" />}
      {children}
    </button>
  );
}

export function Switch({ on, onChange, label, testId }: { on: boolean; onChange: (v: boolean) => void; label: string; testId?: string }) {
  return (
    <button type="button" role="switch" aria-checked={on} aria-label={label} data-testid={testId} onClick={() => onChange(!on)}
      className={`relative inline-flex h-7 w-12 flex-none items-center rounded-full p-[3px] transition-colors duration-300 ${on ? "bg-[var(--cb-pill)]" : "bg-[var(--cb-line-2)]"}`}>
      <motion.span aria-hidden="true" className={`block h-[22px] w-[22px] rounded-full shadow-[0_1px_3px_rgba(0,0,0,.2)] ${on ? "bg-[var(--cb-on-pill)]" : "bg-white"}`}
        initial={false} animate={{ x: on ? 20 : 0 }} transition={{ duration: 0.4, ease: BACK }} />
    </button>
  );
}

export function Field({ label, children, hint, wide = false }: { label: string; children: ReactNode; hint?: ReactNode; wide?: boolean }) {
  return (
    <label className={`grid min-w-0 content-start gap-1.5 ${wide ? "sm:col-span-2" : ""}`}>
      <span className="cb-label">{label}</span>
      {children}
      {hint && <span className="cb-faint text-[12px] leading-snug">{hint}</span>}
    </label>
  );
}

export function SwitchRow({ title, hint, on, onChange, testId }: { title: string; hint?: string; on: boolean; onChange: (v: boolean) => void; testId?: string }) {
  return (
    <div className="flex items-center justify-between gap-4 rounded-[16px] bg-[var(--cb-surface-2)] px-3.5 py-2.5 shadow-[inset_0_0_0_1px_var(--cb-line)]">
      <div className="min-w-0"><b className="text-[13px] font-semibold">{title}</b>{hint && <p className="cb-faint text-[12px]">{hint}</p>}</div>
      <Switch on={on} onChange={onChange} label={title} testId={testId} />
    </div>
  );
}

export function Chip({ tone = "", children, dot = false, testId }: { tone?: "" | "up" | "down" | "warn" | "sea" | "ink"; children: ReactNode; dot?: boolean; testId?: string }) {
  return <span data-testid={testId} className={`cb-chip ${tone ? `is-${tone}` : ""}`}>{dot && <span className="cb-dot" />}{children}</span>;
}

export const CONV_STATUS: Record<string, { label: string; tone: "up" | "down" | "warn" | "sea" }> = {
  AUTO: { label: "AI отвечает", tone: "up" },
  WAITING_HUMAN: { label: "Ждёт менеджера", tone: "down" },
  HUMAN_ACTIVE: { label: "У менеджера", tone: "warn" },
};
export const BOOKING_STATUS: Record<string, { label: string; tone: "" | "up" | "down" | "warn" | "sea" }> = {
  pending: { label: "Ожидает", tone: "warn" }, confirmed: { label: "Подтверждена", tone: "up" },
  cancelled: { label: "Отменена", tone: "down" }, completed: { label: "Завершена", tone: "sea" },
};

export function PillTabs<T extends string>({ items, value, onSelect, variant = "ink", label, layoutId }: { items: { id: T; label: string; count?: number }[]; value: T | null; onSelect: (v: T) => void; variant?: "ink" | "glass"; label: string; layoutId: string }) {
  const ink = variant === "ink";
  return (
    <nav aria-label={label} className={`cb-noscroll min-w-0 max-w-full overflow-x-auto rounded-full bg-[var(--cb-glass)] shadow-[inset_0_0_0_1px_var(--cb-rim)] ${ink ? "" : "backdrop-blur-md"}`}>
      <div className="relative flex w-max gap-0.5 p-1">
        {items.map((it) => {
          const on = it.id === value;
          return (
            <button key={it.id} type="button" data-testid={`tab-${it.id}`} aria-current={on ? "page" : undefined} onClick={() => onSelect(it.id)}
              className={`relative inline-flex items-center gap-1.5 whitespace-nowrap rounded-full font-semibold transition-colors ${ink ? "px-4 py-2.5" : "px-[15px] py-2"} text-[13.5px] ${on ? (ink ? "text-[var(--cb-on-pill)]" : "") : ink ? "hover:bg-[var(--cb-well)]" : "cb-muted hover:text-[var(--cb-text)]"}`}>
              {on && <motion.span layoutId={layoutId} className={`absolute inset-0 rounded-full ${ink ? "bg-[var(--cb-pill)]" : "bg-[var(--cb-glass-3)] [.cb[data-theme=dark]_&]:bg-white/15"}`} transition={{ duration: 0.5, ease: EXPO }} />}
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
    <h1 aria-label={text} className="text-[24px] font-semibold leading-[1.04] tracking-[-0.025em] lg:text-[clamp(24px,1.9vw,30px)]">
      {text.split(" ").map((w, wi) => (
        <span key={`${text}-${wi}`} aria-hidden="true">
          <span className="inline-block overflow-hidden pb-[.08em] -mb-[.08em] align-top">
            {[...w].map((c, ci) => {
              const d = n++ * 0.02;
              return <motion.span key={ci} className="inline-block" initial={{ y: "105%" }} animate={{ y: 0 }} transition={{ duration: 0.7, ease: EXPO, delay: d }}>{c}</motion.span>;
            })}
          </span>{" "}
        </span>
      ))}
    </h1>
  );
}

export function Count({ value, format = (n: number) => Math.round(n).toLocaleString("ru-RU"), className = "" }: { value: number; format?: (n: number) => string; className?: string }) {
  const mv = useMotionValue(0);
  const text = useTransform(mv, (v) => format(v));
  const [s, setS] = useState(format(0));
  useEffect(() => text.on("change", setS), [text]);
  useEffect(() => { const c = animate(mv, value || 0, { duration: 1.2, ease: EXPO }); return () => c.stop(); }, [value, mv]);
  return <span className={className}>{s}</span>;
}

export function Sheet({ open, onClose, title, children, testId, width = 460 }: { open: boolean; onClose: () => void; title: string; children: ReactNode; testId?: string; width?: number }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    if (open) window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [open, onClose]);
  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50">
          <motion.div className="absolute inset-0 bg-[rgba(10,16,22,.28)] backdrop-blur-[2px]" onClick={onClose} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} />
          <motion.aside role="dialog" aria-label={title} data-testid={testId}
            className="cb-float cb-scroll absolute bottom-3 right-3 top-3 flex flex-col overflow-y-auto rounded-[24px] max-sm:left-3"
            style={{ width: `min(${width}px, calc(100vw - 24px))` }}
            initial={{ x: 40, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={{ x: 30, opacity: 0, transition: { duration: 0.18 } }} transition={{ duration: 0.5, ease: EXPO }}>
            <div className="sticky top-0 z-[1] flex items-center justify-between gap-3 border-b border-[var(--cb-line)] bg-[var(--cb-float)] px-4 py-3">
              <b className="text-[16px] font-bold">{title}</b>
              <button type="button" data-testid="sheet-close" onClick={onClose} className="cb-btn cb-btn-ghost h-9 w-9 p-0" aria-label="Закрыть"><X size={17} /></button>
            </div>
            <div className="grid gap-3 p-4">{children}</div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}

export function Empty({ icon, title, hint, action }: { icon?: ReactNode; title: string; hint?: string; action?: ReactNode }) {
  return (
    <div className="grid place-items-center gap-2 px-6 py-8 text-center">
      {icon && <span className="cb-well grid h-12 w-12 place-items-center rounded-full text-[var(--cb-primary)]">{icon}</span>}
      <b className="text-[15px]">{title}</b>
      {hint && <p className="cb-muted max-w-sm text-[13px]">{hint}</p>}
      {action}
    </div>
  );
}

export function Loading({ label = "Загрузка…" }: { label?: string }) {
  return <div className="cb-muted flex items-center gap-2 p-6 text-[13px]"><Loader2 size={16} className="animate-spin" />{label}</div>;
}

export function SaveBar({ dirty, saving, onSave, onReset, savedAt }: { dirty: boolean; saving: boolean; onSave: () => void; onReset: () => void; savedAt?: number | null }) {
  return (
    <div className="sticky bottom-[88px] z-30 mt-5 flex justify-end lg:bottom-4">
      <div className="cb-float flex items-center gap-2 rounded-full p-1.5 pl-4">
        <span className="cb-muted text-[12.5px] font-semibold" data-testid="save-status">
          {saving ? "Сохраняем…" : dirty ? "Есть несохранённые изменения" : savedAt ? <span className="inline-flex items-center gap-1 text-[var(--cb-up)]"><Check size={14} />Сохранено</span> : "Все изменения сохранены"}
        </span>
        <Btn size="sm" variant="ghost" onClick={onReset} disabled={!dirty || saving} testId="reset-btn">Отменить</Btn>
        <Btn size="sm" variant="ink" onClick={onSave} disabled={!dirty} loading={saving} testId="save-btn">Сохранить</Btn>
      </div>
    </div>
  );
}

export function SecretField({ label, view, value, onChange, placeholder, testId, hint }: { label: string; view?: { set: boolean; masked: string }; value: string; onChange: (v: string) => void; placeholder?: string; testId?: string; hint?: ReactNode }) {
  return (
    <Field label={label} hint={hint ?? (view?.set ? `Сохранён: ${view.masked}. Оставьте поле пустым, чтобы не менять.` : "Не задан. Хранится в зашифрованном виде и не показывается повторно.")}>
      <input type="password" autoComplete="new-password" className="cb-input" data-testid={testId} value={value} placeholder={view?.set ? view.masked : placeholder} onChange={(e) => onChange(e.target.value)} />
    </Field>
  );
}
