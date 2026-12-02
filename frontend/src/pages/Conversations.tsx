import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Bot, ChevronDown, Hand, Instagram, MessageSquare, Pause, Play, Search, SendHorizontal, Sparkles } from "lucide-react";
import { Btn, CONV_STATUS, Chip, Empty, Loading, Pane, PillTabs } from "@/components/corbel/ui";
import { AIRuns, LinkedBookings, Thread } from "@/components/chat/Thread";
import { errText, fmtDateTime, useGet, useSend } from "@/lib/api";

import { tx } from "@/lib/i18n";
const FIELD_RU: Record<string, string> = { category: tx("Категория"), quantity: tx("Количество"), date: tx("Дата"), start_time: tx("Время"), duration_minutes: tx("Длительность, мин"), existing_booking: tx("Существующая бронь"), customer_name: tx("Имя клиента"), customer_phone: tx("Телефон") };
const TG: Record<string, string> = { queued: tx("в очереди"), sent: tx("отправлено"), error: tx("ошибка отправки"), not_configured: tx("Telegram не настроен"), disabled: tx("отключено в настройках") };
const DOT: Record<string, string> = { AUTO: "bg-[var(--cb-up)]", WAITING_HUMAN: "bg-[var(--cb-down)]", HUMAN_ACTIVE: "bg-[var(--cb-warn)]" };

const hue = (s: string) => [...(s || "x")].reduce((a, ch) => (a * 31 + ch.charCodeAt(0)) % 360, 7);
function Avatar({ c, size = 30 }: { c: any; size?: number }) {
  const name = who(c).replace("@", "");
  return <span className="cb-av relative text-[11px]" style={{ width: size, height: size, ["--h" as any]: hue(c?.customer_id || c?.id || name) }} aria-hidden="true">{name.slice(0, 2).toUpperCase()}
    <span className={`absolute -bottom-px -right-px h-2.5 w-2.5 rounded-full ring-2 ring-[var(--cb-float)] ${DOT[c?.status] || ""}`} /></span>;
}
const who = (c: any) => (c?.customer?.username ? `@${c.customer.username}` : c?.customer?.name || tx("Клиент"));

function Section({ title, children, open: initial = false, testId }: { title: string; children: React.ReactNode; open?: boolean; testId?: string }) {
  const [open, setOpen] = useState(initial);
  return (
    <div className="border-t border-[var(--cb-line)] first:border-t-0" data-testid={testId}>
      <button type="button" className="flex w-full items-center justify-between py-2.5 text-left text-[13px] font-bold" onClick={() => setOpen(!open)} aria-expanded={open}>
        {title}<ChevronDown size={15} className={`transition-transform duration-200 ${open ? "rotate-180" : ""}`} />
      </button>
      {open && <div className="pb-3">{children}</div>}
    </div>
  );
}

