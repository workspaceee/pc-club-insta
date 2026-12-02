import { useEffect, useRef } from "react";
import { Bell, Bot, CalendarCheck, UserRound } from "lucide-react";
import { BOOKING_STATUS, Chip } from "@/components/corbel/ui";
import { fmtTime, localDT } from "@/lib/api";

const KIND: Record<string, string> = { reminder: "Напоминание", reply: "Ответ", clarify: "Уточнение", booking: "Бронь", unavailable: "Нет мест", handoff: "Передача", manual: "Вручную", booking_update: "Изменение брони", late_ok: "Опоздание", late_shifted: "Сдвиг брони", late_ask: "Опоздание", greeting: "Приветствие", attachment: "Вложение", invalid: "Бронь невозможна", pending: "Бронь ожидает" };
const STATE: Record<string, string> = { queued: "в очереди", sending: "отправка…", sent: "отправлено", failed: "не отправлено", cancelled: "отменено" };

export function Thread({ messages, typing }: { messages: any[]; typing?: boolean }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages.length, typing]);
  return (
    <div className="grid gap-2 text-[13.5px]" data-testid="thread">
      {messages.map((m) => {
        const out = m.direction === "out";
        return (
          <div key={m.id} className={`flex flex-col ${out ? "items-end" : "items-start"}`} data-testid={`msg-${m.direction}`}>
            <div className={`cb-bubble ${out ? (m.sender === "human" ? "human" : "out") : "in"}`}>{m.text || <i className="opacity-70">[вложение]</i>}</div>
            <span className="cb-faint mt-1 flex items-center gap-1.5 px-1 text-[11px]">
              {out ? (m.sender === "human" ? <UserRound size={11} /> : m.sender === "system" ? <Bell size={11} /> : <Bot size={11} />) : null}
              {out && m.sender === "human" && <span>{m.meta?.by ? m.meta.by.split("@")[0] : "Менеджер"} ·</span>}
              {fmtTime(m.created_at)}
              {out && m.kind && <span>· {KIND[m.kind] || m.kind}</span>}
              {out && m.state && <span className={m.state === "failed" ? "text-[var(--cb-down)]" : ""}>· {STATE[m.state] || m.state}{m.error ? `: ${m.error}` : ""}</span>}
              {!out && m.processing === "skipped" && <span>· AI не отвечал ({m.skip_reason === "manual_mode" ? "ручной режим" : m.skip_reason})</span>}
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
  reply: { label: "Ответ", tone: "up" }, clarify: { label: "Уточнение", tone: "sea" }, booking: { label: "Бронь создана", tone: "up" },
  unavailable: { label: "Нет мест → альтернативы", tone: "warn" }, handoff: { label: "Передача менеджеру", tone: "down" }, skip: { label: "Пропущено", tone: "" },
};

export function AIRuns({ runs }: { runs: any[] }) {
  if (!runs?.length) return <p className="cb-muted text-[13px]">Пока нет обработок.</p>;
  return (
    <ul className="grid gap-2" data-testid="ai-runs">
      {runs.map((r) => {
        const res = r.trace?.result;
        const o = OUTCOME[r.outcome.kind] || { label: r.outcome.kind, tone: "" };
        return (
          <li key={r.id} className="rounded-[16px] bg-[var(--cb-surface-2)] p-3 text-[12.5px] shadow-[inset_0_0_0_1px_var(--cb-line)]">
            <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2"><Chip tone={o.tone} dot>{o.label}</Chip><span className="cb-faint">{fmtTime(r.created_at)} · {r.trace?.latency_ms ? `${(r.trace.latency_ms / 1000).toFixed(1)} с` : ""}</span></div>
            {r.outcome.reason && <p className="mb-1"><b>Причина:</b> {r.outcome.reason}</p>}
            {res && <p className="cb-muted">намерение <b>{res.intent}</b> · действие <b>{res.action}</b> · уверенность <b>{Math.round(res.confidence * 100)}%</b>{res.sources?.length ? ` · источники: ${res.sources.join(", ")}` : ""}</p>}
            {res?.extracted && Object.values(res.extracted).some((v) => v != null) && (
              <p className="cb-muted mt-1">извлечено: {Object.entries(res.extracted).filter(([, v]) => v != null).map(([k, v]) => `${k}=${v}`).join(", ")}</p>
            )}
            {r.trace?.knowledge?.length > 0 && <p className="cb-faint mt-1">база знаний: {r.trace.knowledge.map((k: any) => k.title).join(" · ")}</p>}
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
          <span className="flex items-center gap-2"><CalendarCheck size={15} />{b.category_name} × {b.quantity} · {localDT(b.start_local)}–{b.end_local.slice(11)}</span>
          <Chip tone={BOOKING_STATUS[b.status]?.tone}>{BOOKING_STATUS[b.status]?.label}</Chip>
        </li>
      ))}
    </ul>
  );
}
