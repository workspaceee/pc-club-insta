import { useEffect, useRef } from "react";
import { Bell, Bot, CalendarCheck, ReceiptText, UserRound } from "lucide-react";
import { BOOKING_STATUS, Chip } from "@/components/corbel/ui";
import { API, fmtTime, localDT } from "@/lib/api";

/** Receipt pictures are stored with the public URL they were sent with; in the panel load them from this backend. */
export const receiptSrc = (url: string) => { const i = url.indexOf("/api/receipts/"); return i >= 0 ? `${API}${url.slice(i + 4)}` : url; };

import { tx } from "@/lib/i18n";
const KIND: Record<string, string> = { reminder: tx("Напоминание"), reply: tx("Ответ"), clarify: tx("Уточнение"), booking: tx("Бронь"), unavailable: tx("Нет мест"), handoff: tx("Передача"), manual: tx("Вручную"), booking_update: tx("Изменение брони"), late_ok: tx("Опоздание"), late_shifted: tx("Сдвиг брони"), late_ask: tx("Опоздание"), greeting: tx("Приветствие"), attachment: tx("Вложение"), invalid: tx("Бронь невозможна"), pending: tx("Бронь ожидает"), receipt: tx("Чек брони") };
/** Pictures of a message (receipt tickets and images from Instagram). */
const images = (m: any) => (m.attachments || []).filter((a: any) => a.type === "image" && a.url);
const STATE: Record<string, string> = { queued: tx("в очереди"), sending: tx("отправка…"), sent: tx("отправлено"), failed: tx("не отправлено"), cancelled: tx("отменено") };

export function Thread({ messages, typing }: { messages: any[]; typing?: boolean }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages.length, typing]);
  return (
    <div className="grid gap-2 text-[13.5px]" data-testid="thread">
      {messages.map((m) => {
        const out = m.direction === "out";
        return (
          <div key={m.id} className={`flex flex-col ${out ? "items-end" : "items-start"}`} data-testid={`msg-${m.direction}`}>
            {(m.text || !images(m).length) && (
              <div className={`cb-bubble ${out ? (m.sender === "human" ? "human" : "out") : "in"}`}>{m.text || <i className="opacity-70">{tx("[вложение]")}</i>}</div>
            )}
            {images(m).map((a: any, i: number) => (
              <a key={i} href={receiptSrc(a.url)} target="_blank" rel="noreferrer" className={`${m.text ? "mt-1.5" : ""} block w-[200px] overflow-hidden rounded-[16px] bg-[var(--cb-surface-2)] shadow-[0_0_0_1px_var(--cb-line)] transition-transform hover:scale-[1.02]`} data-testid={a.kind === "receipt" ? "msg-receipt" : "msg-image"}>
                <img src={receiptSrc(a.url)} alt={a.kind === "receipt" ? tx("Чек брони") : tx("Изображение")} className="block h-auto w-full" loading="lazy"
                  onError={(e) => { e.currentTarget.style.display = "none"; const n = e.currentTarget.nextElementSibling as HTMLElement | null; if (n) n.dataset.unavailable = "1"; }} />
                {a.kind === "receipt" && <span className="cb-receipt-cap flex items-center gap-1.5 px-2.5 py-1.5 text-[11.5px] font-semibold"><ReceiptText size={13} />{tx("Чек брони")}<em className="cb-faint not-italic">{tx(" · ждёт повторного подтверждения")}</em></span>}
              </a>
            ))}
            <span className="cb-faint mt-1 flex items-center gap-1.5 px-1 text-[11px]">
              {out ? (m.sender === "human" ? <UserRound size={11} /> : m.sender === "system" ? <Bell size={11} /> : <Bot size={11} />) : null}
              {out && m.sender === "human" && <span>{m.meta?.by ? m.meta.by.split("@")[0] : tx("Менеджер")} ·</span>}
              {fmtTime(m.created_at)}
              {out && m.kind && <span>· {KIND[m.kind] || m.kind}</span>}
              {out && m.state && <span className={m.state === "failed" ? "text-[var(--cb-down)]" : ""}>· {STATE[m.state] || m.state}{m.error ? `: ${m.error}` : ""}</span>}
              {!out && m.processing === "skipped" && <span>{tx("· AI не отвечал ({0})", [m.skip_reason === "manual_mode" ? tx("ручной режим") : m.skip_reason])}</span>}
            </span>
          </div>
        );
      })}
      {typing && <div className="flex"><div className="cb-bubble in cb-typing cb-muted" data-testid="typing"><span /><span /><span /></div></div>}
      <div ref={end} />
    </div>
  );
}