function Detail({ id }: { id: string }) {
  const q = useGet<any>(["conv", id], `/conversations/${id}`, { refetchInterval: 4000 });
  const send = useSend([["conv", id], ["convs"], ["conv-counts"], ["dashboard"]]);
  const [text, setText] = useState("");
  if (q.isLoading || !q.data) return <Pane><Loading /></Pane>;
  const { conversation: c, messages, ai_runs, bookings, in_window } = q.data;
  const act = async (a: string, msg: string, data?: any) => {
    try { const r = await send.mutateAsync({ url: `/conversations/${id}/${a}`, data }); toast.success(r?.answering ? tx("{0}. AI отвечает на {1} сообщ.", [msg, r.answering]) : msg); } catch (e) { toast.error(errText(e)); }
  };
  const reply = async () => {
    if (!text.trim()) return;
    try { await send.mutateAsync({ url: `/conversations/${id}/reply`, data: { text } }); setText(""); } catch (e) { toast.error(errText(e)); }
  };
  const st = CONV_STATUS[c.status];
  const lastIn = messages.length > 0 && messages[messages.length - 1].direction === "in";
  const blocked = c.channel === "instagram" && !in_window;
  return (
    <div className="grid min-w-0 items-start gap-3 2xl:grid-cols-[minmax(0,1fr)_320px]">
      <Pane className="flex min-w-0 flex-col !p-4" testId="conversation-detail">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-2.5"><Avatar c={c} size={36} /><div className="min-w-0">
            <b className="flex items-center gap-1.5 text-[15px]">{c.channel === "instagram" ? <Instagram size={14} /> : <Bot size={14} />}{who(c)}</b>
            <p className="cb-faint text-[11.5px]">{c.channel === "instagram" ? (in_window ? tx("Окно ответа Instagram открыто (24 ч)") : tx("24-часовое окно Instagram закрыто")) : tx("Тестовый чат панели")}</p>
            </div></div>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <Chip tone={st?.tone} dot testId="conv-status">{st?.label}</Chip>
            {c.status === "AUTO" && <Btn size="sm" variant="ghost" onClick={() => act("pause", tx("AI приостановлен"))} testId="pause-ai-btn"><Pause size={14} />{tx("Пауза AI")}</Btn>}
            {c.status === "WAITING_HUMAN" && <Btn size="sm" onClick={() => act("take", tx("Диалог в вашей работе"))} testId="take-btn"><Hand size={14} />{tx("Взять")}</Btn>}
            {c.status !== "AUTO" && lastIn && <Btn size="sm" onClick={() => act("resume", tx("AI снова ведёт диалог"), { answer_pending: true })} testId="resume-answer-btn" title={tx("AI ответит на последние сообщения клиента")}><Sparkles size={14} />{tx("AI, ответь")}</Btn>}
            {c.status !== "AUTO" && <Btn size="sm" variant="ink" onClick={() => act("resume", tx("AI снова ведёт диалог"))} testId="resume-ai-btn"><Play size={14} />{tx("Вернуть AI")}</Btn>}
          </div>
        </div>
        {c.status !== "AUTO" && (
          <div className="mb-2.5 rounded-[14px] bg-[var(--cb-down-soft)] px-3 py-2 text-[12.5px]" data-testid="handoff-banner">
            <b className="text-[var(--cb-down)]">{c.status === "HUMAN_ACTIVE" ? tx("Ведёт {0}", [c.assignee ? c.assignee.split("@")[0] : tx("менеджер")]) : tx("Ждёт менеджера")}.</b>{" "}
            {c.handoff?.reason ? <>{tx("Причина: {0}.", [c.handoff.reason])} </> : null}{tx("AI молчит, пока вы не вернёте диалог.")}
            {c.handoff?.telegram && <span className="cb-muted"> · Telegram: {TG[c.handoff.telegram] || c.handoff.telegram}</span>}
          </div>
        )}
        <div className="cb-scroll -mx-1 h-[min(52vh,480px)] overflow-y-auto px-1"><Thread messages={messages} /></div>
        <form className="mt-2.5 flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); reply(); }}>
          <textarea className="cb-textarea !min-h-[44px] !py-2.5" rows={1} value={text} disabled={blocked} data-testid="manager-reply-input"
            placeholder={blocked ? tx("Instagram не даёт ответить: клиент писал больше 24 ч назад") : tx("Ответить клиенту от имени менеджера…")}
            onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); reply(); } }} />
          <Btn type="submit" variant="ink" disabled={!text.trim() || blocked} loading={send.isPending} testId="manager-reply-btn" title={tx("Отправить")}><SendHorizontal size={15} /></Btn>
        </form>
        <p className="cb-faint mt-1 text-[11px]">{tx("Enter — отправить, Shift+Enter — новая строка. Ответ ставит AI на паузу в этом диалоге.")}</p>
      </Pane>
      <Pane className="!p-4 !pt-1.5" testId="conversation-side">
        {c.handoff && (
          <Section title={tx("Передача менеджеру")} open testId="handoff-card">
            <p className="cb-faint mb-1 text-[11.5px]">{fmtDateTime(c.handoff.at)}</p>
            <p className="mb-1 text-[13px] font-semibold">{c.handoff.reason}</p>
            <p className="cb-muted mb-1 text-[12.5px]">«{c.handoff.last_message}»</p>
            {Object.entries(c.handoff.collected || {}).length > 0 && <ul className="text-[12.5px]">{Object.entries(c.handoff.collected).map(([k, v]: any) => <li key={k}>{FIELD_RU[k] || k}: <b>{String(v)}</b></li>)}</ul>}
          </Section>
        )}
        {bookings?.length > 0 && <Section title={tx("Брони ({0})", [bookings.length])} open><LinkedBookings bookings={bookings} /></Section>}
        {Object.keys(c.booking_draft || {}).length > 0 && (
          <Section title={tx("Собрано для брони")} open><ul className="text-[12.5px]">{Object.entries(c.booking_draft).map(([k, v]: any) => <li key={k}>{FIELD_RU[k] || k}: <b>{String(v)}</b></li>)}</ul></Section>
        )}
        <Section title={tx("Решения AI ({0})", [ai_runs?.length || 0])} testId="ai-runs-section"><AIRuns runs={ai_runs} /></Section>
      </Pane>
    </div>
  );
}

