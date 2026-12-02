import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Bot, Hand, Instagram, MessageSquare, Pause, Play, Search, Send } from "lucide-react";
import { Btn, CONV_STATUS, Chip, Empty, Loading, Pane, PaneHead, PillTabs } from "@/components/corbel/ui";
import { AIRuns, LinkedBookings, Thread } from "@/components/chat/Thread";
import { errText, fmtDateTime, useGet, useSend } from "@/lib/api";

const FIELD_RU: Record<string, string> = { category: "Категория", quantity: "Количество", date: "Дата", start_time: "Время", duration_minutes: "Длительность, мин" };
const TG: Record<string, string> = { queued: "в очереди", sent: "отправлено", error: "ошибка отправки", not_configured: "Telegram не настроен", disabled: "отключено в настройках" };

const who = (c: any) => (c?.customer?.username ? `@${c.customer.username}` : c?.customer?.name || "Клиент");

function Detail({ id }: { id: string }) {
  const q = useGet<any>(["conv", id], `/conversations/${id}`, { refetchInterval: 5000 });
  const send = useSend([["conv", id], ["convs"], ["conv-counts"], ["dashboard"]]);
  if (q.isLoading || !q.data) return <Loading />;
  const { conversation: c, messages, ai_runs, bookings, in_window } = q.data;
  const act = async (a: string, msg: string) => {
    try { await send.mutateAsync({ url: `/conversations/${id}/${a}` }); toast.success(msg); } catch (e) { toast.error(errText(e)); }
  };
  const st = CONV_STATUS[c.status];
  return (
    <div className="grid gap-4 2xl:grid-cols-[minmax(0,1fr)_360px]">
      <Pane className="flex min-h-[520px] flex-col" testId="conversation-detail">
        <PaneHead title={<span className="flex items-center gap-2">{c.channel === "instagram" ? <Instagram size={17} /> : <MessageSquare size={17} />}{who(c)}</span>}
          hint={c.channel === "instagram" ? (in_window ? "Окно ответа Instagram открыто (24 ч)" : "24-часовое окно Instagram закрыто — автоответ невозможен") : "Тестовый чат панели"}
          right={<>
            <Chip tone={st?.tone} dot testId="conv-status">{st?.label}</Chip>
            {c.status === "AUTO" && <Btn size="sm" onClick={() => act("pause", "AI приостановлен")} testId="pause-ai-btn"><Pause size={14} />Приостановить AI</Btn>}
            {c.status === "WAITING_HUMAN" && <Btn size="sm" onClick={() => act("take", "Диалог в вашей работе")} testId="take-btn"><Hand size={14} />Взять в работу</Btn>}
            {c.status !== "AUTO" && <Btn size="sm" variant="ink" onClick={() => act("resume", "AI снова ведёт диалог")} testId="resume-ai-btn"><Play size={14} />Вернуть AI</Btn>}
          </>} />
        {c.status !== "AUTO" && (
          <div className="mb-4 rounded-[16px] bg-[var(--cb-down-soft)] p-3.5 text-[13px]" data-testid="handoff-banner">
            <b className="text-[var(--cb-down)]">Автоответы приостановлены.</b> {c.handoff?.reason ? <>Причина: {c.handoff.reason}.</> : null} Ответьте клиенту в Instagram, затем нажмите «Вернуть AI».
            {c.handoff?.telegram && <span className="cb-muted block pt-1">Telegram-уведомление: {TG[c.handoff.telegram] || c.handoff.telegram}</span>}
          </div>
        )}
        <div className="cb-scroll -mx-1 max-h-[62vh] flex-1 overflow-y-auto px-1"><Thread messages={messages} /></div>
      </Pane>
      <div className="grid content-start gap-4">
        {c.handoff && (
          <Pane testId="handoff-card"><PaneHead title="Передача менеджеру" hint={fmtDateTime(c.handoff.at)} />
            <p className="mb-2 text-[13.5px]"><b>{c.handoff.reason}</b></p>
            <p className="cb-muted mb-2 text-[13px]">«{c.handoff.last_message}»</p>
            {Object.entries(c.handoff.collected || {}).length > 0 && <ul className="text-[13px]">{Object.entries(c.handoff.collected).map(([k, v]: any) => <li key={k}>{FIELD_RU[k] || k}: <b>{String(v)}</b></li>)}</ul>}
          </Pane>
        )}
        {Object.keys(c.booking_draft || {}).length > 0 && (
          <Pane><PaneHead title="Собрано для брони" /><ul className="text-[13px]">{Object.entries(c.booking_draft).map(([k, v]: any) => <li key={k}>{FIELD_RU[k] || k}: <b>{String(v)}</b></li>)}</ul></Pane>
        )}
        {bookings?.length > 0 && <Pane><PaneHead title="Брони из этого диалога" /><LinkedBookings bookings={bookings} /></Pane>}
        <Pane><PaneHead title="Решения AI" hint="Что поняла модель и что сделал backend" /><AIRuns runs={ai_runs} /></Pane>
      </div>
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
    <div className="grid gap-4 xl:grid-cols-[380px_minmax(0,1fr)]">
      <Pane className="min-w-0" testId="conversation-list">
        <div className="mb-3 grid gap-3">
          <PillTabs layoutId="conv-filter" variant="glass" label="Фильтр" value={filter} onSelect={setFilter}
            items={[{ id: "all", label: "Все" }, { id: "WAITING_HUMAN", label: "Ждут", count: counts.WAITING_HUMAN }, { id: "HUMAN_ACTIVE", label: "У менеджера", count: counts.HUMAN_ACTIVE }, { id: "AUTO", label: "AI" }]} />
          <label className="relative"><Search size={15} className="cb-faint absolute left-3.5 top-1/2 -translate-y-1/2" /><input className="cb-input pl-9" placeholder="Поиск по клиенту или тексту" value={qs} onChange={(e) => setQs(e.target.value)} data-testid="conv-search" /></label>
        </div>
        {q.isLoading ? <Loading /> : !q.data?.items?.length ? <Empty icon={<Send size={20} />} title="Диалогов пока нет" hint="Напишите в тестовый чат или подключите Instagram." /> : (
          <ul className="cb-scroll grid max-h-[70vh] gap-1 overflow-y-auto">
            {q.data.items.map((c: any) => (
              <li key={c.id}>
                <button data-testid={`conv-item-${c.id}`} onClick={() => nav(`/conversations/${c.id}`)} className={`cb-row grid w-full gap-1 rounded-[16px] px-3 py-2.5 text-left ${id === c.id ? "bg-[var(--cb-glass-3)] shadow-[inset_0_0_0_1px_var(--cb-line)]" : ""}`}>
                  <span className="flex items-center justify-between gap-2">
                    <b className="flex min-w-0 items-center gap-1.5 truncate text-[13.5px]">{c.channel === "instagram" ? <Instagram size={13} /> : <Bot size={13} />}{who(c)}</b>
                    <span className="flex items-center gap-1.5">{c.unread > 0 && <span className="h-2 w-2 rounded-full bg-[var(--cb-down)]" />}<span className="cb-faint text-[11.5px]">{fmtDateTime(c.last_message_at)}</span></span>
                  </span>
                  <span className="cb-muted truncate text-[12.5px]">{c.last_direction === "out" ? "→ " : ""}{c.last_text}</span>
                  <span><Chip tone={CONV_STATUS[c.status]?.tone}>{CONV_STATUS[c.status]?.label}</Chip></span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Pane>
      {id ? <Detail id={id} /> : <Pane><Empty icon={<MessageSquare size={20} />} title="Выберите диалог" hint="Здесь будет переписка, причины передачи и решения AI." /></Pane>}
    </div>
  );
}
