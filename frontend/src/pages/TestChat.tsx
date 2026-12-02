import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { BrainCircuit, ClipboardList, Copy, MessagesSquare, RotateCcw, SendHorizontal } from "lucide-react";
import { Btn, CONV_STATUS, Chip, Pane, PaneHead } from "@/components/corbel/ui";
import { AIRuns, LinkedBookings, Thread } from "@/components/chat/Thread";
import { errText, useApi, useGet, useSend } from "@/lib/api";

import { tx } from "@/lib/i18n";
const SAMPLES = [tx("Хочу забронировать два компьютера на 19:00"), tx("Два VIP на три часа, завтра"), tx("Сколько стоит час на PS5?"), tx("А завтра кто-нибудь будет на смене?"), tx("Позовите администратора")];
const newSession = () => `sim-${Date.now().toString(36)}`;

export default function TestChat() {
  const nav = useNavigate();
  const api = useApi();
  const [session, setSession] = useState(() => localStorage.getItem("cb-sim") || newSession());
  const [text, setText] = useState("");
  const [lastExt, setLastExt] = useState<{ id: string; text: string } | null>(null);
  const q = useGet<any>(["sim", session], `/simulator/${session}`, { refetchInterval: 1500 });
  const send = useSend([["sim", session], ["convs"]]);
  const conv = q.data?.conversation;
  const submit = async (t: string, ext?: string) => {
    if (!t.trim()) return;
    localStorage.setItem("cb-sim", session);
    const external_id = ext || `mid.${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;
    try {
      const r = await send.mutateAsync({ url: "/simulator/messages", data: { session_id: session, text: t, external_id } });
      if (r.duplicate) toast.info(tx("Повторная доставка отклонена: сообщение с этим ID уже обработано"));
      setLastExt({ id: external_id, text: t });
      setText("");
    } catch (e) { toast.error(errText(e)); }
  };
  const reset = () => { const s = newSession(); setSession(s); localStorage.setItem("cb-sim", s); setLastExt(null); };
  const resume = async () => { try { await api.post(`/conversations/${conv.id}/resume`); q.refetch(); toast.success(tx("AI снова ведёт диалог")); } catch (e) { toast.error(errText(e)); } };
  return (
    <div className="grid items-start gap-3 lg:grid-cols-[minmax(0,620px)_minmax(0,1fr)]">
      <Pane className="flex flex-col !p-4" testId="test-chat">
        <PaneHead icon={<MessagesSquare />} title={tx("Переписка как в Direct")} hint={tx("Тот же путь, что и из Instagram. Ответ остаётся в панели.")}
          right={<>{conv && <Chip tone={CONV_STATUS[conv.status]?.tone} dot testId="sim-status">{CONV_STATUS[conv.status]?.label}</Chip>}<Btn size="sm" onClick={reset} testId="sim-reset-btn"><RotateCcw size={14} />{tx("Новый клиент")}</Btn></>} />
        {conv && conv.status !== "AUTO" && (
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-[16px] bg-[var(--cb-down-soft)] p-3 text-[13px]" data-testid="sim-handoff">
            <span><b className="text-[var(--cb-down)]">{tx("Диалог передан менеджеру.")}</b> {tx("{0} — AI больше не отвечает.", [conv.handoff?.reason])}</span>
            <span className="flex gap-2"><Btn size="sm" onClick={() => nav(`/conversations/${conv.id}`)}>{tx("Открыть диалог")}</Btn><Btn size="sm" variant="ink" onClick={resume} testId="sim-resume-btn">{tx("Вернуть AI")}</Btn></span>
          </div>
        )}
        <div className="cb-scroll -mx-1 mb-3 h-[min(46vh,420px)] overflow-y-auto px-1 text-[13.5px]">
          {q.data?.messages?.length ? <Thread messages={q.data.messages} typing={q.data.processing} /> : <div className="grid h-full place-items-center"><div className="grid justify-items-center gap-2 text-center"><span className="cb-ico !h-11 !w-11 !rounded-full"><MessagesSquare /></span><b className="text-[14px]">{tx("Начните переписку")}</b><p className="cb-muted max-w-[300px] text-[12.5px]">{tx("Напишите сообщение от имени клиента или выберите пример ниже — AI ответит так же, как в Direct.")}</p></div></div>}
        </div>
        <div className="cb-noscroll -mx-1 mb-2.5 flex gap-1.5 overflow-x-auto px-1">{SAMPLES.map((s) => <button key={s} className="cb-btn cb-btn-sm flex-none !h-8 !px-3 text-[12px]" onClick={() => submit(s)} data-testid="sim-sample">{s}</button>)}</div>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); submit(text); }}>
          <input className="cb-input !h-11" value={text} onChange={(e) => setText(e.target.value)} placeholder={tx("Сообщение клиента…")} data-testid="sim-input" />
          <Btn type="submit" variant="ink" loading={send.isPending} testId="sim-send-btn" title={tx("Отправить")}><SendHorizontal size={15} /><span className="max-sm:hidden">{tx("Отправить")}</span></Btn>
        </form>
        {lastExt && <button className="cb-faint mt-2 inline-flex items-center gap-1.5 self-start text-[12px] hover:underline" onClick={() => submit(lastExt.text, lastExt.id)} data-testid="sim-duplicate-btn"><Copy size={12} />{tx("Повторить последнее событие с тем же ID (проверка дублей)")}</button>}
      </Pane>
      <div className="grid content-start gap-3">
        {q.data?.conversation?.booking_draft && Object.keys(q.data.conversation.booking_draft).length > 0 && (
          <Pane><PaneHead icon={<ClipboardList />} title={tx("Собрано для брони")} /><pre className="cb-code block whitespace-pre-wrap p-3">{JSON.stringify(q.data.conversation.booking_draft, null, 1)}</pre></Pane>
        )}
        <Pane testId="sim-ai-runs"><PaneHead icon={<BrainCircuit />} title={tx("Решения AI")} hint={tx("Структурированный результат модели и действие backend")} /><AIRuns runs={q.data?.ai_runs || []} /></Pane>
      </div>
    </div>
  );
}