export default function Conversations() {
  const { id } = useParams();
  const nav = useNavigate();
  const [filter, setFilter] = useState<string>("all");
  const [qs, setQs] = useState("");
  const status = filter === "all" ? "" : filter;
  const q = useGet<any>(["convs", status, qs], `/conversations?status=${status}&q=${encodeURIComponent(qs)}`, { refetchInterval: 8000 });
  const counts = q.data?.counts || {};
  return (
    <div className="grid items-start gap-3 lg:grid-cols-[320px_minmax(0,1fr)]">
      <Pane className={`min-w-0 !p-3 ${id ? "max-lg:hidden" : ""}`} testId="conversation-list">
        <div className="mb-2 grid gap-2">
          <PillTabs layoutId="conv-filter" variant="glass" label={tx("Фильтр")} value={filter} onSelect={setFilter}
            items={[{ id: "all", label: tx("Все") }, { id: "WAITING_HUMAN", label: tx("Ждут"), count: counts.WAITING_HUMAN }, { id: "HUMAN_ACTIVE", label: tx("Менеджер"), count: counts.HUMAN_ACTIVE }, { id: "AUTO", label: "AI" }]} />
          <label className="relative block">
            <Search size={14} className="cb-faint pointer-events-none absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
            <input className="cb-input !h-9 !pl-8 text-[13px]" placeholder={tx("Поиск по клиенту или тексту")} value={qs} onChange={(e) => setQs(e.target.value)} data-testid="conv-search" />
          </label>
        </div>
        {q.isLoading ? <Loading /> : !q.data?.items?.length ? <Empty icon={<MessageSquare size={18} />} title={tx("Диалогов нет")} hint={tx("Напишите в тестовый чат или подключите Instagram.")} /> : (
          <ul className="cb-scroll grid max-h-[calc(100dvh-260px)] min-h-[200px] gap-0.5 overflow-y-auto">
            {q.data.items.map((c: any) => (
              <li key={c.id}>
                <button data-testid={`conv-item-${c.id}`} onClick={() => nav(`/conversations/${c.id}`)} title={CONV_STATUS[c.status]?.label}
                  className={`cb-row flex w-full items-center gap-2.5 rounded-[12px] px-2 py-2 text-left ${id === c.id ? "bg-[var(--cb-glass-3)] shadow-[inset_0_0_0_1px_var(--cb-line)]" : ""}`}>
                  <Avatar c={c} />
                  <span className="grid min-w-0 flex-1 gap-0.5">
                  <span className="flex items-center justify-between gap-2">
                    <b className="flex min-w-0 items-center gap-1.5 truncate text-[13px]">
                      {c.channel === "instagram" ? <Instagram size={12} /> : <Bot size={12} />}{who(c)}
                    </b>
                    <span className="flex flex-none items-center gap-1.5">{c.unread > 0 && <span className="rounded-full bg-[var(--cb-pill)] px-1.5 text-[10.5px] font-bold leading-4 text-[var(--cb-on-pill)]">{c.unread}</span>}<span className="cb-faint text-[11px]">{fmtDateTime(c.last_message_at)}</span></span>
                  </span>
                  <span className="cb-muted truncate text-[12px]">{c.last_direction === "out" ? "→ " : ""}{c.last_text}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Pane>
      {id ? (
        <div className="min-w-0">
          <button className="cb-btn cb-btn-sm cb-btn-ghost mb-2 lg:!hidden" onClick={() => nav("/conversations")} data-testid="back-to-list">{tx("← Все диалоги")}</button>
          <Detail id={id} />
        </div>
      ) : (
        <Pane className="max-lg:hidden"><Empty icon={<MessageSquare size={18} />} title={tx("Выберите диалог")} hint={tx("Переписка, ответ от имени менеджера и решения AI.")} /></Pane>
      )}
    </div>
  );
}