const OUTCOME: Record<string, { label: string; tone: any }> = {
  reply: { label: tx("Ответ"), tone: "up" }, clarify: { label: tx("Уточнение"), tone: "sea" }, booking: { label: tx("Бронь создана"), tone: "up" },
  unavailable: { label: tx("Нет мест → альтернативы"), tone: "warn" }, handoff: { label: tx("Передача менеджеру"), tone: "down" }, skip: { label: tx("Пропущено"), tone: "" },
};

export function AIRuns({ runs }: { runs: any[] }) {
  if (!runs?.length) return <p className="cb-muted text-[13px]">{tx("Пока нет обработок.")}</p>;
  return (
    <ul className="grid gap-2" data-testid="ai-runs">
      {runs.map((r) => {
        const res = r.trace?.result;
        const o = OUTCOME[r.outcome.kind] || { label: r.outcome.kind, tone: "" };
        return (
          <li key={r.id} className="rounded-[16px] bg-[var(--cb-surface-2)] p-3 text-[12.5px] shadow-[inset_0_0_0_1px_var(--cb-line)]">
            <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2"><Chip tone={o.tone} dot>{o.label}</Chip><span className="cb-faint">{fmtTime(r.created_at)} · {r.trace?.latency_ms ? tx("{0} с", [(r.trace.latency_ms / 1000).toFixed(1)]) : ""}</span></div>
            {r.outcome.reason && <p className="mb-1"><b>{tx("Причина:")}</b> {r.outcome.reason}</p>}
            {res && <p className="cb-muted">{tx("намерение")} <b>{res.intent}</b> {tx("· действие")} <b>{res.action}</b> {tx("· уверенность")} <b>{Math.round(res.confidence * 100)}%</b>{res.sources?.length ? tx(" · источники: {0}", [res.sources.join(", ")]) : ""}</p>}
            {res?.extracted && Object.values(res.extracted).some((v) => v != null) && (
              <p className="cb-muted mt-1">{tx("извлечено: {0}", [Object.entries(res.extracted).filter(([, v]) => v != null).map(([k, v]) => `${k}=${v}`).join(", ")])}</p>
            )}
            {r.trace?.knowledge?.length > 0 && <p className="cb-faint mt-1">{tx("база знаний: {0}", [r.trace.knowledge.map((k: any) => k.title).join(" · ")])}</p>}
            {r.trace?.error && <p className="mt-1 text-[var(--cb-down)]">{r.trace.error}</p>}
          </li>
        );
      })}
    </ul>
  );
}

export function LinkedBookings({ bookings }: { bookings: any[] }) {
  if (!bookings?.length) return null;
  return (
    <ul className="grid gap-1.5">
      {bookings.map((b) => (
        <li key={b.id} className="flex items-center justify-between gap-2 rounded-[14px] bg-[var(--cb-surface-2)] px-3 py-2 text-[13px]">
          <span className="flex items-center gap-2"><CalendarCheck size={15} />{b.category_name} × {b.quantity} · {localDT(b.start_local)}–{b.end_local.slice(11)}{b.code && <span className="cb-faint text-[11.5px]">· {b.code}</span>}</span>
          <Chip tone={BOOKING_STATUS[b.status]?.tone}>{BOOKING_STATUS[b.status]?.label}</Chip>
        </li>
      ))}
    </ul>
  );
}
